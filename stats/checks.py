"""Accuracy checks for warehouse/cricbot.db.      python -m stats.checks

1. Consistency: every scorecard must agree with the recorded match result.
2. Reference figures: known records, mostly the answers the bot already gives from Firestore.
Exit code 1 if any consistency check fails. Reference differences are reported for review.
"""
import sqlite3
import sys

from stats.build import DATABASE

TOTALS = """SELECT match_id, innings, SUM(runs_total) AS runs FROM deliveries
            WHERE super_over = 0 GROUP BY match_id, innings"""

# Each query returns offending rows; an empty result means the check passed.
CONSISTENCY = {
    "ball total = batter runs + extras":
        "SELECT id FROM deliveries WHERE runs_total != runs_batter + wides + noballs + byes + legbyes + penalty",
    "winning run margin matches the scorecard":
        f"""WITH t AS ({TOTALS}) SELECT m.id, m.date, m.win_by_runs, a.runs - b.runs FROM matches m
            JOIN t a ON a.match_id = m.id AND a.innings = 1 JOIN t b ON b.match_id = m.id AND b.innings = 2
            WHERE m.win_by_runs IS NOT NULL AND m.method IS NULL AND a.runs - b.runs != m.win_by_runs""",
    "a chase that won passed the first-innings score":
        f"""WITH t AS ({TOTALS}) SELECT m.id, m.date FROM matches m
            JOIN t a ON a.match_id = m.id AND a.innings = 1 JOIN t b ON b.match_id = m.id AND b.innings = 2
            WHERE m.win_by_wickets IS NOT NULL AND m.method IS NULL AND b.runs <= a.runs""",
    "winner is one of the two teams":
        "SELECT id, winner FROM matches WHERE winner IS NOT NULL AND winner NOT IN (team1, team2)",
    "every decided match has a winner":
        "SELECT id FROM matches WHERE result != 'no result' AND winner IS NULL",
    # 6 balls x 4 overs, plus any over the umpires miscounted (e.g. a 7-ball over in match 392198).
    "no bowler exceeds 4 overs (allowing miscounted overs)":
        """SELECT b.match_id, b.player_id, b.balls FROM bowling_innings b WHERE b.balls > 24 + (
               SELECT COALESCE(SUM(n - 6), 0) FROM (
                   SELECT SUM(wides = 0 AND noballs = 0) AS n FROM deliveries d
                   WHERE d.match_id = b.match_id AND d.innings = b.innings AND d.bowler_id = b.player_id
                   GROUP BY d.over_no) WHERE n > 6)""",
}

# (label, expected, SQL). Cricsheet uses scorecard names, e.g. 'V Kohli'.
_RUNS = """SELECT SUM(runs) FROM batting_innings JOIN players p ON p.id = player_id
           JOIN matches m ON m.id = match_id WHERE p.name = '{}' AND season {}"""
_SIXES = """SELECT SUM(sixes) FROM batting_innings JOIN players p ON p.id = player_id
            JOIN matches m ON m.id = match_id WHERE p.name = '{}' AND season <= 2024"""
_WKTS = """SELECT SUM(wickets) FROM bowling_innings JOIN players p ON p.id = player_id
           JOIN matches m ON m.id = match_id WHERE p.name = '{}' AND season {}"""
_H2H = """SELECT SUM(winner = '{0}') || '-' || SUM(winner = '{1}') FROM matches
          WHERE '{0}' IN (team1, team2) AND '{1}' IN (team1, team2) AND season <= {2}"""

REFERENCE = [
    ("Kohli runs to 2024", 8004, _RUNS.format("V Kohli", "<= 2024")),
    ("Dhawan runs to 2024", 6769, _RUNS.format("S Dhawan", "<= 2024")),
    ("Rohit runs to 2024", 6628, _RUNS.format("RG Sharma", "<= 2024")),
    ("Dhoni runs to 2024", 5243, _RUNS.format("MS Dhoni", "<= 2024")),
    ("Kohli runs in 2016", 973, _RUNS.format("V Kohli", "= 2016")),
    ("Gayle sixes", 355, _SIXES.format("CH Gayle")),
    ("Rohit sixes to 2024", 280, _SIXES.format("RG Sharma")),
    ("Kohli sixes to 2024", 272, _SIXES.format("V Kohli")),
    ("Chahal wickets to 2024", 205, _WKTS.format("YS Chahal", "<= 2024")),
    ("Bravo wickets", 183, _WKTS.format("DJ Bravo", "<= 2024")),
    ("Bumrah wickets in 2024", 20, _WKTS.format("JJ Bumrah", "= 2024")),
    ("Gayle highest score", 175, """SELECT MAX(runs) FROM batting_innings JOIN players p ON p.id = player_id
                                    WHERE p.name = 'CH Gayle'"""),
    ("Raina highest score", 100, """SELECT MAX(runs) FROM batting_innings JOIN players p ON p.id = player_id
                                    WHERE p.name = 'SK Raina'"""),
    ("CSK-MI wins to 2024", "17-20", _H2H.format("Chennai Super Kings", "Mumbai Indians", 2024)),
]


def run_consistency(db):
    return {label: db.execute(sql).fetchall() for label, sql in CONSISTENCY.items()}


def main() -> int:
    if not DATABASE.exists():
        print("no database - run: python -m stats.build", file=sys.stderr)
        return 1
    db = sqlite3.connect(str(DATABASE))
    matches, first, last = db.execute("SELECT COUNT(*), MIN(date), MAX(date) FROM matches").fetchone()
    print("%d matches, %s to %s\n" % (matches, first, last))

    failed = 0
    print("Consistency")
    for label, rows in run_consistency(db).items():
        failed += bool(rows)
        print("  %s %s%s" % ("FAIL" if rows else "ok  ", label, ": %d e.g. %s" % (len(rows), rows[:3]) if rows else ""))

    print("\nReference figures (expected / database)")
    matched = 0
    for label, expected, sql in REFERENCE:
        actual = db.execute(sql).fetchone()[0]
        matched += actual == expected
        print("  %s %-26s %s / %s" % ("ok  " if actual == expected else "DIFF", label, expected, actual))
    print("\n%d of %d reference figures match; %d consistency checks failed" % (matched, len(REFERENCE), failed))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
