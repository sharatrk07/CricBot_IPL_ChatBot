# CricBot - IPL chatbot

Ask IPL questions in plain English ("CSK vs MI head to head", "how many sixes has Gayle hit", "best bowlers of 2016").

```
React UI ──► Gateway /chat (Flask) ──► Rasa NLU/Core ──► Action server ──► Firestore (curated IPL data, 2008-2025)
 (Firebase Auth)       │                                      └ filters by slots + numeric ranking
                       └─ no answer? ──► ESPNcricinfo "Ask" endpoint (live / anything not in Firestore)
```

* **Gateway** (`gateway/`) is the only thing the UI talks to. It tries Rasa first and falls back to ESPN
  when Rasa has no answer; each browser tab gets its own session id so conversation state never leaks.
* **Actions** (`actions/`): `actions.py` declares what collection to read and how to phrase a row;
  `base.py` does slot filtering, numeric ranking (Firestore stores every value as a *string*) and caching;
  `extract.py` pulls year/team/venue/player out of the message text; `team_actions.py` computes team records
  from the `*_with_All` and `Overall_Match_Results_*` collections.
* **ESPN fallback** (`gateway/espn.py`) uses the `/_next/data/<buildId>/` URL; the build id is configurable
  and re-discovered automatically when ESPN redeploys (HTTP 404).

## Setup (Python 3.8, Rasa 3.6)

```bash
source CricBot_env/bin/activate
pip install -r requirements.txt          # pinned to stay compatible with Rasa's TensorFlow/protobuf
cp .env.example .env                     # then set FIREBASE_CREDENTIALS (service-account JSON, never commit it)
cp frontend/.env.example frontend/.env   # Firebase web config + REACT_APP_API_URL
(cd frontend && npm install)
rasa train                               # needs network once to fetch distilbert
python run.py                            # rasa + actions + gateway + frontend; logs in ./logs
```

## Tests

```bash
pytest                                                          # actions, extraction, gateway, ESPN client (offline)
rasa data validate
rasa test nlu --nlu tests/nlu_test.yml --model models/<model>.tar.gz   # held-out intent accuracy
rasa test core --stories tests/test_stories.yml
```

`tests/fixtures/firestore_sample.json` holds two real documents per collection; `test_action_contracts.py` checks
every action's collection and formatter against it, so a renamed column fails CI instead of failing a user.

## Configuration

All settings are environment variables - see `.env.example` (`FIREBASE_CREDENTIALS`, `RASA_URL`, `GATEWAY_PORT`,
`CORS_ORIGINS`, `ESPN_BUILD_ID`, ...). Nothing secret is committed.

## Ball-by-ball database

```bash
python -m stats.build --download   # latest Cricsheet IPL archive -> warehouse/cricbot.db
python -m stats.checks             # consistency + known-figure checks
```

Both `warehouse/` files are git-ignored. Data from [Cricsheet](https://cricsheet.org), used under the
[ODC Attribution License](https://opendatacommons.org/licenses/by/1-0/). Super overs are excluded from
player statistics; franchise renames (e.g. Delhi Daredevils -> Delhi Capitals) are merged.

When the database has been built, the gateway answers these from it before asking Rasa:

- run, six, four and wicket leaders ("top 10 run scorers in 2026", "most wickets against MI")
- one player's batting or bowling record ("Kohli runs in 2016", "Bumrah wickets")
- top innings ("Raina top 5 highest scores")
- batter against bowler ("Kohli vs Bumrah")

It answers only when it understands every word of the question; anything else goes to Rasa,
Firestore and ESPN as before. Player nicknames are listed in `stats/answers.py` (`ALIASES`).
Without the database the chatbot still works.

## Small talk and suggestions

`gateway/smalltalk.py` answers everyday messages ("hi, how are you?") with set replies before Rasa is
asked, and handles a greeting followed by a question ("hey, most sixes in IPL?"). Add phrasings to
`RULES` there. Small talk and unanswered questions show clickable suggestions (`SUGGESTIONS` in
`gateway/app.py`).
