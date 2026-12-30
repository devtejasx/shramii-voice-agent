import pytest

from voice_agent import detail, run
from voice_agent.calling import read_key
from voice_agent.decision import ALL_SLOTS, TECH, plan
from voice_agent.detail import DANGER, TIME, check_time, merge
from voice_agent.graph import new_day
from voice_agent.models import ReplyFacts, VisitDetails
from voice_agent import rag
from voice_agent.rag import load_passages, numbers
from voice_agent.run import run_day, scripted_answer
from voice_agent.store import CUSTOMERS, read_responses

DONE = {"appliance_problem": "x", "landmark": "y", "preferred_day": "tomorrow", "preferred_slot": "booked_time",
        "other_day": None, "plan_change": None, "is_dangerous": False}


def call(outcome="confirmed", status="complete", **details):
    return {"attempts": 2, "outcome": outcome, "detail_status": status, "details": {**DONE, **details}, "own_words": ["words"]}


def all_confirmed(**changes):
    return {c: call() for c in new_day()["queue"]} | changes


@pytest.mark.parametrize("raw, outcome", [("1", "confirmed"), (" 2 ", "cancelled"), ("3", "reschedule"), ("एक", "confirmed"),
                                          ("7", "wrong_key"), ("12", "wrong_key"), ("", "no_answer"), (None, "no_answer")])
def test_every_key_has_an_outcome(raw, outcome):
    assert read_key(raw) == outcome


def test_full_day(fake_model):
    state = run_day()
    got = {c: d["decision"] for c, d in state["decisions"].items()}
    assert got == {"B01": "KEEP", "B02": "CANCELLED", "B03": "KEEP", "B04": "MOVED", "B05": "RELEASED", "B06": "KEEP",
                   "B07": "REBOOK", "B08": "KEEP", "B09": "KEEP", "B10": "KEEP",
                   "W1": "FILLED", "W2": "WAITING", "W3": "FILLED", "W4": "FILLED"}
    assert state["assigned"]["B04"] == "T1|11-13" and state["assigned"]["W1"] == "T1|16-18"
    assert state["assigned"]["W3"] == "T2|16-18" and state["assigned"]["W4"] == "T2|09-11"


def test_schedule_is_always_possible(fake_model):
    assigned = run_day()["assigned"]
    assert len(set(assigned.values())) == len(assigned)                                    # no double booking
    assert set(assigned.values()) <= set(ALL_SLOTS)                                        # inside working hours
    assert all(CUSTOMERS[c]["appliance"] in TECH[s[:2]]["skills"] for c, s in assigned.items())   # right skill


def test_every_decision_has_a_one_line_reason(fake_model):
    for decision in run_day()["decisions"].values():
        assert decision["reason"] and "\n" not in decision["reason"]


def test_every_response_is_saved(fake_model):
    state = run_day()
    menu = [(r["customer_id"], r["outcome"]) for r in read_responses(state["run_id"]) if r["step"] == "menu"]
    assert menu.count(("B05", "no_answer")) == 2 and menu.count(("B08", "wrong_key")) == 2
    assert ("B10", "wrong_key") in menu and ("B10", "confirmed") in menu
    assert {c for c, _ in menu} == set(CUSTOMERS)


def test_human_queue_has_urgent_first_and_unanswered_question(fake_model):
    cases = run_day()["handoffs"]
    assert [c["customer_id"] for c in cases] == ["B06", "B05", "B08", "B10", "B09"]
    assert cases[0]["type"] == "urgent" and cases[-1]["type"] == "callback"


def test_question_is_answered_before_goodbye(fake_model):
    said = [text for who, text in run_day(["B03"])["calls"]["B03"]["transcript"] if who == "agent"]
    assert said[-2:] == ["It is ₹299.", "Thank you, I have noted everything. We will send you a message with the final time."]


def test_partial_run_does_not_overwrite_the_full_day(fake_model, monkeypatch, tmp_path):
    monkeypatch.setattr(run, "OUTPUT", tmp_path)
    assert run.save_output(run_day()) == "schedule.md"
    assert run.save_output(run_day(["B01"])) == "partial.md"


def test_held_slot_is_not_given_away_without_a_human(fake_model):
    state = run_day(answer=lambda ask: None if ask["stage"] == "human" else scripted_answer(ask))
    assert state["decisions"]["B05"]["decision"] == "HUMAN" and state["assigned"]["B05"] == "T2|09-11"
    assert state["decisions"]["W4"]["decision"] == "WAITING"


def test_model_failure_goes_to_a_human(fake_model, monkeypatch):
    def broken(*_):
        raise TimeoutError
    monkeypatch.setattr(detail, "extract", broken)
    state = run_day(["B01"], answer=lambda ask: None if ask["stage"] == "human" else scripted_answer(ask))
    assert state["decisions"]["B01"]["decision"] == "HUMAN" and "model failed" in state["decisions"]["B01"]["reason"]
    with pytest.raises(TimeoutError):
        run_day(["B01"], strict=True)


def test_move_to_a_busy_time_goes_to_a_human():
    _, decisions, _ = plan(all_confirmed(B04=call("reschedule", preferred_slot="11-13")), new_day()["assigned"], {})
    assert decisions["B04"]["decision"] == "HUMAN"


def test_two_customers_can_move_in_a_chain():
    calls = all_confirmed(B02=call("cancelled"), B03=call("reschedule", preferred_slot="11-13"),
                          B04=call("reschedule", preferred_slot="14-16"))
    assigned, decisions, _ = plan(calls, new_day()["assigned"], {})
    assert (assigned["B03"], assigned["B04"]) == ("T1|11-13", "T1|14-16")


def test_plan_gives_the_same_answer_when_repeated():
    calls = all_confirmed(B02=call("cancelled"), B04=call("reschedule", preferred_slot="11-13"))
    first, _, _ = plan(calls, new_day()["assigned"], {})
    second, decisions, _ = plan(calls | {"W1": call()}, first, {})
    assert second == first and decisions["B04"]["decision"] == "MOVED"


def test_waiting_customer_who_declines_loses_the_slot():
    calls = all_confirmed(B07=call("cancelled"))
    assigned, _, offers = plan(calls, new_day()["assigned"], {})
    assert offers == ["W2"]
    assigned, decisions, offers = plan(calls | {"W2": call("cancelled")}, assigned, {})
    assert offers == ["W3"] and "Declined" in decisions["W2"]["reason"]


def test_later_reply_fills_gaps_and_keeps_old_facts():
    old = VisitDetails(appliance_problem="no cooling")
    assert old.missing() == ["landmark", "preferred_slot"]
    new = ReplyFacts(appliance_problem=None, landmark="City Mall", preferred_slot="any", other_day=None, plan_change=None,
                     is_dangerous=False, customer_question=None)
    merged = merge(old, new)
    assert merged.appliance_problem == "no cooling" and merged.missing() == []


@pytest.mark.parametrize("other_day, slot, day", [(None, "any", "tomorrow"), ("anytime tomorrow", "any", "tomorrow"), (None, None, None),
                                                  ("day after tomorrow", None, "another_day"), ("Friday evening", "16-18", "another_day")])
def test_day_is_worked_out_in_code(other_day, slot, day):
    assert VisitDetails(other_day=other_day, preferred_slot=slot).with_day().preferred_day == day


@pytest.mark.parametrize("text, danger", [("Geyser se chingaari nikal rahi hai", True), ("मशीन से चिंगारी निकल रही है", True),
                                          ("there is a burning smell", True), ("water is leaking", False), ("fridge band hai", False)])
def test_danger_words(text, danger):
    assert bool(DANGER.search(text)) is danger


@pytest.mark.parametrize("text, has_time", [("Near Central Library.", False), ("Metro Pillar 45 ke paas", False), ("kal shaam ko", True),
                                            ("यही समय ठीक है", True), ("Come at 10", True), ("Same works for me", True)])
def test_a_time_needs_a_time_word(text, has_time):
    assert bool(TIME.search(text)) is has_time


@pytest.mark.parametrize("reply, slot, other_day, expected", [
    ("Somvaar ko subah aana, kal nahi", "09-11", None, None),              # model missed Monday: ask again, do not guess
    ("Somvaar ko subah aana", "09-11", "Monday morning", "09-11"),
    ("kabhi bhi aa jao kal", "16-18", "anytime tomorrow", "any"),
    ("Near Central Library.", "14-16", None, None),
    ("kal shaam ko", "16-18", None, "16-18")])
def test_time_must_fit_the_words(reply, slot, other_day, expected):
    facts = ReplyFacts(appliance_problem=None, landmark=None, preferred_slot=slot, other_day=other_day, plan_change=None, is_dangerous=False,
                       customer_question=None)
    assert check_time(reply, facts).preferred_slot == expected


def test_price_passages_keep_one_price_each():
    prices = [d for d in load_passages() if d.id.startswith("price")]
    assert len(prices) == 12 and all(d.page_content.count("₹") == 1 for d in prices)


def test_invented_price_is_caught():
    assert not numbers("It costs ₹2,999") <= numbers("Price of AC gas refill: ₹2,499.")
    assert numbers("It costs ₹2,499") <= numbers("Price of AC gas refill: ₹2,499.")


def test_every_passage_has_a_hindi_answer_with_the_same_numbers():
    passages = {doc.id: doc.page_content for doc in rag.load_passages()}
    assert set(rag.HINDI_ANSWERS) == set(passages)
    for source, hindi in rag.HINDI_ANSWERS.items():
        assert rag.numbers(hindi) <= rag.numbers(passages[source]), source


def test_a_question_the_model_missed_is_still_found():
    assert detail.find_question("Buttons kaam nahi kar rahe. Kya aap card lete ho?") == "Kya aap card lete ho?"
    assert detail.find_question("Kya aap shaam 5 baje aa sakte ho?") is None        # about the visit time
    assert detail.find_question("Near Central Library.") is None


def test_the_name_of_the_appliance_is_not_a_problem():
    assert detail.only_names_the_appliance("refrigerator", "refrigerator") and detail.only_names_the_appliance("AC repair", "ac")
    assert not detail.only_names_the_appliance("refrigerator is not cooling", "refrigerator")


def test_an_answer_must_use_the_words_of_the_passage():
    hours = "What are your working hours? Technicians visit from 9 am to 6 pm, Monday to Saturday. We are closed on Sunday."
    assert rag.uses_the_words_of("We are closed on Sunday.", hours)
    assert not rag.uses_the_words_of("No.", hours)
    assert not rag.uses_the_words_of("No, we do not buy old refrigerators.", "Which appliances do you repair? We repair refrigerators and TVs.")


def test_another_day_is_not_a_cancelled_visit(monkeypatch):
    empty = dict(appliance_problem="noise", landmark="near a temple", preferred_slot=None, other_day=None, is_dangerous=False, customer_question=None)
    monkeypatch.setattr(detail, "ask_model", lambda *rest: ReplyFacts(plan_change="cancel", **empty))
    fridge = CUSTOMERS["B01"]
    assert detail.extract("Somvaar ko aana, kal hum shaadi mein ja rahe hain", fridge, "09-11", []).plan_change == "not_home"
    assert detail.extract("Mujhe visit nahi chahiye", fridge, "09-11", []).plan_change == "cancel"
