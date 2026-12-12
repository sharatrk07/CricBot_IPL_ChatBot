import pytest

from actions import router
from actions.extract import extract_limit

PLAYERS = {"raina": [["s", "k"]], "dhoni": [["m", "s"]], "kohli": [["v"]]}
IMPACT = [{"Player": "S K Raina", "High_Score": "87", "Year": "2014", "Team": "Chennai Super Kings"},
          {"Player": "S K Raina", "High_Score": "100*", "Year": "2010", "Team": "Chennai Super Kings"},
          {"Player": "S K Raina", "High_Score": "9", "Year": "2019", "Team": "Chennai Super Kings"},
          {"Player": "M S Dhoni", "High_Score": "84*", "Year": "2018", "Team": "Chennai Super Kings"}]


@pytest.fixture(autouse=True)
def _players(monkeypatch):
    from actions import extract
    monkeypatch.setattr(extract, "known_players", lambda: PLAYERS)


@pytest.mark.parametrize("text,n", [("top 5 highest scores", 5), ("best 3 bowlers", 3), ("5 best batsmen", 5),
                                    ("top 50 players", 10), ("who has most runs", None)])
def test_extract_limit(text, n):
    assert extract_limit(text) == n


def test_player_top_scores_question_is_answered(fake_rows):
    fake_rows({"IPL_Players_Overall_Data_2008_2024": IMPACT})
    result = router.answer("Suresh raina top 5 highest scores")
    reply = result["text"]
    assert [r["Name"] for r in result["table"]] == ["S K Raina"] * 3
    assert reply.index("100*") < reply.index("87") < reply.index("highest score of 9 ")
    assert "Dhoni" not in reply


def test_trailing_apostrophe_and_in_ipl(fake_rows):
    fake_rows({"IPL_Players_Overall_Data_2008_2024": IMPACT})
    assert "100*" in router.answer("Suresh raina's top 5 highest scores in IPL")["text"]


def test_dhoni_top_5_scores(fake_rows):
    fake_rows({"IPL_Players_Overall_Data_2008_2024": IMPACT})
    assert "M S Dhoni" in router.answer("MS Dhoni top 5 scores")["text"]


def test_unknown_topic_returns_none(fake_rows):
    fake_rows({})
    assert router.answer("what is the weather today") is None


def test_every_routed_action_name_exists():
    registry = router._registry()
    missing = {n for _, names in router.TOPIC_RULES for n in names if n not in registry}
    assert not missing, missing
