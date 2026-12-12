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
from gateway import smalltalk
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
NO_ANSWER = ("Hmm, I didn't get that one. 🏏 I'm all about IPL stats: try a player's name with 'runs' or "
             "'wickets', or two players like 'Kohli vs Bumrah'. Or just tap one below!")
# Shown as buttons under small talk and unanswered questions; each must be answerable.
SUGGESTIONS = ["Most sixes in IPL", "Top run scorers in 2026", "Kohli vs Bumrah", "Virat Kohli runs in 2016"]
DB_QUOTA = ("My IPL stats database has reached its daily read limit, so I can't look that up right now. "
            "It resets daily - please try again later.")
DB_DOWN = "My IPL stats database is unreachable right now. Please try again in a few minutes."


def _table(source: str, rows, title: str = ""):
    return {"source": source, "type": "table",
            "data": [{"row": r, "filters": ("Source: %s" % title) if title else ""} for r in rows]}


def _text(source: str, text: str, **extra):
    return dict({"source": source, "type": "text", "text": text}, **extra)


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


def _no_answer(**extra):
    problem = _database_problem()
    if not problem:
        extra["suggestions"] = SUGGESTIONS
    return _text("none", problem or NO_ANSWER, **extra)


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

        chat_reply, question = smalltalk.split(message)
        if not question:  # nothing but small talk
            extra = {} if chat_reply.startswith("Goodbye") else {"suggestions": SUGGESTIONS}
            return jsonify(_text("smalltalk", chat_reply, **extra))
        body, status = find_answer(question, session)
        if chat_reply:  # "hey, most sixes?" -> say hello, then answer
            body["prefix"] = chat_reply
        return jsonify(body), status

    def find_answer(message: str, session: str):
        """(response body, HTTP status) for a stats question."""
        reply = warehouse(message)
        if reply:
            if reply.get("table"):
                return _table("warehouse", reply["table"], reply.get("title") or ""), 200
            extra = {"suggestions": reply["suggestions"]} if reply.get("suggestions") else {}
            return _text("warehouse", reply["text"], **extra), 200

        try:
            texts, table = split_reply(rasa.reply(session, message))
        except requests.RequestException as exc:
            logger.warning("Rasa unavailable (%s); using the Firestore router / ESPN", exc)
            texts, table = [], None
        if table:
            return _table("rasa", table["table"], table.get("title", "")), 200
        if not is_fallback(texts):
            return _text("rasa", "\n".join(texts)), 200

        reply = local(message)  # Rasa had no confident intent: try the Firestore keyword router
        if reply:
            if reply.get("table"):
                return _table("firestore", reply["table"], reply.get("title") or ""), 200
            return _text("firestore", reply["text"]), 200

        try:
            rows, error = espn.ask(message)
        except EspnError as exc:
            logger.warning("ESPN fallback failed: %s", exc)
            return _no_answer(error=str(exc)), 502
        if rows:
            return {"source": "espn", "type": "table", "data": rows}, 200
        logger.info("No answer for %r (espn: %s)", message, error)
        return _no_answer(), 200

    return app


if __name__ == "__main__":  # python -m gateway.app
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    create_app().run(host=settings.GATEWAY_HOST, port=settings.GATEWAY_PORT, debug=settings.GATEWAY_DEBUG)
