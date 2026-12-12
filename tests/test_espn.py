import json
from pathlib import Path

import pytest

import settings
from gateway.espn import EspnClient, EspnError, extract_rows, slugify

SAMPLE = json.loads((Path(__file__).parent / "fixtures" / "espn_sample.json").read_text())


class FakeResp:
    def __init__(self, status=200, payload=None, text=""):
        self.status_code, self._payload, self.text = status, payload, text

    def json(self):
        if self._payload is None:
            raise ValueError("not json")
        return self._payload


class FakeSession:
    def __init__(self, *responses):
        self.responses, self.calls, self.headers = list(responses), [], {}

    def get(self, url, **kwargs):
        self.calls.append(url)
        return self.responses.pop(0)


def test_slugify_matches_the_original_trimword_rule():
    assert slugify("Who has hit the most 6s?") == "Who-has-hit-the-most-6s"
    assert slugify("CSK vs MI / head-to-head") == "CSK-vs-MI-head-to-head"
    assert slugify("  ?? ") == ""


def test_url_has_the_exact_shape_espn_expects():
    url = EspnClient(FakeSession()).url_for("most sixes")
    assert url == ("https://www.espncricinfo.com/ask/_next/data/%s/cricket-qna/most-sixes%%26tournament%%3Dipl.json"
                   "?results=cricket-qna&results=most-sixes%%26tournament%%3Dipl" % settings.ESPN_BUILD_ID)


def test_extract_rows_from_real_sample():
    rows, err = extract_rows(SAMPLE, 5)
    assert err is None and len(rows) == 1
    assert rows[0]["row"]["Name"] == "Chennai Super Kings"
    assert rows[0]["filters"].startswith("Opposition:")


def test_extract_rows_limits_and_reports_errors():
    payload = {"pageProps": {"parsedData": {"scrappedData": {"data": {"cmpData": {"parsedData": [{"a": i} for i in range(9)]}}}}}}
    assert len(extract_rows(payload, 3)[0]) == 3
    assert extract_rows({"pageProps": {"parsedData": {"errorMessage": "bad query"}}}, 5) == ([], "bad query")
    assert extract_rows({}, 5) == ([], None)


def test_ask_returns_rows():
    rows, err = EspnClient(FakeSession(FakeResp(200, SAMPLE))).ask("csk vs mi")
    assert len(rows) == 1 and err is None


def test_stale_build_id_is_rediscovered_and_retried():
    session = FakeSession(
        FakeResp(404),
        FakeResp(200, text='<script id="__NEXT_DATA__">{"buildId":"NEWID123","x":1}</script>'),
        FakeResp(200, SAMPLE),
    )
    client = EspnClient(session)
    rows, _ = client.ask("csk vs mi")
    assert rows and client.build_id == "NEWID123"
    assert "/NEWID123/" in session.calls[-1]


def test_403_is_reported_not_retried():
    session = FakeSession(FakeResp(403, text="Access Denied"))
    with pytest.raises(EspnError, match="403"):
        EspnClient(session).ask("csk vs mi")
    assert len(session.calls) == 1


def test_empty_question_never_hits_the_network():
    session = FakeSession()
    assert EspnClient(session).ask("???") == ([], "Empty question")
    assert session.calls == []
