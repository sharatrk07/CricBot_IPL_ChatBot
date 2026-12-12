"""Build warehouse/cricbot.db (SQLite) from the Cricsheet IPL archive.

    python -m stats.build               # use the archive already in warehouse/raw/
    python -m stats.build --download    # fetch the latest archive first

Data: Cricsheet (https://cricsheet.org), Open Data Commons Attribution License.
"""
import argparse
import json
import os
import shutil
import sqlite3
import sys
import urllib.request
import zipfile
from pathlib import Path
from typing import Any, Dict, Iterable

ROOT = Path(__file__).resolve().parent.parent
ARCHIVE = ROOT / "warehouse" / "raw" / "ipl_json.zip"
DATABASE = ROOT / "warehouse" / "cricbot.db"
URL = "https://cricsheet.org/downloads/ipl_json.zip"

# Franchise renames: one franchise, one name (the current one).
TEAM_RENAMES = {
    "Delhi Daredevils": "Delhi Capitals",
    "Kings XI Punjab": "Punjab Kings",
    "Royal Challengers Bangalore": "Royal Challengers Bengaluru",
    "Rising Pune Supergiant": "Rising Pune Supergiants",
    "Pune Warriors": "Pune Warriors India",
}
# Same ground under different spellings (after dropping the ", City" suffix).
VENUE_RENAMES = {
    "Feroz Shah Kotla": "Arun Jaitley Stadium",
    "Sardar Patel Stadium": "Narendra Modi Stadium",
    "Subrata Roy Sahara Stadium": "Maharashtra Cricket Association Stadium",
    "Punjab Cricket Association Stadium": "Punjab Cricket Association IS Bindra Stadium",
}

SCHEMA = """
CREATE TABLE matches (
    id INTEGER PRIMARY KEY, season INTEGER NOT NULL, date TEXT NOT NULL, venue TEXT, city TEXT,
    team1 TEXT, team2 TEXT, toss_winner TEXT, toss_decision TEXT,
    winner TEXT,                 -- includes the super-over winner; NULL for no result
    result TEXT NOT NULL,        -- 'win' | 'tie' (decided by super over) | 'no result'
    win_by_runs INTEGER, win_by_wickets INTEGER, method TEXT, stage TEXT, player_of_match TEXT
);
CREATE TABLE players (id TEXT PRIMARY KEY, name TEXT NOT NULL);
CREATE TABLE appearances (match_id INTEGER, team TEXT, player_id TEXT, PRIMARY KEY (match_id, player_id));
CREATE TABLE deliveries (
    id INTEGER PRIMARY KEY, match_id INTEGER NOT NULL, innings INTEGER NOT NULL, super_over INTEGER NOT NULL,
    over_no INTEGER NOT NULL,    -- 0-based: 0-5 powerplay, 6-14 middle, 15-19 death
    ball_no INTEGER NOT NULL, batting_team TEXT, bowling_team TEXT,
    batter_id TEXT, non_striker_id TEXT, bowler_id TEXT,
    runs_batter INTEGER, runs_total INTEGER,
    wides INTEGER, noballs INTEGER, byes INTEGER, legbyes INTEGER, penalty INTEGER,
    is_four INTEGER, is_six INTEGER
);
CREATE TABLE wickets (delivery_id INTEGER, player_out_id TEXT, kind TEXT, bowler_credit INTEGER);

-- One row per batter per innings (super overs excluded, as in official records).
CREATE VIEW batting_innings AS
WITH batted AS (
    SELECT match_id, innings, batter_id AS player_id, batting_team, bowling_team FROM deliveries WHERE super_over = 0
    UNION SELECT match_id, innings, non_striker_id, batting_team, bowling_team FROM deliveries WHERE super_over = 0
), faced AS (
    SELECT match_id, innings, batter_id AS player_id, SUM(runs_batter) AS runs,
           SUM(wides = 0) AS balls, SUM(is_four) AS fours, SUM(is_six) AS sixes
    FROM deliveries WHERE super_over = 0 GROUP BY match_id, innings, batter_id
), dismissed AS (
    SELECT d.match_id, d.innings, w.player_out_id AS player_id
    FROM wickets w JOIN deliveries d ON d.id = w.delivery_id
    WHERE d.super_over = 0 AND w.kind != 'retired hurt'
)
SELECT b.match_id, b.innings, b.player_id, b.batting_team AS team, b.bowling_team AS opponent,
       COALESCE(f.runs, 0) AS runs, COALESCE(f.balls, 0) AS balls,
       COALESCE(f.fours, 0) AS fours, COALESCE(f.sixes, 0) AS sixes,
       EXISTS (SELECT 1 FROM dismissed x WHERE x.match_id = b.match_id AND x.innings = b.innings
               AND x.player_id = b.player_id) AS out
FROM batted b LEFT JOIN faced f USING (match_id, innings, player_id);

-- One row per bowler per innings. Byes, leg byes and penalties are not charged to the bowler.
CREATE VIEW bowling_innings AS
SELECT d.match_id, d.innings, d.bowler_id AS player_id, d.bowling_team AS team, d.batting_team AS opponent,
       SUM(d.wides = 0 AND d.noballs = 0) AS balls,
       SUM(d.runs_batter + d.wides + d.noballs) AS runs,
       SUM((SELECT COUNT(*) FROM wickets w WHERE w.delivery_id = d.id AND w.bowler_credit = 1)) AS wickets
FROM deliveries d WHERE d.super_over = 0 GROUP BY d.match_id, d.innings, d.bowler_id;
"""

INDEXES = """
CREATE INDEX ix_del_batter ON deliveries(batter_id);
CREATE INDEX ix_del_bowler ON deliveries(bowler_id);
CREATE INDEX ix_del_match ON deliveries(match_id, innings, super_over);
CREATE INDEX ix_wkt_del ON wickets(delivery_id);
"""

BOWLER_KINDS = {"bowled", "caught", "caught and bowled", "lbw", "stumped", "hit wicket"}


def team_name(name):
    return TEAM_RENAMES.get(name, name)


def venue_name(name):
    base = (name or "").split(",")[0].strip()
    return VENUE_RENAMES.get(base, base)


def load_match(db: sqlite3.Connection, match_id: int, match: Dict[str, Any], players: Dict[str, str]) -> None:
    info = match["info"]
    registry = info["registry"]["people"]

    def pid(name):
        key = registry.get(name, name)
        players.setdefault(key, name)
        return key

    teams = [team_name(t) for t in info["teams"]]
    outcome = info.get("outcome", {})
    by = outcome.get("by", {})
    winner = outcome.get("winner") or outcome.get("eliminator")
    result = "tie" if outcome.get("result") == "tie" else ("win" if winner else "no result")
    awards = info.get("player_of_match") or [None]
    date = info["dates"][0]
    db.execute("INSERT INTO matches VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (
        match_id, int(date[:4]),  # IPL season = calendar year played (labels like '2020/21' vary)
        date, venue_name(info.get("venue")), info.get("city"), teams[0], teams[1],
        team_name(info.get("toss", {}).get("winner")), info.get("toss", {}).get("decision"),
        team_name(winner), result, by.get("runs"), by.get("wickets"), outcome.get("method"),
        info.get("event", {}).get("stage"), pid(awards[0]) if awards[0] else None))

    for team, names in info.get("players", {}).items():
        db.executemany("INSERT OR IGNORE INTO appearances VALUES (?,?,?)",
                       [(match_id, team_name(team), pid(n)) for n in names])

    for number, innings in enumerate(match.get("innings", []), 1):
        batting = team_name(innings["team"])
        bowling = teams[1] if batting == teams[0] else teams[0]
        super_over = int(bool(innings.get("super_over")))
        for over in innings.get("overs", []):
            for ball_no, ball in enumerate(over["deliveries"], 1):
                runs, extras = ball["runs"], ball.get("extras", {})
                boundary = not runs.get("non_boundary")
                cursor = db.execute(
                    "INSERT INTO deliveries VALUES (NULL,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (match_id, number, super_over, over["over"], ball_no, batting, bowling,
                     pid(ball["batter"]), pid(ball["non_striker"]), pid(ball["bowler"]),
                     runs["batter"], runs["total"], extras.get("wides", 0), extras.get("noballs", 0),
                     extras.get("byes", 0), extras.get("legbyes", 0), extras.get("penalty", 0),
                     int(boundary and runs["batter"] == 4), int(boundary and runs["batter"] == 6)))
                for wicket in ball.get("wickets", []):
                    db.execute("INSERT INTO wickets VALUES (?,?,?,?)", (
                        cursor.lastrowid, pid(wicket["player_out"]), wicket["kind"],
                        int(wicket["kind"] in BOWLER_KINDS)))


def build(matches: Iterable, database: Path) -> int:
    """Write ``(match_id, match_json)`` pairs to a new database, replacing the old one only on success."""
    database.parent.mkdir(parents=True, exist_ok=True)
    temp = database.with_suffix(".tmp")
    if temp.exists():
        temp.unlink()
    db = sqlite3.connect(str(temp))
    try:
        db.executescript(SCHEMA)
        players: Dict[str, str] = {}
        count = 0
        for match_id, match in matches:
            load_match(db, match_id, match, players)
            count += 1
        db.executemany("INSERT INTO players VALUES (?,?)", players.items())
        db.executescript(INDEXES)
        db.commit()
    finally:
        db.close()
    os.replace(str(temp), str(database))
    return count


def read_archive(path: Path):
    """Yield matches straight from the zip (nothing is extracted to disk)."""
    with zipfile.ZipFile(str(path)) as archive:
        for name in sorted(archive.namelist()):
            if name.endswith(".json"):
                yield int(Path(name).stem), json.loads(archive.read(name))


def download(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".part")
    request = urllib.request.Request(URL, headers={"User-Agent": "ipl-stats-loader"})
    with urllib.request.urlopen(request, timeout=120) as response, open(str(temp), "wb") as out:
        shutil.copyfileobj(response, out)
    if not zipfile.is_zipfile(str(temp)):
        raise RuntimeError("downloaded file is not a zip archive")
    os.replace(str(temp), str(path))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--download", action="store_true", help="fetch the latest archive first")
    args = parser.parse_args()
    if args.download or not ARCHIVE.exists():
        print("downloading %s ..." % URL)
        download(ARCHIVE)
    count = build(read_archive(ARCHIVE), DATABASE)
    print("built %s from %d matches (%.1f MB)" % (DATABASE.relative_to(ROOT), count, DATABASE.stat().st_size / 1e6))
    return 0


if __name__ == "__main__":
    sys.exit(main())
