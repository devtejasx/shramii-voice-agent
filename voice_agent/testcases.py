"""Runs the 8 test cases from the assignment on the real model:  python -m voice_agent.testcases   (or one: ... testcases 5)

Each case is a separate run with one customer. The dispatcher does not answer, so you can see what the system does alone.
"""
import json
import sys

from .run import OUTPUT, run_day
from .store import load, set_do_not_call


def run_case(case: dict) -> dict:
    def answer(ask: dict):
        if ask["stage"] == "human":
            return None
        replies = case.get(ask["stage"], [])
        return replies[ask["attempt"] - 1] if ask["attempt"] <= len(replies) else None

    cid = case["customer"]
    state = run_day([cid], answer=answer)
    set_do_not_call(cid, False)         # the same made-up customers are used again in other runs
    call, decision, want = state["calls"][cid], state["decisions"][cid], case["expected"]
    to_human = [f"{h['type']}: {h['reason']}" for h in state["handoffs"]]
    ok = (decision["decision"] == want["decision"] and call["outcome"] == want["outcome"]
          and (not want.get("callback") or any(h["type"] == "callback" for h in state["handoffs"])))
    return {"case": case["case"], "behaviour": case["behaviour"], "customer": cid, "passed": ok, "outcome": call["outcome"],
            "decision": decision["decision"], "reason": decision["reason"], "slot_held": decision["slot"], "sent_to_human": to_human,
            "details": call.get("details"), "transcript": call["transcript"]}


def as_markdown(results: list[dict]) -> str:
    lines = ["# Results for the 8 test cases", "", f"Passed: {sum(r['passed'] for r in results)} of {len(results)}. "
             "Real model, one customer per run, no answer from the dispatcher.", "",
             "| Case | Customer behaviour | Decision | Reason | Result |", "|---|---|---|---|---|"]
    lines += [f"| {r['case']} | {r['behaviour']} | {r['decision']} | {r['reason']} | {'pass' if r['passed'] else 'FAIL'} |" for r in results]
    for r in results:
        lines += ["", f"## Case {r['case']}: {r['behaviour']}", ""]
        lines += [f"- **{who}:** {text}" for who, text in r["transcript"]]
        lines += ["", f"Decision: **{r['decision']}**. {r['reason']}.",
                  f"Slot: {'held as ' + r['slot_held'] if r['slot_held'] else 'free for the waiting list'}. "
                  f"Sent to a human: {'; '.join(r['sent_to_human']) or 'no'}."]
        if r["details"]:
            lines += ["", "```json", json.dumps(r["details"], ensure_ascii=False), "```"]
    return "\n".join(lines) + "\n"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    wanted = sys.argv[1:]
    results = []
    for case in load("test_cases"):
        if wanted and str(case["case"]) not in wanted:
            continue
        result = run_case(case)
        results.append(result)
        print(f"\nCase {case['case']}: {case['behaviour']}")
        for who, text in result["transcript"]:
            print(f"{who:>9}: {text}")
        print(f" decision: {result['decision']}. {result['reason']}\n    human: {'; '.join(result['sent_to_human']) or 'no'}"
              f"\n   result: {'pass' if result['passed'] else 'FAIL'}", flush=True)
    if not wanted:
        OUTPUT.mkdir(exist_ok=True)
        (OUTPUT / "test_cases.md").write_text(as_markdown(results), encoding="utf-8")
        print(f"\nPassed {sum(r['passed'] for r in results)} of {len(results)}. Saved to output/test_cases.md")


if __name__ == "__main__":
    main()
