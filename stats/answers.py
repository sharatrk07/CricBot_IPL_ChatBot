"""Answer stat questions from the ball-by-ball database (see stats/build.py).

Handles: run / six / four / wicket leaders, one player's batting or bowling record, a
player's top innings and batter-against-bowler matchups, optionally narrowed by season,
team or opponent.

It answers only when it understands *every* word of the question. Anything else ("most
runs conceded", "fastest fifty") returns None and is left to the rest of the bot, because
silently ignoring a word would give a confident answer to a different question.
"""
import logging
import re
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import settings
from actions.extract import extract_limit
from actions.query import TEAM_ALIASES, TEAM_SHORT
from stats.build import DATABASE

logger = logging.getLogger(__name__)

# What people type -> the scorecard name in the database. Needed where initials are not enough.
ALIASES = {
    "virat": "V Kohli", "virat kohli": "V Kohli", "king kohli": "V Kohli",
    "rohit": "RG Sharma", "rohit sharma": "RG Sharma", "hitman": "RG Sharma",
    "rahul sharma": "R Sharma", "ishant sharma": "I Sharma", "abhishek sharma": "Abhishek Sharma",
    "msd": "MS Dhoni", "mahendra singh dhoni": "MS Dhoni",
    "abd": "AB de Villiers", "de villiers": "AB de Villiers",
    "sky": "SA Yadav", "suryakumar": "SA Yadav", "suryakumar yadav": "SA Yadav",
    "kuldeep yadav": "Kuldeep Yadav", "umesh yadav": "UT Yadav",
    "hardik": "HH Pandya", "hardik pandya": "HH Pandya", "krunal pandya": "KH Pandya",
    "yuvraj": "Yuvraj Singh", "harbhajan": "Harbhajan Singh", "rinku singh": "RK Singh",
    "sehwag": "V Sehwag", "jadeja": "RA Jadeja", "dwayne bravo": "DJ Bravo", "bravo": "DJ Bravo",
}

# The database holds scorecard names ("MS Dhoni"); full names for well-known players.
FULL_NAMES = {
    "MS Dhoni": "Mahendra Singh Dhoni", "V Kohli": "Virat Kohli", "RG Sharma": "Rohit Gurunath Sharma",
    "SK Raina": "Suresh Kumar Raina", "KL Rahul": "Kannaur Lokesh Rahul",
    "AB de Villiers": "Abraham Benjamin de Villiers", "CH Gayle": "Christopher Henry Gayle",
    "DA Warner": "David Andrew Warner", "JJ Bumrah": "Jasprit Jasbirsingh Bumrah",
    "HH Pandya": "Hardik Himanshu Pandya", "KH Pandya": "Krunal Himanshu Pandya",
    "RA Jadeja": "Ravindrasinh Anirudhsinh Jadeja", "R Ashwin": "Ravichandran Ashwin",
    "SA Yadav": "Suryakumar Ashok Yadav", "YS Chahal": "Yuzvendra Singh Chahal",
    "DJ Bravo": "Dwayne John Bravo", "V Sehwag": "Virender Sehwag", "G Gambhir": "Gautam Gambhir",
    "S Dhawan": "Shikhar Dhawan", "SV Samson": "Sanju Viswanath Samson", "RR Pant": "Rishabh Rajendra Pant",
    "AD Russell": "Andre Dwayne Russell", "JC Buttler": "Joseph Charles Buttler",
    "SP Narine": "Sunil Philip Narine", "SL Malinga": "Separamadu Lasith Malinga",
    "SS Iyer": "Shreyas Santosh Iyer", "AM Rahane": "Ajinkya Madhukar Rahane",
}

# Chat spellings.
SHORTHAND = {"wt": "what", "wat": "what", "wht": "what", "whats": "what", "whos": "who", "fullform": "full form",
             "fullname": "full name", "abt": "about", "plz": "please", "pls": "please"}
# Words that may surround a name in "what is the full form of X" / "who is X".
PROFILE_WORDS = set("who what is the of full form name me tell about please can you give".split())

# Words that carry no extra condition. A word outside this set (and not a player, team or
# season) means the question asks for something this module cannot work out.
FILLER = set("""
a all and are as at batsman batsmen batter batters batting best biggest bowler bowlers bowling by
career did do does ever far for four fours from get getter getters got had has have he his history hit
hits hitter hitters how in individual innings ipl is knock knocks leader leaders leading made many match
me most much number of on one overall performance player players please record records run runs
score scored scorer scorers scores season seasons show single six sixes so stat stats t20 take taken
taker takers tell the time top total tournament vs versus against was were what which who whom
whose wicket wickets with year give list an numbers highest 4s 6s
""".split())

LEADER_WORDS = {"most", "top", "leading", "highest", "best", "leader", "leaders", "biggest"}
SEASON_PHRASES = r"\b(?:this|last|latest|current|recent) (?:season|year|ipl)\b"


class _Question:
    """The parts of a question that were understood."""

    def __init__(self):
        self.players: List[str] = []       # player ids, in order of mention
        self.ambiguous: List[str] = []     # names to offer when a surname is shared
        self.ambiguous_word = ""
        self.team: Optional[str] = None
        self.opponent: Optional[str] = None
        self.season: Optional[int] = None
        self.limit: Optional[int] = None
        self.words: List[str] = []         # what is left after removing the parts above


def _connect(path: Path) -> sqlite3.Connection:
    db = sqlite3.connect("file:%s?mode=ro" % path, uri=True)
    db.row_factory = sqlite3.Row
    return db


def _player_index(db) -> Tuple[Dict[str, str], Dict[str, List[Tuple[str, str, int]]]]:
    """(full name -> id, surname -> [(name, id, matches)] most-capped first)."""
    full, surnames = {}, {}
    rows = db.execute("SELECT p.id, p.name, COUNT(a.match_id) AS n FROM players p "
                      "JOIN appearances a ON a.player_id = p.id GROUP BY p.id ORDER BY n DESC").fetchall()
    for r in rows:
        key = r["name"].lower().replace("'", "")
        full.setdefault(key, r["id"])
        surnames.setdefault(key.split()[-1], []).append((r["name"], r["id"], r["n"]))
    return full, surnames


def _resolve_surname(first: Optional[str], group) -> Tuple[Optional[str], int, list]:
    """(player id, words consumed, candidates) for a surname optionally preceded by ``first``."""
    consumed = 1
    if first and first not in FILLER:
        narrowed = [g for g in group if g[0].lower().split()[0] == first]
        narrowed = narrowed or [g for g in group if len(g[0].split()) > 1 and g[0][0].lower() == first[0]
                                and g[0].split()[0].isupper()]
        if narrowed:
            group, consumed = narrowed, 2
    # A shared surname means the famous one only when they are far more capped than the next.
    if len(group) == 1 or group[0][2] >= 2.5 * group[1][2]:
        return group[0][1], consumed, []
    return None, consumed, group


def _find_players(words: List[str], full, surnames, q: _Question) -> List[str]:
    """Remove player names from ``words``, recording them on ``q``."""
    by_name = {alias: full.get(name.lower()) for alias, name in ALIASES.items()}
    left: List[str] = []
    i = 0
    while i < len(words):
        for size in (4, 3, 2, 1):  # longest exact name or alias first
            phrase = " ".join(words[i:i + size])
            pid = by_name.get(phrase) or (full.get(phrase) if size > 1 else None)
            if len(words[i:i + size]) == size and pid:
                q.players.append(pid)
                i += size
                break
        else:
            word = words[i]
            nxt = words[i + 1] if i + 1 < len(words) else None
            if nxt in surnames and word not in FILLER:  # "<first name> <surname>"
                pid, used, group = _resolve_surname(word, surnames[nxt])
                if used == 2:
                    _record(q, pid, group, nxt)
                    i += 2
                    continue
            if word in surnames and word not in FILLER:
                pid, _, group = _resolve_surname(None, surnames[word])
                _record(q, pid, group, word)
            else:
                left.append(word)
            i += 1
    return left


def _record(q: _Question, pid, group, word) -> None:
    if pid:
        q.players.append(pid)
    else:
        q.ambiguous = [g[0] for g in group[:5]]
        q.ambiguous_word = word.title()


def _find_teams(text: str, q: _Question) -> str:
    found = []
    pairs = sorted(((a, full) for full, aliases in TEAM_ALIASES.items() for a in aliases),
                   key=lambda p: -len(p[0]))
    for alias, team in pairs:
        pattern = r"\b%s\b" % re.escape(alias)
        match = re.search(pattern, text)
        while match:
            before = text[:match.start()].split()
            against = bool(before) and before[-1] in ("vs", "versus", "against", "v")
            found.append((match.start(), team, against))
            text = text[:match.start()] + "_" * len(alias) + text[match.end():]
            match = re.search(pattern, text)
    for _, team, against in sorted(found):
        if against or q.team:
            q.opponent = team
        else:
            q.team = team
    return re.sub(r"_+", " ", text)


def parse(db, text: str) -> Optional[_Question]:
    q = _Question()
    low = text.lower().replace("'s ", " ").replace("’s ", " ").replace("'", "")
    low = " ".join(re.findall(r"[a-z0-9]+", low))
    low = re.sub(r"\bhead to head\b", "vs", low)
    q.limit = extract_limit(low)
    low = re.sub(r"\b(top|best|first|highest|last) \d{1,2}\b", r"\1", low)
    low = re.sub(r"\b\d{1,2} (best|highest|top|most)\b", r"\1", low)

    if re.search(SEASON_PHRASES, low):
        q.season = db.execute("SELECT MAX(season) FROM matches").fetchone()[0]
        low = re.sub(SEASON_PHRASES, " ", low)
    years = re.findall(r"\b20\d\d\b", low)
    if len(years) > 1 or (years and q.season):
        return None
    if years:
        q.season = int(years[0])
        low = low.replace(years[0], " ")

    low = _find_teams(low, q)
    full, surnames = _player_index(db)
    q.words = _find_players(low.split(), full, surnames, q)
    if any(w not in FILLER for w in q.words):
        return None
    return q


# -- answers ------------------------------------------------------------------

def _value(number: Any) -> Any:
    """The UI table hides zeros, so spell them out."""
    return "None" if number in (0, None) else number


def _where(q: _Question, team_column="i.team", opponent_column="i.opponent", team=True):
    clauses, args = ["1=1"], []
    if q.season:
        clauses.append("m.season = ?")
        args.append(q.season)
    if team and q.team:
        clauses.append("%s = ?" % team_column)
        args.append(q.team)
    if q.opponent:
        clauses.append("%s = ?" % opponent_column)
        args.append(q.opponent)
    return " AND ".join(clauses), args


def _scope(db, q: _Question) -> str:
    if q.season:
        parts = ["IPL %d" % q.season]
    else:
        first, last = db.execute("SELECT MIN(season), MAX(season) FROM matches").fetchone()
        parts = ["IPL %d-%d" % (first, last)]
    if q.team:
        parts.append("for " + TEAM_SHORT.get(q.team, q.team))
    if q.opponent:
        parts.append("against " + TEAM_SHORT.get(q.opponent, q.opponent))
    return " ".join(parts)


def _name(db, pid: str) -> str:
    return db.execute("SELECT name FROM players WHERE id = ?", (pid,)).fetchone()[0]


def _reply(title: str, rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    lines = ["%d. %s - %s" % (i, r["Name"], ", ".join("%s: %s" % (k, v) for k, v in r.items() if k != "Name"))
             for i, r in enumerate(rows, 1)]
    return {"text": title + "\n\n" + "\n".join(lines), "table": rows, "title": title}


def _nothing(subject: str, scope: str) -> Dict[str, Any]:
    return {"text": "I have no record of %s in %s." % (subject, scope), "table": None, "title": None}


def leaders(db, q: _Question, stat: str) -> Dict[str, Any]:
    view, label = ("bowling_innings", "Wickets") if stat == "wickets" else ("batting_innings", stat.title())
    where, args = _where(q)
    rows = db.execute(
        "SELECT p.name, SUM(i.%s) AS total, COUNT(*) AS innings FROM %s i "
        "JOIN matches m ON m.id = i.match_id JOIN players p ON p.id = i.player_id WHERE %s "
        "GROUP BY i.player_id HAVING total > 0 ORDER BY total DESC, innings, p.name LIMIT ?"
        % (stat, view, where), args + [q.limit or settings.RESULT_LIMIT]).fetchall()
    scope = _scope(db, q)
    if not rows:
        return _nothing(label.lower(), scope)
    return _reply("Most %s, %s" % (label.lower(), scope),
                  [{"Name": r["name"], label: r["total"], "Innings": r["innings"], "Seasons": scope} for r in rows])


def batting_record(db, q: _Question, pid: str) -> Dict[str, Any]:
    where, args = _where(q)
    r = db.execute(
        "SELECT COUNT(*) AS innings, SUM(runs) AS runs, SUM(balls) AS balls, SUM(fours) AS fours, "
        "SUM(sixes) AS sixes, SUM(out) AS outs, MAX(runs) AS best, SUM(runs >= 100) AS hundreds, "
        "SUM(runs BETWEEN 50 AND 99) AS fifties FROM batting_innings i JOIN matches m ON m.id = i.match_id "
        "WHERE i.player_id = ? AND " + where, [pid] + args).fetchone()
    name, scope = _name(db, pid), _scope(db, q)
    if not r["innings"]:
        return _nothing("%s batting" % name, scope)
    return _reply("%s batting, %s" % (name, scope), [{
        "Name": name, "Runs": _value(r["runs"]), "Innings": r["innings"], "Highest score": _value(r["best"]),
        "Average": round(r["runs"] / r["outs"], 2) if r["outs"] else "Not dismissed",
        "Strike rate": round(100.0 * r["runs"] / r["balls"], 2) if r["balls"] else "None",
        "Hundreds": _value(r["hundreds"]), "Fifties": _value(r["fifties"]),
        "Fours": _value(r["fours"]), "Sixes": _value(r["sixes"]), "Seasons": scope}])


def bowling_record(db, q: _Question, pid: str) -> Dict[str, Any]:
    where, args = _where(q)
    base = "FROM bowling_innings i JOIN matches m ON m.id = i.match_id WHERE i.player_id = ? AND " + where
    r = db.execute("SELECT COUNT(*) AS innings, SUM(balls) AS balls, SUM(runs) AS runs, "
                   "SUM(wickets) AS wickets " + base, [pid] + args).fetchone()
    name, scope = _name(db, pid), _scope(db, q)
    if not r["innings"]:
        return _nothing("%s bowling" % name, scope)
    best = db.execute("SELECT wickets, runs " + base + " ORDER BY wickets DESC, runs LIMIT 1", [pid] + args).fetchone()
    return _reply("%s bowling, %s" % (name, scope), [{
        "Name": name, "Wickets": _value(r["wickets"]), "Innings": r["innings"],
        "Best figures": "%d/%d" % (best["wickets"], best["runs"]),
        "Economy": round(6.0 * r["runs"] / r["balls"], 2) if r["balls"] else "None",
        "Average": round(r["runs"] / r["wickets"], 2) if r["wickets"] else "None", "Seasons": scope}])


def top_innings(db, q: _Question) -> Dict[str, Any]:
    where, args = _where(q)
    if q.players:
        where, args = where + " AND i.player_id = ?", args + [q.players[0]]
    rows = db.execute(
        "SELECT p.name, i.runs, i.balls, i.opponent, i.out, m.date FROM batting_innings i "
        "JOIN matches m ON m.id = i.match_id JOIN players p ON p.id = i.player_id WHERE " + where +
        " ORDER BY i.runs DESC, i.balls, m.date LIMIT ?", args + [q.limit or settings.RESULT_LIMIT]).fetchall()
    scope = _scope(db, q)
    who = _name(db, q.players[0]) if q.players else None
    if not rows:
        return _nothing("%s batting" % who if who else "any innings", scope)
    return _reply("%s highest scores, %s" % (who or "IPL", scope), [{
        "Name": r["name"], "Runs": "%d%s" % (r["runs"], "" if r["out"] else "*"), "Balls": r["balls"],
        "Against": r["opponent"],
        "Date": datetime.strptime(r["date"], "%Y-%m-%d").strftime("%b %d, %Y")} for r in rows])


def matchup(db, q: _Question) -> Dict[str, Any]:
    first, second = q.players[0], q.players[1]

    def is_bowler(pid):
        faced, bowled = db.execute("SELECT (SELECT COUNT(*) FROM deliveries WHERE batter_id = ?), "
                                   "(SELECT COUNT(*) FROM deliveries WHERE bowler_id = ?)", (pid, pid)).fetchone()
        return bowled > faced

    batter, bowler = (second, first) if is_bowler(first) and not is_bowler(second) else (first, second)
    where, args = _where(q, team=False, opponent_column="d.bowling_team")
    r = db.execute(
        "SELECT COUNT(*) AS deliveries, SUM(d.wides = 0) AS balls, SUM(d.runs_batter) AS runs, "
        "SUM(d.is_four) AS fours, SUM(d.is_six) AS sixes, "
        "SUM((SELECT COUNT(*) FROM wickets w WHERE w.delivery_id = d.id AND w.bowler_credit = 1 "
        "AND w.player_out_id = d.batter_id)) AS outs "
        "FROM deliveries d JOIN matches m ON m.id = d.match_id "
        "WHERE d.super_over = 0 AND d.batter_id = ? AND d.bowler_id = ? AND " + where,
        [batter, bowler] + args).fetchone()
    title = "%s vs %s" % (_name(db, batter), _name(db, bowler))
    scope = _scope(db, q)
    if not r["deliveries"]:
        return _nothing(title, scope)
    return _reply("%s, %s" % (title, scope), [{
        "Name": title, "Runs": _value(r["runs"]), "Balls": r["balls"], "Dismissals": _value(r["outs"]),
        "Strike rate": round(100.0 * r["runs"] / r["balls"], 2) if r["balls"] else "None",
        "Fours": _value(r["fours"]), "Sixes": _value(r["sixes"]), "Seasons": scope}])


def _route(db, q: _Question) -> Optional[Dict[str, Any]]:
    words = set(q.words)
    text = " ".join(q.words)
    stat = ("wickets" if words & {"wicket", "wickets"} else
            "sixes" if words & {"six", "sixes", "6s"} else
            "fours" if words & {"four", "fours", "4s"} else
            "runs" if words & {"run", "runs", "score", "scores", "scored", "scorer", "scorers"} else None)
    one_innings = bool(re.search(r"\b(?:in (?:a|an|one|single) (?:single )?(?:innings|match))\b", text))
    top_scores = bool(re.search(r"\b(?:highest|best|top|biggest) (?:individual )?(?:scores?|innings|knocks?)\b", text))
    versus = bool(words & {"vs", "versus", "against"})

    if q.ambiguous:
        if not (stat or versus or q.season or words & {"stats", "record"}):
            return None
        return {"text": "Which %s do you mean: %s?" % (q.ambiguous_word, ", ".join(q.ambiguous)),
                "table": None, "title": None}
    if len(q.players) == 2:
        return matchup(db, q) if versus and not q.team and not one_innings else None
    if len(q.players) > 2:
        return None

    if top_scores or (one_innings and stat == "runs"):
        # "CSK highest score" usually means a team total, which this module does not answer.
        if stat in ("wickets", "sixes", "fours") or (not q.players and (q.team or q.opponent)):
            return None
        return top_innings(db, q)
    if one_innings:
        return None
    if q.players:
        pid = q.players[0]
        if stat == "wickets" or words & {"bowling"}:
            return bowling_record(db, q, pid)
        if stat or words & {"batting"}:
            return batting_record(db, q, pid)
        if words & {"stats", "stat", "record", "performance", "numbers"} or q.season or q.opponent:
            bowled, faced = db.execute("SELECT (SELECT COUNT(*) FROM deliveries WHERE bowler_id = ?), "
                                       "(SELECT COUNT(*) FROM deliveries WHERE batter_id = ?)",
                                       (pid, pid)).fetchone()
            return (bowling_record if bowled > faced else batting_record)(db, q, pid)
        return None
    if stat and words & (LEADER_WORDS | {"scorer", "scorers", "takers", "taker", "hitters"}):
        return leaders(db, q, stat)
    return None


def _expand(text: str) -> str:
    low = re.sub(r"['’]s\b", "", text.lower()).replace("'", "").replace("’", "")  # "Dhoni's" -> "dhoni"
    return " ".join(SHORTHAND.get(w, w) for w in re.findall(r"[a-z0-9]+", low))


def profile(db, text: str) -> Optional[Dict[str, Any]]:
    """"MS Dhoni full form", "who is Kohli" or just a player's name."""
    words = text.split()
    full, surnames = _player_index(db)
    q = _Question()
    left = _find_players([w for w in words if w not in PROFILE_WORDS], full, surnames, q)
    if left or len(q.players) + bool(q.ambiguous) != 1:
        return None
    if q.ambiguous:
        return {"text": "Which %s do you mean: %s?" % (q.ambiguous_word, ", ".join(q.ambiguous)),
                "table": None, "title": None}
    pid = q.players[0]
    name = _name(db, pid)
    buttons = ["%s stats" % name, "%s top 5 highest scores" % name]
    if re.search(r"\bfull (?:form|name)\b", text):
        said = ("%s's full name is %s. 🏏 Want to see their numbers?" % (name, FULL_NAMES[name])
                if name in FULL_NAMES else
                "I only have the scorecard name, %s, not the full name. I do have their numbers, though!" % name)
        return {"text": said, "table": None, "title": None, "suggestions": buttons}
    matches, first, last = db.execute(
        "SELECT COUNT(*), MIN(m.season), MAX(m.season) FROM appearances a JOIN matches m ON m.id = a.match_id "
        "WHERE a.player_id = ?", (pid,)).fetchone()
    runs = db.execute("SELECT SUM(runs) FROM batting_innings WHERE player_id = ?", (pid,)).fetchone()[0]
    wickets = db.execute("SELECT SUM(wickets) FROM bowling_innings WHERE player_id = ?", (pid,)).fetchone()[0]
    who = "%s (%s)" % (FULL_NAMES[name], name) if FULL_NAMES.get(name, name) != name else name
    years = str(first) if first == last else "%d to %d" % (first, last)
    return {"text": "%s played %d IPL matches from %s, with %d runs and %d wickets. "
                    "What would you like to see next?" % (who, matches, years, runs or 0, wickets or 0),
            "table": None, "title": None, "suggestions": buttons}


def answer(text: str, database: Path = DATABASE) -> Optional[Dict[str, Any]]:
    """{text, table, title} for a question this database covers, else None."""
    if not database.exists():
        return None
    db = _connect(database)
    try:
        text = _expand(text) if not re.search(r"\d", text) else text
        reply = None if re.search(r"\d", text) else profile(db, text)
        if reply:
            return reply
        q = parse(db, text)
        return _route(db, q) if q else None
    finally:
        db.close()
