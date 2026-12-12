import settings
from actions import team_actions as t

CSK_WITH_ALL = [
    {"Against": "Mumbai Indians", "Ground": "Wankhede Stadium", "Chennai Super Kings": "5", "Opponent": "3", "No Result": "0", "Total": "8"},
    {"Against": "Mumbai Indians", "Ground": "MA Chidambaram Stadium", "Chennai Super Kings": "9", "Opponent": "4", "No Result": "1", "Total": "14"},
    {"Against": "Delhi Capitals", "Ground": "Wankhede Stadium", "Chennai Super Kings": "2", "Opponent": "0", "No Result": "0", "Total": "2"},
]
RESULTS = [
    {"Season": "2023", "Date": "01/04/2023", "Versus": "Gujarat Titans", "Venue": "Ahmedabad", "Result": "Chennai Super Kings won by 5 wickets"},
    {"Season": "2023", "Date": "05/04/2023", "Versus": "Lucknow Super Giants", "Venue": "Chennai", "Result": "Lucknow Super Giants won by 12 runs"},
    {"Season": "2022", "Date": "02/04/2022", "Versus": "Kolkata Knight Riders", "Venue": "Mumbai", "Result": "No result"},
]


def run(action, tracker, dispatcher, **slots):
    events = action.run(dispatcher, tracker(**slots), {})
    return dispatcher.messages[-1], events


def test_tally_sums_the_team_column_not_the_opponent_column():
    out = t.tally(CSK_WITH_ALL, "Chennai Super Kings")
    assert out == {"won": 16, "lost": 7, "no_result": 1, "total": 24}


def test_overall_record(fake_rows, tracker, dispatcher):
    fake_rows({"CSK_with_All": CSK_WITH_ALL})
    msg, _ = run(t.action_team_overall_record(), tracker, dispatcher, team="csk")
    assert "24 matches" in msg and "16 won" in msg and "7 lost" in msg and "69.6%" in msg


def test_head_to_head_filters_opponent(fake_rows, tracker, dispatcher):
    fake_rows({"CSK_with_All": CSK_WITH_ALL})
    msg, _ = run(t.Action_head_to_head(), tracker, dispatcher, team="CSK", opponent="MI")
    assert "vs Mumbai Indians" in msg and "22 matches" in msg and "14 won" in msg


def test_ground_record(fake_rows, tracker, dispatcher):
    fake_rows({"CSK_with_All": CSK_WITH_ALL})
    msg, _ = run(t.action_team_ground_performance(), tracker, dispatcher, team="CSK", ground="wankhede")
    assert "10 matches" in msg and "7 won" in msg


def test_missing_required_slot_falls_back(fake_rows, tracker, dispatcher):
    fake_rows({"CSK_with_All": CSK_WITH_ALL})
    msg, _ = run(t.Action_head_to_head(), tracker, dispatcher, team="CSK")  # no opponent
    assert msg == settings.FALLBACK_TEXT
    msg, _ = run(t.action_team_overall_record(), tracker, dispatcher)  # no team
    assert msg == settings.FALLBACK_TEXT


def test_unknown_team_falls_back(fake_rows, tracker, dispatcher):
    msg, _ = run(t.action_team_overall_record(), tracker, dispatcher, team="Australia")
    assert msg == settings.FALLBACK_TEXT


def test_season_summary_and_match_list(fake_rows, tracker, dispatcher):
    fake_rows({"Overall_Match_Results_CSK": RESULTS})
    msg, _ = run(t.Action_team_results_by_year(), tracker, dispatcher, team="CSK")
    assert "2023: won 1 of 2" in msg
    msg, _ = run(t.Action_team_results_by_year(), tracker, dispatcher, team="CSK", season="2023")
    assert "Gujarat Titans" in msg and "Lucknow" in msg


def test_no_result_matches(fake_rows, tracker, dispatcher):
    fake_rows({"Overall_Match_Results_CSK": RESULTS})
    msg, _ = run(t.action_team_no_result_matches(), tracker, dispatcher, team="CSK")
    assert "1 no-result" in msg and "Kolkata" in msg


def test_most_successful_team_is_derived_from_the_champions_table(dispatcher, tracker):
    t.Action_most_successful_team().run(dispatcher, tracker(), {})
    assert "Mumbai Indians" in dispatcher.messages[0] and "Chennai Super Kings" in dispatcher.messages[0]
    assert "5" in dispatcher.messages[0]


def test_collection_names_follow_the_real_naming_quirks():
    assert t.with_all_collection("Punjab Kings") == "PBKS_with_All"
    assert t.with_all_collection("Royal Challengers Bengaluru") == "RCB_With_All"
    assert t.results_collection("Punjab Kings") == "Overall_Match_Results_PK"
