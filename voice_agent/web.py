"""A phone in the browser for the same graph:  python -m voice_agent.web  then open http://localhost:5055"""
import os
import uuid

import uvicorn
from fastapi import FastAPI
from fastapi.responses import FileResponse
from langgraph.types import Command
from pydantic import BaseModel

from .graph import build_graph, new_day
from .run import config_for, save_output, schedule_rows, scripted_answer
from .store import CUSTOMERS, ROOT

app = FastAPI()
graph = build_graph()


class Start(BaseModel):
    customers: list[str] | None = None


class Reply(BaseModel):
    run_id: str
    reply: str | dict | None = None


def view(run_id: str, state: dict) -> dict:
    """What the page needs to draw: the open question, the call so far, the schedule and the human queue."""
    waiting = state.get("__interrupt__")
    ask = waiting[0].value if waiting else None
    if not waiting:
        save_output({"run_id": run_id, **state})
    cid = (ask or {}).get("customer_id") or next(reversed(state["calls"]), None)     # after the last call, keep showing it
    return {"run_id": run_id, "ask": ask, "suggested": scripted_answer(ask) if ask else None,
            "customer": CUSTOMERS.get(cid), "transcript": state["calls"].get(cid, {}).get("transcript", []),
            "calls": state["calls"], "decisions": state["decisions"], "handoffs": state["handoffs"], "human": state["human"],
            "schedule": schedule_rows(state) if state["decisions"] else [], "names": {c: p["name"] for c, p in CUSTOMERS.items()}}


@app.get("/")
def page():
    return FileResponse(ROOT / "web" / "index.html")


@app.get("/api/customers")
def customers():
    return [{"id": c, "name": CUSTOMERS[c]["name"]} for c in new_day()["queue"]]


@app.post("/api/start")
def start(body: Start):
    run_id = uuid.uuid4().hex[:8]
    return view(run_id, graph.invoke(new_day(body.customers), config_for(run_id)))


@app.post("/api/reply")
def reply(body: Reply):
    return view(body.run_id, graph.invoke(Command(resume={"reply": body.reply}), config_for(body.run_id)))


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=int(os.getenv("PORT", "5055")), log_level="warning")
