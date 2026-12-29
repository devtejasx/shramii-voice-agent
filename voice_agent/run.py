"""Runs the graph. `answer` is whoever is on the other end: the script, the terminal or the browser."""
import json
import uuid
from typing import Callable

from langgraph.types import Command
from langsmith import traceable

from .decision import ALL_SLOTS, TECH
from .graph import build_graph, new_day
from .store import BOOKINGS, CUSTOMERS, OUTPUT, load, read_responses, save_run

SCRIPT = load("scripted_customers")


def scripted_answer(ask: dict):
    """The mock customer (or mock dispatcher) for one interrupt."""
    if ask["stage"] == "human":
        return {c["customer_id"]: SCRIPT["dispatcher"][c["customer_id"]] for c in ask["cases"]
                if c["customer_id"] in SCRIPT["dispatcher"]}
    replies = SCRIPT[ask["customer_id"]].get(ask["stage"], [])
    return replies[ask["attempt"] - 1] if ask["attempt"] <= len(replies) else None


def config_for(run_id: str, strict: bool = False) -> dict:
    return {"configurable": {"thread_id": run_id, "strict": strict}, "recursion_limit": 300}


@traceable(name="voice_agent_run")   # one parent trace in LangSmith instead of one per phone reply
def run_day(customers: list[str] | None = None, answer: Callable = scripted_answer, strict: bool = False,
            run_id: str | None = None, show: Callable = lambda state: None) -> dict:
    run_id = run_id or uuid.uuid4().hex[:8]
    graph, config = build_graph(), config_for(run_id, strict)
    state = graph.invoke(new_day(customers), config)
    while "__interrupt__" in state:
        show(state)
        state = graph.invoke(Command(resume={"reply": answer(state["__interrupt__"][0].value)}), config)
    show(state)
    return {"run_id": run_id, **{k: v for k, v in state.items() if k != "__interrupt__"}}


def schedule_rows(state: dict) -> list[dict]:
    by_slot = {slot: cid for cid, slot in state["assigned"].items()}
    rows = []
    for slot in ALL_SLOTS:
        cid = by_slot.get(slot)
        rows.append({"technician": TECH[slot[:2]]["name"], "time": slot[3:], "customer_id": cid,
                     "customer": CUSTOMERS[cid]["name"] if cid else None,
                     "appliance": CUSTOMERS[cid]["appliance"] if cid else None,
                     **({k: state["decisions"][cid][k] for k in ("decision", "reason")} if cid else
                        {"decision": "EMPTY", "reason": "Nobody on the waiting list fits this slot"})})
    return rows


def save_output(state: dict) -> str:
    """A full day goes to result.json and schedule.md. A run with only some customers must not overwrite it."""
    full = set(BOOKINGS) <= set(state["calls"])
    json_name, table_name = ("result.json", "schedule.md") if full else ("partial.json", "partial.md")
    save_run(state, full)           # PostgreSQL and MongoDB
    OUTPUT.mkdir(exist_ok=True)     # the same result as files, easy to read on GitHub
    result = {"run_id": state["run_id"], "schedule": schedule_rows(state), "decisions": state["decisions"],
              "human_queue": state["handoffs"], "calls": state["calls"], "responses": read_responses(state["run_id"])}
    (OUTPUT / json_name).write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf-8")

    lines = ["# Tomorrow's schedule", "", "| Technician | Time | Customer | Appliance | Decision | Reason |", "|---|---|---|---|---|---|"]
    lines += [f"| {r['technician']} | {r['time']} | {r['customer_id'] or '-'} {r['customer'] or ''} | {r['appliance'] or '-'} "
              f"| {r['decision']} | {r['reason']} |" for r in result["schedule"]]
    lines += ["", "# Every decision", "", "| Customer | Decision | Reason |", "|---|---|---|"]
    lines += [f"| {c} {CUSTOMERS[c]['name']} | {d['decision']} | {d['reason']} |" for c, d in state["decisions"].items()]
    lines += ["", "# Sent to a human", "", "| Customer | Type | Reason |", "|---|---|---|"]
    lines += [f"| {h['customer_id']} {CUSTOMERS[h['customer_id']]['name']} | {h['type']} | {h['reason']} |" for h in state["handoffs"]]
    (OUTPUT / table_name).write_text("\n".join(lines) + "\n", encoding="utf-8")
    return table_name
