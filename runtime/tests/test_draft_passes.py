"""Tests of the flow key `draft_passes` (PB23): a skill task whose run ends as a draft with questions, which a later step of the same flow
answers in the chat, passes to the next task like a done one. The key is only ever `true` and only on a skill task; the plan shows it and its
hash covers it; the store keeps it in a column (migration 23) and the release rule reads that column alone; it changes rule 2 of
`autonomy.review_action` and nothing else. Offline, on the stand-in tree. Invented names only.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_draft_passes.py
"""
from __future__ import annotations

import copy
import importlib.util
import itertools
import json
import sqlite3

import pytest

import standin_tree as st
from test_ops_flows import new_request, pending, tasks_of, world, write_flow  # noqa: F401  (the fixture and the helpers of the flows' tests)

autonomy = st.load("autonomy")
endings = st.load("endings")
flow_files = st.load("flow_files")
ops = st.load("ops")
plan = st.load("plan")
routines = st.load("routines")
SCRIPT = st.REPO / "providers" / "store" / "sqlite.py"
spec = importlib.util.spec_from_file_location("store_sqlite_draft_passes", SCRIPT)
store = importlib.util.module_from_spec(spec)
spec.loader.exec_module(store)

PASSING = {"flow": "weekly-draft", "title": "A weekly draft",
           "tasks": [{"key": "draft", "skill": "demo-writes", "title": "Draft", "text": "Draft the week.", "draft_passes": True},
                     {"key": "next", "skill": "demo-writes", "title": "Next", "text": "Go on.", "depends_on": ["draft"]}]}


def test_draft_passes_is_only_true_and_only_on_a_skill_task(world):
    root = str(world["tree"])
    assert flow_files.problems(PASSING, "weekly-draft", root) == []
    for bad in (False, 1, "true", None, 0):
        data = copy.deepcopy(PASSING)
        data["tasks"][0]["draft_passes"] = bad
        found = flow_files.problems(data, "weekly-draft", root)
        assert len(found) == 1 and "draft_passes" in found[0], (bad, found)
    step = {"flow": "weekly-draft", "title": "x", "tasks": [{"key": "bring", "step": "ingest", "title": "Bring", "args": {"source": "survey"},
                                                             "draft_passes": True}]}
    assert any("a step task has no key 'draft_passes'" in p for p in flow_files.problems(step, "weekly-draft", root))
    loaded = flow_files.normalise(PASSING, "weekly-draft", root)
    assert loaded["tasks"][0]["draft_passes"] is True and "draft_passes" not in loaded["tasks"][1]
    assert flow_files.needs_plan(loaded) is True
    # the store refuses it on a step task, and the column refuses any value but NULL and 1
    ctx = st.load("ops_core").context(world["path"])
    with pytest.raises(Exception, match="no draft to pass"):
        ctx["store"].request_add(ctx["conn"], title="R", text="R.", flow="demo",
                                 tasks=[{"key": "bring", "step": "ingest", "title": "Bring", "text": "Bring.", "args": {"source": "survey"},
                                         "draft_passes": True}])
    with pytest.raises(sqlite3.IntegrityError):
        ctx["conn"].execute("INSERT INTO tasks (title, text, state, draft_passes, created_at, updated_at) VALUES ('x', 'x', 'planned', 2, 'a', 'a')")


ENDING_LIST = endings.ENDINGS
FACTS = [{"enabled": e, "checkpoints": c} for e in (True, False) for c in ("every-phase", "milestones", "none")]


def decision(ending, why=None, blocked=False):
    return {"kind": "review", "payload": {"ending": ending, "why": why, "changeset": {"blocked": blocked}, "routing": {}}}


def test_draft_passes_releases_only_a_draft_with_questions_that_every_other_rule_releases():
    saw_release = False
    for ending, proven, consent, mandatory, milestone, facts in itertools.product(
            ENDING_LIST, (True, False), (True, False), (True, False), (True, False), FACTS):
        plain = {"milestone": milestone}
        passing = {"milestone": milestone, "draft_passes": 1}
        before = autonomy.review_action(plain, decision(ending), facts, proven, mandatory, consent)
        after = autonomy.review_action(passing, decision(ending), facts, proven, mandatory, consent)
        if ending != "draft_with_questions":
            assert after == before, (ending, proven, consent, mandatory, facts)    # no other ending moves with the key
        elif after == "release":
            saw_release = True
            # what the key released is what the same run would have had if it had ended `done`
            assert autonomy.review_action(plain, decision("done"), facts, proven, mandatory, consent) == "release"
            assert (proven or consent) and not mandatory and facts["enabled"] and facts["checkpoints"] != "every-phase"
            assert not (facts["checkpoints"] == "milestones" and milestone)
        else:
            assert before == "hold"
    assert saw_release
    for ending in ("question", "gate", "blocked", "unclassified"):
        assert autonomy.review_action({"draft_passes": 1}, decision(ending), {"enabled": True, "checkpoints": "none"}, True, False, True) == "hold"
    # a passed draft is still held when its change set is blocked or says no file changed, and when its run was of an imported skill
    ok = {"enabled": True, "checkpoints": "none"}
    assert autonomy.review_action({"draft_passes": 1}, decision("draft_with_questions", blocked=True), ok, True, False) == "hold"
    assert autonomy.review_action({"draft_passes": 1}, decision("draft_with_questions", why=autonomy.NO_CHANGE + " x"), ok, True, False) == "hold"
    imported = decision("draft_with_questions")
    imported["payload"]["routing"] = {"imported": True}
    assert autonomy.review_action({"draft_passes": 1}, imported, ok, True, False, True) == "hold"
    assert autonomy.review_action({"draft_passes": None}, decision("draft_with_questions"), ok, True, False) == "hold"
    assert autonomy.review_action({}, decision("draft_with_questions"), ok, True, False) == "hold"


def approved(world, data=PASSING):
    write_flow(world, "weekly-draft", data)
    rid = new_request(world)
    opened = ops.route(world["path"], rid, flow="weekly-draft")["pending_id"]
    item = pending(world, opened)
    ops.approve(world["path"], opened, item["payload"]["plan_sha256"])
    return opened, item, tasks_of(world, rid)


def test_the_plan_names_the_task_and_its_hash_covers_the_key_and_the_store_keeps_it(world):
    _opened, item, rows = approved(world)
    assert "A draft with questions passes to the next task: Draft." in item["body"]
    tasks = item["payload"]["tasks"]
    assert tasks[0]["draft_passes"] is True and "draft_passes" not in tasks[1]
    assert rows["draft"]["draft_passes"] == 1 and rows["next"]["draft_passes"] is None
    without = copy.deepcopy(tasks)
    without[0].pop("draft_passes")
    assert plan.plan_hash(without) != plan.plan_hash(tasks) == item["payload"]["plan_sha256"]


def test_a_routine_s_approved_content_moves_when_the_key_is_added(world):
    root = str(world["tree"])
    plain = copy.deepcopy(PASSING)
    plain["tasks"][0].pop("draft_passes")
    a = flow_files.template_sha256(flow_files.normalise(PASSING, "weekly-draft", root))
    b = flow_files.template_sha256(flow_files.normalise(plain, "weekly-draft", root))
    assert a != b


def test_the_run_never_reads_the_flow_file_for_it(world):
    """The release rule reads the store's column: the file edited after the plan was approved changes nothing."""
    _opened, _item, rows = approved(world, {**PASSING, "tasks": [{k: v for k, v in PASSING["tasks"][0].items() if k != "draft_passes"}, PASSING["tasks"][1]]})
    assert rows["draft"]["draft_passes"] is None
    write_flow(world, "weekly-draft", PASSING)       # the file now says true
    ctx = st.load("ops_core").context(world["path"])
    row = ctx["store"].task_get(ctx["conn"], rows["draft"]["id"])
    assert row["draft_passes"] is None
    assert autonomy.review_action(row, decision("draft_with_questions"), {"enabled": True, "checkpoints": "none"}, True, False, True) == "hold"


def test_the_store_migrates_to_23_and_keeps_draft_passes(tmp_path):
    path = tmp_path / "twenty-two.sqlite"
    old = sqlite3.connect(path)
    old.execute("PRAGMA foreign_keys = ON")
    old.execute("CREATE TABLE schema_version (version INTEGER PRIMARY KEY, applied_at TEXT NOT NULL, description TEXT NOT NULL)")
    for version in range(1, 23):
        for statement in store.MIGRATIONS[version][1]:
            old.execute(statement)
        old.execute("INSERT INTO schema_version VALUES (?, '2026-12-01T00:00:00.000000Z', 'x')", (version,))
    old.execute("INSERT INTO tasks (title, text, state, created_at, updated_at) VALUES ('R', 'R.', 'planned', 'a', 'a')")
    old.execute("INSERT INTO tasks (parent_id, title, text, state, created_at, updated_at) VALUES (1, 'T', 'T.', 'ready', 'a', 'a')")
    old.commit()
    before = [tuple(r) for r in old.execute("SELECT * FROM tasks ORDER BY 1")]
    old.close()
    out = store.init_db(path)
    assert out["migrated_from"] == 22 and out["applied"] == [23, 24, 25] and out["schema_version"] == 25
    conn = store.open_db(path)
    after = [tuple(r) for r in conn.execute("SELECT * FROM tasks ORDER BY 1")]
    assert [row[:-2] for row in after] == before and [r[-2:] for r in after] == [(None, None), (None, None)]
    assert [r["name"] for r in conn.execute("PRAGMA table_info(tasks)")][-2:] == ["draft_passes", "nothing_code"]
    made = store.request_add(conn, title="R2", text="R2.", flow="demo", tasks=[
        {"key": "a", "skill": "demo", "title": "A", "text": "A.", "draft_passes": True}, {"key": "b", "skill": "demo", "title": "B", "text": "B.", "depends_on": ["a"]}])
    rows = {t["key"]: t for t in store.tasks_list(conn, made["request"]) if t.get("key")}
    assert rows["a"]["draft_passes"] == 1 and rows["b"]["draft_passes"] is None
    assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"


def test_flow_save_keeps_draft_passes(world):
    opened, _item, _rows = approved(world)
    saved = ops.flow_save(world["path"], "weekly-draft-copy", pending_id=opened)
    on_disk = json.loads((world["project"] / saved["path"]).read_text(encoding="utf-8"))
    assert on_disk["tasks"][0]["draft_passes"] is True and "draft_passes" not in on_disk["tasks"][1]
    assert ops.check_flow(world["path"], "weekly-draft-copy")["ok"] is True
