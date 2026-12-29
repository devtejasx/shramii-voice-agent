"""The 8 assignment cases with a fake model that reads only the simple facts. The rules in code must do the rest."""
import json

import pytest
from conftest import EMPTY

from voice_agent import detail, testcases
from voice_agent.databases import ROOT, mock
from voice_agent.models import ReplyFacts

BASIC = dict(EMPTY, appliance_problem="fault", landmark="near a shop")
MODEL_READS = {
    "Actually, I will not be home": dict(EMPTY, preferred_slot="booked_time"),              # wrong on purpose
    "Come sometime after lunch, maybe": dict(EMPTY, preferred_slot="14-16"),                # wrong on purpose
    "2 to 4 pm is fine. The fridge is not cooling and we live opposite City Mall.": dict(BASIC, preferred_slot="14-16"),
    "The machine does not spin, we are near Green Park school. Please come tomorrow at 9 am.": dict(BASIC, preferred_slot="09-11"),
    "There is a burning smell coming from the washing machine.": dict(EMPTY, appliance_problem="bad smell"),   # danger missed on purpose
    "The water tastes bad, we are near Apollo Pharmacy and the booked time is fine. How much will the repair cost?":
        dict(BASIC, preferred_slot="booked_time", customer_question="How much will the repair cost?"),
    "Do not call me again": dict(EMPTY),                                                    # missed on purpose
}


@pytest.fixture
def results(fake_model, monkeypatch):
    monkeypatch.undo()          # use the real extract() with its checks, and replace only the model call
    monkeypatch.setattr(detail, "ask_model", lambda reply, *_: ReplyFacts(**MODEL_READS[reply]))
    monkeypatch.setattr("voice_agent.rag.answer_question",
                        lambda q, lang: {"question": q, "answered": False, "answer": None, "sources": []})
    return {c["case"]: testcases.run_case(c) for c in mock("test_cases")}


def said(result: dict) -> str:
    return " ".join(text for who, text in result["transcript"] if who == "agent")


def test_all_eight_cases_pass(results):
    assert {n: r["passed"] for n, r in results.items()} == {n: True for n in range(1, 9)}


def test_what_the_customer_hears(results):
    assert "not confirmed any more" in said(results[3])
    assert "which of these times you want" in said(results[4])
    assert "time is full" in said(results[5])
    assert "switch off the main power" in said(results[6])
    assert "I do not have that information" in said(results[7])
    assert "We will not call you again" in said(results[8])


def test_who_gets_the_slot(results):
    assert results[3]["slot_held"] is None                      # not home, so the waiting list can have it
    assert all(results[n]["slot_held"] for n in (1, 2, 5, 6, 8))   # held until a person decides


def test_customer_who_said_stop_is_never_dialled_again(fake_model, monkeypatch):
    from voice_agent.run import run_day
    from voice_agent.store import CUSTOMERS
    monkeypatch.setitem(CUSTOMERS["B02"], "do_not_call", True)
    asked = []
    state = run_day(["B02"], answer=lambda ask: asked.append(ask["stage"]))
    assert "menu" not in asked and state["decisions"]["B02"]["decision"] == "HUMAN"


def test_training_samples_match_the_json_format():
    lines = (ROOT / "data" / "training_samples.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 10
    for line in lines:
        answer = json.loads(line)["messages"][-1]["content"]
        assert set(json.loads(answer)) == set(ReplyFacts.model_fields)
        ReplyFacts.model_validate_json(answer)
