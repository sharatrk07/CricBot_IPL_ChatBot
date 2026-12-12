"""Central configuration, read from environment variables (and an optional .env file).

Nothing here is secret by itself; secrets live in `.env` / real environment
variables, which are git-ignored. See `.env.example` for every supported key.
"""
import os
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parent

try:  # python-dotenv is optional at runtime
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env")
except ImportError:  # pragma: no cover
    pass


def _path(value: Optional[str]) -> Optional[Path]:
    if not value:
        return None
    p = Path(value).expanduser()
    return p if p.is_absolute() else ROOT / p


# --- Firestore / action server ------------------------------------------------
FIREBASE_CREDENTIALS = _path(
    os.getenv("FIREBASE_CREDENTIALS") or os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
)
# The IPL data is historical, so cache it for a day. A disk copy survives restarts and is used
# (even if stale) when Firestore is unreachable or over its free read quota.
FIRESTORE_CACHE_TTL = int(os.getenv("FIRESTORE_CACHE_TTL", "86400"))  # seconds
CACHE_DIR = _path(os.getenv("CACHE_DIR", ".cache/firestore"))
FIRESTORE_TIMEOUT = float(os.getenv("FIRESTORE_TIMEOUT", "15"))  # seconds per query; never hang a chat request
RESULT_LIMIT = int(os.getenv("RESULT_LIMIT", "5"))

# --- Gateway ------------------------------------------------------------------
RASA_URL = os.getenv("RASA_URL", "http://localhost:5005").rstrip("/")
RASA_TIMEOUT = float(os.getenv("RASA_TIMEOUT", "30"))
GATEWAY_HOST = os.getenv("GATEWAY_HOST", "127.0.0.1")
GATEWAY_PORT = int(os.getenv("GATEWAY_PORT", "8081"))
GATEWAY_DEBUG = os.getenv("GATEWAY_DEBUG", "0") == "1"
CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",") if o.strip()]

# --- ESPNcricinfo "Ask" fallback ---------------------------------------------
ESPN_BASE_URL = os.getenv("ESPN_BASE_URL", "https://www.espncricinfo.com").rstrip("/")
# Next.js build id that appears in the /_next/data/<id>/ URL. It changes whenever
# ESPN redeploys; when a request 404s the client re-discovers it (see gateway/espn.py).
ESPN_BUILD_ID = os.getenv("ESPN_BUILD_ID", "Y23c3yFF7-wh3NNz_Usz7")
ESPN_TOURNAMENT = os.getenv("ESPN_TOURNAMENT", "ipl")
ESPN_TIMEOUT = float(os.getenv("ESPN_TIMEOUT", "8"))
ESPN_MAX_ROWS = int(os.getenv("ESPN_MAX_ROWS", "5"))
ESPN_USER_AGENT = os.getenv(
    "ESPN_USER_AGENT",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/134.0.0.0 Safari/537.36",
)

# Text the action server emits when it has no answer; the gateway treats it
# (and an empty Rasa reply) as the signal to fall back to ESPN.
FALLBACK_TEXT = "Sorry, I didn't get that. Can you please rephrase your question"
