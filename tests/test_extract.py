import pytest

from actions.extract import ExtractedSlots, extract_slots
from actions.query import person_matches

PLAYERS = {
    "kohli": [["v"], ["virat"]], "sharma": [["r", "g"], ["i"], ["rohit", "gurunath"]],
    "gayle": [["c", "h"]], "dhoni": [["m", "s"]], "best": [["x"]],
}


def test_year_team_opponent_and_order():
    out = extract_slots("what is the result of CSK vs MI in 2019?", PLAYERS)
    assert out["year"] == "2019" and out["team"] == "Chennai Super Kings" and out["opponent"] == "Mumbai Indians"


def test_opponent_follows_the_order_of_mention():
    out = extract_slots("mumbai indians against chennai super kings", PLAYERS)
    assert (out["team"], out["opponent"]) == ("Mumbai Indians", "Chennai Super Kings")


def test_venue_aliases():
    assert extract_slots("rcb record at chinnaswamy", PLAYERS)["venue"] == "chinnaswamy"
    assert extract_slots("csk at chepauk", PLAYERS)["venue"] == "chidambaram"
    assert "venue" not in extract_slots("mumbai indians record", PLAYERS)  # team name is not a venue


def test_player_with_and_without_first_name():
    assert extract_slots("How many sixes has Virat Kohli hit?", PLAYERS)["player_name"] == "virat kohli"
    assert extract_slots("gayle sixes", PLAYERS)["player_name"] == "gayle"
    assert extract_slots("rohit sharma runs", PLAYERS)["player_name"] == "rohit sharma"


def test_stopwords_never_become_players():
    assert "player_name" not in extract_slots("who has the best strike rate", PLAYERS)  # 'best' is a surname too
    assert "player_name" not in extract_slots("most sixes in ipl", PLAYERS)


def test_unrelated_text_extracts_nothing():
    assert extract_slots("hello there", PLAYERS) == {}
    assert extract_slots("", PLAYERS) == {}


@pytest.mark.parametrize("row,query,expected", [
    ("V Kohli", "virat kohli", True), ("V Kohli", "kohli", True), ("V Kohli", "rahul kohli", False),
    ("R G Sharma", "rohit sharma", True), ("I Sharma", "rohit sharma", False),
    ("Christopher Henry Gayle", "chris gayle", True), ("D A Warner*", "david warner", True),
    ("V Kohli", "dhoni", False),
])
def test_person_matches(row, query, expected):
    assert person_matches(row, query) is expected


def test_nlu_slots_win_over_extraction():
    class T:
        latest_message = {"text": "csk vs mi in 2019"}
        slots = {"year": "2020", "team": None}

        def get_slot(self, n):
            return self.slots.get(n)

    s = ExtractedSlots(T())
    assert s.get_slot("year") == "2020"        # NLU value kept
    assert s.get_slot("team") is not None      # missing slot filled from text
