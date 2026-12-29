"""A plan replaced by `plan-level` waits for the person, also inside the limit (issue 1032, package 3). Offline, on the stand-in tree of
test_plan_levels.py (no model). Invented names only.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_team_limit_levels.py
"""
from __future__ import annotations

import standin_tree as st
from test_plan_levels import planned, said, tree  # noqa: F401  (the fixture and the helpers of the levels' tests)
from test_team_limit import LIMIT, configure

ops = st.load("ops")
ops_core = st.load("ops_core")
team_limit = st.load("team_limit")


def test_a_plan_replaced_by_another_level_waits(tree, monkeypatch):
    said(monkeypatch, False)
    path, old, item = planned(tree)
    configure(tree, team_limit=LIMIT)
    entry = {"enabled": True, "mode": "milestones"}
    payload = {**item["payload"], "tasks": [{**t, "agent": "business"} for t in item["payload"]["tasks"]]}
    assert team_limit.why_not(LIMIT, {"business": entry}, payload, True, lambda task: True) is None      # the limit covers the plan
    new = ops.plan_level(path, old, item["payload"]["plan_sha256"], "standard", channel="terminal")["pending_id"]
    found = ops.pending(path, new)
    assert found["status"] == "open" and found["resolved_by"] is None
    ctx = ops_core.context(path)
    assert [t for t in ctx["store"].tasks_list(ctx["conn"]) if t["parent_id"]] == []
