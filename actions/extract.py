"""Fill slots from the raw user message when NLU did not tag entities.

The NLU training data only annotates a few entities, so ``player_name``, ``year`` and
``team_name`` were almost never filled and every question returned the unfiltered
leaderboard. These deterministic extractors close that gap. Slot values coming from
NLU always win; extraction only fills the gaps.
"""
import logging
import re
import time
from typing import Any, Dict, List, Optional, Set

import settings
from actions import firestore_client
from actions.query import TEAM_ALIASES, norm

logger = logging.getLogger(__name__)

_LIMIT = re.compile(r"\b(?:top|best|first|highest|last)\s+(\d{1,2})\b|\b(\d{1,2})\s+(?:best|highest|top|most)\b", re.I)
MAX_LIMIT = 10

_YEAR = re.compile(r"\b(20(?:0[89]|1\d|2[0-5]))\b")

# What people type -> a word that appears in the stored stadium name.
VENUE_ALIASES = {
    "wankhede": "wankhede", "chepauk": "chidambaram", "chidambaram": "chidambaram",
    "chinnaswamy": "chinnaswamy", "eden gardens": "eden", "eden": "eden",
    "kotla": "jaitley", "arun jaitley": "jaitley", "motera": "narendra", "narendra modi": "narendra",
    "mohali": "bindra", "bindra": "bindra", "uppal": "rajiv", "rajiv gandhi": "rajiv",
    "sawai mansingh": "sawai", "brabourne": "brabourne", "dy patil": "patil", "ekana": "ekana",
    "dharamsala": "himachal", "guwahati": "barsapara", "barsapara": "barsapara",
    "visakhapatnam": "rajasekhara", "ranchi": "jsca", "raipur": "shaheed", "cuttack": "barabati",
    "barabati": "barabati", "holkar": "holkar", "indore": "holkar", "nagpur": "vidarbha",
    "sharjah": "sharjah", "sheikh zayed": "zayed", "abu dhabi": "zayed", "dubai": "dubai",
    "wanderers": "wanderers", "kingsmead": "kingsmead", "newlands": "newlands",
    "centurion": "supersport", "supersport": "supersport", "kochi": "nehru", "kimberley": "diamond",
}

# Words that can never start/continue a player name.
STOPWORDS: Set[str] = set("""
a about after all an and any are as at be been best by can career centuries century consecutive did do does
fastest fifties fifty first for from get give had has have he her him his how hundred hundreds in innings ipl is it its
many match matches most of on or other over overall per played player players record records result results
runs score scored scores season seasons show side six sixes stats status tell than that the their them there this
to top total tournament was were what when where which who whom whose will with won wickets wicket year years
against vs versus between highest lowest average averages strike rate rates economy economical bowler batsman
batting bowling captain coach umpire hit took taken take hat trick ducks duck catches catch title titles win wins
""".split())


def _team_mentions(text: str) -> List[str]:
    """Canonical teams mentioned in ``text``, in order of appearance."""
    found = []
    low = norm(text)
    for full, aliases in TEAM_ALIASES.items():
        for alias in aliases:
            m = re.search(r"(?<!\w)%s(?!\w)" % re.escape(alias), low)
            if m:
                found.append((m.start(), full))
                break
    found.sort()
    return [full for _, full in found]


def _venue(text: str) -> Optional[str]:
    low = norm(text)
    for alias in sorted(VENUE_ALIASES, key=len, reverse=True):
        if re.search(r"(?<!\w)%s(?!\w)" % re.escape(alias), low):
            return VENUE_ALIASES[alias]
    return None


_players_cache: Dict[str, Any] = {"at": 0.0, "index": {}}


def known_players() -> Dict[str, List[List[str]]]:
    """surname -> list of the other words of known full names (from Firestore, cached)."""
    if _players_cache["index"] and time.monotonic() - _players_cache["at"] < settings.FIRESTORE_CACHE_TTL:
        return _players_cache["index"]
    names: List[str] = []
    for collection, column in (("All_Players_Records", "Name"), ("IPL_Players_Overall_Data_2008_2024", "Player")):
        try:
            names += [r.get(column, "") for r in firestore_client.fetch_rows(collection)]
        except Exception:
            logger.warning("could not load %s for player extraction", collection, exc_info=True)
    index: Dict[str, List[List[str]]] = {}
    for name in set(names):
        words = norm(name).replace("*", "").split()
        if words and len(words[-1]) >= 3:
            index.setdefault(words[-1], []).append(words[:-1])
    if index:
        _players_cache.update(at=time.monotonic(), index=index)
    return index


def _player(text: str, index: Dict[str, List[List[str]]]) -> Optional[str]:
    words = re.findall(r"[a-z']+", text.casefold())
    team_words = {w for aliases in TEAM_ALIASES.values() for a in aliases for w in a.split()}
    for i, word in enumerate(words):
        if word in STOPWORDS or word in team_words or word not in index:
            continue
        # Pull in the preceding word only if it fits a known first name / initial for this surname.
        if i > 0:
            prev = words[i - 1]
            if prev not in STOPWORDS and prev not in team_words and any(
                any(t.startswith(prev) or prev.startswith(t) or (len(t) == 1 and prev[0] == t) for t in lead)
                for lead in index[word]
            ):
                return "%s %s" % (prev, word)
        return word
    return None


def extract_limit(text: str) -> Optional[int]:
    """'top 5 ...' -> 5 (capped at MAX_LIMIT); None when the user gave no count."""
    m = _LIMIT.search(text or "")
    n = int(m.group(1) or m.group(2)) if m else 0
    return min(n, MAX_LIMIT) if n > 0 else None


def extract_slots(text: str, players: Optional[Dict[str, List[List[str]]]] = None) -> Dict[str, Any]:
    """Slots inferred from ``text``: year, team, opponent, venue, player_name."""
    out: Dict[str, Any] = {}
    if not text:
        return out
    years = _YEAR.findall(text)
    if years:
        out["year"] = years[0]
    teams = _team_mentions(text)
    if teams:
        out["team"] = teams[0]
        out["team_name"] = teams[0]
    if len(teams) > 1:
        out["opponent"] = teams[1]
    venue = _venue(text)
    if venue:
        out["venue"] = venue
        out["ground"] = venue
    index = known_players() if players is None else players
    player = _player(text, index) if index else None
    if player:
        out["player_name"] = player
    return out


class ExtractedSlots:
    """Tracker wrapper: ``get_slot`` returns the NLU slot, else the value extracted from the message."""

    def __init__(self, tracker: Any):
        self._tracker = tracker
        text = (getattr(tracker, "latest_message", None) or {}).get("text") or ""
        self.limit = extract_limit(text)
        try:
            self._extracted = extract_slots(text)
        except Exception:
            logger.warning("slot extraction failed", exc_info=True)
            self._extracted = {}

    def get_slot(self, name: str) -> Any:
        value = self._tracker.get_slot(name)
        if isinstance(value, str) and not value.strip():
            value = None
        return value if value else self._extracted.get(name)
