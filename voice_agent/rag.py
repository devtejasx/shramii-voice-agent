"""RAG: answers a customer question from data/faq.md and data/price_list.md, or passes it to a human."""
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
Copy prices exactly. Use one or two short sentences, in {language}.

Passages:
{passages}"""),
    ("human", "{question}"),
])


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


def answer_question(question: str, language: str) -> dict:
    found = vector_store().similarity_search(question, k=4)
    passages = {doc.id: doc.page_content for doc in found}
    chain = PROMPT | chat_model().with_structured_output(FaqAnswer, method="json_schema").with_retry(stop_after_attempt=2)
    result = chain.invoke({"question": question, "language": "Hindi" if language == "hi" else "English",
                           "passages": "\n".join(f"[{i}] {t}" for i, t in passages.items())}, {"run_name": "answer_from_faq"})
    sources = [s.strip("[]") for s in result.source_ids if s.strip("[]") in passages]
    # Do not trust the model alone: it must name a real passage, and every number must come from that passage.
    grounded = bool(sources) and numbers(result.answer) <= numbers(" ".join(passages[s] for s in sources))
    answered = result.answer_is_in_passages and bool(result.answer.strip()) and grounded
    return {"question": question, "answered": answered, "answer": result.answer if answered else None,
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
