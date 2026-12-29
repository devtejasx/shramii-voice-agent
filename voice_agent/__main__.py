"""python -m voice_agent simulate          run all calls with the scripted customers
python -m voice_agent call B01          talk to the agent yourself in the terminal (one or more ids)"""
import sys

from .run import OUTPUT, run_day, save_output, scripted_answer
from .store import CUSTOMERS


def printer():
    seen = {}

    def show(state):
        for cid, call in state["calls"].items():
            new = call["transcript"][seen.get(cid, 0):]
            if new and cid not in seen:
                print(f"\n--- {cid} {CUSTOMERS[cid]['name']} ---")
            for who, text in new:
                print(f"{who:>9}: {text}", flush=True)
            seen[cid] = len(call["transcript"])
    return show


def ask_in_terminal(ask: dict):
    if ask["stage"] == "human":
        return scripted_answer(ask)
    print(f"\n    agent: {ask['say']}")
    return input("      you: ") or None


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    command, ids = (sys.argv[1] if len(sys.argv) > 1 else ""), sys.argv[2:]
    if command == "simulate":
        state = run_day(ids or None, show=printer())
    elif command == "call" and ids:
        state = run_day(ids, answer=ask_in_terminal)
    else:
        sys.exit(__doc__)
    table = save_output(state)
    print("\n" + (OUTPUT / table).read_text(encoding="utf-8"))
    print(f"Saved: {OUTPUT / table}, the same as .json, PostgreSQL and MongoDB")


if __name__ == "__main__":
    main()
