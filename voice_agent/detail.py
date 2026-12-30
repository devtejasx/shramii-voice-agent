"""Agent 2: asks for the problem, landmark and time, and turns the free reply into structured JSON."""
import re

from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableConfig
from langgraph.types import interrupt

from .llm import chat_model
from .calling import STOP
from .decision import find_slot
from .messages import SPOKEN_APPLIANCE, say
from .models import ReplyFacts, VisitDetails
from .store import CUSTOMERS, save_response, set_do_not_call

MAX_QUESTIONS = 2

PROMPT = ChatPromptTemplate.from_messages([
    ("system", """You read one phone reply from a customer of an appliance repair service and fill in JSON.
The reply can be in English, Hindi, or Hindi written in English letters.
Write only what the customer said. Never guess. If something was not said, use null.

Time words: subah / morning = 09-11. 9-10 baje = 09-11. 11-12 baje, dopahar 12 = 11-13. 2-3 baje, afternoon = 14-16. \
4-5 baje, shaam / evening = 16-18. kabhi bhi / anytime = any.
"Same time", "booked time", "wahi time", "yahi samay" = booked_time. "kal" = tomorrow, "parso" = day after tomorrow.
Days: somvaar = Monday, mangalvaar = Tuesday, budhvaar = Wednesday, guruvaar = Thursday, shukravaar = Friday, shanivaar = Saturday.
Vague times such as "after lunch", "sometime", "maybe", "shayad" are not a time: use null.
plan_change: "I will not be home", "ghar par nahi rahunga", "I am travelling" = not_home. "I do not need the visit" = cancel. \
"Do not call me again", "call mat karna" = stop_calls.
Place words: ke saamne = opposite. ke peeche = behind. ke paas = near. ke bagal mein = next to. ke upar = above.
Danger words: chingaari = sparks. jalne ki smell = burning smell. dhuaan = smoke. current / jhatka = electric shock. aag = fire.

Examples:
Reply: "Mixer band pada hai, ghar post office ke peeche, parso subah aana"
{{"appliance_problem": "mixer does not start", "landmark": "behind the post office", "preferred_slot": "09-11", \
 "other_day": "day after tomorrow morning", "plan_change": null, "is_dangerous": false, "customer_question": null}}
Reply: "Mixer se awaaz aati hai. Theek hone mein kitni der lagegi?"
{{"appliance_problem": "mixer makes a noise", "landmark": null, "preferred_slot": null, "other_day": null, "plan_change": null, \
"is_dangerous": false, "customer_question": "How long will the repair take?"}}
Reply: "theek hai ji"
{{"appliance_problem": null, "landmark": null, "preferred_slot": null, "other_day": null, "plan_change": null, \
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
VAGUE = re.compile(r"\b(may ?be|perhaps|some ?time|after lunch|not sure|shayad|lunch ke baad|dekhte hain)\b|शायद|लंच के बाद", re.IGNORECASE)
NOT_HOME = re.compile(r"\b(not|won'?t) be (at )?home|not at home|ghar (par|pe|mein) nahi|घर (पर|में) नहीं", re.IGNORECASE)
ANY_TIME = re.compile(r"\b(any ?time|whenever|kabhi bhi)\b|कभी भी", re.IGNORECASE)
OTHER_DAY = re.compile(r"\b((mon|tues|wednes|thurs|fri|satur|sun)day|day after|next week|parso|somvaa?r|mangalvaa?r|budhvaa?r|guruvaa?r|"
                       r"shukravaa?r|shanivaa?r|ravivaa?r|itvaa?r)\b|परसों|सोमवार|मंगलवार|बुधवार|गुरुवार|शुक्रवार|शनिवार|रविवार", re.IGNORECASE)


# The model sometimes misses a question, most often one in Hindi. Then the customer would get no answer at all.
QUESTION = re.compile(r"how (much|long|many)|do you|can i|will i|is there|are you|(which|what) .*\?|kitn[aei]|kya |क्या |कितन", re.I)
HOURS = {"nau": 9, "नौ": 9, "das": 10, "दस": 10, "gyarah": 11, "ग्यारह": 11, "barah": 12, "बारह": 12, "ek": 1, "एक": 1, "do": 2, "दो": 2,
         "teen": 3, "तीन": 3, "char": 4, "chaar": 4, "चार": 4, "paanch": 5, "panch": 5, "पांच": 5, "पाँच": 5}
HOUR = re.compile(rf"(?<!\S)(\d+|{'|'.join(HOURS)})(?::\d\d)?\s*(?:am|pm|a\.m|p\.m|baje|bje|बजे|o'?clock|(?:to|-|and|se|से)\s*\d)|(?:at|between)\s+(\d+)", re.I)


def find_question(text: str) -> str | None:
    """The question in the reply, in the customer's own words. A wish about the visit time is not a question for the FAQ."""
    for part in re.split(r"(?<=[.!?।])", text):
        if not (m := QUESTION.search(part)):
            continue
        if "?" not in part:         # speech has no punctuation. "charge kitna hai": the topic is just before the question word
            before = part[:m.start()].split()
            part = " ".join((before[-3:] if re.match("kitn|कितन", m[0], re.I) else []) + [part[m.start():]])
        if not HOUR.search(part):
            return part.strip()
    return None


def only_names_the_appliance(problem: str, appliance: str) -> bool:
    """"refrigerator" is not a problem. The model once wrote it when the customer only told us the landmark."""
    names = set(re.findall(r"\w+", f"{appliance.replace('_', ' ')} {SPOKEN_APPLIANCE[appliance][0]}".lower()))
    return not set(re.findall(r"\w+", problem.lower())) - names - {"the", "my", "a", "is", "repair", "problem", "issue", "visit"}


def check_time(reply: str, facts: ReplyFacts, booked: str = "") -> ReplyFacts:
    """Compare the time the model read with the words in the reply. When they do not fit, drop it, so we ask again."""
    if not TIME.search(reply) or VAGUE.search(reply):
        facts.preferred_slot = None
    elif facts.plan_change == "not_home" and facts.preferred_slot in ("booked_time", "any", booked):
        facts.preferred_slot = None
    elif ANY_TIME.search(reply):
        facts.preferred_slot = "any"
    model_saw_other_day = VisitDetails(other_day=facts.other_day).with_day().preferred_day == "another_day"
    if OTHER_DAY.search(reply) and not model_saw_other_day:
        facts.preferred_slot = facts.other_day = None
    return facts


def ask_model(reply: str, customer: dict, slot: str, asked_for: list[str]) -> ReplyFacts:
    chain = PROMPT | chat_model().with_structured_output(ReplyFacts, method="json_schema").with_retry(stop_after_attempt=2)
    return chain.invoke({"reply": reply, "appliance": customer["appliance"].replace("_", " "), "slot": slot,
                         "asked_for": ", ".join(asked_for).replace("_", " ")}, {"run_name": "extract_details"})


def extract(reply: str, customer: dict, slot: str, asked_for: list[str]) -> ReplyFacts:
    """The model reads the reply, then plain code checks the parts where a mistake would hurt."""
    facts = ask_model(reply, customer, slot, asked_for)
    if DANGER.search(reply):
        facts.is_dangerous = True
    if STOP.search(reply):
        facts.plan_change = "stop_calls"
    elif NOT_HOME.search(reply) or (facts.plan_change == "cancel" and OTHER_DAY.search(reply)):
        facts.plan_change = "not_home"      # "come on Monday, tomorrow we are at a wedding" is a new day and not a cancelled visit
    if facts.appliance_problem and only_names_the_appliance(facts.appliance_problem, customer["appliance"]):
        facts.appliance_problem = None
    if not facts.customer_question:
        facts.customer_question = find_question(reply)
    return check_time(reply, facts, slot)


def merge(old: VisitDetails, new: ReplyFacts) -> VisitDetails:
    """Later replies fill gaps and correct earlier ones; a null never deletes something we already know."""
    known = {k: v for k, v in new.model_dump(exclude={"customer_question"}).items() if v is not None}
    known["is_dangerous"] = old.is_dangerous or new.is_dangerous
    return old.model_copy(update=known).with_day()


def is_free_now(state: dict, cid: str, details: VisitDetails) -> bool:
    """Can we give the time they asked for, as far as we know during this call? The decision agent has the final word."""
    booked = state["assigned"][cid].split("|")[1]
    if details.preferred_day == "another_day" or details.preferred_slot in ("booked_time", "any", booked):
        return True
    gone = [c for c, k in state["calls"].items() if k["outcome"] == "cancelled" or k.get("details", {}).get("preferred_day") == "another_day"]
    taken = {c: s for c, s in state["assigned"].items() if c not in gone}
    return find_slot(CUSTOMERS[cid]["appliance"], [details.preferred_slot], taken) is not None


def detail_agent(state: dict, config: RunnableConfig) -> dict:
    cid = state["current"]
    customer, call = CUSTOMERS[cid], state["calls"][cid]
    details = VisitDetails(**call.get("details", {}))
    asked = call.get("questions_asked", 0) + 1
    missing = details.missing()
    lead = call.get("lead")                       # what we learned from the last reply, said before the next question
    fields = ["exact_slot" if lead == "vague_time" and f == "preferred_slot" else f for f in missing]
    question = (say(lead, customer) + " " if lead else "") + say("ask", customer, missing=fields)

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

    outcome = call["outcome"]
    if details.is_dangerous:
        status, closing = "danger", "danger"
    elif details.plan_change == "stop_calls":
        status, closing, outcome = "stopped", "stop_calls", "do_not_call"
        set_do_not_call(cid)
    elif details.plan_change == "cancel":
        status, closing, outcome = "complete", "cancelled", "cancelled"
    elif status == "ok" and not details.missing():
        status, closing = "complete", "details_done"
        if not is_free_now(state, cid, details):
            closing = "slot_full"
    elif status != "ok" or asked >= MAX_QUESTIONS:
        status, closing = ("unclear" if status == "ok" else status), "details_unclear"
    else:
        status, closing = "asking", None

    save_response(config["configurable"]["thread_id"], cid, "details", asked, raw, status)
    if details.plan_change == "not_home":         # pressed 1 but will not be home, so it is not a confirmed visit
        outcome = "reschedule"
    lead = None
    if status == "asking" and facts:
        lead = "not_home" if facts.plan_change == "not_home" else "vague_time" if VAGUE.search(raw) else None

    open_question = facts.customer_question if facts and status not in ("danger", "stopped") else None
    goodbye = say(closing, customer) if closing else None
    lines = [["agent", question], ["customer", raw or "(silence)"]]
    if goodbye and not open_question:       # with an open question, the FAQ agent answers first and then says goodbye
        lines.append(["agent", goodbye])
    call = {**call, "outcome": outcome, "lead": lead, "details": details.model_dump(), "detail_status": status, "questions_asked": asked,
            "own_words": call.get("own_words", []) + [raw], "transcript": call["transcript"] + lines,
            "open_question": open_question, "goodbye": goodbye}
    return {"calls": {cid: call}}


def after_details(state: dict) -> str:
    call = state["calls"][state["current"]]
    if call.get("open_question"):
        return "faq_agent"
    return "detail_agent" if call["detail_status"] == "asking" else "next_customer"
