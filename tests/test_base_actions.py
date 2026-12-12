from rasa_sdk.events import AllSlotsReset

import settings
from actions.actions import (
    Action_most_runs_overall, action_bowler_impact_by_year,
    action_player_impact_by_season, Action_30_to_50_consecutive_innings,
)

RUNS = [
    {"Player": "Shubman Gill", "Runs": "3216", "Innings": "100", "Teams": "KKR, GTI", "Matches": "103", "Centuries": "4", "Fifties": "20"},
    {"Player": "V Kohli", "Runs": "8004", "Innings": "250", "Teams": "RCB", "Matches": "252", "Centuries": "8", "Fifties": "55"},
    {"Player": "S Dhawan", "Runs": "6769", "Innings": "221", "Teams": "DC, KXIP, MI, SRH", "Matches": "222", "Centuries": "2", "Fifties": "51"},
    {"Player": "R Sharma", "Runs": "999", "Innings": "20", "Teams": "MI", "Matches": "20", "Centuries": "0", "Fifties": "1"},
]


def run(action, tracker_cls, **slots):
    from tests.conftest import FakeDispatcher
    d = FakeDispatcher()
    events = action.run(d, tracker_cls(**slots), {})
    return d.messages, events


def test_top_results_are_ranked_numerically(fake_rows, tracker):
    fake_rows({"Most_Runs_Overall": RUNS})
    msgs, events = run(Action_most_runs_overall(), tracker)
    text = msgs[0]
    assert text.index("V Kohli") < text.index("S Dhawan") < text.index("Shubman Gill")
    assert "R Sharma" not in text  # only the top three are shown
    assert events == [AllSlotsReset()]


def test_player_slot_filters_case_insensitively(fake_rows, tracker):
    fake_rows({"Most_Runs_Overall": RUNS})
    msgs, _ = run(Action_most_runs_overall(), tracker, player_name="kohli")
    assert "V Kohli" in msgs[0] and "8004" in msgs[0]


def test_team_slot_uses_aliases(fake_rows, tracker):
    fake_rows({"Most_Runs_Overall": RUNS})
    msgs, _ = run(Action_most_runs_overall(), tracker, team_name="rcb")
    assert "V Kohli" in msgs[0]


def test_unknown_player_falls_back(fake_rows, tracker):
    fake_rows({"Most_Runs_Overall": RUNS})
    msgs, _ = run(Action_most_runs_overall(), tracker, player_name="nobody")
    assert msgs == [settings.FALLBACK_TEXT]


def test_slot_without_matching_column_is_ignored_not_fatal(fake_rows, tracker):
    # 'venue' has no column in this collection, so it must not wipe out the results.
    fake_rows({"Most_Runs_Overall": RUNS})
    msgs, _ = run(Action_most_runs_overall(), tracker, venue="Wankhede")
    assert "V Kohli" in msgs[0]


def test_formatter_keyerror_degrades_to_generic_text(fake_rows, tracker):
    fake_rows({"Most_Runs_Overall": [{"Player": "X", "Runs": "5"}]})  # formatter also wants Centuries/Fifties
    msgs, _ = run(Action_most_runs_overall(), tracker)
    assert "Player: X" in msgs[0]


def test_firestore_failure_returns_fallback_instead_of_crashing(monkeypatch, tracker):
    from actions import firestore_client

    def boom(_):
        raise RuntimeError("no credentials")

    monkeypatch.setattr(firestore_client, "fetch_rows", boom)
    msgs, _ = run(Action_most_runs_overall(), tracker)
    assert msgs == [settings.FALLBACK_TEXT]


def test_missing_collection_defers_to_fallback(fake_rows, tracker):
    fake_rows({})
    msgs, _ = run(Action_30_to_50_consecutive_innings(), tracker)
    assert msgs == [settings.FALLBACK_TEXT]


def test_season_selects_the_right_collection(fake_rows, tracker):
    fake_rows({
        "Player_Impact_2014_2016": [{"Player": "V Kohli", "Team": "RCB", "Season": "2016", "Runs": "973",
                                     "Average": "81", "Strike_Rate": "152", "Team_Runs_Percentage": "40%"}],
        "2022_2024_Bowler_Impact": [{"Player": "H Patel", "Team": "RCB", "Season": "2024", "Wickets": "24",
                                     "Matches": "14", "Economy_Rate": "9.7"}],
    })
    msgs, _ = run(action_player_impact_by_season(), tracker, year="2016", player_name="Kohli")
    assert "973" in msgs[0]
    msgs, _ = run(action_bowler_impact_by_year(), tracker, year="2024")
    assert "24 wickets" in msgs[0]
    msgs, _ = run(action_bowler_impact_by_year(), tracker, year="2030")  # outside stored data
    assert msgs == [settings.FALLBACK_TEXT]


def test_answers_also_carry_a_structured_table(fake_rows, tracker):
    from tests.conftest import FakeDispatcher

    class D(FakeDispatcher):
        def utter_message(self, text=None, json_message=None, **_):
            self.messages.append(text)
            self.custom = json_message

    fake_rows({"Most_Runs_Overall": RUNS})
    d = D()
    Action_most_runs_overall().run(d, tracker(), {})
    table = d.custom["table"]
    assert [r["Name"] for r in table] == ["V Kohli", "S Dhawan", "Shubman Gill"]
    assert "Innings" in table[0] and d.custom["title"] == "Most Runs Overall"
