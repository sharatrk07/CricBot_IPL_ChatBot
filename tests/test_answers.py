"""Questions answered from the ball-by-ball database, on a tiny hand-made match."""
import pytest

from stats import answers
from stats.build import build

from test_warehouse import ball

MATCH = {
    "info": {
        "dates": ["2016-04-10"], "teams": ["Royal Challengers Bangalore", "Mumbai Indians"],
        "outcome": {"winner": "Mumbai Indians", "by": {"wickets": 5}}, "toss": {}, "registry": {"people": {}},
        "players": {"Royal Challengers Bangalore": ["V Kohli", "RG Sharma", "I Sharma"],
                    "Mumbai Indians": ["JJ Bumrah"]},
    },
    "innings": [{"team": "Royal Challengers Bangalore", "overs": [{"over": 0, "deliveries": [
        ball("V Kohli", bowler="JJ Bumrah", runs=4, non_striker="RG Sharma"),
        ball("V Kohli", bowler="JJ Bumrah", runs=6, non_striker="RG Sharma"),
        ball("RG Sharma", bowler="JJ Bumrah", runs=1, non_striker="I Sharma"),
        ball("V Kohli", bowler="JJ Bumrah", wicket=("V Kohli", "bowled"), non_striker="I Sharma"),
    ]}]}],
}


@pytest.fixture(scope="module")
def ask(tmp_path_factory):
    path = tmp_path_factory.mktemp("answers") / "t.db"
    build([(1, MATCH)], path)
    return lambda text: answers.answer(text, path)


def row(reply):
    return reply["table"][0]


def test_leaders(ask):
    assert row(ask("who has hit the most sixes in IPL"))["Name"] == "V Kohli"
    assert row(ask("most wickets in 2016"))["Wickets"] == 1
    assert len(ask("top 2 run scorers")["table"]) == 2


def test_player_record_accepts_full_name_and_season(ask):
    reply = row(ask("Virat Kohli's runs in 2016"))
    assert (reply["Name"], reply["Runs"], reply["Strike rate"]) == ("V Kohli", 10, 333.33)


@pytest.mark.parametrize("text", ["Kohli vs Bumrah", "Bumrah vs Kohli", "Virat Kohli against Bumrah head to head"])
def test_matchup_puts_the_batter_first(ask, text):
    reply = row(ask(text))
    assert (reply["Name"], reply["Runs"], reply["Balls"], reply["Dismissals"]) == ("V Kohli vs JJ Bumrah", 10, 3, 1)


def test_top_innings(ask):
    assert row(ask("Kohli top 5 highest scores"))["Runs"] == "10"
    assert row(ask("Rohit Sharma highest score"))["Runs"] == "1*"


def test_shared_surname_asks_which_player(ask):
    reply = ask("Sharma runs")
    assert reply["table"] is None and "RG Sharma" in reply["text"] and "I Sharma" in reply["text"]


def test_no_data_is_said_plainly(ask):
    assert "no record" in ask("Kohli runs in 2019")["text"]


@pytest.mark.parametrize("text", [
    "most runs conceded", "most runs as captain", "most sixes in an innings", "fastest fifty",
    "Kohli runs at Wankhede", "Kohli strike rate", "csk vs mi", "CSK highest score", "Kohli full form in 2016",
    "points table 2016", "most runs in 2016 and 2017", "hi",
])
def test_questions_it_does_not_fully_understand_are_left_alone(ask, text):
    assert ask(text) is None


def test_missing_database_is_ignored(tmp_path):
    assert answers.answer("most sixes", tmp_path / "none.db") is None


@pytest.mark.parametrize("text", ["Bumrah fullform wt", "Virat Kohli's full name", "Kohli’s full form", "wt is the full form of Rohit Sharma"])
def test_full_name_questions(ask, text):
    said = ask(text)["text"]
    assert "full name" in said


def test_who_is_and_a_bare_name_give_a_summary(ask):
    for text in ("who is Kohli", "Kohli"):
        assert "Virat Kohli (V Kohli) played 1 IPL matches" in ask(text)["text"]


def test_player_replies_offer_buttons_that_work(ask):
    for button in ask("Kohli full name")["suggestions"]:
        assert ask(button)["table"]
