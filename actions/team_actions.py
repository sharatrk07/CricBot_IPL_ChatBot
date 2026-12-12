"""Team-level actions (records, head-to-head, venues, season summaries).

The old code pointed at collections that do not exist in Firestore (Head_To_Head,
Team_Matches, ...). These actions compute the same answers from the two real
collection families:

* ``<TEAM>_with_All``              - per opponent+ground win/loss tallies for one team
* ``Overall_Match_Results_<TEAM>`` - one row per match (Season, Versus, Venue, Result)
"""
import logging
from collections import Counter, OrderedDict
from typing import Any, Dict, List, Optional, Text, Tuple

from rasa_sdk import Tracker
from rasa_sdk.events import AllSlotsReset
from rasa_sdk.executor import CollectingDispatcher

from actions import firestore_client
from actions.base import FALLBACK_TEXT, FirebaseAction, slot
from actions.extract import ExtractedSlots
from actions.query import TEAM_SHORT, Row, canonical_team, team_matches, text_matches, to_number

logger = logging.getLogger(__name__)

_WITH_ALL = {"PK": "PBKS_with_All", "RCB": "RCB_With_All"}
_TALLY_COLS = {"Against", "Ground", "Total", "No Result", "Opponent"}

# IPL champions by season (public record), used by Action_most_successful_team.
CHAMPIONS = OrderedDict([
    (2008, "Rajasthan Royals"), (2009, "Deccan Chargers"), (2010, "Chennai Super Kings"),
    (2011, "Chennai Super Kings"), (2012, "Kolkata Knight Riders"), (2013, "Mumbai Indians"),
    (2014, "Kolkata Knight Riders"), (2015, "Mumbai Indians"), (2016, "Sunrisers Hyderabad"),
    (2017, "Mumbai Indians"), (2018, "Chennai Super Kings"), (2019, "Mumbai Indians"),
    (2020, "Mumbai Indians"), (2021, "Chennai Super Kings"), (2022, "Gujarat Titans"),
    (2023, "Chennai Super Kings"), (2024, "Kolkata Knight Riders"), (2025, "Royal Challengers Bengaluru"),
])


def with_all_collection(team: str) -> str:
    short = TEAM_SHORT[team]
    return _WITH_ALL.get(short, "%s_with_All" % short)


def results_collection(team: str) -> str:
    return "Overall_Match_Results_%s" % TEAM_SHORT[team]


def tally(rows: List[Row], team: str) -> Dict[str, int]:
    """Sum wins/losses/no-results over ``<TEAM>_with_All`` rows."""
    out = {"won": 0, "lost": 0, "no_result": 0, "total": 0}
    for r in rows:
        own = next((c for c in r if c not in _TALLY_COLS), None)  # the column named after the team
        out["won"] += int(to_number(r.get(own)) or 0)
        out["lost"] += int(to_number(r.get("Opponent")) or 0)
        out["no_result"] += int(to_number(r.get("No Result")) or 0)
        out["total"] += int(to_number(r.get("Total")) or 0)
    return out


def describe(team: str, t: Dict[str, int], scope: str = "") -> str:
    decided = t["won"] + t["lost"]
    pct = 100.0 * t["won"] / decided if decided else 0.0
    ties = t["total"] - decided - t["no_result"]
    text = "%s%s: %d matches - %d won, %d lost" % (team, scope, t["total"], t["won"], t["lost"])
    if t["no_result"]:
        text += ", %d no result" % t["no_result"]
    if ties > 0:
        text += ", %d tied/other" % ties
    return text + " (win %.1f%%)." % pct


class TeamAction(FirebaseAction):
    """Base: resolves team/opponent/ground slots, then calls ``answer``."""

    needs_opponent = False
    needs_ground = False

    def collection_name(self) -> Text:  # not used; kept for the base contract
        return ""

    def slots(self, tracker: Tracker) -> Tuple[Optional[str], Optional[str], Optional[str]]:
        team = canonical_team(slot(tracker, "team") or slot(tracker, "team_name"))
        opp = canonical_team(slot(tracker, "opponent") or slot(tracker, "opponent_team"))
        ground = slot(tracker, "ground") or slot(tracker, "venue")
        return team, opp, ground

    def answer(self, team: str, opponent: Optional[str], ground: Optional[str], tracker: Tracker) -> Optional[str]:
        raise NotImplementedError

    def run(self, dispatcher: CollectingDispatcher, tracker: Tracker, domain: Dict[Text, Any]) -> List[Dict[Text, Any]]:
        tracker = ExtractedSlots(tracker)
        team, opp, ground = self.slots(tracker)
        message = None
        if team and not (self.needs_opponent and not opp) and not (self.needs_ground and not ground):
            try:
                message = self.answer(team, opp, ground, tracker)
            except Exception:
                logger.exception("%s failed", self.name())
        dispatcher.utter_message(text=message or FALLBACK_TEXT)
        return [AllSlotsReset()]

    def record(self, team: str, opponent: Optional[str] = None, ground: Optional[str] = None) -> Dict[str, int]:
        rows = firestore_client.fetch_rows(with_all_collection(team))
        if opponent:
            rows = [r for r in rows if team_matches(r.get("Against"), opponent)]
        if ground:
            rows = [r for r in rows if text_matches(r.get("Ground"), ground)]
        return tally(rows, team)


class _Overall(TeamAction):
    def answer(self, team, opponent, ground, tracker):
        t = self.record(team, opponent, ground)
        return describe(team, t, " overall") if t["total"] else None


class _VsOpponent(TeamAction):
    needs_opponent = True

    def answer(self, team, opponent, ground, tracker):
        t = self.record(team, opponent, ground)
        return describe(team, t, " vs %s" % opponent) if t["total"] else None


class _AtGround(TeamAction):
    needs_ground = True

    def answer(self, team, opponent, ground, tracker):
        t = self.record(team, opponent, ground)
        return describe(team, t, " at %s" % ground) if t["total"] else None


class Action_team_win_percentage(_Overall):
    pass


class action_team_overall_record(_Overall):
    pass


class Action_team_home_away_performance(_Overall):
    pass


class Action_head_to_head(_VsOpponent):
    pass


class action_team_opponent_record(_VsOpponent):
    pass


class action_team_performance_by_opponent(_VsOpponent):
    pass


class Action_team_performance_against_opponent(_VsOpponent):
    pass


class action_team_ground_performance(_AtGround):
    pass


class action_team_home_ground_record(_AtGround):
    pass


class Action_team_performance_at_venue(_AtGround):
    pass


class action_head_to_head_by_ground(TeamAction):
    needs_opponent = True
    needs_ground = True

    def answer(self, team, opponent, ground, tracker):
        t = self.record(team, opponent, ground)
        return describe(team, t, " vs %s at %s" % (opponent, ground)) if t["total"] else None


class action_team_no_result_matches(TeamAction):
    def answer(self, team, opponent, ground, tracker):
        rows = [r for r in firestore_client.fetch_rows(results_collection(team))
                if "no result" in r.get("Result", "").casefold()]
        if opponent:
            rows = [r for r in rows if team_matches(r.get("Versus"), opponent)]
        if not rows:
            return "%s has no recorded no-result matches." % team
        recent = sorted(rows, key=lambda r: to_number(r.get("Season")) or 0, reverse=True)[:3]
        lines = ["%s: vs %s at %s" % (r.get("Season"), r.get("Versus"), r.get("Venue")) for r in recent]
        return "%s has had %d no-result matches. Most recent:\n%s" % (team, len(rows), "\n".join(lines))


class action_most_dominant_team_at_venue(TeamAction):
    needs_ground = True

    def run(self, dispatcher, tracker, domain):
        tracker = ExtractedSlots(tracker)
        ground = slot(tracker, "ground") or slot(tracker, "venue")
        message = None
        if ground:
            best: List[Tuple[float, int, str, Dict[str, int]]] = []
            for team in TEAM_SHORT:
                try:
                    t = tally([r for r in firestore_client.fetch_rows(with_all_collection(team))
                               if text_matches(r.get("Ground"), ground)], team)
                except Exception:
                    continue
                decided = t["won"] + t["lost"]
                if decided >= 3:
                    best.append((t["won"] / decided, t["won"], team, t))
            if best:
                best.sort(reverse=True)
                pct, _, team, t = best[0]
                message = "Most dominant at %s (min. 3 decided matches): %s" % (ground, describe(team, t))
        dispatcher.utter_message(text=message or FALLBACK_TEXT)
        return [AllSlotsReset()]


class _Seasons(TeamAction):
    """Per-season win/loss summary, or the match list when a season is given."""

    def answer(self, team, opponent, ground, tracker):
        rows = firestore_client.fetch_rows(results_collection(team))
        season = slot(tracker, "season") or slot(tracker, "year")
        if opponent:
            rows = [r for r in rows if team_matches(r.get("Versus"), opponent)]
        if season:
            rows = [r for r in rows if r.get("Season") == str(season)]
            if not rows:
                return None
            lines = ["%s - vs %s at %s: %s" % (r.get("Date"), r.get("Versus"), r.get("Venue"), r.get("Result"))
                     for r in rows[:5]]
            more = "\n...and %d more." % (len(rows) - 5) if len(rows) > 5 else ""
            return "%s in %s:\n%s%s" % (team, season, "\n".join(lines), more)
        if not rows:
            return None
        wins, played = Counter(), Counter()
        for r in rows:
            played[r.get("Season")] += 1
            if r.get("Result", "").startswith(team) and " won" in r.get("Result", ""):
                wins[r.get("Season")] += 1
        seasons = sorted(played, key=lambda s: to_number(s) or 0, reverse=True)[:6]
        lines = ["%s: won %d of %d" % (s, wins[s], played[s]) for s in seasons]
        return "%s season by season (latest first):\n%s" % (team, "\n".join(lines))


class Action_team_results_by_year(_Seasons):
    pass


class Action_team_season_performance(_Seasons):
    pass


class Action_team_matches(_Seasons):
    pass


class Action_most_successful_team(FirebaseAction):
    def collection_name(self) -> Text:
        return ""

    def run(self, dispatcher, tracker, domain):
        titles = Counter(CHAMPIONS.values())
        n = titles.most_common(1)[0][1]
        leaders = [t for t, c in titles.most_common() if c == n]
        ranked = ", ".join("%s (%d)" % (t, c) for t, c in titles.most_common(4))
        last = max(CHAMPIONS)
        dispatcher.utter_message(
            text="%s %s the most IPL titles with %d each. Top teams: %s. Latest champion (%d): %s."
            % (" and ".join(leaders), "have" if len(leaders) > 1 else "has", n, ranked, last, CHAMPIONS[last]))
        return []
