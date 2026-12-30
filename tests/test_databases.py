"""These need the two databases. They are skipped when the databases are not running. Everything is rolled back or removed."""
import psycopg
import pytest
from langgraph.types import Command

from voice_agent import databases
from voice_agent.graph import build_graph, new_day
from voice_agent.run import config_for

try:
    databases.postgres().close()
    databases.mongo().command("ping")
except Exception:
    pytest.skip("databases are not running", allow_module_level=True)

ROW = "INSERT INTO schedule VALUES ('2000-01-01', %s, %s, %s, 'KEEP', 'test', 'test')"


@pytest.fixture
def pg():
    connection = databases.postgres()
    yield connection
    connection.rollback()
    connection.close()


def test_same_technician_slot_cannot_be_booked_twice(pg):
    pg.execute(ROW, ("T1", "09-11", "B01"))
    with pytest.raises(psycopg.errors.UniqueViolation):
        pg.execute(ROW, ("T1", "09-11", "B02"))


def test_customer_cannot_have_two_slots_on_one_day(pg):
    pg.execute(ROW, ("T1", "09-11", "B01"))
    with pytest.raises(psycopg.errors.UniqueViolation):
        pg.execute(ROW, ("T1", "11-13", "B01"))


def test_slot_outside_the_technicians_hours_is_refused(pg):
    with pytest.raises(psycopg.errors.ForeignKeyViolation):
        pg.execute(ROW, ("T2", "14-16", "B05"))


def test_a_call_to_one_customer_does_not_replace_the_schedule(monkeypatch):
    saved = []
    monkeypatch.setattr(databases, "save_schedule", saved.append)
    state = {"run_id": "pytest", "assigned": {}, "decisions": {}, "handoffs": [], "human": {}, "calls": {}}
    databases.save_run(state, full_day=False)
    assert saved == []
    databases.save_run(state, full_day=True)
    assert saved == [state]


def test_saved_responses_survive_a_repeat():
    for outcome in ("wrong_key", "confirmed"):
        databases.save_response("pytest", "B01", "menu", 1, "1", outcome)
    rows = databases.read_responses("pytest")
    with databases.postgres() as pg:
        pg.execute("DELETE FROM call_responses WHERE run_id = 'pytest'")
    assert [r["outcome"] for r in rows] == ["confirmed"]


def test_a_call_goes_on_after_a_restart(fake_model):
    call = config_for("pytest-restart")
    before = build_graph(databases.checkpoints())
    before.invoke(new_day(["B01"]), call)
    before.invoke(Command(resume={"reply": "1"}), call)
    databases.checkpoints.cache_clear()             # a new program: new connections, and nothing in its memory
    after = build_graph(databases.checkpoints())
    try:
        done = after.invoke(Command(resume={"reply": "The fridge is broken, near the temple, same time"}), call)
        assert done["calls"]["B01"]["outcome"] == "confirmed" and done["decisions"]["B01"]["decision"] == "KEEP"
    finally:
        databases.checkpoints().delete_thread("pytest-restart")
