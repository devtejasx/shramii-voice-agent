"""Agent 3: builds tomorrow's schedule from the saved calls. Plain rules, no language model.

Slots must never be double-booked and every reason must be true, so code decides. The language model only did the
part that needs language: turning a free reply into the fields used here.
"""
from langgraph.types import interrupt

from .models import VisitDetails
from .store import BOOKINGS, CUSTOMERS, TECHNICIANS, WAITLIST

TECH = {t["id"]: t for t in TECHNICIANS}
ALL_SLOTS = [f"{t['id']}|{s}" for t in TECHNICIANS for s in t["slots"]]


def find_slot(appliance: str, times: list[str], assigned: dict) -> str | None:
    """First free slot at one of these times with a technician who repairs this appliance."""
    taken = set(assigned.values())
    for slot in ALL_SLOTS:
        tech, time = slot.split("|")
        if slot not in taken and time in times and appliance in TECH[tech]["skills"]:
            return slot
    return None


def why_human(call: dict) -> str | None:
    """The reason a person must look at this call, or None if the call is clear."""
    if call["outcome"] == "no_answer":
        return f"No answer after {call['attempts']} calls, so the home may be locked"
    if call["outcome"] == "wrong_key":
        return f"Pressed a wrong key {call['attempts']} times, so we do not know if the visit is wanted"
    if call["outcome"] == "do_not_call":
        return "Asked us not to call again, so the agent will not phone. Decide on the visit and tell them by message"
    status = call.get("detail_status", "complete")
    if status == "danger":
        return f"URGENT, possible danger. Customer said: \"{call['own_words'][-1]}\""
    if status == "unclear":
        gaps = ", ".join(VisitDetails(**call["details"]).missing()).replace("_", " ")
        return f"Confirmed the visit but these details are still missing: {gaps}"
    if status.startswith("model_error"):
        return "The language model failed on this call, so nobody has read the reply yet"
    return None


NEW_DAY = "They gave no new day, so a person must ask for one"


def needs_new_day(call: dict) -> bool:
    """Will not be home at the booked time, and we still do not know when they want the visit."""
    details = call.get("details", {})
    return (call.get("detail_status") == "unclear" and details["plan_change"] == "not_home"
            and details["preferred_day"] != "another_day" and not details["preferred_slot"])


def note(decision: str, reason: str, slot: str | None = None) -> dict:
    return {"decision": decision, "slot": slot, "reason": reason}


def plan(calls: dict, assigned: dict, human: dict) -> tuple[dict, dict, list[str]]:
    """Returns (who has which slot, one decision with a reason per customer, waiting customers to call now)."""
    assigned, decisions, moves = dict(assigned), {}, []

    # 1. Every booking: keep it, free it, or hold it for a human.
    for cid, booking in BOOKINGS.items():
        call, slot = calls.get(cid), assigned.get(cid)
        if not call:
            decisions[cid] = note("NOT CALLED", "This customer was not part of this run", slot)
            continue
        details = call.get("details", {})
        problem = why_human(call)
        if cid in human:
            if human[cid]["action"] == "release":
                assigned.pop(cid, None)
                decisions[cid] = note("RELEASED", f"Dispatcher freed the slot: {human[cid]['note']}")
            else:
                decisions[cid] = note("KEEP", f"Dispatcher kept the visit: {human[cid]['note']}", slot)
        elif needs_new_day(call):
            assigned.pop(cid, None)
            decisions[cid] = note("REBOOK", "Will not be home tomorrow, so the slot is free. " + NEW_DAY)
        elif problem and not (call.get("detail_status") == "unclear" and details["preferred_day"] == "another_day"):
            decisions[cid] = note("HUMAN", problem, slot)
        elif call["outcome"] == "cancelled":
            assigned.pop(cid, None)
            how = "said they do not want the visit" if call.get("details") else "pressed 2"
            decisions[cid] = note("CANCELLED", f"Customer {how}, so the slot is free")
        elif details["preferred_day"] == "another_day":
            assigned.pop(cid, None)
            decisions[cid] = note("REBOOK", f"Wants {details['other_day'] or 'another day'}, so tomorrow's slot is free")
        else:
            time, booked = details["preferred_slot"], f"{booking['technician']}|{booking['slot']}"
            if slot != booked:
                decisions[cid] = note("MOVED", f"Asked for {time}, and {TECH[slot[:2]]['name']} was free then", slot)
            elif time in ("booked_time", "any", booking["slot"]):
                said = "Confirmed the visit" if call["outcome"] == "confirmed" else "Pressed 3 but then accepted the booked time"
                decisions[cid] = note("KEEP", f"{said}, and {'the booked time' if time == 'booked_time' else time} suits them", slot)
            else:
                moves.append((cid, time))

    # 2. Customers who want another time tomorrow. One move can free a slot for another, so repeat until nothing changes.
    moved = True
    while moves and moved:
        moved = False
        for cid, time in list(moves):
            slot = find_slot(BOOKINGS[cid]["appliance"], [time], assigned)
            if slot:
                assigned[cid] = slot
                decisions[cid] = note("MOVED", f"Asked for {time}, and {TECH[slot[:2]]['name']} was free then", slot)
                moves.remove((cid, time))
                moved = True
    for cid, time in moves:
        decisions[cid] = note("HUMAN", f"Wants {time} tomorrow but no technician with the right skill is free then", assigned[cid])

    # 3. Waiting customers who were already offered a slot and called.
    for cid in WAITLIST:
        call, slot = calls.get(cid), assigned.get(cid)
        if not call:
            continue
        details, problem = call.get("details", {}), why_human(call)
        if cid in human:
            if human[cid]["action"] == "release":
                assigned.pop(cid, None)
                decisions[cid] = note("WAITING", f"Dispatcher freed the slot: {human[cid]['note']}")
            else:
                decisions[cid] = note("FILLED", f"Dispatcher kept the visit: {human[cid]['note']}", slot)
        elif call["outcome"] in ("no_answer", "wrong_key", "cancelled", "do_not_call"):
            assigned.pop(cid, None)
            said = {"no_answer": "Did not answer", "wrong_key": "Pressed a wrong key on", "cancelled": "Declined",
                    "do_not_call": "Asked for no more calls at"}[call["outcome"]]
            decisions[cid] = note("WAITING", f"{said} the offer, so the slot goes to the next person")
        elif problem and not needs_new_day(call):
            decisions[cid] = note("HUMAN", problem, slot)
        elif not slot or needs_new_day(call) or details["preferred_day"] == "another_day" or details["preferred_slot"] not in ("booked_time", "any", slot[3:]):
            assigned.pop(cid, None)
            decisions[cid] = note("WAITING", "Wanted a different time from the one offered, so the slot goes to the next person")
        else:
            decisions[cid] = note("FILLED", f"Took the freed {slot[3:]} slot (days on the waiting list: {CUSTOMERS[cid]['days_waiting']})", slot)

    # 4. Offer the slots that are still free. Longest wait first. Nobody is offered a second slot on the same day.
    offers = []
    for cid, person in sorted(WAITLIST.items(), key=lambda item: -item[1]["days_waiting"]):
        if cid in calls:        # decided in step 3
            continue
        if person.get("do_not_call"):
            decisions[cid] = note("WAITING", "Asked us not to call, so no offer was made")
            continue
        slot = find_slot(person["appliance"], person["can_take"], assigned)
        if slot:
            assigned[cid] = slot
            offers.append(cid)
            decisions[cid] = note("OFFER", f"Longest wait that fits the free {slot[3:]} slot", slot)
        else:
            decisions[cid] = note("WAITING", "No free slot matches this appliance and these times")
    return assigned, decisions, offers


def decision_agent(state: dict) -> dict:
    assigned, decisions, offers = plan(state["calls"], state["assigned"], state["human"])
    return {"assigned": assigned, "decisions": decisions, "queue": offers}


def open_cases(state: dict) -> list[dict]:
    """What a person must see: held visits first (danger on top), then questions the FAQ could not answer."""
    cases = []
    for cid, decision in state["decisions"].items():
        if decision["decision"] == "HUMAN" and cid not in state["shown"]:
            cases.append({"customer_id": cid, "type": "urgent" if "URGENT" in decision["reason"] else "unclear",
                          "reason": decision["reason"], "slot_held": decision["slot"]})
    for cid, call in state["calls"].items():
        if needs_new_day(call) and cid not in state["shown"]:
            cases.append({"customer_id": cid, "type": "callback", "reason": "Will not be home tomorrow. " + NEW_DAY, "slot_held": None})
        for item in call.get("faq", []):
            if not item["answered"] and cid not in state["shown"]:
                cases.append({"customer_id": cid, "type": "callback", "slot_held": None,
                              "reason": f"FAQ has no answer to: {item['question']}"})
    order = {"urgent": 0, "unclear": 1, "callback": 2}
    return sorted(cases, key=lambda c: order[c["type"]])


def after_decision(state: dict) -> str:
    if state["queue"]:
        return "next_customer"      # a waiting customer must also confirm before a technician is sent
    return "human_handoff" if open_cases(state) else "finish"


def human_handoff(state: dict) -> dict:
    """Stops the graph and shows the open cases. The dispatcher answers keep or release for each held slot."""
    cases = open_cases(state)
    answers = interrupt({"stage": "human", "cases": cases})["reply"] or {}
    held = {c["customer_id"] for c in cases if c["slot_held"]}
    return {"human": {cid: a for cid, a in answers.items() if cid in held},
            "handoffs": cases, "shown": [c["customer_id"] for c in cases]}
