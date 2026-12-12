"""Single entry point for the UI: ball-by-ball database, then Rasa / Firestore, then ESPN Ask.

POST /chat {"message": "...", "session_id": "..."} ->
    {"source": "warehouse"|"rasa"|"firestore"|"espn"|"none", "type": "text"|"table", "text": "...", "data": [{row, filters}]}
GET  /health
"""
import logging
import re
import uuid
from typing import Optional

import requests
from flask import Flask, jsonify, request
from flask_cors import CORS

import settings
from gateway.espn import EspnClient, EspnError
from gateway.rasa_client import RasaClient, is_fallback, split_reply


def _warehouse_answer(text: str):
    """Ball-by-ball database; None when it is not built or does not cover the question."""
    try:
        from stats import answers
        return answers.answer(text)
    except Exception:
        logger.exception("warehouse answer failed")
        return None


def _local_answer(text: str):
    """Firestore keyword router (imported lazily so the gateway still boots without Firebase)."""
    try:
        from actions import router
        return router.answer(text)
    except Exception:
        logger.exception("local router failed")
        return None

logger = logging.getLogger(__name__)

MAX_MESSAGE_LEN = 300
_SESSION_RE = re.compile(r"[^A-Za-z0-9_\-]")
NO_ANSWER = "Sorry, I couldn't find an answer for that. Try rephrasing, e.g. 'most sixes in IPL'."
DB_QUOTA = ("My IPL stats database has reached its daily read limit, so I can't look that up right now. "
            "It resets daily - please try again later.")
DB_DOWN = "My IPL stats database is unreachable right now. Please try again in a few minutes."


def _table_response(source: str, rows, title: str = ""):
    return jsonify({"source": source, "type": "table",
                    "data": [{"row": r, "filters": ("Source: %s" % title) if title else ""} for r in rows]})


def _database_problem() -> Optional[str]:
    """A user-facing explanation when the last Firestore read failed, else None."""
    try:
        from actions import firestore_client
    except Exception:
        return None
    err = firestore_client.last_error
    if not err:
        return None
    return DB_QUOTA if ("429" in err or "uota" in err or "ResourceExhausted" in err) else DB_DOWN


def create_app(rasa: Optional[RasaClient] = None, espn: Optional[EspnClient] = None, local=_local_answer,
               warehouse=_warehouse_answer) -> Flask:
    app = Flask(__name__)
    CORS(app, resources={r"/*": {"origins": settings.CORS_ORIGINS}})
    rasa = rasa or RasaClient()
    espn = espn or EspnClient()

    @app.get("/health")
    def health():
        return jsonify({"status": "ok", "espn_build_id": espn.build_id})

    @app.post("/chat")
    def chat():
        payload = request.get_json(silent=True) or {}
        message = payload.get("message")
        if not isinstance(message, str) or not message.strip():
            return jsonify({"error": "'message' must be a non-empty string"}), 400
        message = message.strip()
        if len(message) > MAX_MESSAGE_LEN:
            return jsonify({"error": "message too long (max %d characters)" % MAX_MESSAGE_LEN}), 400
        # Per-session id so Rasa slots never leak between users.
        session = _SESSION_RE.sub("", str(payload.get("session_id") or ""))[:64] or uuid.uuid4().hex

        reply = warehouse(message)
        if reply:
            if reply.get("table"):
                return _table_response("warehouse", reply["table"], reply.get("title") or "")
            return jsonify({"source": "warehouse", "type": "text", "text": reply["text"]})

        try:
            texts, table = split_reply(rasa.reply(session, message))
        except requests.RequestException as exc:
            logger.warning("Rasa unavailable (%s); using the Firestore router / ESPN", exc)
            texts, table = [], None
        if table:
            return _table_response("rasa", table["table"], table.get("title", ""))
        if not is_fallback(texts):
            return jsonify({"source": "rasa", "type": "text", "text": "\n".join(texts)})

        reply = local(message)  # Rasa had no confident intent: try the Firestore keyword router
        if reply:
            if reply.get("table"):
                return _table_response("firestore", reply["table"], reply.get("title") or "")
            return jsonify({"source": "firestore", "type": "text", "text": reply["text"]})

        try:
            rows, error = espn.ask(message)
        except EspnError as exc:
            logger.warning("ESPN fallback failed: %s", exc)
            return jsonify({"source": "none", "type": "text", "text": _database_problem() or NO_ANSWER,
                            "error": str(exc)}), 502
        if rows:
            return jsonify({"source": "espn", "type": "table", "data": rows})
        logger.info("No answer for %r (espn: %s)", message, error)
        return jsonify({"source": "none", "type": "text", "text": _database_problem() or NO_ANSWER})

    return app


if __name__ == "__main__":  # python -m gateway.app
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    create_app().run(host=settings.GATEWAY_HOST, port=settings.GATEWAY_PORT, debug=settings.GATEWAY_DEBUG)
