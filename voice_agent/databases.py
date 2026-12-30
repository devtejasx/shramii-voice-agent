"""PostgreSQL and MongoDB.

PostgreSQL holds the facts that must agree: customers, visits, technicians, waiting list, call responses, schedule.
LangGraph also saves every step of a running call there, so a call goes on after a restart.
MongoDB holds what differs from call to call: transcripts, extracted JSON and the agents' decision logs.

  python -m voice_agent.databases          create the tables and load the mock data (this clears earlier runs)
  python -m voice_agent.databases report   tomorrow's schedule (SQL), one saved document and the human cases (MongoDB)
"""
import atexit
import json
import os
import sys
from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row
from pymongo import MongoClient

load_dotenv()
ROOT = Path(__file__).resolve().parent.parent
POSTGRES_URL = os.getenv("POSTGRES_URL", "postgresql://homefix@127.0.0.1:5433/postgres")
MONGO_URL = os.getenv("MONGO_URL", "mongodb://127.0.0.1:27018")
TOMORROW = date.today() + timedelta(days=1)
HUMAN_CASES = {"sent_to_human": True}


def postgres():
    return psycopg.connect(POSTGRES_URL, row_factory=dict_row, connect_timeout=5)


@lru_cache(maxsize=1)
def checkpoints():
    """Where LangGraph saves the state of every call after each step. All graphs of this program share one pool of connections."""
    from langgraph.checkpoint.postgres import PostgresSaver
    from psycopg_pool import ConnectionPool

    pool = ConnectionPool(POSTGRES_URL, min_size=1, max_size=4, open=True, kwargs={"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row})
    atexit.register(pool.close)
    saver = PostgresSaver(pool)
    saver.setup()       # creates its own tables the first time
    return saver


def mongo():
    return MongoClient(MONGO_URL, serverSelectionTimeoutMS=5000)["homefix"]


def mock(name: str) -> list[dict]:
    return json.loads((ROOT / "data" / f"{name}.json").read_text(encoding="utf-8"))


def setup() -> None:
    bookings, waitlist, technicians = mock("bookings"), mock("waitlist"), mock("technicians")
    with postgres() as pg:
        pg.execute((ROOT / "db" / "schema.sql").read_text(encoding="utf-8"))
        for p in bookings + waitlist:
            pg.execute("INSERT INTO customers VALUES (%s, %s, %s, %s)", (p["id"], p["name"], p["phone"], p["language"]))
        for t in technicians:
            pg.execute("INSERT INTO technicians VALUES (%s, %s, %s)", (t["id"], t["name"], t["skills"]))
            for slot in t["slots"]:
                pg.execute("INSERT INTO technician_slots VALUES (%s, %s)", (t["id"], slot))
        for b in bookings:
            pg.execute("INSERT INTO visits VALUES (%s, %s, %s, %s, %s)",
                       (b["id"], TOMORROW, b["appliance"], b["technician"], b["slot"]))
        for w in waitlist:
            pg.execute("INSERT INTO waiting_list VALUES (%s, %s, %s, %s)",
                       (w["id"], w["appliance"], w["days_waiting"], w["can_take"]))
    checkpoints()
    with postgres() as pg:
        pg.execute("TRUNCATE checkpoints, checkpoint_blobs, checkpoint_writes")
    db = mongo()
    for name in ("transcripts", "extractions", "decision_logs"):
        db[name].drop()
        db[name].create_index([("run_id", 1), ("customer_id", 1)], unique=True)


def read_day() -> tuple[list[dict], list[dict], list[dict]]:
    """Tomorrow's visits, the waiting list and the technicians."""
    with postgres() as pg:
        bookings = pg.execute("""SELECT c.*, v.appliance, v.technician_id AS technician, v.slot
                                 FROM visits v JOIN customers c ON c.id = v.customer_id ORDER BY c.id""").fetchall()
        waitlist = pg.execute("""SELECT c.*, w.appliance, w.days_waiting, w.can_take
                                 FROM waiting_list w JOIN customers c ON c.id = w.customer_id ORDER BY c.id""").fetchall()
        technicians = pg.execute("""SELECT t.*, array_agg(s.slot ORDER BY s.slot) AS slots FROM technicians t
                                    JOIN technician_slots s ON s.technician_id = t.id GROUP BY t.id ORDER BY t.id""").fetchall()
    return bookings, waitlist, technicians


def save_response(run_id: str, customer_id: str, step: str, attempt: int, raw: str | None, outcome: str) -> None:
    """The primary key makes a repeated save (after a crash and resume) harmless."""
    with postgres() as pg:
        pg.execute("""INSERT INTO call_responses (run_id, customer_id, step, attempt, raw_input, outcome)
                      VALUES (%s, %s, %s, %s, %s, %s)
                      ON CONFLICT (run_id, customer_id, step, attempt)
                      DO UPDATE SET raw_input = EXCLUDED.raw_input, outcome = EXCLUDED.outcome""",
                   (run_id, customer_id, step, attempt, raw, outcome))


def read_responses(run_id: str) -> list[dict]:
    with postgres() as pg:
        return pg.execute("SELECT * FROM call_responses WHERE run_id = %s ORDER BY saved_at", (run_id,)).fetchall()


def set_do_not_call(customer_id: str, value: bool = True) -> None:
    with postgres() as pg:
        pg.execute("UPDATE customers SET do_not_call = %s WHERE id = %s", (value, customer_id))


def save_schedule(state: dict) -> None:
    """One transaction: if any insert breaks a rule, the whole new schedule is undone and the old one stays."""
    with postgres() as pg:
        pg.execute("DELETE FROM schedule WHERE service_date = %s", (TOMORROW,))
        for cid, place in state["assigned"].items():
            technician, slot = place.split("|")
            d = state["decisions"][cid]
            pg.execute("INSERT INTO schedule VALUES (%s, %s, %s, %s, %s, %s, %s)",
                       (TOMORROW, technician, slot, cid, d["decision"], d["reason"], state["run_id"]))


def save_run(state: dict, full_day: bool) -> None:
    """Final schedule to PostgreSQL, then the documents of each call to MongoDB."""
    run_id = state["run_id"]
    if full_day:                    # a call to one customer must not replace the schedule of the whole day
        save_schedule(state)

    db, now = mongo(), datetime.now(timezone.utc)
    cases = {}
    for case in state["handoffs"]:
        cases.setdefault(case["customer_id"], []).append({"type": case["type"], "reason": case["reason"]})
    for cid, call in state["calls"].items():
        key = {"run_id": run_id, "customer_id": cid}
        lines = [{"who": who, "text": text} for who, text in call["transcript"]]
        db.transcripts.replace_one(key, {**key, "lines": lines, "saved_at": now}, upsert=True)
        if call.get("details"):
            db.extractions.replace_one(key, {**key, "replies": call["own_words"], "details": call["details"],
                                             "status": call["detail_status"], "questions": call.get("faq", []),
                                             "saved_at": now}, upsert=True)
        db.decision_logs.replace_one(key, {**key, **state["decisions"][cid], "sent_to_human": cid in cases,
                                           "human_cases": cases.get(cid, []), "human_answer": state["human"].get(cid),
                                           "saved_at": now}, upsert=True)


def report() -> None:
    sql = (ROOT / "db" / "tomorrow_schedule.sql").read_text(encoding="utf-8")
    print(f"PostgreSQL\n{sql}")
    with postgres() as pg:
        for r in pg.execute(sql).fetchall():
            print(f"{r['technician']:<13} {r['slot']}  {r['customer'] or '-':<15} {r['decision']:<10} {r['reason'] or ''}")
        planned = pg.execute("SELECT run_id FROM schedule ORDER BY service_date DESC LIMIT 1").fetchone()
    if not planned:
        sys.exit("No full day is saved yet. Run: python -m voice_agent simulate")
    db, run_id = mongo(), planned["run_id"]     # the documents of the same run as the schedule above
    print("\nMongoDB, one saved document from extractions")
    print(json.dumps(db.extractions.find_one({"run_id": run_id}, {"_id": 0}), ensure_ascii=False, indent=2, default=str))
    query = {"run_id": run_id, **HUMAN_CASES}
    print(f"\nMongoDB, cases sent to a human\ndb.decision_logs.find({json.dumps(query)})")
    for doc in db.decision_logs.find(query).sort("customer_id"):
        for case in doc["human_cases"]:
            print(f"{doc['customer_id']}  {case['type']:<9} {case['reason']}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1:] == ["report"]:
        report()
    else:
        setup()
        print("Tables created and mock data loaded.")
