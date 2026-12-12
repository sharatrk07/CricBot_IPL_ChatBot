import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

FIXTURES = Path(__file__).parent / "fixtures"


class FakeTracker:
    """Minimal stand-in for rasa_sdk.Tracker (only slots are used by our actions)."""

    def __init__(self, **slots):
        self.slots = slots

    def get_slot(self, name):
        return self.slots.get(name)


class FakeDispatcher:
    def __init__(self):
        self.messages = []

    def utter_message(self, text=None, **_):
        self.messages.append(text)


@pytest.fixture
def tracker():
    return FakeTracker


@pytest.fixture
def dispatcher():
    return FakeDispatcher()


@pytest.fixture(scope="session")
def firestore_sample():
    """2 real documents per Firestore collection (values are all strings, like production)."""
    return json.loads((FIXTURES / "firestore_sample.json").read_text(encoding="utf-8"))


@pytest.fixture
def fake_rows(monkeypatch):
    """Patch Firestore: ``fake_rows({'Collection': [row, ...]})``."""
    from actions import firestore_client

    def install(data):
        monkeypatch.setattr(firestore_client, "fetch_rows", lambda name: [dict(r) for r in data.get(name, [])])

    return install


@pytest.fixture(autouse=True)
def no_real_firestore(monkeypatch):
    """Unit tests must never reach the real database (it made one test hang offline)."""
    from actions import extract, firestore_client

    def blocked():
        raise RuntimeError("tests must not use the real Firestore; use the fake_rows fixture")

    monkeypatch.setattr(firestore_client, "get_db", blocked)
    extract._players_cache.update(at=0.0, index={})


@pytest.fixture(autouse=True)
def isolated_disk_cache(monkeypatch, tmp_path):
    import settings
    from actions import firestore_client

    monkeypatch.setattr(settings, "CACHE_DIR", tmp_path / "cache")
    firestore_client.clear_cache()
