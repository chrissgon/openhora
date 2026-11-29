"""Offline tests for migration 22 of providers/store/sqlite.py, its first part (runtime-reads): the table `approval_ends` and the three
causes of an ended standing approval (REQ-8, EDGE-8, EDGE-9; limit L13). Every name and text below is invented.
The expiries are far in the future on purpose: an approval past its expiry ends as expired whatever ends it (pilot review T-rr-9 F-2),
so an expiry near today would change what these tests see once the real clock passes it.

Run: uv run --with pytest==9.1.1 pytest -q providers/store/tests/test_sqlite_approval_ends.py

Nothing here reads a table, trigger or column that a later part of migration 22 adds.
"""
from __future__ import annotations

import importlib.util
import re
import sqlite3
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / "sqlite.py"
spec = importlib.util.spec_from_file_location("store_sqlite_approval_ends", SCRIPT)
store = importlib.util.module_from_spec(spec)
spec.loader.exec_module(store)

HASH = "c" * 64
OTHER = "d" * 64
STAMP = "2026-10-17T00:00:00.000000Z"
BOUNDS = {"policy": "post", "agent": "marketing", "file": "docs/workbench/policies/post.json"}
DESIGN = dict(BOUNDS, agent="design")
EXPIRES = "2097-01-01T23:59:59Z"
EXPIRES_STORED = "2097-01-01T23:59:59.000000Z"
LATER = "2097-01-02T00:00:00Z"
PAST = "2026-01-01T23:59:59Z"
PAST_STORED = "2026-01-01T23:59:59.000000Z"
REFUSED = "an approval end is written once, with the move of a standing approval"
ISO = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{6}Z")


@pytest.fixture
def conn(tmp_path):
    path = tmp_path / "state" / "tasks.sqlite"
    store.init_db(path)
    return store.open_db(path)


def standing(conn, bounds=BOUNDS, expires_at=EXPIRES, digest=HASH):
    return store.approval_standing_add(conn, what="posts", by="user", policy_sha256=digest, bounds=bounds, expires_at=expires_at)


def end_of(conn, approval_id):
    row = conn.execute("SELECT approval_id, cause, replaced_by, ended_at FROM approval_ends WHERE approval_id = ?",
                       (approval_id,)).fetchone()
    return None if row is None else {key: row[key] for key in row.keys()}


def plant_end(conn, approval_id, cause="expired", replaced_by=None, ended_at=STAMP):
    conn.execute("INSERT INTO approval_ends (approval_id, cause, replaced_by, ended_at) VALUES (?, ?, ?, ?)",
                 (approval_id, cause, replaced_by, ended_at))


def test_the_store_is_at_22_and_approval_ends_has_the_designs_columns_checks_and_triggers(conn):
    assert store.SCHEMA_VERSION == 22 == max(store.MIGRATIONS)
    assert [r[1] for r in conn.execute("PRAGMA table_info(approval_ends)")] == ["approval_id", "cause", "replaced_by", "ended_at"]
    triggers = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'trigger' AND tbl_name = 'approval_ends'")}
    assert {"approval_ends_never_edited", "approval_ends_never_deleted", "approval_ends_only_after_the_move"} <= triggers
    assert store.APPROVAL_END_CAUSES == ("ended-by-person", "replaced", "expired")
    sql = conn.execute("SELECT sql FROM sqlite_master WHERE name = 'approval_ends'").fetchone()[0]
    assert all(f"'{word}'" in sql for word in store.APPROVAL_END_CAUSES), "the CHECK holds the same words"


def test_a_store_at_21_migrates_to_22_keeps_its_approvals_and_backfills_no_end(tmp_path):
    path = tmp_path / "twenty-one.sqlite"
    old = sqlite3.connect(path)
    old.execute("CREATE TABLE schema_version (version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL, description TEXT NOT NULL)")
    for version in [v for v in sorted(store.MIGRATIONS) if v < 22]:
        for statement in store.MIGRATIONS[version][1]:
            old.execute(statement)
        old.execute("INSERT INTO schema_version VALUES (?, ?, 'x')", (version, STAMP))
    old.execute("INSERT INTO approvals (scope, what, policy_sha256, bounds, approved_at, approved_by, expires_at, status) "
                "VALUES ('standing', 'posts', ?, '{}', ?, 'user', ?, 'revoked')", (HASH, STAMP, EXPIRES_STORED))
    old.commit()
    before = [tuple(r) for r in old.execute("SELECT * FROM approvals ORDER BY id")]
    old.close()
    out = store.init_db(path)
    assert out["migrated_from"] == 21 and out["applied"] == [22] and out["schema_version"] == 22
    conn = store.open_db(path)
    assert [tuple(r) for r in conn.execute("SELECT * FROM approvals ORDER BY id")] == before
    assert conn.execute("SELECT COUNT(*) FROM approval_ends").fetchone()[0] == 0, "nothing is backfilled"
    assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
    assert store.init_db(path)["applied"] == []


def test_revoke_records_ended_by_person_with_its_end_time_and_the_approval_stays(conn):
    approval = standing(conn)
    counter = store.change_counter(conn)
    first = store.iso(store.utcnow())
    out = store.approval_revoke(conn, approval["id"], by="user")
    last = store.iso(store.utcnow())
    assert (out["status"], out["revoked_by"]) == ("revoked", "user")
    end = end_of(conn, approval["id"])
    assert (end["approval_id"], end["cause"], end["replaced_by"]) == (approval["id"], "ended-by-person", None)
    assert ISO.fullmatch(end["ended_at"]) and first <= end["ended_at"] <= last
    assert [r["id"] for r in store.approvals_list(conn)] == [approval["id"]], "the approval row stays"
    assert store.change_counter(conn) == counter + 1, "one transaction moved the status and wrote the end"


def test_a_newer_approval_of_the_same_policy_and_agent_ends_the_old_one_as_replaced_with_its_id(conn):
    first = standing(conn)
    other = standing(conn, bounds=DESIGN)
    before = store.iso(store.utcnow())
    second = standing(conn, expires_at="2097-02-01T23:59:59Z", digest=OTHER)
    after = store.iso(store.utcnow())
    assert second["revoked"] == [first["id"]]
    end = end_of(conn, first["id"])
    assert (end["cause"], end["replaced_by"]) == ("replaced", second["id"]) and before <= end["ended_at"] <= after
    assert end_of(conn, other["id"]) is None and end_of(conn, second["id"]) is None
    statuses = {r["id"]: r["status"] for r in store.approvals_list(conn, scope="standing")}
    assert statuses == {first["id"]: "revoked", other["id"]: "active", second["id"]: "active"}


def test_approval_expire_ends_an_active_approval_past_its_expiry_at_its_expiry(conn):
    approval = standing(conn)
    assert approval["expires_at"] == EXPIRES_STORED
    row = store.approval_expire(conn, approval["id"], LATER)
    assert row == {"approval_id": approval["id"], "cause": "expired", "replaced_by": None, "ended_at": EXPIRES_STORED}
    assert end_of(conn, approval["id"]) == row
    assert store.approval_get(conn, approval["id"])["status"] == "expired"
    assert len(store.approvals_list(conn)) == 1, "the approval row stays"


def test_approval_expire_is_refused_with_nothing_written_unless_active_and_past_its_expiry(conn):
    approval = standing(conn)
    revoked = standing(conn, bounds=DESIGN)
    store.approval_revoke(conn, revoked["id"], by="user")
    plan = store.approval_add(conn, scope="plan", what="the posts of one week", by="user", payload_sha256=OTHER)
    counter = store.change_counter(conn)
    for approval_id, now in ((approval["id"], EXPIRES), (approval["id"], "2096-12-31T00:00:00Z"),
                             (revoked["id"], LATER), (plan["id"], LATER)):
        with pytest.raises(store.StoreError, match="only an active approval past its expiry is expired"):
            store.approval_expire(conn, approval_id, now)
    with pytest.raises(store.StoreError, match="no approval 999"):
        store.approval_expire(conn, 999, LATER)
    with pytest.raises(store.StoreError) as bad:
        store.approval_expire(conn, approval["id"], "soon")
    assert bad.value.code == store.EXIT_USAGE
    assert store.approval_get(conn, approval["id"])["status"] == "active" and end_of(conn, approval["id"]) is None
    assert end_of(conn, revoked["id"])["cause"] == "ended-by-person" and end_of(conn, plan["id"]) is None
    assert store.change_counter(conn) == counter, "a refusal writes nothing"


def test_approvals_expire_writes_the_same_end_for_each_approval_it_moves(conn):
    due = standing(conn)
    later = standing(conn, bounds=DESIGN, expires_at="2097-03-01T23:59:59Z")
    assert store.approvals_expire(conn, "2097-02-01T00:00:00Z") == 1
    assert end_of(conn, due["id"]) == {"approval_id": due["id"], "cause": "expired", "replaced_by": None, "ended_at": EXPIRES_STORED}
    assert end_of(conn, later["id"]) is None and store.approval_get(conn, later["id"])["status"] == "active"


def test_only_a_standing_approval_that_ends_gets_an_end_and_never_without_its_cause(conn):
    plan = store.approval_add(conn, scope="plan", what="the posts of one week", by="user", payload_sha256=OTHER)
    assert store.approval_revoke(conn, plan["id"], by="user")["status"] == "revoked" and end_of(conn, plan["id"]) is None
    fresh = store.approval_add(conn, scope="plan", what="the posts of next week", by="user", payload_sha256=HASH)
    approval = standing(conn)
    now = store.iso(store.utcnow())
    for status, cause in (("revoked", None), ("revoked", "expired"), ("expired", "replaced"), ("expired", "lapsed")):
        with pytest.raises(store.StoreError, match="needs an end cause"):
            with store.write(conn):
                store._approval_move(conn, approval["id"], status, now, cause=cause)
    with pytest.raises(store.StoreError, match="takes no end cause"):
        with store.write(conn):
            store._approval_move(conn, fresh["id"], "revoked", now, cause="ended-by-person")
    assert store.approval_get(conn, approval["id"])["status"] == "active"
    assert store.approval_get(conn, fresh["id"])["status"] == "pending-execution"
    assert conn.execute("SELECT COUNT(*) FROM approval_ends").fetchone()[0] == 0


def test_limit_13_an_approval_end_is_never_edited_or_deleted(conn):
    approval = standing(conn)
    store.approval_revoke(conn, approval["id"], by="user")
    end = end_of(conn, approval["id"])
    for statement, refusal in (("UPDATE approval_ends SET cause = 'expired' WHERE approval_id = ?", "never edited"),
                               ("UPDATE approval_ends SET ended_at = '2097-01-01T00:00:00.000000Z' WHERE approval_id = ?", "never edited"),
                               ("DELETE FROM approval_ends WHERE approval_id = ?", "never deleted"),
                               ("DELETE FROM approvals WHERE id = ?", "never deleted")):
        with pytest.raises(sqlite3.DatabaseError, match=refusal):
            conn.execute(statement, (approval["id"],))
    assert end_of(conn, approval["id"]) == end
    assert store.approval_get(conn, approval["id"])["status"] == "revoked"


def test_the_table_refuses_a_cause_outside_the_list_a_replaced_without_its_id_and_a_second_end(conn):
    approval = standing(conn)
    newer = standing(conn, bounds=DESIGN)
    # A direct status move with no end row (in code only _approval_move moves a status, and it writes the end): the table's own
    # checks are reached past the insert trigger, which lets an end through only for a standing approval moved to its cause's status.
    conn.execute("UPDATE approvals SET status = 'revoked' WHERE id = ?", (approval["id"],))
    for args, refusal in (((approval["id"], "lapsed", None, STAMP), "CHECK constraint failed"),
                          ((approval["id"], "replaced", None, STAMP), "CHECK constraint failed"),
                          ((approval["id"], "ended-by-person", newer["id"], STAMP), "CHECK constraint failed"),
                          ((approval["id"], "ended-by-person", None, None), "NOT NULL constraint failed"),
                          ((approval["id"], "replaced", 999, STAMP), "FOREIGN KEY constraint failed"),
                          ((approval["id"], "replaced", approval["id"], STAMP), REFUSED),
                          ((approval["id"], "expired", None, STAMP), REFUSED),
                          ((newer["id"], "ended-by-person", None, STAMP), REFUSED),
                          ((999, "expired", None, STAMP), REFUSED)):
        with pytest.raises(sqlite3.IntegrityError, match=refusal):
            plant_end(conn, *args)
    plant_end(conn, approval["id"], "ended-by-person")
    with pytest.raises(sqlite3.IntegrityError, match=REFUSED):
        plant_end(conn, approval["id"], "ended-by-person")
    for statement in ("INSERT OR REPLACE INTO approval_ends (approval_id, cause, replaced_by, ended_at) VALUES (?, 'expired', NULL, ?)",
                      "REPLACE INTO approval_ends (approval_id, cause, replaced_by, ended_at) VALUES (?, 'expired', NULL, ?)"):
        with pytest.raises(sqlite3.IntegrityError, match=REFUSED):
            conn.execute(statement, (approval["id"], STAMP))
    assert end_of(conn, approval["id"]) == {"approval_id": approval["id"], "cause": "ended-by-person", "replaced_by": None,
                                            "ended_at": STAMP}
    plan = store.approval_add(conn, scope="plan", what="the posts of one week", by="user", payload_sha256=OTHER)
    store.approval_revoke(conn, plan["id"], by="user")
    with pytest.raises(sqlite3.IntegrityError, match=REFUSED):
        plant_end(conn, plan["id"], "ended-by-person")


def test_an_end_that_cannot_be_written_rolls_back_the_move_of_the_status(conn):
    approval = standing(conn)
    # A failure planted for this connection only: a temporary trigger on approval_ends.
    conn.execute("CREATE TEMP TRIGGER planted_failure BEFORE INSERT ON approval_ends "
                 "BEGIN SELECT RAISE(ABORT, 'planted failure'); END")
    counter = store.change_counter(conn)
    with pytest.raises(sqlite3.IntegrityError, match="planted failure"):
        store.approval_revoke(conn, approval["id"], by="user")
    with pytest.raises(sqlite3.IntegrityError, match="planted failure"):
        standing(conn, digest=OTHER)
    with pytest.raises(sqlite3.IntegrityError, match="planted failure"):
        store.approvals_expire(conn, LATER)
    assert store.approval_get(conn, approval["id"])["status"] == "active"
    assert len(store.approvals_list(conn)) == 1, "the newer approval was rolled back with the end it could not write"
    assert end_of(conn, approval["id"]) is None and store.change_counter(conn) == counter


def test_revoking_an_active_approval_past_its_expiry_ends_it_as_expired_at_its_expiry(conn):
    lapsed = standing(conn, expires_at=PAST)
    counter = store.change_counter(conn)
    out = store.approval_revoke(conn, lapsed["id"], by="user")
    assert (out["status"], out["revoked_by"]) == ("expired", "user"), "the expiry wins over the person's revoke"
    assert end_of(conn, lapsed["id"]) == {"approval_id": lapsed["id"], "cause": "expired", "replaced_by": None, "ended_at": PAST_STORED}
    assert store.change_counter(conn) == counter + 1, "one transaction moved the status and wrote the end"
    with pytest.raises(store.StoreError, match="only moves forward"):
        store.approval_revoke(conn, lapsed["id"], by="user")
    current = standing(conn, bounds=DESIGN)
    assert store.approval_revoke(conn, current["id"], by="user")["status"] == "revoked"
    assert end_of(conn, current["id"])["cause"] == "ended-by-person"


def test_a_newer_approval_ends_an_earlier_one_past_its_expiry_as_expired_and_replaces_the_current_one(conn):
    # approval_add takes a standing approval without ending the others, so two active ones of one policy and agent can be planted.
    current = store.approval_add(conn, scope="standing", what="posts", by="user", policy_sha256=HASH, bounds=BOUNDS, expires_at=EXPIRES)
    lapsed = store.approval_add(conn, scope="standing", what="posts", by="user", policy_sha256=HASH, bounds=BOUNDS, expires_at=PAST)
    counter = store.change_counter(conn)
    before = store.iso(store.utcnow())
    newer = standing(conn, digest=OTHER)
    after = store.iso(store.utcnow())
    assert newer["revoked"] == [current["id"]], "an approval past its expiry is expired, not revoked"
    assert end_of(conn, lapsed["id"]) == {"approval_id": lapsed["id"], "cause": "expired", "replaced_by": None, "ended_at": PAST_STORED}
    end = end_of(conn, current["id"])
    assert (end["cause"], end["replaced_by"]) == ("replaced", newer["id"]) and before <= end["ended_at"] <= after
    statuses = {r["id"]: r["status"] for r in store.approvals_list(conn, scope="standing")}
    assert statuses == {current["id"]: "revoked", lapsed["id"]: "expired", newer["id"]: "active"}
    assert store.change_counter(conn) == counter + 1, "one transaction"
