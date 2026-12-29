"""What the agents need from the databases. With USE_DATABASES=0 (the automated tests and the public demo) it uses the JSON files."""
import os
from pathlib import Path

from . import databases

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
OUTPUT = ROOT / "output"
USE_DATABASES = os.getenv("USE_DATABASES", "1") == "1"
ONLINE = os.getenv("ONLINE_DEMO") == "1"      # set by api/index.py. Many visitors share it, so nothing is kept after a call.

load = databases.mock
try:
    _bookings, _waitlist, TECHNICIANS = databases.read_day() if USE_DATABASES else [load(n) for n in ("bookings", "waitlist", "technicians")]
except databases.psycopg.Error as error:
    raise SystemExit(f"PostgreSQL is not ready. Start the databases, then run: python -m voice_agent.databases\n({error})")
BOOKINGS = {b["id"]: b for b in _bookings}
WAITLIST = {w["id"]: w for w in _waitlist}
CUSTOMERS = BOOKINGS | WAITLIST
_test_responses: list[dict] = []


def save_response(run_id: str, customer_id: str, step: str, attempt: int, raw: str | None, outcome: str) -> None:
    if USE_DATABASES:
        databases.save_response(run_id, customer_id, step, attempt, raw, outcome)
    elif not ONLINE:
        _test_responses.append(dict(run_id=run_id, customer_id=customer_id, step=step, attempt=attempt, raw_input=raw, outcome=outcome))


def read_responses(run_id: str) -> list[dict]:
    return databases.read_responses(run_id) if USE_DATABASES else [r for r in _test_responses if r["run_id"] == run_id]


def set_do_not_call(customer_id: str, value: bool = True) -> None:
    if ONLINE:
        return
    CUSTOMERS[customer_id]["do_not_call"] = value
    if USE_DATABASES:
        databases.set_do_not_call(customer_id, value)


def save_run(state: dict, full_day: bool) -> None:
    if USE_DATABASES:
        databases.save_run(state, full_day)
