"""Everyday messages, alone, combined and in front of a question."""
import pytest

from gateway import smalltalk
from gateway.app import SUGGESTIONS

from test_gateway import FakeEspn, FakeRasa, client, post


@pytest.mark.parametrize("message, expected", [
    ("hi", "Hello!"),
    ("Hello there!", "Hello!"),
    ("how are you?", "doing great"),
    ("what are you doing", "ready to dig"),
    ("What you are looking for?", "help you find IPL stats"),
    ("who are you", "CricBot"),
    ("what can you do?", "run and wicket leaders"),
    ("thank you so much", "welcome"),
    ("bye", "Goodbye"),
    ("I'm bored", "cricket"),
    ("what's the weather today?", "only know about the IPL"),
])
def test_small_talk_gets_a_reply(message, expected):
    reply, question = smalltalk.split(message)
    assert expected in reply and question == ""


def test_several_things_in_one_message_are_all_answered():
    reply, question = smalltalk.split("hi how are you and what you are looking for and all")
    assert question == ""
    assert "Hello!" in reply and "doing great" in reply and "help you find IPL stats" in reply


@pytest.mark.parametrize("message, question", [
    ("hey, most sixes in IPL?", "most sixes in IPL?"),
    ("Hi! Kohli vs Bumrah", "Kohli vs Bumrah"),
    ("thanks. and in 2016?", "2016?"),
])
def test_greeting_before_a_question_keeps_the_question(message, question):
    reply, rest = smalltalk.split(message)
    assert reply and rest.endswith(question)


@pytest.mark.parametrize("message", [
    "most sixes in IPL", "Kohli vs Bumrah", "all rounder stats", "help me with Kohli runs",
    "great innings by Kohli", "and in 2016", "points table 2023", "history of CSK",
])
def test_questions_are_not_treated_as_small_talk(message):
    assert smalltalk.split(message) == ("", message)


def test_gateway_replies_to_small_talk_without_calling_rasa():
    rasa = FakeRasa(["unused"])
    r = post(client(rasa, FakeEspn()), message="hi")
    assert r.json["source"] == "smalltalk" and r.json["suggestions"] == SUGGESTIONS and rasa.calls == []


def test_gateway_greets_and_answers():
    rasa = FakeRasa(["Gayle"])
    r = post(client(rasa, FakeEspn()), message="hey, most sixes", session_id="s")
    assert (r.json["prefix"], r.json["text"]) == ("Hello!", "Gayle") and rasa.calls == [("s", "most sixes")]


def test_unanswered_question_offers_suggestions():
    r = post(client(FakeRasa(), FakeEspn()), message="gibberish words")
    assert r.json["suggestions"] == SUGGESTIONS
