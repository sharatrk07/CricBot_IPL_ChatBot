"""Generate name-bearing NLU examples into data/nlu_generated.yml.

The hand-written NLU data barely mentions players, teams or seasons, so real questions
("how many sixes has Chris Gayle hit") scored low and fell through to ESPN. These
templates teach the classifier that the *words around* a name decide the intent.

    python scripts/augment_nlu.py

Names listed in HELD_OUT are deliberately excluded so tests/nlu_test.yml stays a fair
generalisation check.
"""
import itertools
import random
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "data" / "nlu_generated.yml"
PLAYERS = ["Chris Gayle", "MS Dhoni", "Rohit Sharma", "AB de Villiers", "David Warner", "Suresh Raina",
           "Jasprit Bumrah", "Lasith Malinga", "Rashid Khan", "Andre Russell", "Shikhar Dhawan",
           "Yuzvendra Chahal", "KL Rahul", "Hardik Pandya", "Sunil Narine", "Ravindra Jadeja"]
TEAMS = ["CSK", "MI", "DC", "SRH", "PBKS", "GT", "LSG", "Chennai Super Kings", "Mumbai Indians",
         "Delhi Capitals", "Sunrisers Hyderabad", "Gujarat Titans", "KKR", "Punjab Kings"]
YEARS = ["2009", "2012", "2014", "2017", "2019", "2021", "2023", "2024"]
VENUES = ["Wankhede", "Chepauk", "Eden Gardens", "Chinnaswamy", "Mohali", "Kotla", "Jaipur"]
HELD_OUT = {"Virat Kohli", "Kohli", "Jos Buttler", "Rajasthan Royals"}

TEMPLATES = {
    "ask_most_sixes_all_time": ["how many sixes has {p} hit in ipl", "{p} total sixes in ipl", "sixes hit by {p}",
                                "how many sixes did {p} smash", "{p} six count"],
    "ask_most_runs_overall": ["how many runs has {p} scored in ipl", "{p} runs in ipl", "total runs by {p}",
                              "what are {p}'s career ipl runs", "{p} run tally"],
    "ask_most_wickets_in_ipl": ["how many wickets has {p} taken in ipl", "{p} wickets in ipl", "total wickets of {p}",
                                "{p} wicket tally in the ipl"],
    "ask_most_centuries": ["how many centuries has {p} scored", "{p} hundreds in ipl", "{p} number of tons"],
    "ask_most_fifties": ["how many fifties has {p} scored", "{p} half centuries in ipl", "{p} number of 50s"],
    "ask_head_to_head": ["{t} vs {o} head to head", "{t} against {o} record", "{t} v {o} h2h",
                         "{t} versus {o} head to head record", "head to head {t} and {o}"],
    "ask_team_overall_record": ["{t} overall record", "how many matches has {t} won", "{t} win percentage in ipl",
                                "how good is {t} in the ipl", "{t} win loss record"],
    "ask_player_impact_by_season": ["{p} performance in {y}", "how did {p} do in {y}", "{p} stats in the {y} season",
                                    "what did {p} score in ipl {y}"],
    "ask_bowler_impact_by_year": ["top bowlers of {y}", "best bowling figures in {y}", "who took the most wickets in {y}",
                                  "leading wicket takers of ipl {y}"],
    "ask_team_ground_performance": ["{t} record at {v}", "how does {t} perform at {v}", "{t} at {v} win loss record",
                                    "{t} results in {v}"],
}


def lines(template, rng):
    needs = [k for k in "ptoyv" if "{%s}" % k in template]
    pools = {"p": PLAYERS, "t": TEAMS, "o": TEAMS, "y": YEARS, "v": VENUES}
    for _ in range(6):
        vals = {k: rng.choice(pools[k]) for k in needs}
        if "t" in vals and vals.get("o") == vals["t"]:
            continue
        if any(v in HELD_OUT for v in vals.values()):
            continue
        yield template.format(**vals)


def main():
    rng = random.Random(7)
    out = ['version: "3.1"', "nlu:"]
    for intent, templates in TEMPLATES.items():
        seen = []
        for template in templates:
            seen += [l for l in lines(template, rng) if l not in seen]
        out += ["  - intent: %s" % intent, "    examples: |"] + ["      - %s" % l for l in seen]
    OUT.write_text("\n".join(out) + "\n")
    print("wrote %s (%d examples)" % (OUT, sum(l.startswith("      - ") for l in out)))


if __name__ == "__main__":
    main()
