"""Saves what the model on the laptop answers to every scripted reply, for the public demo:  python -m online.record"""
import json
import os
from pathlib import Path

os.environ.update(USE_DATABASES="0", LANGSMITH_TRACING="false")      # before voice_agent is imported

from voice_agent import detail, rag  # noqa: E402
from voice_agent.run import run_day  # noqa: E402

FILE = Path(__file__).with_name("recorded.json")


def main():
    replies, questions = {}, {}
    ask_model, answer_question = detail.ask_model, rag.answer_question

    def keep_reply(reply, *rest):
        facts = ask_model(reply, *rest)
        replies[reply] = facts.model_dump()
        return facts

    def keep_answer(question, language):
        result = answer_question(question, language)
        questions[f"{language}: {question}"] = result
        return result

    detail.ask_model, rag.answer_question = keep_reply, keep_answer
    state = run_day()
    FILE.write_text(json.dumps({"replies": replies, "questions": questions}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(state['calls'])} calls, {len(replies)} replies and {len(questions)} questions saved in {FILE.name}")


if __name__ == "__main__":
    main()
