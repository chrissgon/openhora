"""Tests of the step kind `design-decision` and its service (PB23: runtime/step_design_decision.py, runtime/ops_step_decision.py): once every image post of the week is
approved (every `week-post` task of an attached post is done, each only on the approval of its post's hash), the week's results document reads the direction the brief
records as chosen, replacing its one `- Decision: pending` line and nothing else. The world is a real store on the stand-in tree; the approvals are the moves of the
`week-post` tasks to done. Every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_design_decision.py
"""
from __future__ import annotations

import time
from pathlib import Path

import pytest

import standin_tree as st

lab = st.load("lab")
ops = st.load("ops")
ops_core = st.load("ops_core")
ops_steps = st.load("ops_steps")
ops_step_seams = st.load("ops_step_seams")
ops_step_decision = st.load("ops_step_decision")
step_design_decision = st.load("step_design_decision")
week_document = st.load("week_document")
steps = st.load("steps")

WEEK = "2038-W41"
BRIEF, RESULTS = f"docs/design/briefs/social-{WEEK}.md", f"docs/design/results/social-{WEEK}.md"
TIRE, CHAIN = "2038-10-13-tire-pressure", "2038-10-15-chain-wax"
POSTS = [f"docs/marketing/content/{k}.md" for k in (TIRE, CHAIN)]
BRIEF_TEXT = "# Brief\n\n- Type: image\n- Direction: chosen: Ledger, round 2\n- Ready for design-execute: yes\n"
RESULTS_TEXT = "# Results\n\n- Owner: design-execute\n- Decision: pending\n\n| Run | Outputs |\n|---|---|\n| 1 | a.png |\n"


@pytest.fixture
def world(tmp_path, monkeypatch):
    monkeypatch.setenv("WB_LOCAL_EVIDENCE_DIR", str(tmp_path / "evidence"))
    built = st.build(tmp_path, monkeypatch, lab)
    project = built["project"]
    monkeypatch.setattr(ops_core, "ROOT", str(built["tree"]))
    for rel, text in ((BRIEF, BRIEF_TEXT), (RESULTS, RESULTS_TEXT)):
        (project / rel).parent.mkdir(parents=True, exist_ok=True)
        (project / rel).write_text(text, encoding="utf-8")
    ops.accept_config(str(project), ops.project_config.load(str(project))["sha256"])
    monkeypatch.setattr(ops_steps, "_now", lambda: "2038-10-14T12:00:00Z")
    monkeypatch.setenv("TZ", "Etc/GMT+3")      # UTC-03:00
    time.tzset()
    yield {**built, "path": str(project)}
    monkeypatch.undo()
    time.tzset()


def ctx_of(world):
    return ops_core.context(world["path"])


def add(world, kind, args, key, depends=(), request=None):
    ctx = ctx_of(world)
    return steps.add_task(ctx["store"], ctx["conn"], kind, args, key=key, title=key, text=key, request_id=request, depends_on=list(depends))


def finish(world, task, result=None, state="done"):
    ctx = ctx_of(world)
    step_state = {"steps": {"attach": {"result": result}}} if result is not None else None
    ctx["store"].step_task_move(ctx["conn"], task, state=state, step_state=step_state, by="user")


def row(world, task):
    ctx = ctx_of(world)
    return ctx["store"].task_get(ctx["conn"], task)


def build_week(world, attached=POSTS, offered=POSTS, platform="linkedin"):
    """attach (done, with its result) -> publish (done) -> the week-post tasks of `offered` and the flow-form decision (ready)."""
    first = add(world, "attach-image", {"platform": platform, "week": WEEK}, "attach")
    request = first["request"]
    publish = add(world, "prepare-week", {"week": WEEK, "platform": platform}, "publish", ["attach"], request)
    finish(world, first["task"], {"attached": [{"post": p, "image": "docs/design/results/x.png"} for p in attached], "refused": [], "text_only": []})
    finish(world, publish["task"], {})
    kids = {}
    for post in offered:
        key = week_document.child_key(post.split("/")[-1][:-3])
        kids[post] = add(world, "week-post", {"post": post, "platform": platform}, key, ["publish"], request)["task"]
    decision = add(world, "design-decision", {"week": WEEK}, "decision", ["publish"], request)["task"]
    return {"request": request, "decision": decision, "kids": kids}


def results(world):
    return (Path(world["path"]) / RESULTS).read_text(encoding="utf-8")


def keyed(world, request):
    ctx = ctx_of(world)
    return {t["key"]: t for t in ctx["store"].tasks_list(ctx["conn"], request) if t.get("parent_id") == request}


def test_ac_26_after_every_image_post_is_approved_the_results_read_the_decision(world):
    week = build_week(world)
    assert row(world, week["decision"])["state"] == "ready"
    out = ops_steps.run_step(world["path"], week["decision"], unattended=True)
    assert out["ok"] is True
    record = keyed(world, week["request"])["decision-record"]
    assert record["step_kind"] == "design-decision" and record["step_args"] == {"week": WEEK, "record": True} and record["state"] == "planned"
    assert sorted(record["depends_on"]) == sorted(week["kids"].values())
    assert results(world) == RESULTS_TEXT, "the flow form writes nothing"
    finish(world, week["kids"][POSTS[0]])
    assert row(world, record["id"])["state"] == "planned", "one of the two approvals is not enough"
    finish(world, week["kids"][POSTS[1]])
    assert row(world, record["id"])["state"] == "ready"
    out = ops_steps.run_step(world["path"], record["id"], unattended=True)
    assert out["ok"] is True
    assert results(world) == RESULTS_TEXT.replace("- Decision: pending", "- Decision: Ledger (approved per post, 2038-10-14)")
    assert [l for l in results(world).splitlines() if l.startswith("- Decision")] == ["- Decision: Ledger (approved per post, 2038-10-14)"]


def test_the_date_is_the_machines_local_date_of_the_engine_s_clock(world, monkeypatch):
    monkeypatch.setattr(ops_steps, "_now", lambda: "2038-10-15T01:00:00Z")      # 22:00 of the 14th at UTC-03:00
    week = build_week(world)
    ops_steps.run_step(world["path"], week["decision"], unattended=True)
    for task in week["kids"].values():
        finish(world, task)
    ops_steps.run_step(world["path"], keyed(world, week["request"])["decision-record"]["id"], unattended=True)
    assert "(approved per post, 2038-10-14)" in results(world)


def run_record(world, week):
    ops_steps.run_step(world["path"], week["decision"], unattended=True)
    record = keyed(world, week["request"])["decision-record"]["id"]
    for task in week["kids"].values():
        finish(world, task)
    return record, ops_steps.run_step(world["path"], record, unattended=True)


def test_the_decision_line_is_written_only_after_every_image_post_is_approved_and_only_from_pending(world):
    # not_approved: a record task built by hand on a dependency that is not a done week-post writes nothing
    week = build_week(world)
    other = add(world, "prepare-week", {"week": WEEK, "platform": "linkedin"}, "other-parent", [], week["request"])["task"]
    forged = add(world, "design-decision", {"week": WEEK, "record": True}, "forged", ["other-parent"], week["request"])["task"]
    finish(world, other, {})
    out = ops_steps.run_step(world["path"], forged, unattended=True)
    assert out["ok"] is False and out["code"] == "not_approved" and results(world) == RESULTS_TEXT
    # already_decided: another Decision line is not overwritten
    path = Path(world["path"]) / RESULTS
    path.write_text(RESULTS_TEXT.replace("pending", "Mono (approved per post, 2038-10-01)"), encoding="utf-8")
    before = results(world)
    _record, out = run_record(world, week)
    assert out["ok"] is True and results(world) == before
    path.write_text(RESULTS_TEXT, encoding="utf-8")
    # decision_line_missing and direction_unreadable
    for brief, text, code in ((BRIEF_TEXT, "# Results\n\n- Owner: design-execute\n", "decision_line_missing"),
                              (BRIEF_TEXT.replace("chosen: Ledger, round 2", "open: three directions"), RESULTS_TEXT, "direction_unreadable"),
                              (BRIEF_TEXT + "- Direction: chosen: Mono\n", RESULTS_TEXT, "direction_unreadable")):
        fresh = build_week(world)
        (Path(world["path"]) / BRIEF).write_text(brief, encoding="utf-8")
        path.write_text(text, encoding="utf-8")
        _record, out = run_record(world, fresh)
        assert out["ok"] is False and out["code"] == code, (code, out)
        assert results(world) == text


def test_the_pure_rules_of_the_decision_line():
    d = step_design_decision
    assert d.direction_of(BRIEF_TEXT) == "Ledger" and d.direction_of("- Direction: chosen: Dark Mode\n") == "Dark Mode"
    for bad in ("", "- Direction: open: three directions\n", BRIEF_TEXT + "- Direction: chosen: Other\n", "- Direction: chosen:  \n"):
        with pytest.raises(ValueError):
            d.direction_of(bad)
    line = "- Decision: Ledger (approved per post, 2038-10-14)"
    assert d.with_decision("a\n- Decision: pending\nb\n", "Ledger", "2038-10-14") == f"a\n{line}\nb\n"
    assert d.with_decision(f"a\n{line}\n", "Ledger", "2038-10-14") == f"a\n{line}\n"
    with pytest.raises(ValueError, match="decided"):
        d.with_decision("a\n- Decision: Mono (approved per post, 2038-10-01)\n", "Ledger", "2038-10-14")
    with pytest.raises(ValueError, match="decided"):
        d.with_decision("- Decision: pending\n- Decision: pending\n", "Ledger", "2038-10-14")
    with pytest.raises(ValueError, match="missing"):
        d.with_decision("a\n", "Ledger", "2038-10-14")
    kind = steps.kind_of("design-decision")
    assert kind.check({"week": WEEK, "record": True}) == {"week": WEEK, "record": True} and kind.check({"week": WEEK}) == {"week": WEEK}
    for bad in ({}, {"week": "2038-41"}, {"week": WEEK, "record": False}, {"week": WEEK, "extra": 1}, {"record": True}, {"week": "2038-W54"}):
        with pytest.raises(steps.StepFailure):
            kind.check(bad)
    assert kind.footprint({"week": WEEK}) == () and list(kind.footprint({"week": WEEK, "record": True})) == [RESULTS]


def test_no_image_post_and_a_post_that_was_not_offered_add_no_record_task(world):
    none = build_week(world, attached=[], offered=POSTS)
    out = ops_steps.run_step(world["path"], none["decision"], unattended=True)
    assert out["ok"] is True and "decision-record" not in keyed(world, none["request"])
    state = row(world, none["decision"])["step_state"]["steps"]["decide"]["result"]
    assert state == {"added": False, "why": "no_image_posts", "task": None, "posts": 0}
    skipped = build_week(world, attached=POSTS, offered=POSTS[:1])      # prepare-week refused the second post: it has no week-post task
    ops_steps.run_step(world["path"], skipped["decision"], unattended=True)
    assert "decision-record" not in keyed(world, skipped["request"])
    assert row(world, skipped["decision"])["step_state"]["steps"]["decide"]["result"] == {"added": False, "why": "not_offered", "task": None, "posts": 2}
    assert results(world) == RESULTS_TEXT


def test_the_service_adds_only_to_its_own_request_and_once(world):
    week = build_week(world)
    other = build_week(world)
    service = ctx_of(world) and ops_step_seams.services(ctx_of(world))["design_decision"]
    assert set(n for n in dir(service) if not n.startswith("_")) == {"add_record", "approved"}
    ctx = ctx_of(world)
    ctx["store"].step_task_move(ctx["conn"], week["decision"], state="running", by="code")
    first = service.add_record(week["decision"])
    assert first["added"] is True and first["why"] == "added" and first["posts"] == 2
    assert first["task"] == keyed(world, week["request"])["decision-record"]["id"]
    assert "decision-record" not in keyed(world, other["request"]), "the other request is untouched"
    again = service.add_record(week["decision"])
    assert again == {"added": False, "why": "present", "task": first["task"], "posts": 2}
    # refused: a caller that is not a running flow-form design-decision task
    for caller in (other["decision"], first["task"], week["kids"][POSTS[0]], 999999, True, None, "1"):
        with pytest.raises(ops_step_seams.StepServiceError) as e:
            service.add_record(caller)
        assert e.value.code == "refused", caller
    assert service.approved(first["task"]) is False, "the record task's dependencies are not done"
    assert service.approved(week["decision"]) is False, "the flow form is never approved"
    for task in week["kids"].values():
        finish(world, task)
    assert service.approved(first["task"]) is True and service.approved(999999) is False and service.approved(None) is False


def test_the_kind_names_agree_and_the_flow_file_has_no_record_arg():
    assert ops_step_decision.DECISION_KIND == step_design_decision.NAME == "design-decision"
    assert ops_step_decision.ATTACH_KIND == st.load("step_attach_image").KIND.name
    assert ops_step_decision.WEEK_CHILD_KIND == st.load("step_week_post").KIND.name
    assert ops_step_decision.RECORD_TASK == "decision-record"
