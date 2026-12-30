"""Connects the three agents. LangGraph keeps the state and stops at every interrupt() until an answer comes back."""
import operator
from typing import Annotated, TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph

from .calling import after_call, calling_agent
from .decision import after_decision, decision_agent, human_handoff
from .detail import after_details, detail_agent
from .rag import after_faq, faq_agent
from . import databases
from .store import BOOKINGS, USE_DATABASES


class DayState(TypedDict):
    queue: list[str]                                # customers still to call
    current: str | None                             # customer on the line now
    calls: Annotated[dict, operator.or_]            # customer id -> everything that happened on the call
    assigned: dict[str, str]                        # customer id -> "technician|slot"
    decisions: dict[str, dict]                      # customer id -> decision, slot and one-line reason
    human: Annotated[dict, operator.or_]            # customer id -> what the dispatcher decided
    handoffs: Annotated[list, operator.add]         # every case that was sent to a person
    shown: Annotated[list, operator.add]            # customers the dispatcher has already seen


def new_day(customers: list[str] | None = None) -> DayState:
    return {"queue": customers or list(BOOKINGS), "current": None, "calls": {}, "decisions": {}, "human": {},
            "handoffs": [], "shown": [], "assigned": {c: f"{b['technician']}|{b['slot']}" for c, b in BOOKINGS.items()}}


def next_customer(state: DayState) -> dict:
    queue = state["queue"]
    return {"current": queue[0] if queue else None, "queue": queue[1:]}


def build_graph(saver=None):
    """The state is saved after every step: in PostgreSQL, or in memory for the tests and the public demo."""
    g = StateGraph(DayState)
    g.add_node("next_customer", next_customer)
    g.add_node("calling_agent", calling_agent)
    g.add_node("detail_agent", detail_agent)
    g.add_node("faq_agent", faq_agent)
    g.add_node("decision_agent", decision_agent)
    g.add_node("human_handoff", human_handoff)
    g.add_node("finish", lambda state: {"current": None})

    g.add_edge(START, "next_customer")
    g.add_conditional_edges("next_customer", lambda s: "calling_agent" if s["current"] else "decision_agent",
                            ["calling_agent", "decision_agent"])
    g.add_conditional_edges("calling_agent", after_call, ["calling_agent", "detail_agent", "next_customer"])
    g.add_conditional_edges("detail_agent", after_details, ["detail_agent", "faq_agent", "next_customer"])
    g.add_conditional_edges("faq_agent", after_faq, ["detail_agent", "next_customer"])
    g.add_conditional_edges("decision_agent", after_decision, ["next_customer", "human_handoff", "finish"])
    g.add_edge("human_handoff", "decision_agent")
    g.add_edge("finish", END)
    return g.compile(checkpointer=saver or (databases.checkpoints() if USE_DATABASES else InMemorySaver()))
