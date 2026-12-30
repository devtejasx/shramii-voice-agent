"""A phone in the browser for the same graph:  python -m voice_agent.web  then open http://localhost:5055"""
import os
import threading
import uuid

import uvicorn
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from langgraph.types import Command
from pydantic import BaseModel

from . import detail, rag
from .graph import build_graph, new_day
from .run import SCRIPT, config_for, save_output, schedule_rows, scripted_answer
from .speech import language, sentences, spoken
from .store import BOOKINGS, CUSTOMERS, ONLINE, ROOT, TECHNICIANS, WAITLIST

app = FastAPI()
graph = build_graph()
if (ROOT / "web" / "audio").is_dir():      # online, the web host serves these files itself
    app.mount("/audio", StaticFiles(directory=ROOT / "web" / "audio"))
NOTE = "Online demo: scripted replies use the 7B model's own recorded answers, and your own words are read with phrase rules. The full version is on GitHub."


class Start(BaseModel):
    customers: list[str] | None = None


class Reply(BaseModel):
    run_id: str
    reply: str | dict | None = None
    customers: list[str] | None = None         # with the two fields below, a restarted server can rebuild the call
    earlier: list[str | dict | None] = []


def speech(state: dict, ask: dict | None) -> dict[str, str]:
    """How to read the newest lines aloud, sentence by sentence. The page speaks only what is new."""
    lines = [text for call in list(state["calls"].values())[-2:] for who, text in call["transcript"] if who == "agent"] + [(ask or {}).get("say") or ""]
    return {part: spoken(part, language(part)) for line in lines for part in sentences(line) if part}


def view(run_id: str, state: dict) -> dict:
    """What the page needs to draw: the open question, the call so far, the schedule and the human queue."""
    waiting = state.get("__interrupt__")
    ask = waiting[0].value if waiting else None
    if not waiting and not ONLINE:
        save_output({"run_id": run_id, **state})
    cid = (ask or {}).get("customer_id") or next(reversed(state["calls"]), None)     # after the last call, keep showing it
    return {"run_id": run_id, "ask": ask, "suggested": scripted_answer(ask) if ask else None, "speech": speech(state, ask),
            "customer": CUSTOMERS.get(cid), "transcript": state["calls"].get(cid, {}).get("transcript", []),
            "calls": state["calls"], "decisions": state["decisions"], "handoffs": state["handoffs"], "human": state["human"],
            "schedule": schedule_rows(state) if state["decisions"] else [], "names": {c: p["name"] for c, p in CUSTOMERS.items()}}


@app.get("/")
def page():
    return FileResponse(ROOT / "web" / "index.html")


@app.get("/api/day")
def day():
    """What the page shows before the first call: the booked visits, the waiting list and the technicians."""
    about = {c: SCRIPT[c]["about"] for c in CUSTOMERS}
    return {"online": ONLINE, "note": NOTE, "bookings": [{**b, "about": about[b["id"]]} for b in BOOKINGS.values()],
            "waiting": [{**w, "about": about[w["id"]]} for w in WAITLIST.values()], "technicians": TECHNICIANS}


@app.post("/api/start")
def start(body: Start):
    run_id = uuid.uuid4().hex[:8]
    return view(run_id, graph.invoke(new_day(body.customers), config_for(run_id)))


@app.post("/api/reply")
def reply(body: Reply):
    config = config_for(body.run_id)
    if not graph.get_state(config).values:     # this server does not know the call, so it plays the earlier answers again
        graph.invoke(new_day(body.customers), config)
        for earlier in body.earlier:
            graph.invoke(Command(resume={"reply": earlier}), config)
    return view(body.run_id, graph.invoke(Command(resume={"reply": body.reply}), config))


def warm_up() -> None:
    """Loads the models and their fixed instructions while nobody waits, so the first answer is as fast as the others."""
    try:
        detail.ask_model("Hello.", BOOKINGS["B01"], "09-11", ["landmark"])
        rag.vector_store()
    except Exception as error:      # Ollama is not running. A call would then go to a human, so only say it.
        print(f"The language model is not ready: {error}")


if __name__ == "__main__":
    threading.Thread(target=warm_up, daemon=True).start()
    uvicorn.run(app, host="127.0.0.1", port=int(os.getenv("PORT", "5055")), log_level="warning")
