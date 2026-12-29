"""Mock data in, saved responses out. Every key press and reply is one row in SQLite."""
import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
OUTPUT = ROOT / "output"


def load(name: str):
    return json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))


BOOKINGS = {b["id"]: b for b in load("bookings")}
WAITLIST = {w["id"]: w for w in load("waitlist")}
TECHNICIANS = load("technicians")
CUSTOMERS = BOOKINGS | WAITLIST


def save_response(run_id: str, customer_id: str, step: str, attempt: int, raw: str | None, outcome: str) -> None:
    """The primary key makes a repeated save (after a crash and resume) harmless."""
    OUTPUT.mkdir(exist_ok=True)
    db = sqlite3.connect(OUTPUT / "responses.db")
    with db:
        db.execute("""CREATE TABLE IF NOT EXISTS responses (
            run_id TEXT, customer_id TEXT, step TEXT, attempt INTEGER, raw_input TEXT, outcome TEXT,
            saved_at TEXT DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY (run_id, customer_id, step, attempt))""")
        db.execute("INSERT OR REPLACE INTO responses (run_id, customer_id, step, attempt, raw_input, outcome) "
                   "VALUES (?, ?, ?, ?, ?, ?)", (run_id, customer_id, step, attempt, raw, outcome))
    db.close()


def read_responses(run_id: str) -> list[dict]:
    db = sqlite3.connect(OUTPUT / "responses.db")
    db.row_factory = sqlite3.Row
    rows = [dict(r) for r in db.execute("SELECT * FROM responses WHERE run_id = ? ORDER BY rowid", (run_id,))]
    db.close()
    return rows
