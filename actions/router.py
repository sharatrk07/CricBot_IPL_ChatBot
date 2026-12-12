"""Keyword router: answer from Firestore when Rasa's NLU has no confident intent.

Rasa only recognises phrasings it was trained on; many natural questions ("Suresh Raina
top 5 highest scores") fall below its confidence threshold. This router reads the same
signals the actions use (player, teams, year, "top N", topic words) and runs the matching
action directly, so those questions are still answered from the curated data.
"""
import inspect
import logging
import re
from typing import Any, Dict, List, Optional

from rasa_sdk import Action
from rasa_sdk.executor import CollectingDispatcher

import settings
from actions import actions as actions_module, team_actions
from actions.extract import ExtractedSlots

logger = logging.getLogger(__name__)

# (topic regex, action names tried in order). First rule that yields an answer wins.
TOPIC_RULES: List[tuple] = [
    (r"hat.?trick", ["action_ipl_hat_tricks"]),
    (r"orange cap|purple cap|\bcap holders?\b", ["action_cap_holders"]),
    (r"points table|standings|league table", ["action_ipl_points_table"]),
    (r"umpire", ["action_umpire_data"]),
    (r"all.?rounder", ["action_top_allrounders"]),
    (r"captain", ["action_ipl_captains_records"]),
    (r"most (ipl )?(titles|trophies)|most successful team|won the most (ipl )?(titles|trophies)|champions?\b",
     ["action_most_successful_team"]),
    (r"\bducks?\b", ["action_most_ducks_in_career"]),
    (r"catch", ["action_highest_catches"]),
    (r"fastest (century|hundred|100)", ["action_fastest_centuries"]),
    (r"fastest (fifty|50)", ["action_fastest_fifties"]),
    (r"partnership", ["action_highest_partnerships", "action_career_partnerships"]),
    (r"economy|economical", ["action_most_economical"]),
    (r"strike.?rate", ["action_highest_strike_rates_all_time"]),
    (r"high(est)? scores?|top scores?|best scores?|top \d+ scores?|biggest scores?",
     ["action_player_highest_scores", "action_highest_scores_innings"]),
    (r"\bsix(es)?\b", ["action_most_sixes_all_time"]),
    (r"centur|hundred|\btons?\b", ["action_most_centuries"]),
    (r"fift(y|ies)|half.?cent|\b50s\b", ["action_most_fifties"]),
    (r"wickets?|bowl", ["action_most_wickets_in_ipl"]),
    (r"\bruns?\b|\bscor(e|ed|er|ers)\b|batsm|batter|average", ["action_most_runs_overall"]),
]


class _Tracker:
    """Just enough of rasa_sdk.Tracker for the actions: the message text and (empty) slots."""

    def __init__(self, text: str):
        self.latest_message = {"text": text}

    def get_slot(self, name: str) -> Any:
        return None


def _registry() -> Dict[str, type]:
    reg = {}
    for module in (actions_module, team_actions):
        for _, cls in inspect.getmembers(module, inspect.isclass):
            if issubclass(cls, Action) and cls.__module__ == module.__name__ and not cls.__name__.startswith("_"):
                reg[cls().name()] = cls
    return reg


def _run(name: str, text: str) -> Optional[Dict[str, Any]]:
    cls = _registry().get(name)
    if cls is None:
        return None
    dispatcher = CollectingDispatcher()
    cls().run(dispatcher, _Tracker(text), {})
    for message in dispatcher.messages:
        reply = message.get("text")
        if reply and reply != settings.FALLBACK_TEXT:
            custom = message.get("custom") or {}
            return {"text": reply, "table": custom.get("table"), "title": custom.get("title")}
    return None


def candidates(text: str) -> List[str]:
    """Ordered action names worth trying for ``text``."""
    low = text.casefold()
    slots = ExtractedSlots(_Tracker(text))
    year, player = slots.get_slot("year"), slots.get_slot("player_name")
    team, opponent, ground = slots.get_slot("team"), slots.get_slot("opponent"), slots.get_slot("ground")
    names: List[str] = []

    if team and opponent:
        names.append("action_head_to_head_by_ground" if ground else "action_head_to_head")
    elif team and ground:
        names.append("action_team_ground_performance")
    if year and not player and not team and re.search(r"wicket|bowl", low):
        names.append("action_bowler_impact_by_year")
    if year and re.search(r"run|bat|perform|score|stat|did|how", low) and (player or not team):
        names.append("action_player_impact_by_season")
    for pattern, rule_names in TOPIC_RULES:
        if re.search(pattern, low):
            names += rule_names
    if team and not opponent and re.search(r"record|win|won|perform|how good|overall|season", low):
        names.append("action_team_overall_record")
    return list(dict.fromkeys(names))


def answer(text: str) -> Optional[Dict[str, Any]]:
    """Best Firestore answer ({text, table, title}) for a free-text question, or None."""
    for name in candidates(text):
        try:
            reply = _run(name, text)
        except Exception:
            logger.exception("router: %s failed", name)
            continue
        if reply:
            logger.info("router answered %r via %s", text, name)
            return reply
    return None
