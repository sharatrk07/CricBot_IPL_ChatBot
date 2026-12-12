import json

import pytest
import requests

import settings
from gateway.app import NO_ANSWER, create_app
from gateway.espn import EspnError


class FakeRasa:
    def __init__(self, texts=None, error=None):
        self.texts, self.error, self.calls = texts or [], error, []

    def reply(self, sender, message):
        self.calls.append((sender, message))
        if self.error:
            raise self.error
        return self.texts


class FakeEspn:
    build_id = "abc"

    def __init__(self, rows=None, error=None):
        self.rows, self.error, self.calls = rows or [], error, []

    def ask(self, prompt):
        self.calls.append(prompt)
        if self.error:
            raise self.error
        return self.rows, None


def client(rasa, espn, local=lambda text: None, warehouse=lambda text: None):
    return create_app(rasa, espn, local, warehouse).test_client()


def post(c, **body):
    return c.post("/chat", data=json.dumps(body), content_type="application/json")


def test_rasa_answer_is_returned_without_calling_espn():
    espn = FakeEspn()
    r = post(client(FakeRasa(["Kohli scored 8004"]), espn), message="kohli runs", session_id="s1")
    assert r.status_code == 200 and r.json == {"source": "rasa", "type": "text", "text": "Kohli scored 8004"}
    assert espn.calls == []


@pytest.mark.parametrize("texts", [[], [settings.FALLBACK_TEXT]])
def test_rasa_fallback_goes_to_espn_table(texts):
    rows = [{"row": {"Name": "CSK"}, "filters": "f"}]
    r = post(client(FakeRasa(texts), FakeEspn(rows)), message="csk vs mi")
    assert r.json == {"source": "espn", "type": "table", "data": rows}


def test_rasa_down_still_answers_via_espn():
    rows = [{"row": {"a": 1}, "filters": ""}]
    r = post(client(FakeRasa(error=requests.ConnectionError()), FakeEspn(rows)), message="x y")
    assert r.json["source"] == "espn"


def test_no_answer_anywhere():
    r = post(client(FakeRasa(), FakeEspn([])), message="gibberish")
    assert r.status_code == 200 and r.json["text"] == NO_ANSWER and r.json["source"] == "none"


def test_espn_failure_is_a_502_with_friendly_text():
    r = post(client(FakeRasa(), FakeEspn(error=EspnError("blocked"))), message="x y")
    assert r.status_code == 502 and r.json["text"] == NO_ANSWER and r.json["error"] == "blocked"


@pytest.mark.parametrize("body", [{}, {"message": ""}, {"message": "   "}, {"message": 5}, {"message": "x" * 301}])
def test_invalid_messages_are_rejected(body):
    assert post(client(FakeRasa(), FakeEspn()), **body).status_code == 400


def test_session_ids_are_sanitised_and_generated_when_missing():
    rasa = FakeRasa(["ok"])
    c = client(rasa, FakeEspn())
    post(c, message="x y", session_id="../../etc passwd")
    post(c, message="x y")
    assert rasa.calls[0][0] == "etcpasswd"
    assert len(rasa.calls[1][0]) == 32


def test_health_and_cors():
    c = client(FakeRasa(), FakeEspn())
    assert c.get("/health").json["status"] == "ok"
    ok = c.get("/health", headers={"Origin": settings.CORS_ORIGINS[0]})
    bad = c.get("/health", headers={"Origin": "http://evil.example"})
    assert ok.headers.get("Access-Control-Allow-Origin") == settings.CORS_ORIGINS[0]
    assert "Access-Control-Allow-Origin" not in bad.headers


def test_firestore_router_answers_before_espn_is_called():
    espn = FakeEspn([{"row": {"a": 1}, "filters": ""}])
    r = post(client(FakeRasa(), espn, local=lambda t: {"text": "Raina: 87", "table": None}), message="raina top 5 scores")
    assert r.json == {"source": "firestore", "type": "text", "text": "Raina: 87"}
    assert espn.calls == []


def test_firestore_table_answer_is_rendered_as_a_table():
    rows = [{"Name": "S K Raina", "High Score": "100*"}]
    r = post(client(FakeRasa(), FakeEspn(), local=lambda t: {"text": "x", "table": rows, "title": "IPL Players"}),
             message="raina scores")
    assert r.json == {"source": "firestore", "type": "table",
                      "data": [{"row": rows[0], "filters": "Source: IPL Players"}]}


def test_rasa_custom_table_payload_is_passed_through():
    rows = [{"Name": "V Kohli", "Runs": "8004"}]
    rasa = FakeRasa([{"text": "1. V Kohli", "recipient_id": "x"}, {"custom": {"table": rows, "title": "Most Runs Overall"}}])
    r = post(client(rasa, FakeEspn()), message="most runs")
    assert r.json["type"] == "table" and r.json["source"] == "rasa" and r.json["data"][0]["row"] == rows[0]


@pytest.mark.parametrize("error,expected", [("ResourceExhausted: 429 Quota exceeded.", "daily read limit"),
                                            ("ServiceUnavailable: connect failed", "unreachable")])
def test_failure_message_names_the_real_cause(monkeypatch, error, expected):
    from actions import firestore_client
    monkeypatch.setattr(firestore_client, "last_error", error)
    r = post(client(FakeRasa(), FakeEspn(error=EspnError("403"))), message="most sixes in ipl")
    assert expected in r.json["text"]
    r = post(client(FakeRasa(), FakeEspn([])), message="most sixes in ipl")
    assert expected in r.json["text"]


def test_database_answer_comes_first_without_calling_rasa():
    rasa = FakeRasa(["from rasa"])
    reply = {"text": "t", "table": [{"Name": "V Kohli"}], "title": "Most runs"}
    r = post(client(rasa, FakeEspn(), warehouse=lambda text: reply), message="most runs")
    assert r.json["source"] == "warehouse" and r.json["data"][0]["row"] == {"Name": "V Kohli"}
    assert rasa.calls == []
