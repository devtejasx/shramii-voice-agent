"""Agent 2: asks for the problem, landmark and time, and turns the free reply into structured JSON."""
import re

from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableConfig
from langgraph.types import interrupt

from .llm import chat_model
from .messages import say
from .models import ReplyFacts, VisitDetails
from .store import CUSTOMERS, save_response

MAX_QUESTIONS = 2

PROMPT = ChatPromptTemplate.from_messages([
    ("system", """You read one phone reply from a customer of an appliance repair service and fill in JSON.
The reply can be in English, Hindi, or Hindi written in English letters.
Write only what the customer said. Never guess. If something was not said, use null.

Time words: subah / morning = 09-11. 9-10 baje = 09-11. 11-12 baje, dopahar 12 = 11-13. 2-3 baje, afternoon = 14-16. \
4-5 baje, shaam / evening = 16-18. kabhi bhi / anytime = any.
"Same time", "booked time", "wahi time", "yahi samay" = booked_time. "kal" = tomorrow, "parso" = day after tomorrow.
Days: somvaar = Monday, mangalvaar = Tuesday, budhvaar = Wednesday, guruvaar = Thursday, shukravaar = Friday, shanivaar = Saturday.
Place words: ke saamne = opposite. ke peeche = behind. ke paas = near. ke bagal mein = next to. ke upar = above.
Danger words: chingaari = sparks. jalne ki smell = burning smell. dhuaan = smoke. current / jhatka = electric shock. aag = fire.

Examples:
Reply: "Mixer band pada hai, ghar post office ke peeche, parso subah aana"
{{"appliance_problem": "mixer does not start", "landmark": "behind the post office", "preferred_slot": "09-11", \
 "other_day": "day after tomorrow morning", "is_dangerous": false, "customer_question": null}}
Reply: "theek hai ji"
{{"appliance_problem": null, "landmark": null, "preferred_slot": null, "other_day": null, \
"is_dangerous": false, "customer_question": null}}"""),
    # The part that changes comes last, so Ollama can reuse its work on the fixed part above. This makes calls much faster.
    ("human", """Appliance: {appliance}. Visit booked for tomorrow, {slot} (24-hour clock). We asked for: {asked_for}.
Reply: "{reply}\""""),
])

# Safety net: if the model misses a danger, these words still send the case to a human.
DANGER = re.compile(r"\b(sparks?|sparking|smoke|burning|on fire|electric shock|gas leak|ch?ingaa?ri|dhuaa?n?|jalne ki|jhatka|aag)\b"
                    r"|चिंगारी|धुआँ|धुआं|जलने की|झटका|करंट|आग ", re.IGNORECASE)

# The model sometimes fills in a time that nobody said. A time only counts if the reply has a word about time in it.
TIME = re.compile(r"\b(times?|samay|baje|\d+ ?(am|pm)|o'?clock|between \d+|at \d+|same|booked|morning|afternoon|noon|evening|subah|"
                  r"dopahar|shaam|sham|any ?time|whenever|kabhi|kal|tomorrow)\b|समय|टाइम|बजे|सुबह|दोपहर|शाम|कभी|कल", re.IGNORECASE)
ANY_TIME = re.compile(r"\b(any ?time|whenever|kabhi bhi)\b|कभी भी", re.IGNORECASE)
OTHER_DAY = re.compile(r"\b((mon|tues|wednes|thurs|fri|satur|sun)day|day after|next week|parso|somvaa?r|mangalvaa?r|budhvaa?r|guruvaa?r|"
                       r"shukravaa?r|shanivaa?r|ravivaa?r|itvaa?r)\b|परसों|सोमवार|मंगलवार|बुधवार|गुरुवार|शुक्रवार|शनिवार|रविवार", re.IGNORECASE)


def check_time(reply: str, facts: ReplyFacts) -> ReplyFacts:
    """Compare the time the model read with the words in the reply. When they do not fit, drop it, so we ask again."""
    if not TIME.search(reply):
        facts.preferred_slot = None
    elif ANY_TIME.search(reply):
        facts.preferred_slot = "any"
    model_saw_other_day = VisitDetails(other_day=facts.other_day).with_day().preferred_day == "another_day"
    if OTHER_DAY.search(reply) and not model_saw_other_day:
        facts.preferred_slot = facts.other_day = None
    return facts


def extract(reply: str, customer: dict, slot: str, asked_for: list[str]) -> ReplyFacts:
    chain = PROMPT | chat_model().with_structured_output(ReplyFacts, method="json_schema").with_retry(stop_after_attempt=2)
    facts = chain.invoke({"reply": reply, "appliance": customer["appliance"].replace("_", " "), "slot": slot,
                          "asked_for": ", ".join(asked_for).replace("_", " ")}, {"run_name": "extract_details"})
    if DANGER.search(reply):
        facts.is_dangerous = True
    return check_time(reply, facts)


def merge(old: VisitDetails, new: ReplyFacts) -> VisitDetails:
    """Later replies fill gaps and correct earlier ones; a null never deletes something we already know."""
    known = {k: v for k, v in new.model_dump(exclude={"customer_question"}).items() if v is not None}
    known["is_dangerous"] = old.is_dangerous or new.is_dangerous
    return old.model_copy(update=known).with_day()


def detail_agent(state: dict, config: RunnableConfig) -> dict:
    cid = state["current"]
    customer, call = CUSTOMERS[cid], state["calls"][cid]
    details = VisitDetails(**call.get("details", {}))
    asked = call.get("questions_asked", 0) + 1
    missing = details.missing()
    question = say("ask", customer, missing=missing)

    raw = interrupt({"stage": "details", "customer_id": cid, "attempt": asked, "say": question})["reply"] or ""

    try:
        facts = extract(raw, customer, state["assigned"][cid].split("|")[1], missing) if raw.strip() else None
        status = "ok"
    except Exception as error:  # the model is down, too slow, or gave broken JSON twice
        if config["configurable"].get("strict"):
            raise
        facts, status = None, f"model_error: {type(error).__name__}"
    if facts:
        details = merge(details, facts)

    if details.is_dangerous:
        status, closing = "danger", "danger"
    elif status == "ok" and not details.missing():
        status, closing = "complete", "details_done"
    elif status != "ok" or asked >= MAX_QUESTIONS:
        status, closing = ("unclear" if status == "ok" else status), "details_unclear"
    else:
        status, closing = "asking", None

    save_response(config["configurable"]["thread_id"], cid, "details", asked, raw, status)
    open_question = facts.customer_question if facts and status != "danger" else None
    goodbye = say(closing, customer) if closing else None
    lines = [["agent", question], ["customer", raw or "(silence)"]]
    if goodbye and not open_question:       # with an open question, the FAQ agent answers first and then says goodbye
        lines.append(["agent", goodbye])
    call = {**call, "details": details.model_dump(), "detail_status": status, "questions_asked": asked,
            "own_words": call.get("own_words", []) + [raw], "transcript": call["transcript"] + lines,
            "open_question": open_question, "goodbye": goodbye}
    return {"calls": {cid: call}}


def after_details(state: dict) -> str:
    call = state["calls"][state["current"]]
    if call.get("open_question"):
        return "faq_agent"
    return "detail_agent" if call["detail_status"] == "asking" else "next_customer"
