import pytest

from actions import firestore_client as fc


class Doc:
    def __init__(self, data):
        self._d = data

    def to_dict(self):
        return self._d


class FakeDb:
    def __init__(self, docs=None, error=None):
        self.docs, self.error, self.reads = docs or [], error, 0

    def collection(self, name):
        return self

    def stream(self, **kwargs):
        self.reads += 1
        assert kwargs["retry"] is None and kwargs["timeout"] > 0  # must fail fast, never hang
        if self.error:
            raise self.error
        return [Doc(d) for d in self.docs]


def use(monkeypatch, db):
    monkeypatch.setattr(fc, "get_db", lambda: db)


def test_rows_are_cleaned_and_cached_so_firestore_is_read_once(monkeypatch):
    db = FakeDb([{"Player ": "Imran Tahir  ", "Runs": "5"}])
    use(monkeypatch, db)
    assert fc.fetch_rows("C") == [{"Player": "Imran Tahir", "Runs": "5"}]
    fc.fetch_rows("C")
    assert db.reads == 1


def test_disk_cache_survives_a_restart(monkeypatch):
    db = FakeDb([{"a": "1"}])
    use(monkeypatch, db)
    fc.fetch_rows("C")
    fc.clear_cache()  # simulates a new process: memory empty, disk copy present
    assert fc.fetch_rows("C") == [{"a": "1"}]
    assert db.reads == 1


def test_stale_disk_copy_is_served_when_firestore_fails(monkeypatch):
    use(monkeypatch, FakeDb([{"a": "1"}]))
    fc.fetch_rows("C")
    fc.clear_cache()
    monkeypatch.setattr("settings.FIRESTORE_CACHE_TTL", 0)  # everything counts as expired
    use(monkeypatch, FakeDb(error=RuntimeError("429 Quota exceeded")))
    assert fc.fetch_rows("C") == [{"a": "1"}]


def test_error_propagates_when_there_is_no_cached_copy(monkeypatch):
    use(monkeypatch, FakeDb(error=RuntimeError("429 Quota exceeded")))
    with pytest.raises(RuntimeError):
        fc.fetch_rows("never_cached")
