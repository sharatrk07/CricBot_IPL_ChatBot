"""Lazy Firestore access with a memory + disk cache.

Nothing runs at import time, so a missing credential no longer crashes the whole
action server on startup. Collections are cached in memory and on disk
(``.cache/firestore``): the data is historical, and the free Firestore tier allows only
~50k reads/day, so we read each collection at most once per FIRESTORE_CACHE_TTL. If a
read fails (quota, network) a stale disk copy is served instead of an error.
"""
import json
import logging
import threading
import time
from typing import Any, Dict, List, Optional, Tuple

import settings

logger = logging.getLogger(__name__)

_client = None
_lock = threading.Lock()
_cache: Dict[str, Tuple[float, List[Dict[str, Any]]]] = {}
last_error: Optional[str] = None  # why the most recent read failed (None = last read was fine)


def get_db():
    """Return a Firestore client, initialising firebase_admin on first use."""
    global _client
    if _client is not None:
        return _client
    with _lock:
        if _client is None:
            import firebase_admin
            from firebase_admin import credentials, firestore

            if not firebase_admin._apps:
                path = settings.FIREBASE_CREDENTIALS
                if not path or not path.exists():
                    raise RuntimeError(
                        "Firebase credentials not found. Set FIREBASE_CREDENTIALS in .env "
                        "(got: %s)" % path
                    )
                firebase_admin.initialize_app(credentials.Certificate(str(path)))
            _client = firestore.client()
    return _client


def _clean(doc: Dict[str, Any]) -> Dict[str, Any]:
    """Strip whitespace from keys and string values (the data has trailing spaces)."""
    return {(k.strip() if isinstance(k, str) else k): (v.strip() if isinstance(v, str) else v) for k, v in doc.items()}


def _disk_path(collection: str):
    return settings.CACHE_DIR / ("%s.json" % collection.replace("/", "_")) if settings.CACHE_DIR else None


def _read_disk(collection: str, max_age: Optional[float]) -> Optional[List[Dict[str, Any]]]:
    """Rows from the disk copy; ``max_age`` None accepts a stale copy."""
    path = _disk_path(collection)
    try:
        if path and path.exists() and (max_age is None or time.time() - path.stat().st_mtime < max_age):
            return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        logger.warning("unreadable cache file %s", path)
    return None


def _write_disk(collection: str, rows: List[Dict[str, Any]]) -> None:
    path = _disk_path(collection)
    if not path:
        return
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
        tmp.replace(path)
    except OSError:
        logger.warning("could not write cache file %s", path, exc_info=True)


def fetch_rows(collection: str) -> List[Dict[str, Any]]:
    global last_error
    """All documents of a collection (cleaned): memory -> fresh disk copy -> Firestore -> stale disk copy."""
    now = time.monotonic()
    hit = _cache.get(collection)
    if hit and now - hit[0] < settings.FIRESTORE_CACHE_TTL:
        return hit[1]

    rows = _read_disk(collection, settings.FIRESTORE_CACHE_TTL)
    if rows is None:
        try:
            # retry=None: fail fast (e.g. 429 quota) instead of retrying for minutes
            rows = [_clean(d.to_dict()) for d in
                    get_db().collection(collection).stream(retry=None, timeout=settings.FIRESTORE_TIMEOUT)]
            _write_disk(collection, rows)
            logger.info("Loaded %d rows from Firestore: %s", len(rows), collection)
        except Exception:
            rows = _read_disk(collection, None)
            if rows is None:
                last_error = traceback_summary()
                raise
            logger.warning("Firestore unavailable; serving stale cached copy of %s", collection, exc_info=True)
    last_error = None
    _cache[collection] = (now, rows)
    return rows


def traceback_summary() -> str:
    import sys
    exc = sys.exc_info()[1]
    return "%s: %s" % (type(exc).__name__, exc)


def clear_cache() -> None:
    global last_error
    _cache.clear()
    last_error = None
