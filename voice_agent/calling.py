"""Agent 1: calls the customer, plays the menu and saves the choice. No language model is needed for a key press."""
import re

from langchain_core.runnables import RunnableConfig
from langgraph.types import interrupt

from .messages import say
from .store import CUSTOMERS, save_response, set_do_not_call

MAX_ATTEMPTS = 2
STOP = re.compile(r"(do not|don'?t|never|stop) (call|phone|ring)|(call|phone) (mat|nahi|na) kar|dobara (call|phone)|"
                  r"(कॉल|फ़ोन|फोन) (मत|नहीं|ना) कर|दोबारा (कॉल|फ़ोन|फोन)", re.IGNORECASE)
CHOICES = {"1": "confirmed", "2": "cancelled", "3": "reschedule"}
SPOKEN_KEYS = {"one": "1", "ek": "1", "एक": "1", "two": "2", "do": "2", "दो": "2", "three": "3", "teen": "3", "तीन": "3"}


def read_key(raw: str | None) -> str:
    """Turn what came back from the phone line into one of six outcomes."""
    if raw is None or not raw.strip():
        return "no_answer"
    if STOP.search(raw):
        return "do_not_call"
    key = raw.strip().lower()
    return CHOICES.get(SPOKEN_KEYS.get(key, key), "wrong_key")


def calling_agent(state: dict, config: RunnableConfig) -> dict:
    cid = state["current"]
    customer = CUSTOMERS[cid]
    call = state["calls"].get(cid) or {"attempts": 0, "outcome": None, "transcript": []}
    if customer.get("do_not_call"):       # asked on an earlier day: never dial
        return {"calls": {cid: {**call, "outcome": "do_not_call"}}}
    attempt = call["attempts"] + 1
    menu = say("offer" if cid.startswith("W") else "menu", customer, state["assigned"][cid].split("|")[1])

    # The graph stops here until the phone line (script, terminal or browser) sends the key.
    raw = interrupt({"stage": "menu", "customer_id": cid, "attempt": attempt, "say": menu})["reply"]

    outcome = read_key(raw)
    save_response(config["configurable"]["thread_id"], cid, "menu", attempt, raw, outcome)
    if outcome == "do_not_call":
        set_do_not_call(cid)
    last_try = attempt >= MAX_ATTEMPTS
    reply = {"confirmed": "confirmed", "cancelled": "cancelled", "reschedule": "reschedule", "no_answer": None,
             "do_not_call": "stop_calls", "wrong_key": "wrong_key_end" if last_try else "wrong_key"}[outcome]
    lines = [["agent", menu], ["customer", raw or "(no answer)"]] + ([["agent", say(reply, customer)]] if reply else [])
    call = {**call, "attempts": attempt, "outcome": outcome, "transcript": call["transcript"] + lines}
    return {"calls": {cid: call}}


def after_call(state: dict) -> str:
    call = state["calls"][state["current"]]
    if call["outcome"] in ("confirmed", "reschedule"):
        return "detail_agent"
    if call["outcome"] in ("no_answer", "wrong_key") and call["attempts"] < MAX_ATTEMPTS:
        return "calling_agent"
    return "next_customer"
