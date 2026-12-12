"""Thin client for Rasa's REST webhook."""
import logging
from typing import List

import requests

import settings

logger = logging.getLogger(__name__)


class RasaClient:
    def __init__(self, session: requests.Session = None):
        self.session = session or requests.Session()

    def reply(self, sender: str, message: str) -> List[dict]:
        """Bot messages ({text} and/or {custom}); raises requests.RequestException if Rasa is unreachable."""
        resp = self.session.post(
            settings.RASA_URL + "/webhooks/rest/webhook",
            json={"sender": sender, "message": message},
            timeout=settings.RASA_TIMEOUT,
        )
        resp.raise_for_status()
        return [m for m in resp.json() if isinstance(m, dict) and (m.get("text") or m.get("custom"))]


def split_reply(messages: list):
    """(texts, table_payload_or_None) from Rasa messages (plain strings are accepted too)."""
    texts, table = [], None
    for m in messages:
        if isinstance(m, str):
            texts.append(m)
            continue
        if m.get("text"):
            texts.append(m["text"])
        custom = m.get("custom") or {}
        if table is None and custom.get("table"):
            table = custom
    return texts, table


def is_fallback(texts: List[str]) -> bool:
    """True when Rasa had no real answer (empty reply or the fallback sentence)."""
    return not texts or all(t.strip() == settings.FALLBACK_TEXT for t in texts)
