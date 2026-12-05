# import json
# import sys

# def convert_schedule(input_file, output_file):
#     """Convert the tab-separated schedule to JSON format"""
#     schedule = []
    
#     with open(input_file, 'r') as f:
#         lines = f.readlines()
        
#     # Skip header line
#     for line in lines[1:]:
#         # Parse tab-separated values
#         parts = line.strip().split('\t')
#         if len(parts) >= 5:
#             match_number = parts[0]
#             date = parts[1]
#             home_team = parts[2]
#             away_team = parts[3]
#             venue = parts[4]
            
#             # Format date as DD-MM-YYYY
#             date_parts = date.split('-')
#             if len(date_parts) == 3:
#                 day, month, year = date_parts
#                 formatted_date = f"{day}-{month}-{year}"
#             else:
#                 formatted_date = date
                
#             # Skip rows that don't have team names (like Qualifier 1, etc)
#             if not (home_team and away_team) or home_team in ["Qualifier 1", "Eliminator", "Qualifier 2", "Final"]:
#                 continue
                
#             match_data = {
#                 "match_number": match_number,
#                 "date": formatted_date,
#                 "home_team": home_team,
#                 "away_team": away_team,
#                 "venue": venue
#             }
            
#             schedule.append(match_data)
    
#     # Write to JSON file
#     with open(output_file, 'w') as f:
#         json.dump(schedule, f, indent=2)
    
#     print(f"Converted {len(schedule)} matches to {output_file}")

# if __name__ == "__main__":
#     if len(sys.argv) < 3:
#         print("Usage: python convert_schedule.py input_file.txt output_file.json")
#         sys.exit(1)
        
#     input_file = sys.argv[1]
#     output_file = sys.argv[2]
#     convert_schedule(input_file, output_file)