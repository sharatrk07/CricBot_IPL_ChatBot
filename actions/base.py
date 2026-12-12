"""Shared machinery for all Firestore-backed Rasa actions."""
import logging
from typing import Any, Dict, List, Optional, Text

from rasa_sdk import Action, Tracker
from rasa_sdk.events import AllSlotsReset
from rasa_sdk.executor import CollectingDispatcher

import settings
from actions import firestore_client
from actions.extract import ExtractedSlots
from actions.query import (
    Row, canonical_team, person_matches, pick_field, sort_rows, team_matches, text_matches,
)

logger = logging.getLogger(__name__)

FALLBACK_TEXT = settings.FALLBACK_TEXT

# slot name -> candidate column names (first one present in the collection wins)
PLAYER_FIELDS = ["Player", "Player_Name", "Batsman", "Batsman_Name", "Bowler", "Name", "Allrounder", "Player_Pair"]
TEAM_FIELDS = ["Team", "Team_Name", "Team(s)", "Teams", "Team_Names", "Batting_Team", "Bowler_Team",
               "Teams_Represented", "Winner", "Teams_Competing"]
OPPONENT_FIELDS = ["Opponent", "Opponent_Team", "Opposing_Team", "Versus", "Against"]
VENUE_FIELDS = ["Venue", "Ground", "Stadium_Name", "Match_Venue"]
SEASON_FIELDS = ["Season", "Year"]

TEXT_SLOTS = {  # slot -> columns, matched as case-insensitive words
    "player_name": PLAYER_FIELDS,
    "allrounder_name": PLAYER_FIELDS,
    "captain_name": ["Captain_Name"] + PLAYER_FIELDS,
    "umpire_name": ["Umpire_Name"],
    "auctioneer_name": ["Auctioneer_Name"],
    "coach_name": ["Coach_Name"],
    "venue": VENUE_FIELDS,
}
TEAM_SLOTS = {"team_name": TEAM_FIELDS, "team": TEAM_FIELDS}
OPPONENT_SLOTS = {"opponent": OPPONENT_FIELDS, "opponent_team": OPPONENT_FIELDS}
SEASON_SLOTS = ("year", "season")

# Ranking column per collection: (column, descending). Without an entry rows keep stored order.
SORT_KEYS: Dict[str, Any] = {
    "Most_Runs_Overall": ("Runs", True), "Most_Runs_2008_2024": ("Runs", True),
    "Most_Sixes_All_Times": ("Sixes", True), "Most_Sixes_2008_2024": ("Sixes", True),
    "Most_Centuries": ("Hundreds", True), "Most_Fifties": ("Half_Centuries", True),
    "Highest_Strike_Rates_All_Time": ("Strike_Rate", True), "highest_strike_rate_innings": ("Strike_Rate", True),
    "Best_Strike_Rate": ("Strike_Rate", False), "Bowler_Best_Strike_Rate": ("Strike_Rate", False),
    "Most_Economical": ("Economy_Rate", False), "Best_Economy_Rates_Innings": ("Economy_Rate", False),
    "Lowest_Averages": ("Average", False), "Yearwise_Highest_Averages": ("Average", True),
    "Most_Wickets_in_IPL": ("Wickets", True), "Most_Wickets_Innings": ("Wickets", True),
    "Most_4_Wickets_Innings": ("4_Wickets_Matches", True),
    "Most_Wickets_1st_50_Matches": ("First_50_Wickets", True),
    "Most_Wickets_Consecutive_Matches": ("Consecutive_Wickets", True),
    "Fastest_Player_50_Wickets": ("Matches", False),
    "Highest_Scores_Innings": ("Runs", True), "Most_Runs_Conceded": ("Runs", True),
    "Fastest_Centuries": ("Balls_To_Century", False), "Fastest_Fifties": ("Balls_To_Fifty", False),
    "Most_Ducks_In_Career": ("Ducks", True), "Highest_Catches": ("Catches", True),
    "Most_Catch_in_an_Innings": ("Catches", True),
    "Highest_Partnerships": ("Partnership_Runs", True), "Top_10_Partnerships_by_Team": ("Runs", True),
    "Career_Partnerships": ("Partnerships_Runs", True), "Opening_Pairs_50_Plus_Partnerships": ("Partnership_Runs", True),
    "Highest_Scores": ("Runs_Scored", True), "Highest_Run_Chase": ("Target_Score", True),
    "Highest_Match_Total_Scores": ("Total_Runs_(Both_Teams)", True),
    "Highest_Successful_Run_Chases": ("Score", True), "Highest_Scores_Teamwise_Overall": ("Score", True),
    "Lowest_Scores_IPL": ("Score", False), "Lowest_Scores_Teamwise": ("Score", False),
    "Top_Allrounders": ("Total_Runs", True), "All_Players_Records": ("Runs", True),
    "Wicketkeeper_Highest_Scores": ("Runs", True),
    "Wicketkeeper_Most_Dismissals_Per_Innings": ("Total_Dismissals", True),
    "Wicketkeeper_Overall_Records_with_Stumpings": ("Dismissals", True),
    "IPL_Bowlers_Data_2008_2024": ("Wickets", True), "IPL_Players_Overall_Data_2008_2024": ("Runs", True),
    "1000_to_8000_Runs": ("Runs", True), "20_to_50_Consecutive_Innings": ("Consecutive_Innings", True),
    "Innings_Take_to_1st_100": ("Innings", False), "50_On_Debut": ("Runs", True),
    "Bowler_Dismissal_Records": ("Dismissals", True), "IPL_Points_Table_2008_2024": ("Total_Points", True),
    "Umpire_Data": ("Matches", True), "Grounds_Records": ("Total_Matches", True),
    "IPL_Captains_Records": ("Matches", True), "IPL_Team_Captains_Overall_Records": ("Matches", True),
    "Top_Scorers_By_Position": ("Number_of_Runs_in_that_Pos", True),
    "Player_Impact_2008_2010": ("Runs", True), "Player_Impact_2011_2013": ("Runs", True),
    "Player_Impact_2014_2016": ("Runs", True), "Player_Impact_2017_2019": ("Runs", True),
    "Player_Impact_2020_2022": ("Runs", True), "Player_Impact_2023_2024": ("Runs", True),
    "2008_2012_Bowler_Impact": ("Wickets", True), "2013_2016_Bowler_Impact": ("Wickets", True),
    "2017_2021_Bowler_Impact": ("Wickets", True), "2022_2024_Bowler_Impact": ("Wickets", True),
}


def slot(tracker: Tracker, name: str) -> Optional[str]:
    value = tracker.get_slot(name)
    value = value.strip() if isinstance(value, str) else value
    return value or None


NAME_FIELDS = PLAYER_FIELDS + ["Captain_Name", "Umpire_Name", "Auctioneer_Name", "Stadium_Name", "Team", "Team_Name", "Teams_Competing"]


def table_row(row: Row) -> Dict[str, Any]:
    """Row shaped for the UI table: a 'Name' heading plus readable column names."""
    name_col = pick_field(row, NAME_FIELDS)
    out: Dict[str, Any] = {}
    if name_col:
        out["Name"] = row[name_col]
    for key, value in row.items():
        if key != name_col and value not in ("", None):
            out[str(key).replace("_", " ")] = value
    return out


def generic_row_text(row: Row) -> str:
    """Last-resort rendering when a subclass formatter hits a missing column."""
    return ", ".join("%s: %s" % (k, v) for k, v in row.items() if v not in ("", None))


def apply_slot_filters(rows: List[Row], tracker: Tracker) -> List[Row]:
    """Narrow ``rows`` using every filled slot whose column exists in this collection.

    Slots with no matching column are ignored (they cannot apply to this collection),
    so several slots can be combined ("Kohli in 2016 vs CSK").
    """
    if not rows:
        return rows
    sample = rows[0]
    out = rows
    for slot_name, fields in TEXT_SLOTS.items():
        value, col = slot(tracker, slot_name), pick_field(sample, fields)
        if value and col:
            match = person_matches if col in PLAYER_FIELDS or col == "Captain_Name" else text_matches
            out = [r for r in out if match(r.get(col), value)]
    for slot_name, fields in TEAM_SLOTS.items():
        value, col = slot(tracker, slot_name), pick_field(sample, fields)
        if value and col:
            out = [r for r in out if team_matches(r.get(col), value)]
    for slot_name, fields in OPPONENT_SLOTS.items():
        value, col = slot(tracker, slot_name), pick_field(sample, fields)
        if value and col:
            out = [r for r in out if team_matches(r.get(col), value)]
    for slot_name in SEASON_SLOTS:
        value, col = slot(tracker, slot_name), pick_field(sample, SEASON_FIELDS)
        if value and col:
            out = [r for r in out if str(r.get(col)).strip() == str(value).strip()]
    return out


class FirebaseAction(Action):
    """Answer from one Firestore collection: filter by slots, rank numerically, format top rows."""

    #: override to rank by a different column: (column, descending)
    sort_by: Optional[Any] = None

    def name(self) -> Text:
        return self.__class__.__name__.lower()

    def collection_name(self) -> Text:
        """Firestore collection to read; "" means "no data" (the ESPN fallback answers instead)."""
        return ""

    def collection_for(self, tracker: Tracker) -> Text:
        """Hook for actions whose collection depends on slots (e.g. season ranges)."""
        return self.collection_name()

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return generic_row_text(doc)

    # -- engine ---------------------------------------------------------------
    def select_rows(self, tracker) -> List[Row]:
        collection = self.collection_for(tracker)
        if not collection:  # no data for this question -> caller defers to the ESPN fallback
            return []
        rows = apply_slot_filters(firestore_client.fetch_rows(collection), tracker)
        key, desc = self.sort_by or SORT_KEYS.get(collection, (None, True))
        return sort_rows(rows, key, desc)

    def table_payload(self, rows: List[Row], tracker) -> Dict[str, Any]:
        """Structured copy of the answer; the gateway turns it into a table in the UI."""
        title = self.collection_for(tracker).replace("_", " ").strip()
        return {"table": [table_row(r) for r in rows], "title": title}

    def render(self, row: Row) -> Text:
        try:
            return self.format_response(row)
        except (KeyError, TypeError, ValueError):
            logger.warning("%s: formatter failed, using generic text", self.name(), exc_info=True)
            return generic_row_text(row)

    def run(self, dispatcher: CollectingDispatcher, tracker: Tracker, domain: Dict[Text, Any]) -> List[Dict[Text, Any]]:
        tracker = ExtractedSlots(tracker)  # NLU slots first, then values found in the message text
        try:
            rows = self.select_rows(tracker)
        except Exception:
            logger.exception("%s failed", self.name())
            dispatcher.utter_message(text=FALLBACK_TEXT)
            return [AllSlotsReset()]

        if not rows:
            dispatcher.utter_message(text=FALLBACK_TEXT)
        elif (slot(tracker, "player_name") or len(rows) == 1) and not tracker.limit:
            dispatcher.utter_message(text=self.render(rows[0]), json_message=self.table_payload(rows[:1], tracker))
        else:
            top = rows[: tracker.limit or min(3, settings.RESULT_LIMIT)]
            lines = ["%d. %s" % (i, self.render(r)) for i, r in enumerate(top, 1)]
            dispatcher.utter_message(text="Here are the results I found:\n\n" + "\n".join(lines),
                                     json_message=self.table_payload(top, tracker))
        # Slots are text slots that persist across turns; clear so the next question starts clean.
        return [AllSlotsReset()]
