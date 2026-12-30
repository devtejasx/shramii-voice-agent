"""RAG: answers a customer question from data/faq.md and data/price_list.md, or passes it to a human."""
import json
import re
from functools import lru_cache

from langchain_core.documents import Document
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableConfig
from langchain_core.vectorstores import InMemoryVectorStore

from .llm import chat_model, embedding_model
from .messages import say
from .models import FaqAnswer
from .store import CUSTOMERS, DATA

PROMPT = ChatPromptTemplate.from_messages([
    ("system", """You answer one question from a customer of an appliance repair service.
Use only the passages below. If they do not directly answer this exact question, set answer_is_in_passages to false. \
A passage on a similar topic is not an answer. Never use your own knowledge and never promise anything.
Copy prices exactly. Use one or two short sentences.

Passages:
{passages}"""),
    ("human", "{question}"),
])


# The model writes good English, but its Hindi had mistakes: once it said Saturday instead of Sunday.
# So the model finds and judges the passage, and a Hindi customer hears the checked Hindi text of that passage.
HINDI_ANSWERS = json.loads((DATA / "faq_hindi.json").read_text(encoding="utf-8"))


def load_passages() -> list[Document]:
    """One passage per FAQ entry and one per price row, so a passage never mixes two prices."""
    faq = (DATA / "faq.md").read_text(encoding="utf-8").split("\n## ")[1:]
    rows = (DATA / "price_list.md").read_text(encoding="utf-8").strip().splitlines()[2:]
    docs = [Document(" ".join(text.split("\n")).strip(), id=f"faq-{i}") for i, text in enumerate(faq, 1)]
    for i, row in enumerate(rows, 1):
        service, price, note = [cell.strip() for cell in row.strip("|").split("|")]
        docs.append(Document(f"Price of {service}: {price}. {note}.", id=f"price-{i}"))
    return docs


@lru_cache(maxsize=1)
def vector_store() -> InMemoryVectorStore:
    store = InMemoryVectorStore(embedding_model())
    store.add_documents(load_passages())
    return store


def numbers(text: str) -> set[str]:
    return set(re.findall(r"\d+", text.replace(",", "")))


def uses_the_words_of(answer: str, passage: str) -> bool:
    """"No." or "No, we do not buy old fridges." is a guess when the passage never speaks of it. Half of the words must come from there."""
    small = "yes not the and for you your can our are will with have has does that this from they".split()
    words = [w.rstrip("s") for w in re.findall(r"[a-z]{3,}", answer.lower()) if w not in small]
    return bool(words) and sum(w in passage.lower() for w in words) >= len(words) / 2


def in_english(question: str) -> str:
    """The FAQ and its search model are English, so a question in Hindi letters is translated first."""
    if not re.search(r"[\u0900-\u097F]", question):
        return question
    return chat_model().invoke(f"Translate this question to English. Write only the translation.\n{question}", {"run_name": "translate_question"}).content.strip()


def answer_question(question: str, language: str) -> dict:
    question = in_english(question)
    found = vector_store().similarity_search(question, k=4)
    passages = {doc.id: doc.page_content for doc in found}
    chain = PROMPT | chat_model().with_structured_output(FaqAnswer, method="json_schema").with_retry(stop_after_attempt=2)
    result = chain.invoke({"question": question, "passages": "\n".join(f"[{i}] {t}" for i, t in passages.items())}, {"run_name": "answer_from_faq"})
    sources = [s.strip("[]") for s in result.source_ids if s.strip("[]") in passages]
    # Do not trust the model alone: it must name a real passage, and the numbers and words must come from that passage.
    used = " ".join(passages[s] for s in sources)
    grounded = bool(sources) and numbers(result.answer) <= numbers(used) and uses_the_words_of(result.answer, used)
    answered = result.answer_is_in_passages and bool(result.answer.strip()) and grounded
    answer = HINDI_ANSWERS[sources[0]] if answered and language == "hi" else result.answer
    return {"question": question, "answered": answered, "answer": answer if answered else None,
            "sources": sources if answered else []}


def faq_agent(state: dict, config: RunnableConfig) -> dict:
    cid = state["current"]
    customer, call = CUSTOMERS[cid], state["calls"][cid]
    try:
        result = answer_question(call["open_question"], customer["language"])
    except Exception:
        if config["configurable"].get("strict"):
            raise
        result = {"question": call["open_question"], "answered": False, "answer": None, "sources": []}
    spoken = result["answer"] or say("no_faq", customer)
    lines = [["agent", spoken]] + ([["agent", call["goodbye"]]] if call["goodbye"] else [])
    call = {**call, "open_question": None, "faq": call.get("faq", []) + [result], "transcript": call["transcript"] + lines}
    return {"calls": {cid: call}}


def after_faq(state: dict) -> str:
    return "detail_agent" if state["calls"][state["current"]]["detail_status"] == "asking" else "next_customer"
