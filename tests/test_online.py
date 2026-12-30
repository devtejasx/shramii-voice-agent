"""The public demo: the same graph, with online/reader.py in place of the two model calls."""
import json
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from online import reader
from voice_agent import detail, rag, web
from voice_agent.graph import build_graph
from voice_agent.models import VisitDetails
from voice_agent.run import SCRIPT

FRIDGE = {"appliance": "refrigerator"}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(web, "ONLINE", True)
    monkeypatch.setattr(detail, "ask_model", reader.read_reply)
    monkeypatch.setattr(rag, "answer_question", reader.answer_question)
    return TestClient(web.app)


def test_every_scripted_reply_has_a_recorded_answer():
    said = [text for customer, steps in SCRIPT.items() if customer != "dispatcher" for text in steps.get("details", [])]
    assert said and set(said) == set(reader.RECORDED["replies"])


@pytest.mark.parametrize("reply, problem, landmark, slot", [
    ("फ्रिज ठंडा नहीं कर रहा है घर हनुमान मंदिर के पास है जो टाइम बुक है वही ठीक है", "refrigerator is not cooling", "near hanuman temple", "booked_time"),
    ("Fridge se awaaz aa rahi hai, ghar SBI bank ke saamne hai, shaam 5 baje aana", "refrigerator makes a noise", "opposite SBI bank", "16-18"),
    ("My fridge is leaking. We live behind City Mall. 10 am works.", "My fridge is leaking", "behind City Mall", "09-11"),
    ("Haan ji boliye", None, None, None),
])
def test_reads_own_words(reply, problem, landmark, slot):
    facts = reader.read_reply(reply, FRIDGE, "09-11", [])
    assert (facts.appliance_problem, facts.landmark, facts.preferred_slot) == (problem, landmark, slot)


def test_hears_a_question_in_speech_without_punctuation():
    facts = reader.read_reply("फ्रिज से पानी टपक रहा है घर शिव मंदिर के पास है शाम पाँच बजे आइए और विज़िट का चार्ज कितना है", FRIDGE, "09-11", [])
    assert facts.preferred_slot == "16-18" and "₹299" in reader.answer_question(facts.customer_question, "hi")["answer"]
    assert reader.read_reply("kya aap shaam 5 baje aa sakte ho", FRIDGE, "09-11", []).customer_question is None


def is_right(case: dict) -> bool:
    raw = detail.extract(case["reply"], {"appliance": case["appliance"]}, case["slot"], [])
    got = detail.merge(VisitDetails(), raw)
    time = case["slot"] if got.preferred_slot == "booked_time" else got.preferred_slot
    problem, another_day = case["problem"], case["day"] == "another_day"
    return all([
        problem is None or (bool(re.search(problem, got.appliance_problem or "", re.I)) if problem else not got.appliance_problem),
        bool(re.search(case["landmark"], got.landmark or "", re.I)) if case["landmark"] else not got.landmark,
        (got.preferred_day == "another_day") == another_day,
        another_day or (time in case["time"].split("|") if case["time"] else time is None),
        got.is_dangerous == case["danger"],
        case["question"] is None or bool(raw.customer_question) == case["question"],
        got.plan_change == case.get("change", got.plan_change)])


def test_reads_new_replies(monkeypatch):
    monkeypatch.setattr(detail, "ask_model", reader.read_reply)
    evals = Path(__file__).parent.parent / "evals"
    cases = [c for name in ("new", "blind") for c in json.loads((evals / f"replies_online_{name}.json").read_text(encoding="utf-8"))]
    wrong = [c["reply"] for c in cases if not is_right(c)]
    assert len(cases) == 44 and len(wrong) == 2 and all(re.search("after 4|past four", w) for w in wrong)      # the agent asks for the time again


def test_hears_an_electric_shock_as_danger():
    assert reader.read_reply("geyser chhune par current lagta hai", {"appliance": "geyser"}, "09-11", []).is_dangerous


def test_answers_only_what_the_faq_knows():
    assert "₹299" in reader.answer_question("visit charge kitna hai?", "hi")["answer"]
    assert reader.answer_question("Can I pay by UPI?", "en")["sources"] == ["faq-4"]
    assert not reader.answer_question("How much will the repair cost?", "en")["answered"]


def test_a_new_server_can_continue_a_call(client, monkeypatch):
    call = client.post("/api/start", json={"customers": ["B01"]}).json()
    client.post("/api/reply", json={"run_id": call["run_id"], "reply": "1", "customers": ["B01"], "earlier": []})
    monkeypatch.setattr(web, "graph", build_graph())      # a new server: it has never seen this call
    done = client.post("/api/reply", json={"run_id": call["run_id"], "reply": SCRIPT["B01"]["details"][0],
                                           "customers": ["B01"], "earlier": ["1"]}).json()
    assert done["ask"] is None and done["decisions"]["B01"]["decision"] == "KEEP"
    assert done["calls"]["B01"]["details"]["preferred_slot"] == "booked_time"
