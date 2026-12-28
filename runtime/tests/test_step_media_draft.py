"""The draft of a new video in the step kind `media` (package VQ-P11-2; runtime/step_media.py, runtime/ops_draft.py, runtime/draft_set.py, runtime/ops_media_edit.py): the side step `draft`,
the stop `draft-review` where the render waits for the person's word, "render it" bound to the draft's hash and the inputs' hash, a change that sends the video back, the draft's deletion once the
render exists, and a video whose engine cannot draft: its engine calls, the render's argv and `render.json` are what they were (the step summary lists `draft-review`, waived). The renderer is the fake of media_kit (`draft_mode`); every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_step_media_draft.py
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

import pytest

import standin_tree as st
from media_kit import (FakeRefusal, flag, media, ops, ops_core, ops_steps, open_items, run_task, sha, step_media, steps, task_row, to_review, work_file,
                       world)  # noqa: F401  (world is a fixture)

draft_set = st.load("draft_set")
ops_draft = st.load("ops_draft")
ops_media_edit = st.load("ops_media_edit")

ONE = b"the draft of Aster Lane " + b"one"
TWO = b"the draft of Aster Lane " + b"two"


def draft_name(data=ONE) -> str:
    return f"draft-{sha(data)[:12]}.mp4"


def refused(call, *args, **kwargs) -> str:
    with pytest.raises(ops.OpsError) as caught:
        call(*args, **kwargs)
    return str(caught.value)


def answer_and_run(world, task, word="continue"):
    [item] = open_items(world, task)
    ops.answer(world["path"], item["id"], word, channel="terminal")
    return run_task(world, task)


def to_draft(world):
    """A video that waits at the draft: the review passed, the draft made, the question open."""
    world["engine"].draft_mode = "ok"
    task = to_review(world)
    out = answer_and_run(world, task)
    assert out["ok"] is True and out["stopped"] == "draft-review", out
    return task


def state_of(world, task) -> dict:
    return task_row(world, task)["step_state"]


def approve(world, task):
    shown = ops_draft.video_draft_approve(world["path"], task)
    return shown, ops_draft.video_draft_approve(world["path"], task, hash=shown["draft"]["sha256"], channel="terminal")


def test_the_kind_has_the_draft_as_a_side_step_and_the_stop_after_check_and_the_timeout_is_the_measured_one():
    kind = steps.kind_of("media")
    order = kind.order
    assert order.index("check") + 1 == order.index("draft") and order.index("draft") + 1 == order.index("draft-review") and order.index("draft-review") + 1 == order.index("render")
    assert "draft" in kind.side_steps and "draft-review" in kind.stops and "draft-review" in kind.stop_rules
    assert step_media.TIMEOUTS["draft"] == 900 + 300 + 120 and step_media.TIMEOUTS["draft"] < step_media.TIMEOUTS["render"]
    assert step_media.CLEANUP["draft"] == (step_media.DRAFT_PATTERN, step_media.DRAFT_JSON, step_media.DRAFT_APPROVED)
    assert step_media.DRAFT_PATTERN == media.DRAFT.pattern and (step_media.DRAFT_JSON, step_media.DRAFT_APPROVED) == media.DRAFT_FILES
    assert {step_media.DRAFT_JSON, step_media.DRAFT_APPROVED} <= media.WORK_NAMES and draft_set.NAME_PATTERN == media.DRAFT.pattern
    assert not step_media.RENDER_NAME.fullmatch(draft_name()) and not media.RENDER.fullmatch(draft_name())


def test_the_draft_is_asked_with_the_renders_inputs_and_no_cover_and_the_video_waits_for_the_person(world):
    task = to_draft(world)
    engine, folder = world["engine"], media.folder_of(world["data"], world["rid"])
    [draft] = engine.of("draft")
    assert [c["verb"] for c in engine.calls][-2:] == ["check", "draft"] and not engine.of("render")
    assert draft["cls"] == "renderer:video" and draft["timeout"] == 900 + 300 + 120
    assert draft["args"][:4] == ["--edl", os.path.join(folder, "edl.json"), "--beats", os.path.join(folder, "beats.json")]
    assert flag(draft["args"], "--in") == os.path.join(folder, "raw.mp4") and flag(draft["args"], "--out") == folder
    assert flag(draft["args"], "--platform-file").endswith(os.path.join("platforms", "instagram.json"))      # the platform file goes in, so a draft refuses what the render would
    assert flag(draft["args"], "--vocabulary").endswith(os.path.join("shared", "references", "video-presets.json"))
    assert not any("cover" in a for a in draft["args"])
    state = state_of(world, task)
    assert state["steps"]["draft"]["status"] == "done" and state["steps"]["draft"]["result"] == {
        "name": draft_name(), "sha256": sha(ONE), "size": len(ONE), "inputs_sha256": state["steps"]["draft"]["result"]["inputs_sha256"]}
    assert state["steps"]["draft-review"]["status"] == "waiting" and task_row(world, task)["state"] == "waiting"
    record = json.loads(work_file(world, "draft.json").read_text())
    assert draft_set.check_record(record) and record["name"] == draft_name() and record["sha256"] == sha(ONE) and record["platform_checked"] is True
    assert record["inputs"]["edl"] == sha(work_file(world, "edl.json").read_bytes()) and record["inputs"]["beats"] == sha(work_file(world, "beats.json").read_bytes())
    assert work_file(world, draft_name()).read_bytes() == ONE
    [item] = open_items(world, task)
    assert item["kind"] == "question" and item["title"] == "Look at the draft" and item["payload"]["draft_sha256"] == sha(ONE)
    assert item["payload"]["step"] == {"kind": "media", "step": "draft-review"} and "words were transcribed" not in item["body"]


def test_an_engine_that_cannot_draft_skips_the_draft_and_the_render_calls_and_records_are_what_they_were(world):
    task = to_review(world)
    out = answer_and_run(world, task)
    assert out["ok"] is True and out["stopped"] == "deliver", out      # no wait: the render starts as today
    state = state_of(world, task)
    assert state["steps"]["draft"] == {"status": "skipped", "at": state["steps"]["draft"]["at"], "result": {"code": "draft_unsupported", "field": "draft"}}
    assert state["steps"]["draft-review"]["status"] == "done" and state["steps"]["draft-review"]["result"] == {"waived": True}
    engine, folder = world["engine"], media.folder_of(world["data"], world["rid"])
    assert [c["verb"] for c in engine.calls if c["verb"] != "draft"][6:] == ["base", "align", "check", "render", "cover", "verify", "scan"]
    [render] = engine.of("render")
    assert render["args"] == ["--edl", os.path.join(folder, "edl.json"), "--beats", os.path.join(folder, "beats.json"), "--in", os.path.join(folder, "raw.mp4"), "--out", folder,
                              "--platform-file", flag(render["args"], "--platform-file"), "--vocabulary", flag(render["args"], "--vocabulary")]
    digest = sha(b"the rendered video of Aster Lane " + b"one")
    assert json.loads(work_file(world, "render.json").read_text()) == {
        "name": f"render-{digest[:12]}.mp4", "sha256": digest, "size": len(b"the rendered video of Aster Lane one"), "duration_ms": 8000,
        "blocks": [{"id": k, "sha256": v} for k, v in sorted({"oh:caption": "a" * 64, "oh:keyword": "b" * 64}.items())], "blocks_sha256": "c" * 64}
    assert sorted(p.name for p in work_file(world, "x").parent.glob("draft*")) == []
    summary = steps.summary(steps.kind_of("media"), state)      # what is the same: the engine calls, the render's argv and `render.json`; what is not: the step summary lists `draft-review`, waived
    assert summary["draft-review"] == "done" and {k: v for k, v in summary.items() if v != "done"} == {"deliver": "waiting"}


@pytest.mark.parametrize("failure", [RuntimeError("the engine fell over"), FakeRefusal("refused", ""), FakeRefusal("engine_failed"), FakeRefusal("not_configured")])
def test_a_draft_that_fails_is_skipped_and_the_render_starts_with_no_wait(world, failure):
    world["engine"].draft_mode = "ok"
    world["engine"].fail["draft"] = failure
    task = to_review(world)
    out = answer_and_run(world, task)
    assert out["ok"] is True and out["stopped"] == "deliver", out
    state = state_of(world, task)
    assert state["steps"]["draft"]["status"] == "skipped" and state["steps"]["draft"]["result"]["code"] in ("engine_failed", "engine_refused", "not_configured")
    assert state["steps"]["draft-review"]["result"] == {"waived": True} and world["engine"].of("render")


@pytest.mark.parametrize("change", [{"profile": "render"}, {"platform_checked": False}, {"verified": False}, {"bytes": 0}, {"file": "render-" + sha(ONE)[:12] + ".mp4"},
                                    {"sha256": "f" * 64}, {"file": "draft-000000000000.mp4"}, {"output": {}, "out_seconds": 0}, {"path": "/somewhere/render-" + sha(ONE)[:12] + ".mp4"}])
def test_a_draft_answer_that_is_not_the_closed_shape_is_skipped_and_never_waits(world, monkeypatch, change):
    engine = world["engine"]
    real = engine._draft
    monkeypatch.setattr(engine, "_draft", lambda a: {**real(a), **change})
    engine.draft_mode = "ok"
    task = to_review(world)
    out = answer_and_run(world, task)
    assert out["ok"] is True and out["stopped"] == "deliver", out
    assert state_of(world, task)["steps"]["draft"]["status"] == "skipped" and not work_file(world, "draft.json").exists()


def test_a_draft_file_that_is_not_the_one_named_is_skipped(world, monkeypatch):
    engine = world["engine"]
    real = engine._draft

    def lying(a):
        done = real(a)
        Path(done["path"]).chmod(0o600)
        Path(done["path"]).write_bytes(b"another file")      # the store holds bytes that do not hash to the answer's sha256
        return done
    monkeypatch.setattr(engine, "_draft", lying)
    engine.draft_mode = "ok"
    task = to_review(world)
    out = answer_and_run(world, task)
    assert out["stopped"] == "deliver" and state_of(world, task)["steps"]["draft"]["result"]["code"] == "draft_differs"


def test_a_bare_continue_is_the_word_on_the_draft_the_question_names_and_the_render_starts(world):
    task = to_draft(world)
    engine = world["engine"]
    [item] = open_items(world, task)
    assert item["payload"]["draft_sha256"] == sha(ONE) and item["payload"]["inputs_sha256"] == json.loads(work_file(world, "draft.json").read_text())["inputs_sha256"]
    assert item["body"].endswith(step_media.DRAFT_VERDICT_LINE) and steps.VERDICT_LINE not in item["body"]
    assert not work_file(world, "draft-approved.json").exists()
    out = answer_and_run(world, task)      # a `continue` from the terminal, the Inbox or a card: no earlier call of `video-draft-approve`
    assert out["ok"] is True and out["stopped"] == "deliver" and len(engine.of("render")) == 1, out
    assert state_of(world, task)["steps"]["draft-review"]["status"] == "done"


def test_a_continue_is_bound_to_the_draft_the_question_names_not_to_the_one_that_is_there_now(world):
    task = to_draft(world)
    ctx = ops_core.context(world["path"])
    [item] = open_items(world, task)
    record = json.loads(work_file(world, "draft.json").read_text())
    other = dict(record, sha256=sha(TWO), name=draft_name(TWO))      # a newer draft replaced the one the question names
    work_file(world, "draft.json").write_text(json.dumps(other))
    work_file(world, draft_name(TWO)).write_bytes(TWO)
    ops.answer(world["path"], item["id"], "continue", channel="terminal")
    out = run_task(world, task)
    assert out["ok"] is True and out["stopped"] == "draft-review" and not world["engine"].of("render"), out      # not a failure: the video went back and a new draft is asked about
    assert not work_file(world, "draft-approved.json").exists() or json.loads(work_file(world, "draft-approved.json").read_text())["draft_sha256"] != sha(TWO)
    assert len(world["engine"].of("draft")) == 2


def test_a_continue_after_an_input_changed_restarts_and_never_fails(world):
    task = to_draft(world)
    transcript = work_file(world, "transcript.edited.json")
    transcript.write_text(transcript.read_text() + " ")      # the words moved after the draft was drawn
    world["engine"].salt = b"two"
    out = answer_and_run(world, task)
    assert out["ok"] is True and out["stopped"] == "draft-review" and not world["engine"].of("render"), out
    assert len(world["engine"].of("draft")) == 2 and state_of(world, task)["failure"] is None


def test_a_word_given_before_the_words_changed_does_not_render_the_old_edit(world):
    task = to_draft(world)
    approve(world, task)
    transcript = work_file(world, "transcript.edited.json")
    transcript.write_text(transcript.read_text() + " ")      # changed after the approval, before the continue
    world["engine"].salt = b"two"
    out = answer_and_run(world, task)
    assert out["ok"] is True and out["stopped"] == "draft-review" and not world["engine"].of("render"), out
    assert not work_file(world, "draft-approved.json").exists()


def test_the_inputs_of_a_draft_name_the_transcript_the_review_the_vocabulary_and_the_platform_file(world):
    to_draft(world)
    inputs = json.loads(work_file(world, "draft.json").read_text())["inputs"]
    for key, name in (("transcript", "transcript.edited.json"), ("review", "review.json")):
        assert inputs[key] == (sha(work_file(world, name).read_bytes()) if work_file(world, name).exists() else None)
    assert len(inputs["vocabulary"]) == 64 and len(inputs["platform"]) == 64
    assert {"transcript", "review", "vocabulary", "platform"} <= set(draft_set.INPUT_KEYS) and "image" not in draft_set.INPUT_KEYS      # the renderer's answer to `draft` carries no image id


def test_a_draft_record_that_is_gone_at_the_stop_restarts_and_a_lost_one_at_the_render_restarts_too(world, monkeypatch):
    task = to_draft(world)
    work_file(world, "draft.json").unlink()
    world["engine"].salt = b"two"
    out = answer_and_run(world, task)      # at the stop
    assert out["ok"] is True and out["stopped"] == "draft-review" and not world["engine"].of("render"), out
    assert json.loads(work_file(world, "draft.json").read_text())["sha256"] == sha(TWO)
    assert steps.kind_of("media").restarts == {("render", "draft_missing"): "remap", ("render", "draft_changed"): "remap", ("render", "draft_not_approved"): "remap"}
    monkeypatch.setattr(step_media, "_draft_ready", lambda ctx, state, found: None)      # a stop that let the answer pass, and a record that is gone before the render
    kind = steps.kind_of("media")
    monkeypatch.setitem(kind.stop_rules, "draft-review", steps.StopRule(due=step_media._draft_review_due, back=("remap", step_media.DRAFT_BACK), ready=step_media._draft_ready))
    work_file(world, "draft.json").unlink()
    world["engine"].salt = b"three"
    out = answer_and_run(world, task)
    assert out["ok"] is True and out["stopped"] == "draft-review" and not world["engine"].of("render"), out      # the render's check restarted the video; nothing failed
    assert len(world["engine"].of("draft")) == 3


def test_the_question_of_a_void_draft_is_answered_before_its_files_go_and_a_crash_between_leaves_a_video_that_makes_a_new_draft(world, monkeypatch):
    task = to_draft(world)
    [item] = open_items(world, task)
    transcript = work_file(world, "transcript.edited.json")
    transcript.write_text(transcript.read_text() + " ")
    seen = []

    def crash(*a, **k):
        ctx = ops_core.context(world["path"])
        seen.append(ctx["store"].pending_get(ctx["conn"], item["id"])["resolution"])      # the question is already answered when the files are touched
        raise RuntimeError("the machine went down")
    with monkeypatch.context() as patched:
        patched.setattr(media, "remove_work", crash)
        with pytest.raises(RuntimeError):
            ops_draft.video_draft_approve(world["path"], task, hash=sha(ONE), channel="terminal")
    assert seen == ["answered"] and work_file(world, "draft.json").exists()      # the files stayed
    world["engine"].salt = b"two"
    out = run_task(world, task)
    assert out["ok"] is True and out["stopped"] == "draft-review" and len(world["engine"].of("draft")) == 2, out


def test_a_lost_record_seen_by_the_approval_answers_the_question_so_the_next_run_makes_a_new_draft(world):
    task = to_draft(world)
    work_file(world, "draft.json").unlink()
    assert "draft_missing" in refused(ops_draft.video_draft_approve, world["path"], task, hash=sha(ONE), channel="terminal")
    assert not open_items(world, task)
    world["engine"].salt = b"two"
    out = run_task(world, task)
    assert out["ok"] is True and out["stopped"] == "draft-review", out


def test_render_it_approves_this_draft_by_its_hash_and_the_render_starts_and_deletes_the_draft(world):
    task = to_draft(world)
    shown = ops_draft.video_draft_approve(world["path"], task)
    assert shown["needed"] is True and shown["approved"] is False and shown["draft"] == {"name": draft_name(), "sha256": sha(ONE), "size": len(ONE), "seconds": 8.0}
    assert not work_file(world, "draft-approved.json").exists()
    done = ops_draft.video_draft_approve(world["path"], task, hash=sha(ONE), channel="terminal")
    assert done["approved"] is True and done["sha256"] == sha(ONE) and ops_draft.video_draft_approve(world["path"], task)["approved"] is True
    approval = json.loads(work_file(world, "draft-approved.json").read_text())
    record = json.loads(work_file(world, "draft.json").read_text())
    assert approval["draft_sha256"] == sha(ONE) and approval["inputs_sha256"] == record["inputs_sha256"] and approval["task"] == task and approval["at"]
    assert not world["engine"].of("render") and task_row(world, task)["state"] == "waiting"      # approving is not continuing
    out = answer_and_run(world, task)
    assert out["ok"] is True and out["stopped"] == "deliver", out
    assert len(world["engine"].of("render")) == 1 and state_of(world, task)["steps"]["draft-review"]["status"] == "done"
    folder = work_file(world, "x").parent
    assert sorted(p.name for p in folder.glob("draft*")) == [] and sorted(p.name for p in folder.glob("render-*.mp4")) != []      # the final render exists, so the draft, its record and the word on it are gone


def test_a_hash_that_is_not_the_drafts_is_refused_and_a_renders_hash_is_one_of_them(world):
    task = to_draft(world)
    for bad in ("0" * 64, sha(b"the rendered video of Aster Lane one"), "nothex", sha(ONE).upper(), sha(ONE)[:12]):
        assert refused(ops_draft.video_draft_approve, world["path"], task, hash=bad, channel="terminal"), bad
    assert "stale_hash" in refused(ops_draft.video_draft_approve, world["path"], task, hash="0" * 64, channel="terminal")
    assert not work_file(world, "draft-approved.json").exists()
    assert refused(ops_draft.video_draft_approve, world["path"], 999)


def test_an_input_changed_since_the_draft_refuses_the_word_voids_the_draft_and_a_new_one_is_made(world):
    task = to_draft(world)
    beats = work_file(world, "beats.json")
    beats.write_text(beats.read_text() + " ")      # the beats are not the ones the draft was drawn from
    text = refused(ops_draft.video_draft_approve, world["path"], task, hash=sha(ONE), channel="terminal")
    assert "draft_changed" in text and not work_file(world, "draft-approved.json").exists()
    assert not work_file(world, draft_name()).exists() and not work_file(world, "draft.json").exists()      # the old draft is void and gone
    assert task_row(world, task)["state"] == "ready" and not open_items(world, task)
    world["engine"].salt = b"two"
    out = run_task(world, task)
    assert out["ok"] is True and out["stopped"] == "draft-review", out
    assert len(world["engine"].of("draft")) == 2 and not world["engine"].of("render")
    assert work_file(world, draft_name(TWO)).exists() and json.loads(work_file(world, "draft.json").read_text())["sha256"] == sha(TWO)
    assert sorted(p.name for p in work_file(world, "x").parent.glob("draft-*.mp4")) == [draft_name(TWO)]


def test_a_changed_approval_of_the_sounds_or_the_media_set_is_a_changed_input(world):
    task = to_draft(world)
    media.write_work(world["data"], world["rid"], "audio-approved.json", b'{"hash": "x"}\n')      # an approval of sounds that appeared after the draft
    assert "draft_changed" in refused(ops_draft.video_draft_approve, world["path"], task, hash=sha(ONE), channel="terminal")


def test_a_change_of_the_captions_sends_the_video_back_deletes_the_old_draft_and_makes_a_new_one(world):
    task = to_draft(world)
    ctx = ops_core.context(world["path"])
    seen = ops_media_edit.view(ctx, task)
    assert seen["mode"] == "draft" and seen["draft"] == {"name": draft_name(), "sha256": sha(ONE), "size": len(ONE), "seconds": 8.0, "approved": False}
    approve(world, task)
    assert ops_media_edit.view(ctx, task)["draft"]["approved"] is True
    word = seen["view"]["words"][1]
    done = ops_media_edit.edit(ctx, task, seen["view"]["revision"], [{"op": "edit", "index": word["index"], "text": "Maple"}])
    assert done["mode"] == "draft" and done["answered"] is not None
    assert not work_file(world, draft_name()).exists() and not work_file(world, "draft.json").exists() and not work_file(world, "draft-approved.json").exists()
    assert task_row(world, task)["state"] == "ready"
    world["engine"].salt = b"two"
    out = run_task(world, task)
    assert out["ok"] is True and out["stopped"] == "draft-review", out
    assert len(world["engine"].of("base")) == 3 and len(world["engine"].of("draft")) == 2 and not world["engine"].of("render")      # back to `remap`: the edit list is made again
    assert json.loads(work_file(world, "draft.json").read_text())["sha256"] == sha(TWO)
    assert ops_media_edit.view(ctx, task)["draft"]["approved"] is False      # the word on the old draft is not a word on the new one


def test_the_draft_is_not_shown_where_no_edit_is_taken_and_not_after_the_render(world):
    task = to_draft(world)
    ctx = ops_core.context(world["path"])
    approve(world, task)
    answer_and_run(world, task)
    assert ops_media_edit.view(ctx, task)["draft"] is None and ops_media_edit.view(ctx, task)["mode"] == "gate"


def test_a_draft_after_a_redo_from_the_gate_is_made_again(world):
    task = to_draft(world)
    approve(world, task)
    answer_and_run(world, task)
    ctx = ops_core.context(world["path"])
    seen = ops_media_edit.view(ctx, task)
    word = seen["view"]["words"][1]
    world["engine"].salt = b"two"
    done = ops_media_edit.edit(ctx, task, seen["view"]["revision"], [{"op": "edit", "index": word["index"], "text": "Maple"}])
    assert done["mode"] == "gate"
    out = run_task(world, task)
    assert out["ok"] is True and out["stopped"] == "draft-review", out      # a change at the delivery gate shows the person a new draft before the new render
    assert len(world["engine"].of("draft")) == 2 and len(world["engine"].of("render")) == 1


def test_the_draft_is_served_to_the_page_while_the_video_waits_at_it_and_only_then(world):
    watch = st.load("ops_media_watch")
    task = to_draft(world)
    got = watch.video_watch(world["path"], task, channel="page")
    assert got == {"media_type": "video/mp4", "data": ONE}
    assert "page" in refused(watch.video_watch, world["path"], task, channel="messaging")
    with pytest.raises(ops.OpsError):
        watch.video_watch(world["path"], task, channel="terminal")
    p = work_file(world, draft_name())
    p.chmod(0o600)
    p.write_bytes(b"changed after it was shown")
    with pytest.raises(ops.OpsError):
        watch.video_watch(world["path"], task, channel="page")      # the file is not the one the step recorded
    p.write_bytes(ONE)
    approve(world, task)
    answer_and_run(world, task)
    shown = watch.video_watch(world["path"], task, channel="page")      # the render waits for its delivery: what is served now is the delivery's preview, which is the render, never the draft
    assert shown["data"] != ONE and shown["data"].startswith(b"the rendered video") and not list(work_file(world, "x").parent.glob("draft*"))


def test_the_media_store_deletes_a_draft_whose_render_exists_and_keeps_one_that_waits(world):
    task = to_draft(world)
    folder = work_file(world, "x").parent
    names = lambda: sorted(p.name for p in folder.iterdir() if p.name.startswith("draft"))      # noqa: E731
    before = names()
    assert before == sorted([draft_name(), "draft.json"])
    swept = media.purge(world["data"], now=time.time())
    assert names() == before and swept["stray"] == 0      # no render: the draft is kept, whatever the retention
    render = folder / f"render-{sha(b'x')[:12]}.mp4"
    render.write_bytes(b"x")
    swept = media.purge(world["data"], now=time.time())
    assert names() == [] and render.exists() and swept["stray"] >= 2      # a render exists: the draft, its record and the word on it go
    # a draft with its render in a folder that is removed whole needs no sweep
    record = media.load(world["data"], world["rid"])
    assert media.due(record, 10 ** 12) == "all"


def test_the_stores_names_and_the_removal_know_the_draft_kind(world):
    task = to_draft(world)
    assert media.read_work(world["data"], world["rid"], draft_name()) == ONE
    assert media.remove_work(world["data"], world["rid"], [media.DRAFT]) == 1 and not work_file(world, draft_name()).exists()
    with pytest.raises(media.MediaError):
        media.read_work(world["data"], world["rid"], "draft-ZZZ.mp4")
    assert task


# --- round 2 of the review (VQ-P11-2): who may give the word, the crash after the render, a read, the edit's order ---------------------------------------------


ops_actor = st.load("ops_actor")


@pytest.mark.parametrize("channel", ["terminal", "page"])
def test_a_continue_from_the_terminal_or_the_page_on_this_computer_is_the_word_and_the_render_starts(world, channel):
    task = to_draft(world)
    [item] = open_items(world, task)
    ops.answer(world["path"], item["id"], "continue", channel=channel)
    out = run_task(world, task)
    assert out["ok"] is True and out["stopped"] == "deliver" and len(world["engine"].of("render")) == 1, out


@pytest.mark.parametrize("lan", [True, False])
def test_a_continue_from_the_page_over_the_network_or_from_the_mcp_mode_is_not_the_word_and_the_stop_asks_again(world, lan):
    task = to_draft(world)
    [item] = open_items(world, task)
    if lan:
        with ops_actor.on_lan():
            ops.answer(world["path"], item["id"], "continue", channel="page")
    else:
        ops.answer(world["path"], item["id"], "continue", channel="mcp")
    out = run_task(world, task)
    assert out["ok"] is True and out["stopped"] == "draft-review" and not world["engine"].of("render"), out      # asked again, never failed
    [again] = open_items(world, task)
    assert again["id"] != item["id"] and again["body"].startswith(step_media.DRAFT_ON_PAGE_LINE + "\n\n") and again["body"].endswith(step_media.DRAFT_VERDICT_LINE)
    assert again["payload"]["draft_sha256"] == sha(ONE) and not work_file(world, "draft-approved.json").exists() and state_of(world, task)["failure"] is None
    ops.answer(world["path"], again["id"], "continue", channel="terminal")      # the word from where the draft can be seen is the word
    out = run_task(world, task)
    assert out["ok"] is True and out["stopped"] == "deliver" and len(world["engine"].of("render")) == 1, out


class Died(BaseException):
    """The process is gone: nothing in the run catches it."""


def test_a_crash_after_the_render_and_before_its_state_is_saved_does_not_redo_the_edit_nor_ask_again(world, monkeypatch):
    task = to_draft(world)
    [item] = open_items(world, task)
    ops.answer(world["path"], item["id"], "continue", channel="terminal")
    real = steps._execute

    def dies_after_the_render(ctx, kind, state, name):
        outcome = real(ctx, kind, state, name)
        if name == "render":
            raise Died("the machine went down before the render's step was saved")
        return outcome
    with monkeypatch.context() as patched:
        patched.setattr(steps, "_execute", dies_after_the_render)
        with pytest.raises(Died):
            run_task(world, task)
    folder = work_file(world, "x").parent
    assert len(world["engine"].of("render")) == 1 and sorted(p.name for p in folder.glob("render-*.mp4")) != [] and work_file(world, "render.json").exists()
    assert work_file(world, draft_name()).exists() and work_file(world, "draft.json").exists() and work_file(world, "draft-approved.json").exists(), "the draft stays until the render's step is saved"
    ctx = ops_core.context(world["path"])
    ctx["store"].task_fail_orphans(ctx["conn"], [task], [], "the process died")      # what the next start does for a task whose process is gone
    out = run_task(world, task)      # the resume
    assert out["ok"] is True and out["stopped"] == "deliver", out
    assert len(world["engine"].of("draft")) == 1, "no second draft"      # the render itself ran again (the same file: it is named by its hash); the edit was not made over
    assert [i["payload"]["step"]["step"] for i in open_items(world, task)] == ["deliver"], "no new question about a draft"
    assert len(sorted(folder.glob("render-*.mp4"))) == 1 and json.loads(work_file(world, "render.json").read_text())["sha256"]
    assert sorted(p.name for p in folder.glob("draft*")) == [], "the draft goes once the render's step is saved"


def test_a_read_of_a_lost_record_answers_that_there_is_no_draft_and_changes_nothing(world):
    task = to_draft(world)
    work_file(world, "draft.json").unlink()
    [item] = open_items(world, task)
    before = sorted(p.name for p in work_file(world, "x").parent.iterdir())
    assert "draft_missing" in refused(ops_draft.video_draft_approve, world["path"], task)
    assert [i["id"] for i in open_items(world, task)] == [item["id"]], "the question stays open"
    assert sorted(p.name for p in work_file(world, "x").parent.iterdir()) == before, "no file was removed"


def test_the_edit_answers_the_question_of_the_draft_before_it_writes_a_word_of_the_captions(world, monkeypatch):
    task = to_draft(world)
    ctx = ops_core.context(world["path"])
    seen = ops_media_edit.view(ctx, task)
    names = ("transcript.edited.json", "review.json")
    before = {n: work_file(world, n).read_bytes() if work_file(world, n).exists() else None for n in names}
    waits = st.load("ops_waits")

    def fails(*args, **kwargs):
        raise RuntimeError("the answer could not be stored")
    with monkeypatch.context() as patched:
        patched.setattr(waits, "settled", fails)
        with pytest.raises(RuntimeError):
            ops_media_edit.edit(ctx, task, seen["view"]["revision"], [{"op": "edit", "index": seen["view"]["words"][1]["index"], "text": "Maple"}])
    assert {n: work_file(world, n).read_bytes() if work_file(world, n).exists() else None for n in names} == before, "no caption file changed while the question was not answered"
    assert work_file(world, draft_name()).exists(), "the draft stayed too"


# --- round 3 of the review: an answer typed on the page over the local network, and a pass of the retention after a crash ------------------------------------


def lan_say(world, text, lan):
    """One line through the service's `conversation` route, with the real operations layer: on the LAN socket (`lan`) or on the loopback one."""
    service = st.load("service")
    token, port, host = "t" * 40, 8123, ("192.168.1.20" if lan else "127.0.0.1")
    path = world["path"]
    svc = service.Service(ops, [{"id": service.project_id(path), "name": "p", "path": path}], token, port, lan_ip="192.168.1.20")
    body = json.dumps({"text": text}).encode("utf-8")
    sent = {"Host": f"{host}:{port}", "Origin": f"http://{host}:{port}", "Authorization": f"Bearer {token}", "Content-Type": "application/json", "Content-Length": str(len(body))}
    status, _, payload = service.handle(svc, "POST", f"/api/v1/projects/{service.project_id(path)}/conversation", sent, body, lan=lan)
    assert status == 202, payload      # a line is a job: it runs in its own thread, which is where the LAN mark must be carried
    number, deadline = json.loads(payload)["job"], time.monotonic() + 30
    while True:
        status, _, payload = service.handle(svc, "GET", f"/api/v1/jobs/{number}", {"Host": f"127.0.0.1:{port}", "Authorization": f"Bearer {token}"}, b"")
        job = json.loads(payload)
        if job["state"] != "running" or time.monotonic() > deadline:
            return job
        time.sleep(0.05)


@pytest.mark.parametrize("lan, rendered", [(True, False), (False, True)])
def test_a_typed_answer_on_the_page_counts_as_the_word_on_the_draft_only_on_this_computer(world, lan, rendered):
    task = to_draft(world)
    [item] = open_items(world, task)
    job = lan_say(world, f"/answer {item['id']} continue", lan)
    assert job["state"] == "done", job
    out = run_task(world, task)
    assert out["ok"] is True and (out["stopped"] == "deliver") is rendered and (len(world["engine"].of("render")) == 1) is rendered, out
    if not rendered:
        assert out["stopped"] == "draft-review" and open_items(world, task)[0]["id"] != item["id"], "the stop asks again"
        assert not work_file(world, "draft-approved.json").exists()


def test_a_line_from_the_page_over_the_network_is_not_queued_so_it_cannot_be_done_later_as_a_line_with_no_origin(world, monkeypatch):
    ops_say = st.load("ops_say")
    task = to_draft(world)
    monkeypatch.setattr(ops_say, "route_busy", lambda ctx: True)
    with ops_actor.on_lan():
        with pytest.raises(ops_core.OpsError):
            ops.say(world["path"], "please make a plan for a launch video next week", channel="page")
    ctx = ops_core.context(world["path"])
    assert not ops_say._queue_read(ctx, peek=True)
    ops.say(world["path"], "please make a plan for a launch video next week", channel="page")      # on this computer's page the line is queued as before
    assert len(ops_say._queue_read(ctx, peek=True)) == 1


def crash_after_the_render(world, monkeypatch):
    """A video that was answered `continue`, whose render ran and whose process died before the render's step was saved; the task ended as the next start ends it. Returns (task, folder)."""
    task = to_draft(world)
    [item] = open_items(world, task)
    ops.answer(world["path"], item["id"], "continue", channel="terminal")
    real = steps._execute

    def dies(ctx, kind, state, name):
        outcome = real(ctx, kind, state, name)
        if name == "render":
            raise Died("the machine went down before the render's step was saved")
        return outcome
    with monkeypatch.context() as patched:
        patched.setattr(steps, "_execute", dies)
        with pytest.raises(Died):
            run_task(world, task)
    ctx = ops_core.context(world["path"])
    ctx["store"].task_fail_orphans(ctx["conn"], [task], [], "the process died")
    return task, work_file(world, "x").parent


def test_a_pass_of_the_retention_between_the_crash_and_the_resume_spares_the_draft_of_a_render_not_yet_saved(world, monkeypatch):
    upkeep = st.load("upkeep")
    task, folder = crash_after_the_render(world, monkeypatch)
    done = upkeep.sweep_media(ops_core.context(world["path"]), now=time.time())
    assert work_file(world, draft_name()).exists() and work_file(world, "draft-approved.json").exists(), done
    out = run_task(world, task)
    assert out["ok"] is True and out["stopped"] == "deliver" and len(world["engine"].of("draft")) == 1, out
    assert [i["payload"]["step"]["step"] for i in open_items(world, task)] == ["deliver"]
    assert sorted(p.name for p in folder.glob("draft*")) == [], "the draft goes once the render's step is saved"
    again = upkeep.sweep_media(ops_core.context(world["path"]), now=time.time())      # a task whose render is saved: nothing more to spare
    assert again["stray"] == 0


def test_a_draft_that_is_gone_after_the_crash_does_not_redo_the_edit_when_the_render_names_the_same_inputs(world, monkeypatch):
    task, folder = crash_after_the_render(world, monkeypatch)
    assert json.loads(work_file(world, "render.json").read_text())["draft_inputs_sha256"] == json.loads(work_file(world, "draft.json").read_text())["inputs_sha256"]
    assert media._sweep_drafts(ops_core.context(world["path"])["cfg"]["data_dir"], folder.name) >= 3      # the retention's second hand, with no spare: the draft, its record and the word go
    out = run_task(world, task)
    assert out["ok"] is True and out["stopped"] == "deliver" and len(world["engine"].of("draft")) == 1, out
    assert [i["payload"]["step"]["step"] for i in open_items(world, task)] == ["deliver"]


def test_a_draft_that_is_gone_after_the_crash_with_an_input_changed_since_goes_back_to_the_start(world, monkeypatch):
    task, folder = crash_after_the_render(world, monkeypatch)
    media._sweep_drafts(ops_core.context(world["path"])["cfg"]["data_dir"], folder.name)
    transcript = work_file(world, "transcript.edited.json")
    transcript.write_text(transcript.read_text() + " ")      # the words moved: the render that is there is not this edit's
    world["engine"].salt = b"two"
    out = run_task(world, task)
    assert out["ok"] is True and out["stopped"] == "draft-review" and len(world["engine"].of("draft")) == 2, out


def test_a_line_from_the_page_over_the_network_refused_as_busy_ends_its_job_with_the_word_busy(world, monkeypatch):
    ops_say = st.load("ops_say")
    monkeypatch.setattr(ops_say, "route_busy", lambda ctx: True)
    job = lan_say(world, "please make a plan for a launch video next week", True)
    assert job["state"] == "failed" and job["error"]["error"] == "busy" and job["error"]["status"] == 409, job
    assert not ops_say._queue_read(ops_core.context(world["path"]), peek=True)
