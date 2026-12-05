# import requests
# import json
# import re
# from bs4 import BeautifulSoup
# from datetime import datetime
# import argparse
# import logging
# from urllib.parse import quote
# import os
# import sys

# # Configure logging
# logging.basicConfig(
#     level=logging.INFO,
#     format='%(asctime)s - %(levelname)s - %(message)s',
#     handlers=[logging.StreamHandler()]
# )
# logger = logging.getLogger(__name__)

# # Team mappings
# TEAM_MAPPINGS = {
#     "Chennai Super Kings": "CSK",
#     "Delhi Capitals": "DC",
#     "Gujarat Titans": "GT",
#     "Kolkata Knight Riders": "KKR",
#     "Lucknow Super Giants": "LSG",
#     "Mumbai Indians": "MI",
#     "Punjab Kings": "PBKS",
#     "Rajasthan Royals": "RR",
#     "Royal Challengers Bengaluru": "RCB",
#     "Sunrisers Hyderabad": "SRH"
# }

# # Reverse mapping for abbreviations to full names
# REVERSE_TEAM_MAPPINGS = {v: k for k, v in TEAM_MAPPINGS.items()}

# # Additional team name variations
# TEAM_VARIATIONS = {
#     "csk": "Chennai Super Kings",
#     "chennai": "Chennai Super Kings",
#     "dc": "Delhi Capitals",
#     "delhi": "Delhi Capitals",
#     "gt": "Gujarat Titans",
#     "gujarat": "Gujarat Titans",
#     "kkr": "Kolkata Knight Riders",
#     "kolkata": "Kolkata Knight Riders",
#     "lsg": "Lucknow Super Giants",
#     "lucknow": "Lucknow Super Giants",
#     "mi": "Mumbai Indians",
#     "mumbai": "Mumbai Indians",
#     "pbks": "Punjab Kings",
#     "punjab": "Punjab Kings",
#     "rr": "Rajasthan Royals",
#     "rajasthan": "Rajasthan Royals",
#     "rcb": "Royal Challengers Bengaluru", 
#     "bangalore": "Royal Challengers Bengaluru",
#     "bengaluru": "Royal Challengers Bengaluru",
#     "srh": "Sunrisers Hyderabad",
#     "hyderabad": "Sunrisers Hyderabad"
# }

# def standardize_team_name(team_name):
#     """Standardize team name to full name format"""
#     if not team_name:
#         return None
    
#     # Convert to lowercase for case-insensitive matching
#     team_name_lower = team_name.lower()
    
#     # Check if it's already a full name
#     for full_name in TEAM_MAPPINGS.keys():
#         if team_name_lower == full_name.lower():
#             return full_name
    
#     # Check if it's an abbreviation
#     for abbr, full_name in REVERSE_TEAM_MAPPINGS.items():
#         if team_name_lower == abbr.lower():
#             return full_name
    
#     # Check variations
#     if team_name_lower in TEAM_VARIATIONS:
#         return TEAM_VARIATIONS[team_name_lower]
    
#     # If no match found
#     return None

# def generate_url(home_team=None, away_team=None, match_number=None, date=None):
#     """Generate URL based on provided parameters"""
#     if not any([home_team, away_team, match_number]):
#         raise ValueError("At least one of home_team, away_team, or match_number must be provided")
    
#     base_url = "https://cricket.sportskeeda.com/live-cricket-score/"

#     if home_team and away_team:
#         # Standardize team names
#         std_home_team = standardize_team_name(home_team)
#         std_away_team = standardize_team_name(away_team)
        
#         if not std_home_team or not std_away_team:
#             invalid_team = home_team if not std_home_team else away_team
#             raise ValueError(f"Invalid team name: {invalid_team}")
        
#         # Format team names for URL (lowercase, replace spaces with hyphens)
#         home_team_url = std_home_team.lower().replace(" ", "-")
#         away_team_url = std_away_team.lower().replace(" ", "-")
        
#         url_path = f"{home_team_url}-vs-{away_team_url}"
        
#         if match_number and date:
#             # Format date for URL (convert to DD-month-YYYY)
#             try:
#                 if isinstance(date, str):
#                     # Try different date formats
#                     for fmt in ('%Y-%m-%d', '%d-%m-%Y', '%d/%m/%Y', '%m/%d/%Y', '%d %b %Y', '%d %B %Y'):
#                         try:
#                             date_obj = datetime.strptime(date, fmt)
#                             break
#                         except ValueError:
#                             continue
#                     else:
#                         raise ValueError(f"Could not parse date: {date}")
#                 else:
#                     date_obj = date
                
#                 date_str = date_obj.strftime("%d-%B-%Y").lower()
#                 url = f"{base_url}{url_path}-match-{match_number}-{date_str}/scorecard"
#                 return url
#             except Exception as e:
#                 logger.error(f"Error formatting date: {e}")
#                 # If date formatting fails, try without the date
#                 if match_number:
#                     url = f"{base_url}{url_path}-match-{match_number}/scorecard"
#                     return url
#         elif match_number:
#             url = f"{base_url}{url_path}-match-{match_number}/scorecard"
#             return url
#         else:
#             # Without match number, just the teams
#             url = f"{base_url}{url_path}/scorecard"
#             return url
#     elif match_number:
#         # If only match number is provided, need to provide the current IPL season's generic URL
#         url = f"{base_url}match-{match_number}-indian-t20-league-2025/scorecard"
#         return url
#     else:
#         raise ValueError("Insufficient information to generate URL")

# def parse_batting_innings(innings_div):
#     """Parse batting innings data"""
#     batting_data = []
    
#     # Get team name
#     team_name = innings_div.select_one(".scorecard-accordion-title").text.strip() if innings_div.select_one(".scorecard-accordion-title") else "Unknown Team"
    
#     # Get total score
#     total_score_elem = innings_div.select_one(".innings-total-top")
#     total_score = total_score_elem.get_text().strip() if total_score_elem else "0/0"
    
#     # Get overs
#     overs_elem = innings_div.select_one(".scorecard-overs")
#     overs = overs_elem.get_text().strip('()') if overs_elem else "0"
    
#     # Get batsmen data
#     batsmen_rows = innings_div.select(".innings-table-batting .innings-table-row-holder")
    
#     batsmen = []
#     for row in batsmen_rows:
#         # Skip extras and total rows
#         if "innings-extras-row-holder" in row.get("class", []) or "innings-total-row-holder" in row.get("class", []):
#             continue
        
#         # Get batsman info
#         batsman_name_elem = row.select_one(".batsman-name a")
#         batsman_name = batsman_name_elem.text.strip() if batsman_name_elem else "Unknown"
        
#         is_captain = bool(row.select_one(".captain-div"))
#         is_not_out = "batsman-not-out" in row.get("class", [])
        
#         # Check if it's an impact player
#         is_impact_player = bool(row.select_one(".impact-player-div"))
#         impact_role = row.select_one(".impact-tooltip").text.strip() if row.select_one(".impact-tooltip") else None
        
#         # Get dismissal info
#         dismissal_elem = row.select_one(".innings-batsman-reason")
#         dismissal = dismissal_elem.text.strip() if dismissal_elem else "Not out"
        
#         # Get stats
#         runs = row.select_one(".innings-runs").text.strip() if row.select_one(".innings-runs") else "0"
#         balls = row.select_one(".innings-balls").text.strip() if row.select_one(".innings-balls") else "0"
#         fours = row.select_one(".innings-fours").text.strip() if row.select_one(".innings-fours") else "0"
#         sixes = row.select_one(".innings-sixes").text.strip() if row.select_one(".innings-sixes") else "0"
#         strike_rate = row.select_one(".innings-strike-rate").text.strip() if row.select_one(".innings-strike-rate") else "0"
        
#         batsman_data = {
#             "name": batsman_name,
#             "runs": int(runs),
#             "balls": int(balls),
#             "fours": int(fours),
#             "sixes": int(sixes),
#             "strike_rate": float(strike_rate),
#             "dismissal": dismissal,
#             "is_not_out": is_not_out,
#             "is_captain": is_captain,
#             "is_impact_player": is_impact_player
#         }
        
#         if impact_role:
#             batsman_data["impact_role"] = impact_role
            
#         batsmen.append(batsman_data)
    
#     # Get extras info
#     extras_elem = innings_div.select_one(".innings-extras-runs")
#     extras = extras_elem.text.strip() if extras_elem else "0"
    
#     extras_info_elem = innings_div.select_one(".innings-extras-info")
#     extras_details = {}
#     if extras_info_elem:
#         extras_text = extras_info_elem.text.strip()
#         # Parse extras details like B: 0, LB: 3, NB: 1, W: 11
#         extras_matches = re.findall(r'([A-Z]+): (\d+)', extras_text)
#         for key, value in extras_matches:
#             extras_details[key] = int(value)
    
#     # Get did not bat info
#     dnb_elem = innings_div.select_one(".innings-dnb-info")
#     did_not_bat = []
#     if dnb_elem:
#         for player in dnb_elem.select("a"):
#             did_not_bat.append(player.text.strip())
    
#     # Get fall of wickets
#     fow_rows = innings_div.select(".innings-table-fow .innings-table-row-holder")
#     fow = []
    
#     for row in fow_rows:
#         batsman_elem = row.select_one(".fow-batsman a")
#         batsman = batsman_elem.text.strip() if batsman_elem else "Unknown"
        
#         dismissal_elem = row.select_one(".innings-fow-reason")
#         dismissal = dismissal_elem.text.strip() if dismissal_elem else ""
        
#         score_elem = row.select_one(".innings-score")
#         score = score_elem.text.strip() if score_elem else "0-0"
        
#         over_elem = row.select_one(".innings-over")
#         over = over_elem.text.strip() if over_elem else "0.0"
        
#         fow.append({
#             "batsman": batsman,
#             "dismissal": dismissal,
#             "score": score,
#             "over": over
#         })
    
#     # Compile batting innings data
#     batting_innings = {
#         "team": team_name,
#         "total_score": total_score,
#         "overs": overs,
#         "batsmen": batsmen,
#         "extras": {
#             "total": int(extras),
#             "details": extras_details
#         },
#         "did_not_bat": did_not_bat,
#         "fall_of_wickets": fow
#     }
    
#     return batting_innings

# def parse_bowling_innings(innings_div):
#     """Parse bowling innings data"""
#     bowling_data = []
    
#     bowling_rows = innings_div.select(".innings-table-bowling .innings-table-row-holder")
    
#     for row in bowling_rows:
#         bowler_name_elem = row.select_one(".bowler-name a")
#         bowler_name = bowler_name_elem.text.strip() if bowler_name_elem else "Unknown"
        
#         # Check if it's an impact player
#         is_impact_player = bool(row.select_one(".impact-player-div"))
#         impact_role = row.select_one(".impact-tooltip").text.strip() if row.select_one(".impact-tooltip") else None
        
#         overs = row.select_one(".innings-overs").text.strip() if row.select_one(".innings-overs") else "0"
#         maidens = row.select_one(".innings-maiden-overs").text.strip() if row.select_one(".innings-maiden-overs") else "0"
#         runs = row.select_one(".innings-runs").text.strip() if row.select_one(".innings-runs") else "0"
#         wickets = row.select_one(".innings-wickets").text.strip() if row.select_one(".innings-wickets") else "0"
#         economy = row.select_one(".innings-economy").text.strip() if row.select_one(".innings-economy") else "0"
#         extras = row.select_one(".innings-extras").text.strip() if row.select_one(".innings-extras") else "0"
        
#         bowler_data = {
#             "name": bowler_name,
#             "overs": float(overs),
#             "maidens": int(maidens),
#             "runs": int(runs),
#             "wickets": int(wickets),
#             "economy": float(economy),
#             "extras": int(extras),
#             "is_impact_player": is_impact_player
#         }
        
#         if impact_role:
#             bowler_data["impact_role"] = impact_role
            
#         bowling_data.append(bowler_data)
    
#     return bowling_data

# def parse_match_info(soup):
#     """Parse match information"""
#     match_info = {}
    
#     # Get match date and time
#     date_time_elem = soup.select_one(".match-detail-row:nth-of-type(1) .match-detail-info span")
#     if date_time_elem:
#         match_info["date_time"] = date_time_elem.text.strip()
    
#     # Get venue
#     venue_elem = soup.select_one(".match-detail-row:nth-of-type(2) .match-detail-info")
#     if venue_elem:
#         match_info["venue"] = venue_elem.text.strip()
    
#     # Get TV/Streaming info
#     tv_elem = soup.select_one(".match-detail-row:nth-of-type(3) .match-detail-info")
#     if tv_elem:
#         match_info["tv_streaming"] = tv_elem.text.strip()
    
#     # Get match details
#     match_elem = soup.select_one(".match-detail-row:nth-of-type(4) .match-detail-info")
#     if match_elem:
#         match_text = match_elem.get_text(strip=True, separator=" ")
#         match_number_match = re.search(r'(\d+)\w+\s+T20', match_text)
#         if match_number_match:
#             match_info["match_number"] = match_number_match.group(1)
        
#         tournament_elem = match_elem.select_one("a")
#         if tournament_elem:
#             match_info["tournament"] = tournament_elem.text.strip()
    
#     # Get umpires
#     umpires_elem = soup.select_one(".match-detail-row:nth-of-type(5) .match-detail-info")
#     if umpires_elem:
#         match_info["umpires"] = umpires_elem.text.strip()
    
#     # Get referee
#     referee_elem = soup.select_one(".match-detail-row:nth-of-type(6) .match-detail-info")
#     if referee_elem:
#         match_info["referee"] = referee_elem.text.strip()
    
#     # Get toss info
#     toss_elem = soup.select_one(".match-detail-row:nth-of-type(7) .match-detail-info .cmc-toss-info")
#     if toss_elem:
#         match_info["toss"] = toss_elem.text.strip()
    
#     return match_info

# def parse_scorecard(html_content):
#     """Parse the HTML scorecard and return structured data"""
#     soup = BeautifulSoup(html_content, 'html.parser')
    
#     # Check if match has not started yet
#     empty_state = soup.select_one(".empty-state-msg")
#     if empty_state and "Match has not started yet" in empty_state.text:
#         return {"status": "not_started", "message": "Match has not started yet"}
    
#     # Find innings divs
#     innings_divs = soup.select(".one-innings-div")
    
#     if not innings_divs:
#         return {"status": "error", "message": "No innings data found"}
    
#     innings_data = []
    
#     for innings_div in innings_divs:
#         # Skip match info div
#         if "match-info-section" in innings_div.get("id", ""):
#             continue
        
#         # Parse batting data
#         batting_data = parse_batting_innings(innings_div)
        
#         # Parse bowling data
#         bowling_data = parse_bowling_innings(innings_div)
        
#         innings_data.append({
#             "batting": batting_data,
#             "bowling": bowling_data
#         })
    
#     # Parse match information
#     match_info = parse_match_info(soup.select_one("#match-info-section"))
    
#     # Get active and inactive teams
#     team_tabs = soup.select(".inning-tab")
#     teams = []
    
#     for tab in team_tabs:
#         if "match-info-tab" in tab.get("id", ""):
#             continue
#         team_name = tab.text.strip()
#         is_active = "active" in tab.get("class", [])
#         teams.append({"name": team_name, "is_active": is_active})
    
#     # Compile final data
#     scorecard_data = {
#         "status": "completed" if len(innings_data) > 0 else "in_progress",
#         "match_info": match_info,
#         "teams": teams,
#         "innings": innings_data
#     }
    
#     return scorecard_data

# def fetch_scorecard(url):
#     """Fetch scorecard HTML content from URL"""
#     try:
#         headers = {
#             "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
#         }
#         response = requests.get(url, headers=headers)
        
#         if response.status_code == 200:
#             return response.text
#         else:
#             logger.error(f"Failed to fetch URL {url}, status code: {response.status_code}")
#             return None
#     except Exception as e:
#         logger.error(f"Error fetching URL {url}: {e}")
#         return None

# def fetch_and_parse_scorecard(url):
#     """Fetch and parse scorecard from URL"""
#     html_content = fetch_scorecard(url)
    
#     if not html_content:
#         return {"status": "error", "message": f"Failed to fetch scorecard from URL: {url}"}
    
#     return parse_scorecard(html_content)

# def find_recent_matches(home_team, away_team, schedule_file=None):
#     """Find recent matches between two teams from schedule file"""
#     if not schedule_file or not os.path.exists(schedule_file):
#         return {"status": "error", "message": "Schedule file not provided or does not exist"}
    
#     try:
#         with open(schedule_file, 'r') as f:
#             schedule = json.load(f)
        
#         # Standardize team names
#         std_home_team = standardize_team_name(home_team)
#         std_away_team = standardize_team_name(away_team)
        
#         if not std_home_team or not std_away_team:
#             invalid_team = home_team if not std_home_team else away_team
#             return {"status": "error", "message": f"Invalid team name: {invalid_team}"}
        
#         # Find matches between the two teams
#         matches = []
#         for match in schedule:
#             match_teams = [match.get("home_team"), match.get("away_team")]
#             if std_home_team in match_teams and std_away_team in match_teams:
#                 matches.append(match)
        
#         # Sort by date (most recent first)
#         matches.sort(key=lambda x: datetime.strptime(x.get("date", "01-01-1970"), "%d-%m-%Y"), reverse=True)
        
#         # Get the two most recent matches
#         recent_matches = matches[:2]
        
#         if not recent_matches:
#             return {"status": "error", "message": f"No matches found between {std_home_team} and {std_away_team}"}
        
#         # Fetch and parse scorecard for each match
#         results = []
#         for match in recent_matches:
#             url = generate_url(
#                 home_team=match.get("home_team"),
#                 away_team=match.get("away_team"),
#                 match_number=match.get("match_number"),
#                 date=match.get("date")
#             )
#             result = fetch_and_parse_scorecard(url)
#             results.append({
#                 "match_details": match,
#                 "scorecard": result
#             })
        
#         return {"status": "success", "matches": results}
    
#     except Exception as e:
#         logger.error(f"Error finding recent matches: {e}")
#         return {"status": "error", "message": f"Error finding recent matches: {str(e)}"}

# def main():
#     parser = argparse.ArgumentParser(description='IPL Scorecard Scraper')
#     parser.add_argument('--home', help='Home team name or abbreviation')
#     parser.add_argument('--away', help='Away team name or abbreviation')
#     parser.add_argument('--match', help='Match number')
#     parser.add_argument('--date', help='Match date (format: DD-MM-YYYY)')
#     parser.add_argument('--schedule', help='Path to IPL schedule JSON file')
#     parser.add_argument('--output', help='Output JSON file path')
#     parser.add_argument('--url', help='Direct URL to scorecard')
    
#     args = parser.parse_args()
    
#     try:
#         result = None
        
#         if args.url:
#             # Direct URL provided
#             result = fetch_and_parse_scorecard(args.url)
#         elif args.home and args.away and not args.match:
#             # Find recent matches between teams
#             if args.schedule:
#                 result = find_recent_matches(args.home, args.away, args.schedule)
#             else:
#                 logger.error("Schedule file is required when searching for recent matches between teams")
#                 sys.exit(1)
#         else:
#             # Generate URL from provided parameters
#             try:
#                 url = generate_url(
#                     home_team=args.home,
#                     away_team=args.away,
#                     match_number=args.match,
#                     date=args.date
#                 )
#                 result = fetch_and_parse_scorecard(url)
#             except ValueError as e:
#                 logger.error(f"Error generating URL: {e}")
#                 sys.exit(1)
        
#         # Output result
#         if args.output:
#             with open(args.output, 'w') as f:
#                 json.dump(result, f, indent=2)
#             logger.info(f"Scorecard data saved to {args.output}")
#         else:
#             print(json.dumps(result, indent=2))
    
#     except Exception as e:
#         logger.error(f"Error: {e}")
#         sys.exit(1)

# if __name__ == "__main__":
#     main()