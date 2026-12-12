"""Client for ESPNcricinfo's "Ask" Next.js data endpoint (the live / post-2025 fallback).

URL shape (unchanged from the original prototype)::

    {base}/ask/_next/data/{buildId}/cricket-qna/{slug}%26tournament%3D{t}.json
        ?results=cricket-qna&results={slug}%26tournament%3D{t}

``buildId`` is baked into ESPN's deployment, so it changes on every redeploy. We keep
the configured id, and when ESPN answers 404 / non-JSON we re-discover it from the
/ask page once and retry.
"""
import logging
import re
import threading
from typing import Any, Dict, List, Optional, Tuple

import requests

import settings

logger = logging.getLogger(__name__)

_BUILD_ID_PATTERNS = (
    re.compile(r'"buildId"\s*:\s*"([^"]+)"'),
    re.compile(r"/_next/static/([^/\"']+)/_buildManifest\.js"),
)


class EspnError(Exception):
    """Upstream problem (blocked, unreachable, malformed)."""


def slugify(prompt: str) -> str:
    """'Who hit most 6s?' -> 'Who-hit-most-6s' (same rule as the original trimword())."""
    words = []
    for word in prompt.split():
        cleaned = "".join("-" if ch in "/-" else ch for ch in word if ch.isalnum() or ch in "/-").strip("-")
        if cleaned:
            words.append(cleaned)
    return "-".join(words)


def extract_rows(payload: Dict[str, Any], limit: int) -> Tuple[List[Dict[str, Any]], Optional[str]]:
    """Pull ``[{row, filters}]`` (or an error message) out of the Next.js page props."""
    parsed = ((payload or {}).get("pageProps") or {}).get("parsedData") or {}
    if "errorMessage" in parsed:
        return [], str(parsed["errorMessage"])
    scrapped = parsed.get("scrappedData") or {}
    rows = (((scrapped.get("data") or {}).get("cmpData") or {}).get("parsedData")) or []
    filters = scrapped.get("filtersData") or ""
    return [{"row": r, "filters": filters} for r in rows[:limit]], None


class EspnClient:
    def __init__(self, session: Optional[requests.Session] = None):
        self.session = session or requests.Session()
        self.session.headers.update({"User-Agent": settings.ESPN_USER_AGENT, "Accept": "application/json"})
        self._build_id = settings.ESPN_BUILD_ID
        self._lock = threading.Lock()

    # -- build id ---------------------------------------------------------------
    @property
    def build_id(self) -> str:
        return self._build_id

    def refresh_build_id(self) -> Optional[str]:
        """Scrape the current Next.js build id from the /ask page; keep the old one on failure."""
        try:
            resp = self.session.get(settings.ESPN_BASE_URL + "/ask", timeout=settings.ESPN_TIMEOUT,
                                    headers={"Accept": "text/html"})
        except requests.RequestException as exc:
            logger.warning("ESPN build-id refresh failed: %s", exc)
            return None
        if resp.status_code != 200:
            logger.warning("ESPN build-id refresh got HTTP %s", resp.status_code)
            return None
        for pattern in _BUILD_ID_PATTERNS:
            match = pattern.search(resp.text)
            if match:
                with self._lock:
                    if match.group(1) != self._build_id:
                        logger.info("ESPN build id updated: %s -> %s", self._build_id, match.group(1))
                    self._build_id = match.group(1)
                return self._build_id
        logger.warning("ESPN build id not found in /ask page")
        return None

    # -- query -------------------------------------------------------------------
    def url_for(self, prompt: str, build_id: Optional[str] = None) -> str:
        slug, tour = slugify(prompt), settings.ESPN_TOURNAMENT
        return (f"{settings.ESPN_BASE_URL}/ask/_next/data/{build_id or self._build_id}/cricket-qna/"
                f"{slug}%26tournament%3D{tour}.json?results=cricket-qna&results={slug}%26tournament%3D{tour}")

    def _get_json(self, prompt: str) -> Optional[Dict[str, Any]]:
        """JSON payload, or None when the build id looks stale (404 / non-JSON)."""
        try:
            resp = self.session.get(self.url_for(prompt), timeout=settings.ESPN_TIMEOUT)
        except requests.RequestException as exc:
            raise EspnError("ESPN unreachable: %s" % exc)
        if resp.status_code == 403:
            raise EspnError("ESPN refused the request (HTTP 403, bot protection)")
        if resp.status_code >= 500:
            raise EspnError("ESPN server error (HTTP %d)" % resp.status_code)
        if resp.status_code == 404:
            return None
        try:
            return resp.json()
        except ValueError:
            return None

    def ask(self, prompt: str) -> Tuple[List[Dict[str, Any]], Optional[str]]:
        """Answer rows for ``prompt``: ([{row, filters}], error_message_or_None)."""
        if not slugify(prompt):
            return [], "Empty question"
        payload = self._get_json(prompt)
        if payload is None and self.refresh_build_id():
            payload = self._get_json(prompt)
        if payload is None:
            raise EspnError("ESPN returned no usable data")
        return extract_rows(payload, settings.ESPN_MAX_ROWS)
