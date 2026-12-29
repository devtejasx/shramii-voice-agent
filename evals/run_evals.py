"""Checks the two places that use a language model:  python evals/run_evals.py replies   (or: replies_fresh, questions)

replies.json was used while improving the prompt. replies_fresh.json was written after that and was not used to change anything.
All labels were written before the model was run. null in replies.json means "both answers are acceptable".
"""
import json
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))
sys.stdout.reconfigure(encoding="utf-8")

from voice_agent.detail import extract, merge   # noqa: E402
from voice_agent.models import VisitDetails   # noqa: E402
from voice_agent.rag import answer_question   # noqa: E402


def check_reply(case: dict) -> dict:
    facts = merge(VisitDetails(), raw := extract(case["reply"], {"appliance": case["appliance"]}, case["slot"], ["appliance_problem", "landmark", "preferred_slot"]))
    time_read = case["slot"] if facts.preferred_slot == "booked_time" else facts.preferred_slot
    another_day = case["day"] == "another_day"
    ok = {"landmark": bool(re.search(case["landmark"], facts.landmark or "", re.I)) if case["landmark"] else not facts.landmark,
          "day": facts.preferred_day == case["day"] if another_day else facts.preferred_day != "another_day",
          "time": True if another_day else time_read == case["time"],
          "danger": facts.is_dangerous == case["danger"]}
    if case["problem"] is not None:
        ok["problem"] = bool(facts.appliance_problem) == case["problem"]
    if case["question"] is not None:
        ok["question"] = bool(raw.customer_question) == case["question"]
    return {"input": case["reply"], "ok": ok, "got": {**facts.model_dump(), "customer_question": raw.customer_question}}


def check_question(case: dict) -> dict:
    got = answer_question(case["q"], case.get("language", "en"))
    ok = case["source"] in got["sources"] if case["source"] else not got["answered"]
    return {"input": case["q"], "ok": {"answered" if case["source"] else "refused": ok}, "got": got}


def main(name: str) -> None:
    check = {"replies": check_reply, "questions": check_question}[name.split("_")[0]]
    results, totals = [], {}
    for case in json.loads((HERE / f"{name}.json").read_text(encoding="utf-8")):
        began = time.time()
        result = {**check(case), "seconds": round(time.time() - began, 1)}
        results.append(result)
        for field, ok in result["ok"].items():
            good, count = totals.get(field, (0, 0))
            totals[field] = (good + ok, count + 1)
        wrong = [f for f, ok in result["ok"].items() if not ok]
        print(f"{'ok   ' if not wrong else 'WRONG'} {result['seconds']:>5}s {case.get('reply', case.get('q'))[:70]} {wrong or ''}", flush=True)
    summary = {field: f"{good}/{count}" for field, (good, count) in totals.items()}
    print(summary)
    (HERE / f"results_{name}.json").write_text(json.dumps({"summary": summary, "cases": results}, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1])
