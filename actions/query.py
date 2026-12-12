"""Pure helpers for filtering and ranking Firestore rows (no I/O, easy to unit-test).

Firestore in this project stores *every* value as a string (``"Runs": "3216"``), with
inconsistent whitespace and casing. Server-side ``order_by`` therefore sorts
lexicographically ("999" > "3216"), so we filter and rank in Python instead.
"""
import re
from typing import Any, Dict, Iterable, List, Optional, Sequence

Row = Dict[str, Any]

_NUM = re.compile(r"-?\d+(?:\.\d+)?")

# Canonical team -> every spelling that shows up in the data or in user queries.
TEAM_ALIASES: Dict[str, List[str]] = {
    "Chennai Super Kings": ["csk", "chennai super kings", "chennai"],
    "Mumbai Indians": ["mi", "mumbai indians", "mumbai"],
    "Royal Challengers Bengaluru": ["rcb", "royal challengers bengaluru", "royal challengers bangalore", "bengaluru", "bangalore"],
    "Kolkata Knight Riders": ["kkr", "kolkata knight riders", "kolkata"],
    "Delhi Capitals": ["dc", "dd", "delhi capitals", "delhi daredevils", "delhi"],
    "Sunrisers Hyderabad": ["srh", "sunrisers hyderabad", "sunrisers"],
    "Rajasthan Royals": ["rr", "rajasthan royals", "rajasthan"],
    "Punjab Kings": ["pbks", "pk", "kxip", "punjab kings", "kings xi punjab", "punjab"],
    "Gujarat Titans": ["gt", "gti", "gujarat titans", "gujarat"],
    "Lucknow Super Giants": ["lsg", "lucknow super giants", "lucknow"],
    "Deccan Chargers": ["dch", "deccan chargers", "deccan"],
    "Kochi Tuskers Kerala": ["ktk", "kochi tuskers kerala", "kochi"],
    "Pune Warriors India": ["pwi", "pune warriors india", "pune warriors"],
    "Rising Pune Supergiants": ["rps", "rising pune supergiant", "rising pune supergiants"],
    "Gujarat Lions": ["gl", "gujarat lions"],
}
TEAM_SHORT: Dict[str, str] = {
    "Chennai Super Kings": "CSK", "Mumbai Indians": "MI", "Royal Challengers Bengaluru": "RCB",
    "Kolkata Knight Riders": "KKR", "Delhi Capitals": "DC", "Sunrisers Hyderabad": "SRH",
    "Rajasthan Royals": "RR", "Punjab Kings": "PK", "Gujarat Titans": "GT",
    "Lucknow Super Giants": "LSG", "Deccan Chargers": "DCH", "Kochi Tuskers Kerala": "KTK",
    "Pune Warriors India": "PWI", "Rising Pune Supergiants": "RPS", "Gujarat Lions": "GL",
}


def norm(value: Any) -> str:
    """Casefold, drop dots/stray punctuation and collapse whitespace."""
    text = str(value if value is not None else "").casefold().replace(".", " ")
    return re.sub(r"[^\w/() ]+|\s+", " ", text).strip()


def to_number(value: Any) -> Optional[float]:
    """Parse '3,216', '79*', '3/17', '16.67%' -> leading number, else None."""
    if isinstance(value, (int, float)):
        return float(value)
    match = _NUM.search(str(value or "").replace(",", ""))
    return float(match.group()) if match else None


def canonical_team(name: Any) -> Optional[str]:
    """Map 'csk', 'Chennai', 'chennai super kings' ... to the canonical full name."""
    needle = norm(name)
    if not needle:
        return None
    for full, aliases in TEAM_ALIASES.items():
        if needle == norm(full) or needle in aliases:
            return full
    # Looser: an alias appears as a whole word inside the text ("the mumbai team").
    words = set(needle.split())
    for full, aliases in TEAM_ALIASES.items():
        for alias in aliases:
            if (" " in alias and alias in needle) or alias in words:
                return full
    return None


def text_matches(value: Any, needle: Any) -> bool:
    """Every word of ``needle`` occurs (as a substring) in ``value``; case/space-insensitive."""
    hay, words = norm(value), norm(needle).split()
    return bool(words) and all(w in hay for w in words)


def team_matches(value: Any, team: Any) -> bool:
    """True if ``value`` (e.g. 'KKR, GTI' or 'Kolkata Knight Riders') mentions ``team``."""
    full = canonical_team(team)
    if not full:
        return text_matches(value, team)
    hay = norm(value)
    tokens = set(re.split(r"[ ,/()]+", hay))
    for alias in TEAM_ALIASES[full]:
        if " " in alias:
            if alias in hay:
                return True
        elif alias in tokens or (len(alias) > 4 and alias in hay):
            return True
    return False


def pick_field(row: Row, candidates: Sequence[str]) -> Optional[str]:
    """First candidate column that actually exists in ``row``."""
    for name in candidates:
        if name in row:
            return name
    return None


def sort_rows(rows: Iterable[Row], key: Optional[str], descending: bool = True) -> List[Row]:
    """Numeric sort on ``key``; rows without a number go last. No key -> unchanged."""
    rows = list(rows)
    if not key:
        return rows
    have = [r for r in rows if to_number(r.get(key)) is not None]
    missing = [r for r in rows if to_number(r.get(key)) is None]
    have.sort(key=lambda r: to_number(r.get(key)), reverse=descending)
    return have + missing


def person_matches(row_name: Any, query: Any) -> bool:
    """Initials-aware person match: 'Virat Kohli' ~ 'V Kohli', 'Rohit Sharma' !~ 'I Sharma'.

    The last word of ``query`` is the surname and must be a word of ``row_name``; any
    leading words must each agree with some other word of the row name, either as a
    prefix of it or as the initial it abbreviates.
    """
    q, r = norm(query).split(), norm(row_name).replace("*", "").split()
    if not q or not r:
        return False
    surname, lead = q[-1], q[:-1]
    if surname not in r:
        return False
    others = list(r)
    others.remove(surname)
    for token in lead:
        if not any(o.startswith(token) or token.startswith(o) or (len(o) == 1 and token[0] == o) for o in others):
            return False
    return True
