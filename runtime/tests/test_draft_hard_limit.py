"""The hard limits of the draft of a video (package VQ-P11-2, principle 11): a draft is never a render. A `draft-` file where a render is expected is refused by the step and by the
delivery document; a draft's sha256 given as the hash of the delivery to approve is refused and nothing is executed; and the person's word on a draft is a record of its own that is
never the approval of the delivery, nor is the approval of a delivery a word on a draft. The fake renderer of media_kit; every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_draft_hard_limit.py
"""
from __future__ import annotations

import os
import re

import pytest

import standin_tree as st
from media_kit import media, ops, ops_core, ops_steps, open_items, run_task, sha, step_media, steps, task_row, to_review, work_file, world  # noqa: F401
from test_step_media_draft import ONE, answer_and_run, approve, draft_name, to_draft

deliver_document = st.load("deliver_document")
draft_set = st.load("draft_set")


def refused(call, *args, **kwargs) -> str:
    with pytest.raises(ops.OpsError) as caught:
        call(*args, **kwargs)
    return str(caught.value)


def test_the_two_names_are_disjoint_in_the_store_and_in_the_step():
    for name in (draft_name(), "draft-0123456789ab.mp4"):
        assert media.DRAFT.fullmatch(name) and not media.RENDER.fullmatch(name) and not step_media.RENDER_NAME.fullmatch(name)
    render = "render-0123456789ab.mp4"
    assert media.RENDER.fullmatch(render) and not media.DRAFT.fullmatch(render) and not draft_set.NAME.fullmatch(render)


def test_a_draft_named_file_where_the_render_is_expected_fails_the_step_and_writes_no_render_record(world):
    world["engine"].draft_mode = "ok"
    task = to_review(world)
    plain = world["engine"]._render

    def planted(a):
        done = plain(a)
        planted_name = "draft-" + done["sha256"][:12] + ".mp4"
        path = os.path.join(os.path.dirname(done["path"]), planted_name)
        os.rename(done["path"], path)
        return {**done, "path": path}
    world["engine"]._render = planted
    answer = answer_and_run(world, task)      # the review
    assert answer["stopped"] == "draft-review", answer
    approve(world, task)
    out = answer_and_run(world, task)
    assert out["ok"] is False and "render_missing" in str(out), out
    assert not os.path.exists(work_file(world, "render.json"))


def test_the_delivery_document_refuses_a_video_named_as_a_draft(world):
    world["engine"].draft_mode = "ok"
    task = to_draft(world)
    approve(world, task)
    assert answer_and_run(world, task)["stopped"] == "deliver"
    [gate] = open_items(world, task)
    ctx = ops_core.context(world["path"])
    from ops_step_seams import EffectFiles
    doc = EffectFiles(ctx["cfg"]).read(task, 0, gate["payload_sha256"])
    deliver_document.check(doc)
    for bad in (draft_name(), "draft-" + doc["video"]["sha256"][:12] + ".mp4"):
        forged = {**doc, "video": {**doc["video"], "name": bad}}
        with pytest.raises(ValueError):
            deliver_document.check(forged)


def test_the_hash_of_a_draft_is_not_the_hash_of_a_delivery_to_approve(world):
    world["engine"].draft_mode = "ok"
    task = to_draft(world)
    shown, _ = approve(world, task)
    draft_hash = shown["draft"]["sha256"]
    assert answer_and_run(world, task)["stopped"] == "deliver"
    [gate] = open_items(world, task)
    assert draft_hash != gate["payload_sha256"]
    for wrong in (draft_hash, sha(ONE), shown["draft"].get("inputs_sha256") or "0" * 64):
        assert refused(ops.approve, world["path"], gate["id"], wrong)
    [still] = open_items(world, task)
    assert still["id"] == gate["id"] and still.get("status") == "open", "nothing was approved or executed"
    assert task_row(world, task)["step_state"]["steps"]["deliver"]["status"] != "done"


def test_the_word_on_a_draft_is_never_the_approval_of_the_delivery_and_the_reverse(world):
    world["engine"].draft_mode = "ok"
    task = to_draft(world)
    state = task_row(world, task)["step_state"]
    assert state["steps"].get("deliver", {}).get("status") in (None, "pending", "waiting")
    shown, done = approve(world, task)
    assert done["approved"] is True
    assert answer_and_run(world, task)["stopped"] == "deliver", "the word on the draft only lets the render run; the delivery still asks"
    [gate] = open_items(world, task)
    assert gate["kind"] == "effect" and gate["status"] == "open"
    # the delivery's own approval, given to a draft's decision, is refused: a hash of a render approves no draft
    ops_draft = st.load("ops_draft")
    assert refused(ops_draft.video_draft_approve, world["path"], task, hash=gate["payload_sha256"], channel="terminal")


def test_a_draft_approval_record_never_reads_as_a_render_record():
    approval = draft_set.make_approval({"sha256": "a" * 64, "inputs_sha256": "b" * 64}, "2026-12-12T00:00:00+00:00", 3)
    assert set(approval) == {"draft_sha256", "inputs_sha256", "at", "task"} and not re.search(r"render", " ".join(approval))
    assert draft_set.approval_matches(approval, {"sha256": "a" * 64, "inputs_sha256": "b" * 64})
    assert not draft_set.approval_matches(approval, {"sha256": "c" * 64, "inputs_sha256": "b" * 64})
