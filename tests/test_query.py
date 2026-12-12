from actions.query import canonical_team, norm, sort_rows, team_matches, text_matches, to_number


def test_to_number_handles_the_messy_formats_in_firestore():
    assert to_number("3,216") == 3216
    assert to_number("79*") == 79
    assert to_number("3/17") == 3
    assert to_number("16.67%") == 16.67
    assert to_number("") is None and to_number("n/a") is None and to_number(None) is None


def test_numeric_sort_beats_lexicographic_sort():
    rows = [{"Runs": "999"}, {"Runs": "3216"}, {"Runs": "80"}, {"Runs": "-"}]
    assert [r["Runs"] for r in sort_rows(rows, "Runs")] == ["3216", "999", "80", "-"]
    assert [r["Runs"] for r in sort_rows(rows, "Runs", descending=False)] == ["80", "999", "3216", "-"]


def test_sort_without_key_keeps_order():
    rows = [{"a": "2"}, {"a": "1"}]
    assert sort_rows(rows, None) == rows


def test_text_matching_is_case_space_and_dot_insensitive():
    assert text_matches("Imran Tahir  ", "imran tahir")
    assert text_matches("V Kohli", "kohli")
    assert text_matches("D A Warner*", "d.a. warner")
    assert not text_matches("V Kohli", "dhoni")
    assert not text_matches("V Kohli", "")


def test_canonical_team_resolves_abbreviations_and_nicknames():
    assert canonical_team("csk") == "Chennai Super Kings"
    assert canonical_team("Bangalore") == "Royal Challengers Bengaluru"
    assert canonical_team("kxip") == "Punjab Kings"
    assert canonical_team("the mumbai team") == "Mumbai Indians"
    assert canonical_team("Australia") is None


def test_team_matches_does_not_confuse_short_codes_with_substrings():
    assert team_matches("KKR, GTI", "gt")  # GTI is an alias of Gujarat Titans
    assert team_matches("Kolkata Knight Riders", "kkr")
    assert team_matches("DC, SRH", "Sunrisers Hyderabad")
    assert not team_matches("Delhi Capitals", "mi")  # 'mi' must not match inside 'Delhi'? (no)
    assert not team_matches("Mumbai Indians", "dc")


def test_norm_collapses_whitespace():
    assert norm("  Wankhede   Stadium ") == "wankhede stadium"
