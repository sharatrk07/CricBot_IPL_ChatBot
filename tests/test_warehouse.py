"""Counting rules of the Cricsheet loader, on a tiny hand-made match (no download needed)."""
import sqlite3

import pytest

from stats.build import build
from stats.checks import run_consistency


def ball(batter, bowler="B1", runs=0, extras=None, wicket=None, non_boundary=False, non_striker="Zed"):
    extra_total = sum((extras or {}).values())
    delivery = {"batter": batter, "bowler": bowler, "non_striker": non_striker,
                "runs": {"batter": runs, "extras": extra_total, "total": runs + extra_total}}
    if extras:
        delivery["extras"] = extras
    if non_boundary:
        delivery["runs"]["non_boundary"] = True
    if wicket:
        delivery["wickets"] = [{"player_out": wicket[0], "kind": wicket[1]}]
    return delivery


MATCH = {
    "info": {
        "dates": ["2020-10-01"], "season": "2020/21", "venue": "Feroz Shah Kotla, Delhi",
        "teams": ["Delhi Daredevils", "Kings XI Punjab"], "outcome": {"winner": "Delhi Daredevils", "by": {"runs": 7}},
        "toss": {"winner": "Kings XI Punjab", "decision": "field"}, "registry": {"people": {}},
        "players": {"Delhi Daredevils": ["Ann", "Zed", "Idle"]},
    },
    "innings": [
        {"team": "Delhi Daredevils", "overs": [{"over": 0, "deliveries": [
            ball("Ann", runs=4), ball("Ann", runs=6), ball("Ann", runs=4, non_boundary=True),
            ball("Ann", extras={"wides": 1}), ball("Ann", runs=1, extras={"noballs": 1}),
            ball("Ann", extras={"legbyes": 2}), ball("Ann", wicket=("Zed", "run out")),
            ball("Ann", wicket=("Ann", "bowled"), non_striker="Cat"),
        ]}]},
        {"team": "Kings XI Punjab", "overs": [{"over": 0, "deliveries": [
            ball("Pip", bowler="B2", runs=6, non_striker="Quin"), ball("Pip", bowler="B2", runs=6, non_striker="Quin"),
        ]}]},
        {"team": "Kings XI Punjab", "super_over": True, "overs": [{"over": 0, "deliveries": [
            ball("Pip", bowler="B2", runs=6, non_striker="Quin")]}]},
    ],
}


@pytest.fixture
def db(tmp_path):
    build([(1, MATCH)], tmp_path / "t.db")
    connection = sqlite3.connect(str(tmp_path / "t.db"))
    yield connection
    connection.close()


def batting(db, name):
    return db.execute("SELECT runs, balls, fours, sixes, out FROM batting_innings "
                      "JOIN players p ON p.id = player_id WHERE p.name = ?", (name,)).fetchone()


def test_batting_counts_noballs_but_not_wides_and_ignores_all_run_fours(db):
    # 4+6+4(all run)+1 = 15 off 7 balls (the wide is not faced); only one boundary four
    assert batting(db, "Ann") == (15, 7, 1, 1, 1)


def test_non_striker_who_never_faced_can_still_be_out(db):
    assert batting(db, "Zed") == (0, 0, 0, 0, 1)
    assert batting(db, "Idle") is None  # in the XI but did not bat


def test_bowler_is_not_charged_legbyes_or_credited_run_outs(db):
    row = db.execute("SELECT balls, runs, wickets FROM bowling_innings JOIN players p ON p.id = player_id "
                     "WHERE p.name = 'B1'").fetchone()
    assert row == (6, 17, 1)  # 4+6+4+1(wide)+2(no ball + 1); 'bowled' counts, 'run out' does not


def test_super_over_is_excluded_from_stats(db):
    assert batting(db, "Pip")[0] == 12


def test_renames_and_season(db):
    assert db.execute("SELECT season, venue, team1, team2, winner FROM matches").fetchone() == (
        2020, "Arun Jaitley Stadium", "Delhi Capitals", "Punjab Kings", "Delhi Capitals")


def test_consistency_checks_detect_a_wrong_margin(db):
    assert not run_consistency(db)["winning run margin matches the scorecard"]  # 19 - 12 = 7
    db.execute("UPDATE matches SET win_by_runs = 8")
    assert run_consistency(db)["winning run margin matches the scorecard"]
