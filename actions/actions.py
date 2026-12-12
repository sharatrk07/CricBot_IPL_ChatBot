"""Rasa custom actions backed by Firestore.

Most classes only declare *which* collection to read and *how to phrase a row*;
filtering, numeric ranking, caching and slot reset live in ``actions.base``.
Team-level actions are in ``actions.team_actions``.
"""
import logging
from typing import Any, Dict, List, Text

from rasa_sdk import Action, Tracker
from rasa_sdk.events import AllSlotsReset
from rasa_sdk.executor import CollectingDispatcher

import settings
from actions.base import FirebaseAction, slot

logger = logging.getLogger(__name__)

class Action_20_to_50_consecutive_innings(FirebaseAction):
    def collection_name(self) -> Text:
        return "20_to_50_Consecutive_Innings"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Player_Name']} scored {doc['Runs']} runs across {doc['Innings']} consecutive IPL innings."


class Action_30_to_50_consecutive_innings(FirebaseAction):
    def collection_name(self) -> Text:
        return ""  # no such collection in Firestore: defers to the ESPN fallback

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Player']} scored {doc['Runs']} runs across {doc['Innings']} consecutive IPL innings."


class Action_40_to_50_consecutive_innings(FirebaseAction):
    def collection_name(self) -> Text:
        return ""  # no such collection in Firestore: defers to the ESPN fallback

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Player']} scored {doc['Runs']} runs across {doc['Innings']} consecutive IPL innings."


class Action_50_on_debut(FirebaseAction):
    def collection_name(self) -> Text:
        return "50_On_Debut"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Player']} scored {doc['Runs']} runs on debut against {doc['Opponent']} at {doc['Venue']}."


class Action_batsman_dismiss_1st_ball(FirebaseAction):
    def collection_name(self) -> Text:
        return "Batsman_Dismiss_1st_Ball_Innings"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Batsman_Name']} was dismissed on the first ball by {doc['Bowler_Name']} at {doc['Venue']}."


class Action_first_50_innings_count(FirebaseAction):
    def collection_name(self) -> Text:
        return "First_50_Innings_Count"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Player_Name']} scored his first IPL fifty in {doc['Innings']} innings."


class Action_highest_strike_rate_innings(FirebaseAction):
    def collection_name(self) -> Text:
        return "highest_strike_rate_innings"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Batsman']} recorded a strike rate of {doc['Strike_Rate']} against {doc['Opponent']} at {doc['Venue']}."


class Action_innings_to_1st_100(FirebaseAction):
    def collection_name(self) -> Text:
        return "Innings_Take_to_1st_100"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Player']} reached his first century in {doc['Innings']} innings."


class Action_openers_50_and_duck(FirebaseAction):
    def collection_name(self) -> Text:
        return "Openers_50_And_Duck"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Player_Pair']} recorded a 50 and a duck against {doc['Opponent']} at {doc['Venue']}."


class Action_opening_pairs_50_partnerships(FirebaseAction):
    def collection_name(self) -> Text:
        return "Opening_Pairs_50_Plus_Partnerships"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Player_Pair']} achieved multiple 50+ partnerships."


class Action_scoring_99_an_innings(FirebaseAction):
    def collection_name(self) -> Text:
        return "Scoring_99_an_Innings"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Player']} scored 99 off {doc['Balls_faced']} balls against {doc['Opponent']} at {doc['Venue']}."


class Action_top_scorers_by_position(FirebaseAction):
    def collection_name(self) -> Text:
        return "Top_Scorers_By_Position"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Player']} scored {doc['Number_of_Runs_in_that_Pos']} runs from position {doc['Position_at']}."


class Action_yearwise_highest_averages(FirebaseAction):
    def collection_name(self) -> Text:
        return "Yearwise_Highest_Averages"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Player']} had the highest average of {doc['Average']} in {doc['Year']}."


class Action_1000_to_8000_runs(FirebaseAction):
    def collection_name(self) -> Text:
        return "1000_to_8000_Runs"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Player']} quickly reached milestones between 1000 and 8000 runs."


class Action_best_strike_rate(FirebaseAction):
    def collection_name(self) -> Text:
        return "Best_Strike_Rate"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Player']} has the best IPL strike rate of {doc['Strike_Rate']}."


class Action_career_partnerships(FirebaseAction):
    def collection_name(self) -> Text:
        return "Career_Partnerships"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Player']} contributed {doc['Partnerships_Runs']} runs in {doc['Number/Unfinished']} career partnerships."


class Action_fastest_centuries(FirebaseAction):
    def collection_name(self) -> Text:
        return "Fastest_Centuries"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Player_Name']} scored a century in just {doc['Balls_To_Century']} balls against {doc['Opponent_Team']}."


class Action_fastest_fifties(FirebaseAction):
    def collection_name(self) -> Text:
        return "Fastest_Fifties"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Player_Name']} hit a fifty in {doc['Balls_To_Fifty']} balls against {doc['Opponent_Team']}."


class Action_fastest_milestone_runs(FirebaseAction):
    def collection_name(self) -> Text:
        return "Fastest_Milestones_Runs"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Player']} reached {doc['Fastest_to_Score']} IPL runs in {doc['Innings']} innings."


class Action_highest_scores_innings(FirebaseAction):
    def collection_name(self) -> Text:
        return "Highest_Scores_Innings"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Batsman']} scored {doc['Runs']} runs against {doc['Opponent']} at {doc['Ground']}."


class Action_highest_strike_rates_all_time(FirebaseAction):
    def collection_name(self) -> Text:
        return "Highest_Strike_Rates_All_Time"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Player']} maintained a career strike rate of {doc['Strike_Rate']}."


class Action_most_centuries(FirebaseAction):
    def collection_name(self) -> Text:
        return "Most_Centuries"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Player']} has {doc['Hundreds']} centuries with a highest score of {doc['Highest_Score']}."


class Action_most_fifties(FirebaseAction):
    def collection_name(self) -> Text:
        return "Most_Fifties"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Player']} scored {doc['Half_Centuries']} fifties and {doc['Centuries']} centuries, totaling {doc['Runs']} runs."


class Action_most_runs_2008_2024(FirebaseAction):
    def collection_name(self) -> Text:
        return "Most_Runs_2008_2024"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Player']} scored {doc['Runs']} runs between 2008 and 2024."


class Action_most_runs_from_boundaries(FirebaseAction):
    def collection_name(self) -> Text:
        return "Most_Runs_From_Boundaries_Per_Innings"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Player']} scored {doc['Boundary_Runs']} boundary runs hitting {doc['Fours']} fours and {doc['Sixes']} sixes."


class Action_most_runs_overall(FirebaseAction):
    def collection_name(self) -> Text:
        return "Most_Runs_Overall"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Player']} scored {doc['Runs']} runs in IPL with {doc['Centuries']} centuries and {doc['Fifties']} fifties."


class Action_most_sixes_2008_2024(FirebaseAction):
    def collection_name(self) -> Text:
        return "Most_Sixes_2008_2024"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Player']} hit {doc['Sixes']} sixes between 2008 and 2024."


class Action_most_sixes_all_time(FirebaseAction):
    def collection_name(self) -> Text:
        return "Most_Sixes_All_Times"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Player']} smashed {doc['Sixes']} sixes in IPL history."


class action_wicketkeeper_highest_scores(FirebaseAction):
    def collection_name(self) -> Text:
        return "Wicketkeeper_Highest_Scores"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Player']} scored {doc['Runs']} runs off {doc['Balls_Faced']} balls (SR: {doc['Strike_Rate']}) against {doc['Opponent_Team']} at {doc['Match_Venue']} on {doc['Date']}."


class action_wicketkeeper_most_dismissals_innings(FirebaseAction):
    def collection_name(self) -> Text:
        return "Wicketkeeper_Most_Dismissals_Per_Innings"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Player']} of {doc['Team(s)']} had {doc['Total_Dismissals']} dismissals ({doc['Catches']} catches and {doc['Stumpings']} stumpings) against {doc['Opponent_Team']} at {doc['Match_Venue']} on {doc['Date']}."


class action_wicketkeeper_overall_records(FirebaseAction):
    def collection_name(self) -> Text:
        return "Wicketkeeper_Overall_Records_with_Stumpings"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Player']} ({doc['Teams_Represented']}) has {doc['Dismissals']} total dismissals ({doc['Catches']} catches and {doc['Stumpings']} stumpings) in {doc['Match']} matches, averaging {doc['Dismissals_Per_Match']} dismissals per match. With the bat, they've scored {doc['Runs']} runs at an average of {doc['Average']}."


class action_most_4_wickets_innings(FirebaseAction):
    def collection_name(self) -> Text:
        return "Most_4_Wickets_Innings"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Player']} has taken 4 or more wickets in {doc['4_Wickets_Matches']} matches, with a best figure of {doc['Best_Figures']} while playing for {doc['Teams']}."


class action_most_economical(FirebaseAction):
    def collection_name(self) -> Text:
        return "Most_Economical"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Player']} is one of the most economical bowlers with an economy rate of {doc['Economy_Rate']}, taking {doc['Wickets']} wickets in {doc['Matches']} matches while playing for {doc['Team(s)']}."


class action_most_wickets_1st_50_matches(FirebaseAction):
    def collection_name(self) -> Text:
        return "Most_Wickets_1st_50_Matches"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Player_Name']} took {doc['First_50_Wickets']} wickets in their first 50 matches with an average of {doc['First_50_Average']} and a strike rate of {doc['First_50_Strike_Rate']}."


class action_most_wickets_consecutive_matches(FirebaseAction):
    def collection_name(self) -> Text:
        return "Most_Wickets_Consecutive_Matches"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Player_Name']} took {doc['Consecutive_Wickets']} wickets in {doc['Consecutive_Matches']} consecutive matches with an average of {doc['Consecutive_Average']} and a strike rate of {doc['Consecutive_StrikeRate']}."


class action_most_wickets_in_ipl(FirebaseAction):
    def collection_name(self) -> Text:
        return "Most_Wickets_in_IPL"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Player']} has taken {doc['Wickets']} wickets in {doc['Matches']} matches with an average of {doc['Bowling_Average']} and best bowling figures of {doc['Best_Bowling']} while playing for {doc['Teams']}."


class action_most_wickets_innings(FirebaseAction):
    def collection_name(self) -> Text:
        return "Most_Wickets_Innings"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Bowler']} from {doc['Bowler_Team']} took {doc['Wickets']} wickets in {doc['Overs']} overs against {doc['Opponent_Team']} at {doc['Match_Venue']} on {doc['Match_Date']}, conceding just {doc['Runs']} runs."


class Action_best_economy_rates_innings(FirebaseAction):
    def collection_name(self) -> Text:
        return "Best_Economy_Rates_Innings"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Bowler']} from {doc['Team_Name']} had an economy rate of {doc['Economy_Rate']} against {doc['Opponent']} at {doc['Venue']}."


class Action_bowler_best_strike_rate(FirebaseAction):
    def collection_name(self) -> Text:
        return "Bowler_Best_Strike_Rate"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Player']} has a strike rate of {doc['Strike_Rate']} with {doc['Wickets']} wickets."


class Action_bowler_dismissal_records(FirebaseAction):
    def collection_name(self) -> Text:
        return "Bowler_Dismissal_Records"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Bowler']} dismissed {doc['Batsman']} in {doc['Innings_Faced']} innings, with a dismissal percentage of {doc['Dismissal_Percentage']}."


class Action_fastest_player_50_wickets(FirebaseAction):
    def collection_name(self) -> Text:
        return "Fastest_Player_50_Wickets"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Player']} took {doc['Matches']} matches to reach {doc['Wickets']} wickets with an average of {doc['Average']}."


class Action_first_ball_wicket(FirebaseAction):
    def collection_name(self) -> Text:
        return "First_Ball_Wicket"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Player']} took a first-ball wicket against {doc['Dismissed Batsman']} at {doc['Venue']}."


class Action_ipl_bowlers_data_2008_2024(FirebaseAction):
    def collection_name(self) -> Text:
        return "IPL_Bowlers_Data_2008_2024"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Player']} from {doc['Team']} has {doc['Wickets']} wickets in {doc['Matches']} matches with an economy rate of {doc['Economy']}."


class Action_ipl_hat_tricks(FirebaseAction):
    def collection_name(self) -> Text:
        return "IPL_Hat_Tricks"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Bowler']} took a hat-trick dismissing {doc['Dismissed_Batsmen']} in a match against {doc['Opponent_Team']} at {doc['Match_Venue']}."


class Action_lowest_averages(FirebaseAction):
    def collection_name(self) -> Text:
        return "Lowest_Averages"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Player']} has the lowest bowling average of {doc['Average']} in IPL."


class Action_most_runs_conceded(FirebaseAction):
    def collection_name(self) -> Text:
        return "Most_Runs_Conceded"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Player']} conceded {doc['Runs']} runs in {doc['Overs']} overs against {doc['Opponent']} at {doc['Venue']}."


class Action_all_players_records(FirebaseAction):
    def collection_name(self) -> Text:
        return "All_Players_Records"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Name']} has played for {doc['Team(s)']} in {doc['Matches']} matches, scoring {doc['Runs']} runs with a batting average of {doc['Batting_Average']} and taking {doc['Wickets']} wickets with a bowling average of {doc['Bowling_Average']}."


class Action_auctioneers(FirebaseAction):
    def collection_name(self) -> Text:
        return "Auctioneers"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"In {doc['Year']}, the IPL auction was conducted by {doc['Auctioneer_Name']}."


class Action_cap_holders(FirebaseAction):
    def collection_name(self) -> Text:
        return "Cap_Holders"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"In IPL {doc['Year']}, {doc['Orange_Cap_Holder']} from {doc['Orange_Cap_Team']} won the Orange Cap scoring {doc['Runs']} runs with highest score of {doc['Highest_Score']}, while {doc['Purple_Cap_Holder']} from {doc['Purple_Cap_Team']} won the Purple Cap taking {doc['Wickets']} wickets with best bowling figure of {doc['Best_Bowling_Figure']}."


class Action_coaches_overall(FirebaseAction):
    def collection_name(self) -> Text:
        return "Coaches_Overrall"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        coaches_info = []
        for team, coach in doc.items():
            if team != "Year" and coach != "NA":
                coaches_info.append(f"{team}: {coach}")
        
        coaches_text = ", ".join(coaches_info)
        return f"In {doc['Year']}, the coaches were: {coaches_text}."


class Action_grounds_records(FirebaseAction):
    def collection_name(self) -> Text:
        return "Grounds_Records"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Stadium_Name']} located in {doc['City_Name']}, {doc['Country_Name']} has hosted {doc['Total_Matches']} IPL matches."


class Action_highest_catches(FirebaseAction):
    def collection_name(self) -> Text:
        return "Highest_Catches"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Player']} who played for {doc['Team(s)']} has taken {doc['Catches']} catches in {doc['Matches']} matches with maximum {doc['Most_Catches_in_1_Match']} catches in a single match."


class Action_ipl_captains_records(FirebaseAction):
    def collection_name(self) -> Text:
        return "IPL_Captains_Records"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Player']} has captained {doc['Teams_Captained_List']} for {doc['Matches']} matches with {doc['Matches_Won']} wins, {doc['Matches_Lost']} losses, {doc['Matches_No_Result']} no results, and a toss win percentage of {doc['Toss_Win_Percentage']}."


class Action_ipl_players_overall_data(FirebaseAction):
    def collection_name(self) -> Text:
        return "IPL_Players_Overall_Data_2008_2024"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Player']} played for {doc['Team']} in {doc['Year']}, scoring {doc['Runs']} runs in {doc['Innings']} innings with {doc['Fifties']} fifties, {doc['Hundreds']} hundreds at a strike rate of {doc['Strike_Rate']} and average of {doc['Average']}. They contributed to {doc['Team_Runs_Percentage']} of their team's total runs."


class Action_ipl_team_captains_records(FirebaseAction):
    def collection_name(self) -> Text:
        return "IPL_Team_Captains_Overall_Records"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Captain_Name']} as captain of {doc['Team']} led in {doc['Matches']} matches with {doc['Won']} wins, {doc['Lost']} losses, {doc['No_Result']} no results, and a toss win percentage of {doc['Toss_Wins_Percentage']}."


class Action_most_catch_in_an_innings(FirebaseAction):
    def collection_name(self) -> Text:
        return "Most_Catch_in_an_Innings"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Player']} from {doc['Team']} took {doc['Catches']} catches against {doc['Versus']} at {doc['Ground']} on {doc['Date']}."


class Action_most_ducks_in_career(FirebaseAction):
    def collection_name(self) -> Text:
        return "Most_Ducks_In_Career"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Player']} has recorded {doc['Ducks']} ducks in {doc['Innings']} innings. They have played for {doc['Teams']} and scored {doc['Runs']} runs at an average of {doc['Average']} and strike rate of {doc['Strike_Rate']}."


class Action_tied_matches(FirebaseAction):
    def collection_name(self) -> Text:
        return "Tied_Matches"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"The match between {doc['Teams_Competing']} at {doc['Match_Venue']} on {doc['Match_Date']} ended in a tie. {doc['Match_Result']}."


class Action_top_allrounders(FirebaseAction):
    def collection_name(self) -> Text:
        return "Top_Allrounders"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Allrounder']} who played for {doc['Team_Names']} has scored {doc['Total_Runs']} runs at an average of {doc['Batting_Average']} and taken {doc['Total_Wickets']} wickets at an average of {doc['Bowling_Average']} in {doc['Total_Matches']} matches."


class Action_umpire_data(FirebaseAction):
    def collection_name(self) -> Text:
        return "Umpire_Data"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Umpire_Name']} has officiated in {doc['Matches']} IPL matches from {doc['Span']}."


class action_all_ipl_match_data_yearwise(FirebaseAction):
    def collection_name(self) -> Text:
        return "All_ipl_match_data_yearwise_scorecard"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"Match {doc['MatchCode']} ({doc['Year']}): {doc['Teams']} at {doc['Venue']}. {doc['Win_By']}. {doc['Player_of_Match']} was Player of the Match."


class action_team_performance_yearwise(FirebaseAction):
    def collection_name(self) -> Text:
        return "All_Years_Teams_Performance"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Team']} ({doc['Abbreviation']}) in {doc['Season']}: Played {doc['Played']} matches, Won {doc['Won']}, Lost {doc['Lost']}."


class action_close_matches_by_wickets(FirebaseAction):
    def collection_name(self) -> Text:
        return "Close_Matches_by_Wickets"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"On {doc['Date']}, {doc['Team']} achieved {doc['Achieved_Score']} chasing {doc['Target_Runs']} against {doc['Opponent']} at {doc['Venue']}. {doc['Match_Result']}."


class action_end_moment_finish(FirebaseAction):
    def collection_name(self) -> Text:
        return "End_moment_finish"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"On {doc['Date']} at {doc['Ground']}, {doc['Winner']} defeated {doc['Opponent']} by just {doc['Margin']}."


class action_highest_match_total_scores(FirebaseAction):
    def collection_name(self) -> Text:
        return "Highest_Match_Total_Scores"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"Total of {doc['Total_Runs_(Both_Teams)']} runs scored in the match between {doc['Team']} and {doc['Opponent']} at {doc['Venue']} on {doc['Date']}. {doc['Result']}."


class action_highest_partnerships(FirebaseAction):
    def collection_name(self) -> Text:
        return "Highest_Partnerships"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Batsmen_Involved']} of {doc['Batting_Team']} put on {doc['Partnership_Runs']} runs for the {doc['Wicket_Position']} wicket against {doc['Opposing_Team']} at {doc['Stadium_Name']} on {doc['Match_Date']}."


class action_highest_run_chase(FirebaseAction):
    def collection_name(self) -> Text:
        return "Highest_Run_Chase"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Team']} chased down {doc['Target_Score']} making {doc['Runs_Scored']} against {doc['Opposing_Team']} at {doc['Stadium_Name']}. {doc['Match_Result']} on {doc['Match_Date']}."


class action_highest_scores_teamwise(FirebaseAction):
    def collection_name(self) -> Text:
        return "Highest_Scores_Teamwise_Overall"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Team']} scored {doc['Score']} against {doc['Versus']} at {doc['Venue']}. {doc['Result']} on {doc['Scorecard']}."


class action_highest_scores(FirebaseAction):
    def collection_name(self) -> Text:
        return "Highest_Scores"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Batting_Team']} scored {doc['Runs_Scored']} against {doc['Opposing_Team']} at {doc['Stadium_Name']}. {doc['Match_Result']} on {doc['Match_Date']}."


class action_highest_successful_run_chases(FirebaseAction):
    def collection_name(self) -> Text:
        return "Highest_Successful_Run_Chases"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Team']} successfully chased {doc['Target']} scoring {doc['Score']} against {doc['Opponent']} at {doc['Venue']}. {doc['Result']} on {doc['Date']}."


class action_ipl_points_table(FirebaseAction):
    def collection_name(self) -> Text:
        return "IPL_Points_Table_2008_2024"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Team']} in {doc['Season']}: Played {doc['Matches_Played']}, Won {doc['Matches_Won']}, Lost {doc['Matches_Lost']}, Points {doc['Total_Points']}, NRR {doc['Net_Run_Rate']}, Final Position: {doc['Final_Position']}."


class action_lowest_scores_ipl(FirebaseAction):
    def collection_name(self) -> Text:
        return "Lowest_Scores_IPL"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Team']} were bowled out for just {doc['Score']} against {doc['Versus']} at {doc['Venue']}. {doc['Result']} on {doc['Date']}."


class action_lowest_scores_teamwise(FirebaseAction):
    def collection_name(self) -> Text:
        return "Lowest_Scores_Teamwise"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Team']} were bowled out for just {doc['Score']} against {doc['Opponent']} at {doc['Venue']}. {doc['Result']} on {doc['Date']}."


class action_one_sided_finish(FirebaseAction):
    def collection_name(self) -> Text:
        return "One_sided_finish"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"On {doc['Date']} at {doc['Ground']}, {doc['Winner']} crushed {doc['Opponent']} by a huge margin of {doc['Margin']}."


class action_top_partnerships_by_team(FirebaseAction):
    def collection_name(self) -> Text:
        return "Top_10_Partnerships_by_Team"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Batsmen_Involved']} of {doc['Batting_Team']} put on {doc['Runs']} runs for the {doc['Wicket_Position']} wicket against {doc['Opposing_Team']} at {doc['Stadium_Name']} on {doc['Match_Date']}."


class action_player_highest_scores(FirebaseAction):
    """A player's best single-season high scores (per-innings data is not stored)."""
    sort_by = ("High_Score", True)

    def collection_name(self) -> Text:
        return "IPL_Players_Overall_Data_2008_2024"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Player']}: highest score of {doc['High_Score']} in {doc['Year']} for {doc['Team']}."


# --- Intents that reuse an existing collection (declared in domain.yml) -------------------

class action_best_batting_strike_rates(Action_highest_strike_rates_all_time):
    pass


class action_most_boundary_runs(Action_most_runs_from_boundaries):
    pass


class action_best_batting_averages(FirebaseAction):
    """Career batting average among the top-50 run scorers (a sensible 'qualified' list)."""
    sort_by = ("Average", True)

    def collection_name(self) -> Text:
        return "Most_Runs_Overall"

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return f"{doc['Player']} averages {doc['Average']} with {doc['Runs']} runs in {doc['Innings']} IPL innings."


class action_most_runs_in_playoffs(FirebaseAction):
    """No playoff-specific data is stored; the ESPN fallback answers this one."""

    def collection_name(self) -> Text:
        return ""


# --- Actions whose collection depends on the requested season ---------------------------

_PLAYER_IMPACT_RANGES = [(2008, 2010), (2011, 2013), (2014, 2016), (2017, 2019), (2020, 2022), (2023, 2024)]
_BOWLER_IMPACT_RANGES = [(2008, 2012), (2013, 2016), (2017, 2021), (2022, 2024)]


def _year_of(tracker: Tracker):
    for name in ("year", "season"):
        value = slot(tracker, name)
        if value and str(value).isdigit():
            return int(value)
    return None


def _range_collection(ranges, template: str, tracker: Tracker, allow_explicit_range: bool = False):
    """Pick the collection covering the requested year (latest range if none given)."""
    if allow_explicit_range:
        explicit = (slot(tracker, "season_range") or "").replace("-", "_")
        if explicit and any("%d_%d" % r == explicit for r in ranges):
            return template % explicit
    year = _year_of(tracker)
    if year is None:
        return template % ("%d_%d" % ranges[-1])
    for lo, hi in ranges:
        if lo <= year <= hi:
            return template % ("%d_%d" % (lo, hi))
    return None  # outside the stored data -> caller falls back to ESPN


class action_player_impact_by_season(FirebaseAction):
    def collection_for(self, tracker: Tracker) -> Text:
        return _range_collection(_PLAYER_IMPACT_RANGES, "Player_Impact_%s", tracker, allow_explicit_range=True) or ""

    def select_rows(self, tracker: Tracker):
        return super().select_rows(tracker) if self.collection_for(tracker) else []

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return (f"{doc['Player']} from {doc['Team']} scored {doc['Runs']} runs in {doc['Season']} with an average of "
                f"{doc['Average']} and strike rate of {doc['Strike_Rate']}. They contributed "
                f"{doc['Team_Runs_Percentage']} of their team's total runs.")


class action_bowler_impact_by_year(FirebaseAction):
    def collection_for(self, tracker: Tracker) -> Text:
        return _range_collection(_BOWLER_IMPACT_RANGES, "%s_Bowler_Impact", tracker) or ""

    def select_rows(self, tracker: Tracker):
        return super().select_rows(tracker) if self.collection_for(tracker) else []

    def format_response(self, doc: Dict[Text, Any]) -> Text:
        return (f"{doc['Player']} from {doc['Team']} took {doc['Wickets']} wickets in {doc['Matches']} matches with an "
                f"economy rate of {doc['Economy_Rate']} in the {doc['Season']} season.")


class action_fallback(Action):
    def name(self) -> Text:
        return "action_fallback"

    def run(self, dispatcher: CollectingDispatcher, tracker: Tracker, domain: Dict[Text, Any]) -> List[Dict[Text, Any]]:
        dispatcher.utter_message(text=settings.FALLBACK_TEXT)
        return []
