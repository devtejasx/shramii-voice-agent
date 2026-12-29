"""The tests need no model: a small fake reads the scripted replies, so every run is quick and gives the same result."""
import os

os.environ["USE_DATABASES"] = "0"      # before voice_agent is imported
os.environ["LANGSMITH_TRACING"] = "false"

import pytest  # noqa: E402

from voice_agent import detail, rag, store
from voice_agent.models import ReplyFacts

EMPTY = dict(appliance_problem=None, landmark=None, preferred_slot=None, other_day=None, plan_change=None,
             is_dangerous=False, customer_question=None)
SAME = dict(EMPTY, appliance_problem="fault", landmark="near a temple", preferred_slot="booked_time")
FACTS = {
    "B03": dict(SAME, customer_question="How much is the visit charge?"),
    "B04": dict(SAME, preferred_slot="11-13"),
    "B06": dict(SAME, is_dangerous=True),
    "B07": dict(SAME, preferred_slot="16-18", other_day="Friday evening"),
    "B09": dict(SAME, customer_question="Do you give a senior citizen discount?"),
    "B10": EMPTY,
}


@pytest.fixture
def fake_model(monkeypatch, tmp_path):
    monkeypatch.setattr(store, "OUTPUT", tmp_path)
    monkeypatch.setenv("LANGSMITH_TRACING", "false")
    facts = dict(FACTS)
    monkeypatch.setattr(detail, "extract", lambda reply, customer, slot, asked: ReplyFacts(**facts.get(customer["id"], SAME)))

    def answer(question, language):
        known = "visit charge" in question
        return {"question": question, "answered": known, "answer": "It is ₹299." if known else None,
                "sources": ["faq-2"] if known else []}
    monkeypatch.setattr(rag, "answer_question", answer)
    return facts
