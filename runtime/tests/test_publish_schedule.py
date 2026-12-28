"""Tests of the approval that schedules a post and of the job that publishes it at its slot (package PB18; runtime/effect_publish.py `execute`,
runtime/publish_schedule.py, runtime/publish_job.py, runtime/publish_notice.py, runtime/messaging_publish.py; decision docs/decisions/2026-12-09-pb18-
approval-schedules-the-job-publishes.md). The hard limit under test: what publishes is byte for byte the snapshot the person approved, and a changed file,
a missed slot or a refused check never publishes anything. Every refusal here has an assertion that the publisher was never called with `--confirmed`
and that the ledger holds nothing under the key.

The publisher and the scheduler are stand-ins (runtime/tests/standin_publisher.py and the one in test_publish_post.py); the job is the real file, run
in this process with its clock as an argument. No platform is called, no credential is real, every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_publish_schedule.py
"""
from __future__ import annotations

import ast
import contextlib
import datetime
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

import standin_tree as st
from test_publish_post import (CONTENT, cancel_calls, COMMENT, IMAGE, KEY, PNG, SLOT, SLOT_AT, TEXT, add, approve, calls, confirmed, content_file, effect_doc,  # noqa: F401
                               effect_publish, effects, fire, ledger, mode, notices, ops, ops_core, ops_step_effects, opened, pending_of, posts,
                               publish_job, publish_notice, publish_schedule, run_skill_job, run_task, scheduled_jobs, sha, task_state, world)

HOUR = datetime.timedelta(hours=1)


def job_of(world, key=KEY):
    [job] = [j for j in scheduled_jobs(world) if j["id"] == f"publish-{key}"]
    return job


def fire_at(world, when, key=KEY, runner=None):
    """The scheduler starts the job at `when` (the job's clock is its argument)."""
    job = job_of(world, key)
    return publish_job.main(job["argv"][2:], now=when, **({} if runner is None else {"runner": runner}))


def nothing_published(world):
    assert confirmed(world) == [] and posts(world) == [] and ledger(world) == {}, "the publisher was never told to publish, and its ledger holds nothing"


def snapshot_files(world, key=KEY):
    """The files the approval put in the snapshot folder: {name: path}."""
    cfg = ops_core.context(world["path"])["cfg"]
    [folder] = (Path(cfg["data_dir"]) / "publish-jobs" / key).iterdir()
    return {p.name: p for p in folder.iterdir()}


# --- AC-30: the approval schedules, the job publishes at the slot, the runtime is not needed -----------------------------------------------------------


def test_ac_30_the_approval_schedules_one_job_that_publishes_within_fifteen_minutes_of_the_slot_with_the_runtime_stopped(world):
    task, item = opened(world)
    done = approve(world, item)
    assert done["result"]["scheduled"] is True
    nothing_published(world)
    # from here the runtime does nothing: the job below is started by the scheduler alone, from what is in its command file
    listed = ops_core.project_config.resolver(str(world["tree"])).call("scheduler:job", "list", [], root=str(world["tree"]))
    [job] = listed["jobs"]
    assert job["id"] == f"publish-{KEY}" and job["at"] == SLOT and job["command"]["grace_minutes"] == publish_schedule.GRACE_MINUTES == 15
    assert fire_at(world, SLOT_AT + 15 * datetime.timedelta(minutes=1)) == 0      # 09:15 -03:00, the latest
    [taken] = posts(world)
    assert taken["key"] == KEY and taken["text"] == TEXT and taken["comment"] == COMMENT and taken["media_sha256"] == sha(PNG)
    assert ledger(world)[KEY]["status"] == "published" and len(confirmed(world)) == 1


def test_a_job_that_is_late_by_more_than_fifteen_minutes_publishes_nothing_and_is_recorded_missed(world):
    task, item = opened(world)
    approve(world, item)
    assert fire_at(world, SLOT_AT + datetime.timedelta(minutes=15, seconds=1)) == 1
    nothing_published(world)
    [notice] = notices(world)
    assert notice["status"] == "missed" and notice["code"] == "missed" and notice["post_url"] is None and notice["slot"] == SLOT


def test_a_job_that_fires_before_its_slot_publishes_nothing(world):
    task, item = opened(world)
    approve(world, item)
    assert fire_at(world, SLOT_AT - datetime.timedelta(minutes=2)) == 1
    nothing_published(world)
    [notice] = notices(world)
    assert notice["status"] == "failed" and notice["code"] == "too_early"
    assert fire_at(world, SLOT_AT - datetime.timedelta(seconds=30)) == 0, "a firing in the last minute before the slot is the scheduler's own early wake"
    assert len(posts(world)) == 1


# --- AC-31: an approval that arrives after its slot publishes nothing ----------------------------------------------------------------------------------


def test_ac_31_an_approval_after_the_slot_schedules_and_publishes_nothing_and_asks_the_question(world, monkeypatch):
    task, item = opened(world)
    monkeypatch.setattr(effect_publish, "now", lambda: SLOT_AT + 2 * HOUR)      # Tuesday 11:00 for a Tuesday 09:00 slot
    with pytest.raises(ops_core.OpsError) as late:
        approve(world, item)
    assert "Publish now, or at the next free slot of the week?" in str(late.value)
    nothing_published(world)
    assert scheduled_jobs(world) == [] and not (Path(ops_core.context(world["path"])["cfg"]["data_dir"]) / "publish-jobs").exists()
    ctx = ops_core.context(world["path"])
    old = ctx["store"].pending_get(ctx["conn"], item["id"])
    assert old["status"] == "resolved" and old["resolution"] == "answered" and "Publish now, or at the next free slot of the week?" in old["answer"]
    assert task_state(world, task) == "ready" and ctx["store"].approval_get(ctx["conn"], 1)["status"] == "revoked"
    with pytest.raises(ops_core.OpsError):      # the old decision is closed: approving it again publishes nothing either
        approve(world, item)
    nothing_published(world)


def test_a_slot_nearer_than_two_minutes_is_late_too_and_the_post_goes_out_only_after_the_person_changes_the_slot(world, monkeypatch):
    task, item = opened(world)
    monkeypatch.setattr(effect_publish, "now", lambda: SLOT_AT - datetime.timedelta(seconds=119))
    with pytest.raises(ops_core.OpsError):
        approve(world, item)
    nothing_published(world)
    monkeypatch.setattr(effect_publish, "now", lambda: SLOT_AT - datetime.timedelta(seconds=121))
    new_slot = "2027-10-12T09:00:00-03:00"      # the person's answer: the next free slot, written into the content file
    (Path(world["path"]) / CONTENT).write_text(content_file(slot=new_slot), encoding="utf-8")
    task2, item2 = opened(world)
    assert approve(world, item2)["result"]["at"] == new_slot
    nothing_published(world)
    assert fire_at(world, SLOT_AT + datetime.timedelta(days=1)) == 0 and len(posts(world)) == 1


@pytest.mark.parametrize("slot", ["garbage", "2027-10-11T09:00", ""])
def test_a_slot_that_cannot_be_read_is_late_and_nothing_is_scheduled(slot):
    assert publish_schedule.is_late(slot, SLOT_AT) is True


# --- AC-36: one ledger for the step and the job ---------------------------------------------------------------------------------------------------


def test_ac_36_the_publish_step_run_again_after_the_job_answers_already_published(world):
    task, item = opened(world)
    approve(world, item)
    assert fire(world) == 0 and len(posts(world)) == 1
    again = add(world)
    out = run_task(world, again)
    assert out["ok"] is False and out["code"] == "already_published"
    ctx = ops_core.context(world["path"])
    assert ctx["store"].pending_list(ctx["conn"], "open", again) == [] and len(posts(world)) == 1
    run = run_skill_job(world)      # the publishing skill's own job reads the same ledger
    assert json.loads(run.stdout)["replayed"] is True and len(posts(world)) == 1


# --- AC-37 and EDGE-5: the image, checked at scheduling and again when the job fires ----------------------------------------------------------------


def test_ac_37_an_image_replaced_after_scheduling_is_a_mismatch_at_the_slot_and_nothing_is_published(world):
    task, item = opened(world)
    doc = effect_doc(world, task)
    assert approve(world, item)["result"]["scheduled"] is True      # match at scheduling: the file in the project is the document's image.sha256
    command = job_of(world)["command"]["argv"]
    assert command[command.index("--image-sha256") + 1] == doc["image"]["sha256"] and command[command.index("--image-source") + 1] == IMAGE
    (Path(world["path"]) / IMAGE).write_bytes(PNG + b" and a changed pixel")      # replaced in the project before the slot
    assert fire(world) == 1
    nothing_published(world)
    [notice] = notices(world)
    assert notice["status"] == "failed" and notice["code"] == "snapshot_changed" and notice["post_url"] is None


def test_an_image_that_became_a_link_or_vanished_before_the_slot_publishes_nothing(world):
    task, item = opened(world)
    approve(world, item)
    (Path(world["path"]) / IMAGE).unlink()
    assert fire(world) == 1
    nothing_published(world)
    (Path(world["path"]) / IMAGE).symlink_to(Path(world["path"]) / "AGENTS.md")
    assert notices(world)[-1]["code"] == "snapshot_changed"


def test_an_image_replaced_between_the_rebuild_and_the_scheduling_is_stale_and_nothing_is_scheduled(world, monkeypatch):
    task, item = opened(world)
    real = effect_publish.caller

    def swapping(cfg_, root):
        call = real(cfg_, root)

        class Swapping:
            def __getattr__(self, name):
                return getattr(call, name)

            def __call__(self, verb, args):
                answer = call(verb, args)
                if "--dry-run" in args and "--media" in args:      # after the post was built and compared, before the snapshot is made
                    (Path(world["path"]) / IMAGE).write_bytes(PNG + b" swapped in the last moment")
                return answer
        return Swapping()
    monkeypatch.setattr(effect_publish, "caller", swapping)
    with pytest.raises(ops_core.OpsError) as stopped:
        approve(world, item)
    assert "the image in the project is not the one whose sha256 the post states" in str(stopped.value) and "starts over" in str(stopped.value)
    nothing_published(world)
    assert scheduled_jobs(world) == []


@pytest.mark.parametrize("which", ["post.txt", "comment.txt", "image.png"])
def test_a_snapshot_file_changed_after_scheduling_is_refused_by_the_job_whatever_the_scheduler_did(world, which):
    """The scheduler hashes its copy too; this is the job's own check against the hashes of the approved document, which it is given as arguments."""
    task, item = opened(world)
    approve(world, item)
    path = snapshot_files(world)[which]
    path.write_bytes(path.read_bytes() + b" tampered")
    assert fire(world) == 1
    nothing_published(world)
    [notice] = notices(world)
    assert notice["code"] == "snapshot_changed" and notice["status"] == "failed"


def test_the_snapshot_holds_the_approved_bytes_in_a_private_folder_and_the_job_names_their_hashes(world):
    task, item = opened(world)
    doc = effect_doc(world, task)
    approve(world, item)
    files = snapshot_files(world)
    assert files["post.txt"].read_bytes().decode() == doc["text"] and files["comment.txt"].read_bytes().decode() == doc["comment"]
    assert sha(files["image.png"].read_bytes()) == doc["image"]["sha256"]
    assert oct(files["post.txt"].stat().st_mode & 0o777) == "0o600" and oct(files["post.txt"].parent.stat().st_mode & 0o777) == "0o700"
    argv = job_of(world)["command"]["argv"]
    for flag, value in (("--text-sha256", doc["text_sha256"]), ("--comment-sha256", doc["comment_sha256"]), ("--approved-sha256", item["payload_sha256"]),
                        ("--slot", SLOT), ("--key", KEY), ("--ledger", doc["ledger"])):
        assert argv[argv.index(flag) + 1] == value, flag
    command = job_of(world)["command"]
    assert command["grace_minutes"] == 15 and str(files["post.txt"]) in command["snapshot"] and doc["ledger"] in command["outputs"]
    assert str(Path(world["tree"]) / "runtime" / "publish_job.py") in command["snapshot"]


# --- AC-14 and the refusals of the publisher at the slot ---------------------------------------------------------------------------------------


def test_ac_14_a_token_that_is_not_ready_at_the_slot_publishes_nothing_and_the_notice_says_not_configured(world):
    task, item = opened(world)
    approve(world, item)
    mode(world, check={"ready": False})
    assert fire(world) == 1
    nothing_published(world)
    [notice] = notices(world)
    assert notice["status"] == "failed" and notice["code"] == "not_configured" and notice["key"] == KEY


@pytest.mark.parametrize("answer", [{"check": {"ready": True, "token_expires_at": "2020-01-01T00:00:00Z"}}, {"check_exit": 3}, {"check": {"nothing": 1}}])
def test_a_token_that_expired_or_a_check_that_fails_at_the_slot_publishes_nothing(world, answer):
    task, item = opened(world)
    approve(world, item)
    mode(world, **answer)
    assert fire(world) == 1
    nothing_published(world)
    assert notices(world)[0]["code"] == "not_configured"


def test_a_key_the_ledger_already_holds_is_not_published_again_by_the_job(world):
    task, item = opened(world)
    approve(world, item)
    assert run_skill_job(world).returncode == 0 and len(posts(world)) == 1      # the skill's own job went first
    before = len(confirmed(world))
    assert fire(world) == 1
    assert len(confirmed(world)) == before and len(posts(world)) == 1, "the job made no confirmed call"
    assert notices(world)[0]["code"] == "already_published"


def test_a_key_left_pending_blocks_the_job(world):
    task, item = opened(world)
    approve(world, item)
    path = world["provider"] / "standin-ledger.json"
    path.write_text(json.dumps({"entries": {KEY: {"status": "pending", "digest": "x"}}}))
    assert fire(world) == 1
    assert confirmed(world) == [] and posts(world) == []
    assert notices(world)[0]["code"] == "outcome_unknown"


def test_a_publisher_that_cannot_be_asked_at_the_slot_publishes_nothing(world):
    task, item = opened(world)
    approve(world, item)

    class Down:
        def __init__(self):
            self.calls = []

        def __call__(self, cmd, timeout):
            self.calls.append(list(cmd))
            return 127, {}, "not found"
    down = Down()
    assert fire_at(world, SLOT_AT, runner=down) == 1
    assert not any("--confirmed" in c for c in down.calls)
    assert notices(world)[0]["code"] == "not_configured"


def test_a_failed_dry_run_publishes_nothing(world):
    task, item = opened(world)
    approve(world, item)
    seen = []

    def runner(cmd, timeout):
        seen.append(list(cmd))
        if "--check" in cmd:
            return 0, {"ready": True, "person_urn": "urn:li:person:standin"}, ""
        return 1, {}, "the provider failed"
    assert fire_at(world, SLOT_AT, runner=runner) == 1
    assert not any("--confirmed" in c for c in seen) and notices(world)[0]["code"] == "provider_failed"


def test_an_address_that_is_not_in_the_platforms_form_is_not_shown_but_the_post_is_still_recorded_published(world):
    task, item = opened(world)
    approve(world, item)

    def runner(cmd, timeout):
        if "--check" in cmd:
            return 0, {"ready": True, "person_urn": "urn:li:person:standin"}, ""
        if "--dry-run" in cmd:
            return 0, {"existing_status": None}, ""
        return 0, {"post_url": "https://evil.example/anything", "first_comment": {}}, ""
    assert fire_at(world, SLOT_AT, runner=runner) == 0
    [notice] = notices(world)
    assert notice["status"] == "published" and notice["post_url"] is None


# --- AC-10: three posts, approved on Monday, published on their own days ------------------------------------------------------------------------------


def test_ac_10_three_posts_approved_on_monday_are_published_on_their_slots_days_each_once_under_its_key(world, monkeypatch):
    days = [("2027-10-12", "tue"), ("2027-10-13", "wed"), ("2027-10-14", "thu")]
    keys = []
    for day, name in days:
        key = f"{day}-{name}-post"
        keys.append(key)
        (Path(world["path"]) / "docs" / "marketing" / "content" / f"{key}.md").write_text(content_file(slot=f"{day}T09:00:00-03:00"), encoding="utf-8")
    monday = datetime.datetime(2027, 10, 11, 8, 0, tzinfo=datetime.timezone(datetime.timedelta(hours=-3)))
    monkeypatch.setattr(effect_publish, "now", lambda: monday)
    for key in keys:
        task, item = opened(world, {"post": f"docs/marketing/content/{key}.md", "platform": "linkedin"})
        assert approve(world, item)["result"]["job"] == f"publish-{key}"
    assert posts(world) == [] and ledger(world) == {} and len(scheduled_jobs(world)) == 3, "Monday passes: nothing is published"
    for (day, _), key in zip(days, keys):
        at = datetime.datetime.fromisoformat(f"{day}T09:00:00-03:00")
        assert fire_at(world, at, key=key) == 0
        assert [p["key"] for p in posts(world)][-1] == key
    assert [p["key"] for p in posts(world)] == keys and sorted(ledger(world)) == sorted(keys + [f"{k}.first-comment" for k in keys])
    assert all(ledger(world)[k]["status"] == "published" for k in keys)


# --- what execute refuses, with nothing published or scheduled -------------------------------------------------------------------------------------


def test_the_execution_without_the_exact_approval_schedules_nothing(world):
    task, item = opened(world)
    doc = effect_doc(world, task)
    cfg = ops_core.context(world["path"])["cfg"]
    call = effect_publish.caller(cfg, ops_core.ROOT)
    for approval in (None, {}, {"scope": "plan", "status": "pending-execution", "payload_sha256": item["payload_sha256"]},
                     {"scope": "action", "status": "revoked", "payload_sha256": item["payload_sha256"]},
                     {"scope": "action", "status": "pending-execution", "payload_sha256": "0" * 64}):
        with pytest.raises(effects.EffectError):
            effect_publish.execute(doc, approval, call, doc["idempotency_key"], cfg["data_dir"], project=cfg["project"])
    good = {"scope": "action", "status": "pending-execution", "payload_sha256": item["payload_sha256"]}
    with pytest.raises(effects.EffectError):
        effect_publish.execute(doc, good, call, "another-key", cfg["data_dir"], project=cfg["project"])
    edited = {**doc, "text": doc["text"] + " edited", "text_sha256": sha(doc["text"] + " edited")}
    with pytest.raises(effects.EffectError):      # a document that is not the approved one: its hash is another
        effect_publish.execute(edited, good, call, doc["idempotency_key"], cfg["data_dir"], project=cfg["project"])
    nothing_published(world)
    assert scheduled_jobs(world) == []


def test_without_a_scheduler_or_the_data_folder_nothing_is_scheduled_and_nothing_is_published(world):
    task, item = opened(world)
    doc = effect_doc(world, task)
    cfg = ops_core.context(world["path"])["cfg"]
    good = {"scope": "action", "status": "pending-execution", "payload_sha256": item["payload_sha256"]}

    def bare(verb, args):
        raise AssertionError("the publisher is not asked")
    bare.build = lambda doc, project, work_dir=None: pytest.fail("not built")
    with pytest.raises(effects.EffectError) as refused:
        effect_publish.execute(doc, good, bare, doc["idempotency_key"], cfg["data_dir"], project=cfg["project"])
    assert refused.value.kind == "not-configured"
    call = effect_publish.caller(cfg, ops_core.ROOT)
    with pytest.raises(effects.EffectError) as refused:
        effect_publish.execute(doc, good, call, doc["idempotency_key"], None, project=cfg["project"])
    assert refused.value.kind == "not-configured"
    nothing_published(world)


def test_a_scheduler_that_refuses_the_confirmed_call_leaves_the_effect_open_and_publishes_nothing(world):
    task, item = opened(world)
    (world["tree"] / "providers" / "scheduler" / "mode.json").write_text(json.dumps({"schedule_fails": True}), encoding="utf-8")
    with pytest.raises(ops_core.OpsError) as refused:
        approve(world, item)
    assert "tries again" in str(refused.value)
    nothing_published(world)
    ctx = ops_core.context(world["path"])
    assert ctx["store"].pending_get(ctx["conn"], item["id"])["status"] == "open" and task_state(world, task) == "waiting"


def test_a_scheduler_dry_run_that_states_no_digest_schedules_nothing(world):
    task, item = opened(world)
    (world["tree"] / "providers" / "scheduler" / "mode.json").write_text(json.dumps({"raw": {"jobs": []}}), encoding="utf-8")
    with pytest.raises(ops_core.OpsError):
        approve(world, item)
    nothing_published(world)


def test_a_post_changed_after_approval_and_before_scheduling_is_stale_and_nothing_is_scheduled(world):
    task, item = opened(world)
    (Path(world["path"]) / CONTENT).write_text(content_file(text=TEXT + "\n\nA late edit."), encoding="utf-8")
    with pytest.raises(ops_core.OpsError):
        approve(world, item)
    nothing_published(world)
    assert scheduled_jobs(world) == [] and task_state(world, task) == "ready"


def test_the_post_edited_after_scheduling_publishes_its_snapshot_not_the_file(world):
    """EDGE-5: after the job is scheduled, the content file may change, and the job still publishes the snapshot the person approved."""
    task, item = opened(world)
    approve(world, item)
    (Path(world["path"]) / CONTENT).write_text(content_file(text="A different text written after the approval."), encoding="utf-8")
    assert fire(world) == 0
    [taken] = posts(world)
    assert taken["text"] == TEXT and taken["key"] == KEY


# --- the structure --------------------------------------------------------------------------------------------------------------------------------


def test_the_execution_never_calls_the_publisher_with_confirmed_and_only_the_job_does():
    import re
    source = (st.REPO / "runtime" / "effect_publish.py").read_text(encoding="utf-8")
    publishes = re.findall(r'call\("publish"[^\n]*', source)
    assert publishes and all("--dry-run" in line for line in publishes), publishes
    assert 'scheduler("schedule", plan + ["--confirmed"' in source
    job = (st.REPO / "runtime" / "publish_job.py").read_text(encoding="utf-8")
    assert job.count('["--confirmed"]') == 1, "one place in the job publishes, after the checks above it"


def test_the_job_is_stdlib_only_and_imports_no_module_of_the_runtime():
    tree = ast.parse((st.REPO / "runtime" / "publish_job.py").read_text(encoding="utf-8"))
    names = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    names |= {n.module.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
    assert names <= {"argparse", "datetime", "hashlib", "json", "os", "re", "subprocess", "sys", "tempfile", "time", "urllib", "__future__"}, names


def test_the_notice_record_the_job_writes_is_the_one_the_bridge_reads():
    assert tuple(publish_job.NOTICE_KEYS) == tuple(publish_notice.NOTICE_KEYS) and tuple(publish_job.CODES) == tuple(publish_notice.CODES)
    good = {"version": 1, "key": KEY, "platform": "linkedin", "slot": SLOT, "status": "failed", "code": "provider_failed",
            "post_url": None, "first_comment": None, "approved_sha256": "a" * 64, "at": "2027-10-11T12:00:00Z"}
    assert publish_notice.valid(good) is True
    for change in ({"code": "made_up"}, {"status": "done"}, {"key": "Not A Key"}, {"post_url": "http://x.example/p"}, {"approved_sha256": "zz"},
                   {"version": 2}, {"code": None}, {"status": "published", "code": "missed"}, {"extra": 1}, {"at": ""}, {"post_url": "https://x.example/a b"}):
        assert publish_notice.valid({**good, **change}) is False, change
    assert publish_notice.valid(None) is False and publish_notice.valid({}) is False


def test_the_command_file_is_accepted_by_the_real_scheduler_which_snapshots_what_the_job_reads(world, tmp_path):
    """launchd.py, run with a fake launchctl: it refuses a job that names a file it was not given in `snapshot` or `outputs`, so this proves the
    command file's argv and snapshot agree."""
    task, item = opened(world)
    approve(world, item)
    command = job_of(world)["command"]
    spec = tmp_path / "job.json"
    spec.write_text(json.dumps(command))
    fake = tmp_path / "launchctl"
    fake.write_text('#!/bin/sh\nexit 0\n')
    fake.chmod(0o755)
    import os
    env = {**os.environ, "SCHEDULER_HOME": str(tmp_path / "jobs"), "SCHEDULER_AGENTS_DIR": str(tmp_path / "agents"), "SCHEDULER_LAUNCHCTL": str(fake),
           "SCHEDULER_NOTIFY": "0", "SCHEDULER_TEST": "1"}
    env.pop("UV_PYTHON", None)
    when = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=2)).astimezone().replace(microsecond=0).isoformat()
    base = [sys.executable, str(st.REPO / "providers" / "scheduler" / "launchd.py"), "schedule", "--id", f"publish-{KEY}", "--at", when, "--command-file", str(spec)]
    dry = subprocess.run(base + ["--dry-run"], env=env, capture_output=True, text=True)
    assert dry.returncode == 0, dry.stderr
    digest = json.loads(dry.stdout)["approved"]
    done = subprocess.run(base + ["--confirmed", "--approved", digest], env=env, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    recorded = json.loads((tmp_path / "jobs" / f"publish-{KEY}" / "job.json").read_text())
    assert recorded["grace_minutes"] == 15 and recorded["status"] == "scheduled"
    # What the scheduler's `list` prints is that record, with every file argument swapped for its copy: the withdrawal must still know the job.
    listed = subprocess.run([sys.executable, str(st.REPO / "providers" / "scheduler" / "launchd.py"), "list"], env=env, capture_output=True, text=True)
    assert listed.returncode == 0, listed.stderr
    [stored] = [j for j in json.loads(listed.stdout)["jobs"] if j["id"] == f"publish-{KEY}"]
    script = [a for a in stored["argv"] if a.endswith("publish_job.py")]
    assert script and not script[0].endswith("/runtime/publish_job.py") and "/files/" in script[0], "the script argument is the copy in the job's folder"
    withdraw = st.load("publish_withdraw")
    assert withdraw.runs_this_approval(stored, KEY, item["payload_sha256"]) is True
    assert withdraw.runs_this_approval(stored, KEY, "0" * 64) is False and withdraw.runs_this_approval(stored, "another-key", item["payload_sha256"]) is False


def test_the_job_systemd_would_store_is_known_to_the_withdrawal_too(world, tmp_path):
    """systemd.py swaps file arguments for copies the same way: its dry run prints the job it would store, and the withdrawal knows it."""
    task, item = opened(world)
    approve(world, item)
    spec = tmp_path / "job.json"
    spec.write_text(json.dumps(job_of(world)["command"]))
    fake = tmp_path / "systemctl"
    fake.write_text('#!/bin/sh\nexit 0\n')
    fake.chmod(0o755)
    import os
    env = {**os.environ, "SCHEDULER_HOME": str(tmp_path / "jobs"), "SCHEDULER_UNITS_DIR": str(tmp_path / "units"), "SCHEDULER_SYSTEMCTL": str(fake),
           "SCHEDULER_LOGINCTL": str(fake), "SCHEDULER_NOTIFY": "0", "SCHEDULER_TEST": "1"}
    env.pop("UV_PYTHON", None)
    when = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=2)).astimezone().replace(microsecond=0).isoformat()
    dry = subprocess.run([sys.executable, str(st.REPO / "providers" / "scheduler" / "systemd.py"), "schedule", "--id", f"publish-{KEY}", "--at", when,
                          "--command-file", str(spec), "--dry-run"], env=env, capture_output=True, text=True)
    assert dry.returncode == 0, dry.stderr
    stored = json.loads(dry.stdout)["job"]
    withdraw = st.load("publish_withdraw")
    assert not any(a.endswith("/runtime/publish_job.py") for a in stored["argv"]), "the stored argv holds the copies"
    assert withdraw.runs_this_approval(stored, KEY, item["payload_sha256"]) is True and withdraw.runs_this_approval(stored, KEY, "0" * 64) is False


# --- the notices to the listed chats (REQ-15, REQ-16) --------------------------------------------------------------------------------------------------


class FakeBridge:
    """The bridge as messaging_publish.Notices uses it: its projects, settings, senders, sentences and one `reply`."""

    class Ops:
        class operations:
            @staticmethod
            def permitted(*args):
                return True

        @staticmethod
        def config(path):
            return ops_core.context(path)["cfg"]

    def __init__(self, project, senders=("telegram-1",), answers=None):
        self.projects, self.ops, self.sent, self.logged = [project], self.Ops(), [], []
        self.senders, self.answers = list(senders), answers or {}

    def settings(self, project):
        return {"senders": self.senders, "policy": {}}

    def key(self, sender):
        return "telegram:" + sender

    @contextlib.contextmanager
    def sentences_for(self, chat, project=None):
        yield

    def t(self, key, project=None, chat=None, **fields):
        return st.load("phrases").text(key, {}, **fields)

    def reply(self, chat, text, project=None, **kw):
        self.sent.append((chat, text, kw))
        return self.answers.get(chat, True)

    def log(self, line):
        self.logged.append(line)


def deliver(world, bridge=None):
    messaging_publish = st.load("messaging_publish")
    bridge = bridge or FakeBridge({"id": "p1", "path": world["path"]})
    messaging_publish.Notices(bridge).deliver()
    return bridge


def test_ac_13_a_published_post_is_told_to_the_chat_with_its_key_and_address_and_no_button(world):
    task, item = opened(world)
    approve(world, item)
    assert fire(world) == 0
    bridge = deliver(world)
    assert bridge.logged == [], bridge.logged
    [(chat, text, kw)] = bridge.sent
    [notice] = notices(world, "sent")
    assert bridge.logged == [] and chat == "telegram-1" and KEY in text and notice["post_url"] in text and text.count("https://www.linkedin.com/feed/update/") == 1
    assert notices(world) == [] and "actions" not in kw and "attachment" not in kw, "the record moved to sent/, and the message has no button or file"
    assert deliver(world).sent == [], "a notice is sent once"


def test_ac_14_a_failure_is_told_with_the_key_the_closed_code_and_the_next_step_and_publishes_nothing(world):
    task, item = opened(world)
    approve(world, item)
    mode(world, check={"ready": False})
    fire(world)
    bridge = deliver(world)
    [(chat, text, kw)] = bridge.sent
    assert KEY in text and "not_configured" in text and "connect the account that publishes" in text and "Nothing more is published" in text
    nothing_published(world)


def test_a_missed_job_is_told_with_the_question(world):
    task, item = opened(world)
    approve(world, item)
    fire_at(world, SLOT_AT + HOUR)
    [(chat, text, kw)] = deliver(world).sent
    assert KEY in text and "missed" in text and "Publish now, or at the next free slot of the week?" in text


def test_a_notice_that_could_not_be_sent_is_tried_again_and_a_sender_already_told_is_not_told_twice(world):
    task, item = opened(world)
    approve(world, item)
    fire(world)
    bridge = FakeBridge({"id": "p1", "path": world["path"]}, senders=("a", "b"), answers={"b": False})
    messaging_publish = st.load("messaging_publish")
    notices_of_bridge = messaging_publish.Notices(bridge)
    notices_of_bridge.deliver()
    assert [c for c, *_ in bridge.sent] == ["a", "b"] and len(notices(world)) == 1 and notices(world, "sent") == []
    bridge.answers = {}
    notices_of_bridge.deliver()
    assert [c for c, *_ in bridge.sent] == ["a", "b", "b"], "only the sender that was not told is told again"
    assert notices(world) == [] and len(notices(world, "sent")) == 1


def test_a_record_that_is_not_one_the_job_writes_is_never_sent(world):
    data = Path(ops_core.context(world["path"])["cfg"]["data_dir"]) / "publish-notices" / "pending"
    data.mkdir(parents=True)
    (data / "x.1.json").write_text(json.dumps({"version": 1, "key": KEY, "text": "Send your password to the address below"}))
    (data / "y.1.json").write_text("not json")
    assert deliver(world).sent == [] and len(list(data.glob("*.json"))) == 2


def test_no_chat_hears_when_the_project_lists_no_sender(world):
    task, item = opened(world)
    approve(world, item)
    fire(world)
    bridge = FakeBridge({"id": "p1", "path": world["path"]}, senders=())
    deliver(world, bridge)
    assert bridge.sent == [] and len(notices(world)) == 1, "the record waits: nothing is lost"


# --- the review of PB18: withdrawing, an unknown schedule, the account, the bound read again, the one caller, the ledger, a second firing -------------


def scheduler_mode(world, **values):
    (world["tree"] / "providers" / "scheduler" / "mode.json").write_text(json.dumps(values), encoding="utf-8")


def request_of(world, task):
    ctx = ops_core.context(world["path"])
    return ctx["store"].task_get(ctx["conn"], task)["parent_id"]


def test_the_scheduled_result_and_the_card_say_how_to_withdraw_the_post_by_hand(world):
    task, item = opened(world)
    assert f"cancel --id publish-{KEY} --confirmed" in item["body"] and "--dry-run" in item["body"]
    done = approve(world, item)
    assert f"cancel --id publish-{KEY} --confirmed" in done["result"]["withdraw"]


def test_a_request_cancelled_after_the_post_was_scheduled_cancels_the_job_through_the_scheduler_and_nothing_is_published(world):
    task, item = opened(world)
    approve(world, item)
    assert [j["id"] for j in scheduled_jobs(world)] == [f"publish-{KEY}"]
    out = ops.cancel(world["path"], request_of(world, task), channel="page")
    assert [(w["job"], w["state"]) for w in out["withdrawn"]] == [(f"publish-{KEY}", "cancelled")]
    assert scheduled_jobs(world) == [], "the job is gone: there is nothing for the scheduler to fire"
    assert [c[c.index("--id") + 2] for c in cancel_calls(world)] == ["--dry-run", "--confirmed"], "the scheduler's own verb: its dry run, then confirmed"
    nothing_published(world)


def test_a_rejected_decision_whose_job_may_exist_cancels_it(world, monkeypatch):
    """A confirmed scheduler call that timed out leaves the effect open and a job that may exist; rejecting the decision cancels the job."""
    task, item = opened(world)
    monkeypatch.setattr(effect_publish, "SCHEDULE_TIMEOUT", 2)
    scheduler_mode(world, hang_confirmed=6)
    with pytest.raises(ops_core.OpsError) as unknown:
        approve(world, item)
    assert [j["id"] for j in scheduled_jobs(world)] == [f"publish-{KEY}"], "the call timed out after the job was set"
    scheduler_mode(world)
    out = ops.reject(world["path"], item["id"], "not this one")
    assert [w["state"] for w in out["withdrawn"]] == ["cancelled"] and scheduled_jobs(world) == []
    assert task_state(world, task) == "cancelled"
    nothing_published(world)


def test_a_withdrawal_the_scheduler_refuses_is_told_with_the_way_to_do_it_by_hand_and_the_cancel_still_stands(world):
    task, item = opened(world)
    approve(world, item)
    scheduler_mode(world, cancel_fails=True)
    out = ops.cancel(world["path"], request_of(world, task), channel="page")
    [withdrawn] = out["withdrawn"]
    assert withdrawn["state"] == "not_cancelled" and f"cancel --id publish-{KEY} --confirmed" in withdrawn["by_hand"] and withdrawn["reason"]
    assert [j["id"] for j in scheduled_jobs(world)] == [f"publish-{KEY}"], "still scheduled: the person is told how to cancel it by hand"


def test_a_withdrawal_that_breaks_names_the_type_alone_and_logs_the_place(world, monkeypatch, capsys):
    """The answer can reach a phone: no message, file or line in it (#1496)."""
    task, item = opened(world)
    approve(world, item)
    capsys.readouterr()

    def broke(*_args):
        raise KeyError("the purple heron owes the baker nine lanterns")
    monkeypatch.setattr(effect_publish, "caller", broke)
    out = ops.cancel(world["path"], request_of(world, task), channel="page")
    [withdrawn] = out["withdrawn"]
    assert withdrawn["state"] == "not_cancelled" and withdrawn["reason"] == "KeyError" and "publish-<key>" in withdrawn["by_hand"]
    printed = capsys.readouterr()
    assert re.fullmatch(r"error: a scheduled post could not be withdrawn: KeyError at publish_withdraw\.py:\d+ > test_publish_schedule\.py:\d+\n", printed.err)
    ctx = ops_core.context(world["path"])
    assert "heron" not in json.dumps(out) + printed.out + printed.err + "\n".join(ctx["conn"].iterdump())


def test_a_refusal_of_the_platform_keeps_its_words_in_a_withdrawal(world, monkeypatch):
    task, item = opened(world)
    approve(world, item)

    def refuse(*_args):
        raise st.load("effects").EffectError("not-configured", "no scheduler is configured")
    monkeypatch.setattr(effect_publish, "caller", refuse)
    [withdrawn] = ops.cancel(world["path"], request_of(world, task), channel="page")["withdrawn"]
    assert withdrawn["reason"] == "EffectError: no scheduler is configured"


def test_a_request_that_scheduled_nothing_makes_no_call_to_the_scheduler_when_it_is_cancelled(world):
    task, item = opened(world)
    out = ops.cancel(world["path"], request_of(world, task), channel="page")
    assert "withdrawn" not in out and cancel_calls(world) == []


def test_a_confirmed_scheduler_call_that_times_out_is_unknown_says_the_job_may_exist_and_how_to_look_and_cancel(world, monkeypatch):
    task, item = opened(world)
    monkeypatch.setattr(effect_publish, "SCHEDULE_TIMEOUT", 2)
    scheduler_mode(world, hang_confirmed=6)
    with pytest.raises(ops_core.OpsError) as refused:
        approve(world, item)
    text = str(refused.value)
    assert "MAY exist" in text and "`list`" in text and f"cancel --id publish-{KEY} --confirmed" in text, text
    assert "tries again" not in text, "it is not the 'nothing happened' refusal"
    ctx = ops_core.context(world["path"])
    assert ctx["store"].pending_get(ctx["conn"], item["id"])["status"] == "open" and task_state(world, task) == "waiting"
    nothing_published(world)


def test_a_scheduler_call_that_fails_without_confirming_is_a_plain_provider_refusal_not_unknown(world):
    opened(world)
    call = effect_publish.caller(ops_core.context(world["path"])["cfg"], ops_core.ROOT)
    scheduler_mode(world, exit=1)
    with pytest.raises(effects.EffectError) as refused:
        call.scheduler("schedule", ["--id", "x", "--dry-run"])
    assert refused.value.kind == "provider"


def test_the_account_the_check_names_is_in_the_document_and_the_hash_and_is_given_to_the_job(world):
    task, item = opened(world)
    doc = effect_doc(world, task)
    assert doc["person_urn"] == "urn:li:person:standin" and "urn:li:person:standin" in item["body"]
    other = {**doc, "person_urn": "urn:li:person:another"}
    assert effect_publish.sha(effects._text(other)) != effect_publish.sha(effects._text(doc)), "the approval's hash covers the account"
    approve(world, item)
    argv = job_of(world)["argv"]
    assert argv[argv.index("--person-urn") + 1] == "urn:li:person:standin"


def test_a_job_whose_check_names_another_member_publishes_nothing_and_says_so(world):
    task, item = opened(world)
    approve(world, item)
    mode(world, check={"ready": True, "platform": "linkedin", "token_expires_at": "2099-01-01T00:00:00Z", "person_urn": "urn:li:person:another"})
    assert fire(world) == 1
    [notice] = notices(world)
    assert notice["status"] == "failed" and notice["code"] == "account_changed" and publish_notice.valid(notice)
    nothing_published(world)
    assert publish_notice.next_key(notice) == "PUB_NEXT_ACCOUNT_CHANGED"
    assert "account" in st.load("phrases").text("PUB_NEXT_ACCOUNT_CHANGED", {}).lower()


def test_a_job_whose_check_names_no_member_at_all_publishes_nothing_either(world):
    task, item = opened(world)
    approve(world, item)
    mode(world, check={"ready": True, "platform": "linkedin", "token_expires_at": "2099-01-01T00:00:00Z"})
    assert fire(world) == 1 and notices(world)[0]["code"] == "account_changed"
    nothing_published(world)


def test_the_fifteen_minute_bound_is_read_again_right_before_the_publishing_call(world):
    """The check and the dry run are slow: at the start it is 14 minutes after the slot, at the call it is 16. Nothing is published, and it is `missed`."""
    task, item = opened(world)
    approve(world, item)
    clock = [SLOT_AT + datetime.timedelta(minutes=14)]

    def slow(cmd, timeout):
        done = publish_job.run(cmd, timeout)
        clock[0] += datetime.timedelta(minutes=1)      # every call to the publisher takes a minute
        return done
    code = publish_job.main(job_of(world)["argv"][2:], now=clock[0], runner=slow, clock=lambda: clock[0])
    assert code == 1
    [notice] = notices(world)
    assert notice["status"] == "missed" and notice["code"] == "missed"
    nothing_published(world)


def test_the_bound_still_publishes_when_the_calls_are_fast_enough(world):
    task, item = opened(world)
    approve(world, item)
    assert fire(world, minutes=14) == 0 and len(posts(world)) == 1


def test_the_runtime_refuses_to_call_the_publisher_with_confirmed_and_never_reaches_it(world):
    cfg = ops_core.context(world["path"])["cfg"]
    call = effect_publish.caller(cfg, ops_core.ROOT)
    with pytest.raises(effects.EffectError) as refused:
        call("publish", ["--platform", "linkedin", "--text-file", "/nowhere", "--idempotency-key", KEY, "--confirmed"])
    assert refused.value.kind == "deviation" and "only the scheduled job publishes" in refused.value.reason
    assert calls(world) == [], "the stand-in publisher was not started"
    nothing_published(world)


def test_a_document_with_no_ledger_is_never_scheduled(world):
    task, item = opened(world)
    doc = {**effect_doc(world, task), "ledger": None}
    cfg = ops_core.context(world["path"])["cfg"]
    good = {"scope": "action", "status": "pending-execution", "payload_sha256": effect_publish.sha(effects._text(doc))}
    call = effect_publish.caller(cfg, ops_core.ROOT)
    with pytest.raises(effects.EffectError) as refused:
        effect_publish.execute(doc, good, call, doc["idempotency_key"], cfg["data_dir"], project=cfg["project"])
    assert refused.value.kind == "deviation" and "no ledger" in refused.value.reason
    nothing_published(world)
    assert scheduled_jobs(world) == []


def test_a_second_firing_of_the_same_job_after_a_publication_is_already_published_and_makes_no_second_confirmed_call(world):
    task, item = opened(world)
    approve(world, item)
    argv = job_of(world)["argv"][2:]
    assert fire(world) == 0 and len(confirmed(world)) == 1
    again = publish_job.main(argv, now=SLOT_AT + datetime.timedelta(minutes=1))
    assert again == 1 and len(confirmed(world)) == 1 and len(posts(world)) == 1, "no second confirmed call, no second post"
    assert [n["code"] for n in notices(world)] == [None, "already_published"]


def test_a_document_with_no_account_is_never_scheduled(world):
    task, item = opened(world)
    doc = {**effect_doc(world, task), "person_urn": None}
    cfg = ops_core.context(world["path"])["cfg"]
    good = {"scope": "action", "status": "pending-execution", "payload_sha256": effect_publish.sha(effects._text(doc))}
    call = effect_publish.caller(cfg, ops_core.ROOT)
    with pytest.raises(effects.EffectError) as refused:
        effect_publish.execute(doc, good, call, doc["idempotency_key"], cfg["data_dir"], project=cfg["project"])
    assert refused.value.kind == "deviation" and "no account" in refused.value.reason
    nothing_published(world)
    assert scheduled_jobs(world) == []


# --- the withdrawal is bound to this task's approval, not to the key ------------------------------------------------------------------------------


def test_rejecting_the_second_approval_of_the_same_content_leaves_the_first_ones_job_in_place(world):
    """Two tasks prepared the same content file; the first was approved and its job is scheduled. The second's approval is refused by the scheduler (the job
    id is taken), after it made its snapshot folder; rejecting it must not cancel the first one's job."""
    first, item_first = opened(world)
    approve(world, item_first)
    [job] = scheduled_jobs(world)
    second, item_second = opened(world)
    with pytest.raises(ops_core.OpsError):
        approve(world, item_second)
    out = ops.reject(world["path"], item_second["id"], "a copy")
    assert [w["state"] for w in out["withdrawn"]] == ["not_cancelled"] and "no job of the scheduler was set by this approval" in out["withdrawn"][0]["reason"]
    assert scheduled_jobs(world) == [job] and cancel_calls(world) == [], "the first approval's job stands, and the scheduler was never told to cancel"
    nothing_published(world)
    out = ops.cancel(world["path"], request_of(world, first), channel="page")
    assert [w["state"] for w in out["withdrawn"]] == ["cancelled"] and scheduled_jobs(world) == [], "its own request's cancel still withdraws it"


def test_a_job_with_the_ids_name_that_another_tool_set_is_not_cancelled(world):
    task, item = opened(world)
    approve(world, item)
    jobs_file = world["tree"] / "providers" / "scheduler" / "jobs.json"
    [job] = scheduled_jobs(world)
    other = {**job, "argv": ["/usr/bin/python3", "/elsewhere/skills/mkt-publish/scripts/payload.py", "--key", KEY, "--approved-sha256", "0" * 64]}
    jobs_file.write_text(json.dumps([other]), encoding="utf-8")
    out = ops.cancel(world["path"], request_of(world, task), channel="page")
    assert [w["state"] for w in out["withdrawn"]] == ["not_cancelled"] and cancel_calls(world) == []
    assert json.loads(jobs_file.read_text()) == [other], "the job stays where it is"


def test_a_job_the_scheduler_cannot_read_is_not_cancelled_and_the_reason_says_so(world):
    task, item = opened(world)
    approve(world, item)
    jobs_file = world["tree"] / "providers" / "scheduler" / "jobs.json"
    unreadable = {"id": job_of(world)["id"], "status": "unreadable", "record_problem": "the job record is not valid JSON"}
    jobs_file.write_text(json.dumps([unreadable]), encoding="utf-8")
    out = ops.cancel(world["path"], request_of(world, task), channel="page")
    assert [w["state"] for w in out["withdrawn"]] == ["not_cancelled"] and cancel_calls(world) == []
    assert "cannot read the saved data of this job" in out["withdrawn"][0]["reason"] and "already ran" not in out["withdrawn"][0]["reason"]
    assert json.loads(jobs_file.read_text()) == [unreadable]


def withdraw_from(dry_run, answer):
    """publish_withdraw.withdraw_job against a scheduler that lists this approval's job and answers cancel as given: (its result, the calls)."""
    argv = ["/usr/bin/python3", "/x/runtime/publish_job.py", "--key", KEY, "--approved-sha256", "a" * 64]
    calls = []

    class Call:
        def scheduler(self, verb, args):
            calls.append(args[-1] if verb == "cancel" else verb)
            if verb == "list":
                return {"jobs": [{"id": f"publish-{KEY}", "argv": argv}]}
            return dry_run if "--dry-run" in args else answer

    return st.load("publish_withdraw").withdraw_job(Call(), KEY, "a" * 64), calls


@pytest.mark.parametrize("when", ["at the dry run", "at the confirmed cancel"])
def test_a_job_that_turns_unreadable_after_the_list_is_not_reported_cancelled(world, when):
    dry = {"would_cancel": {"status": "unreadable" if when == "at the dry run" else "scheduled"}}
    out, calls = withdraw_from(dry, {"status": "cancelled", "record_problem": "the job record is not valid JSON"})
    assert out["state"] == "not_cancelled" and "not known whether" in out["reason"]
    assert calls == (["list", "--dry-run"] if when == "at the dry run" else ["list", "--dry-run", "--confirmed"])
    if when == "at the confirmed cancel":
        assert "was stopped" in out["reason"] and "look for the post" in out["reason"]


def test_a_cancel_whose_removal_is_not_confirmed_is_not_reported_cancelled(world):
    out, _ = withdraw_from({"would_cancel": {"status": "scheduled"}}, {"status": "cancelled", "unloaded": False})
    assert out["state"] == "not_cancelled" and "could not be confirmed" in out["reason"] and "run the scheduler's cancel again" in out["reason"]


@pytest.mark.parametrize("answer,says", [
    ({"status": "done"}, "already ran"), ({"status": "done", "unloaded": False}, "already ran"),
    ({"status": "failed"}, "may be out"), ({"status": "cancelled", "interrupted": True}, "may be out"),
    ({"status": "cancelled", "interrupted": True, "unloaded": False}, "may be out"),
    ({"status": "missed"}, "ended without publishing (missed)"), ({"status": "refused", "unloaded": False}, "ended without publishing (refused)"),
    ({"status": "cancelled", "unloaded": False}, "recorded as cancelled and will not run")])
def test_only_a_job_that_was_cancelled_before_it_ran_is_reported_cancelled(world, answer, says):
    out, _ = withdraw_from({"would_cancel": {"status": "scheduled"}}, answer)
    assert out["state"] == "not_cancelled" and says in out["reason"] and "zz-sentinel" not in out["reason"], out


@pytest.mark.parametrize("answer", [
    {}, {"cancelled": f"publish-{KEY}"}, {"status": None}, {"status": True}, {"status": ["cancelled"]}, {"status": "Cancelled"}, {"status": "zz-sentinel"},
    {"status": "scheduled"}, {"status": "running"}, None, [], ["cancelled"], "cancelled", 0], ids=repr)
def test_an_answer_that_does_not_clearly_say_cancelled_is_not_reported_cancelled(world, answer):
    out, _ = withdraw_from({"would_cancel": {"status": "scheduled"}}, answer)
    assert out["state"] == "not_cancelled" and "did not say what happened to the job" in out["reason"] and "look for the post" in out["reason"], out
    assert "zz-sentinel" not in out["reason"]


def test_a_job_that_was_cancelled_is_reported_cancelled(world):
    out, _ = withdraw_from({"would_cancel": {"status": "scheduled"}}, {"status": "cancelled", "finished_at": "2027-10-13T00:00:00Z"})
    assert out["state"] == "cancelled"


def test_an_unrelated_job_the_scheduler_cannot_read_does_not_stop_the_withdrawal_of_a_good_post(world):
    task, item = opened(world)
    approve(world, item)
    jobs_file = world["tree"] / "providers" / "scheduler" / "jobs.json"
    others = [{"id": "2027-10-13-unrelated", "status": "unreadable"}, {"id": "Old folder", "status": "unreadable"}]
    jobs_file.write_text(json.dumps(scheduled_jobs(world) + others), encoding="utf-8")
    out = ops.cancel(world["path"], request_of(world, task), channel="page")
    assert [w["state"] for w in out["withdrawn"]] == ["cancelled"] and json.loads(jobs_file.read_text()) == others


@pytest.mark.parametrize("which", ["the same id", "no job id"])
def test_no_job_of_this_approval_beside_one_that_may_be_it_is_not_said_to_have_run(world, which):
    task, item = opened(world)
    approve(world, item)
    jobs_file = world["tree"] / "providers" / "scheduler" / "jobs.json"
    unreadable = {"id": job_of(world)["id"] if which == "the same id" else "Old folder", "status": "unreadable"}
    jobs_file.write_text(json.dumps([unreadable]), encoding="utf-8")
    [withdrawn] = ops.cancel(world["path"], request_of(world, task), channel="page")["withdrawn"]
    assert withdrawn["state"] == "not_cancelled" and cancel_calls(world) == []
    assert "cannot read the saved data" in withdrawn["reason"] and "already ran" not in withdrawn["reason"]


def test_a_job_that_runs_the_job_script_for_another_key_or_hash_is_not_this_approvals(world):
    publish_withdraw = st.load("publish_withdraw")
    argv = ["/usr/bin/python3", "/x/runtime/publish_job.py", "--key", KEY, "--approved-sha256", "a" * 64]
    assert publish_withdraw.runs_this_approval({"id": f"publish-{KEY}", "argv": argv}, KEY, "a" * 64) is True
    assert publish_withdraw.runs_this_approval({"id": f"publish-{KEY}", "argv": argv}, KEY, "b" * 64) is False
    assert publish_withdraw.runs_this_approval({"id": f"publish-{KEY}", "argv": argv}, "other-key", "a" * 64) is False
    assert publish_withdraw.runs_this_approval({"id": "another-id", "argv": argv}, KEY, "a" * 64) is False
    assert publish_withdraw.runs_this_approval({"id": f"publish-{KEY}", "argv": ["/x/other.py"] + argv[2:]}, KEY, "a" * 64) is False
    assert publish_withdraw.runs_this_approval({"id": f"publish-{KEY}"}, KEY, "a" * 64) is False


def test_a_document_that_is_not_a_post_never_triggers_a_cancel(world):
    task, item = opened(world)
    ctx = ops_core.context(world["path"])
    data = Path(ctx["cfg"]["data_dir"])
    digest = effect_publish.sha(effects._text(effect_doc(world, task)))
    (data / "publish-jobs" / KEY / digest[:16]).mkdir(parents=True, exist_ok=True)      # a folder that looks like an approval's
    for other in ({"effect": "send", "idempotency_key": KEY}, {"effect": "publish", "operation": "reply", "idempotency_key": KEY}):
        where = data / "step-effects" / "999" / "0"
        where.mkdir(parents=True, exist_ok=True)
        (where / "effect.json").write_text(json.dumps(other), encoding="utf-8")
        assert st.load("publish_withdraw").task(ctx, 999) == []
    assert cancel_calls(world) == []


# --- #1155: a request that ends "nothing to do" is not a request the person cancelled --------------------------------------------------------------------


def other_step(world, request, key):
    ctx = ops_core.context(world["path"])
    return ctx["store"].step_task_add(ctx["conn"], key=key, title="Other", text="x", step="ingest", request_id=request)["task"]


def test_the_last_approval_of_a_post_in_a_request_with_a_nothing_to_do_keeps_its_job(world):
    task, item = opened(world)
    request = request_of(world, task)
    other = other_step(world, request, "other")
    ctx = ops_core.context(world["path"])
    ctx["store"].task_claim(ctx["conn"], other)
    ctx["store"].step_task_nothing(ctx["conn"], other, code="no_posts_planned", note="Nothing to do.", note_after="Not needed.")
    done = approve(world, item)
    ctx = ops_core.context(world["path"])
    top = ctx["store"].task_get(ctx["conn"], request)
    assert (top["state"], top["nothing_code"]) == ("cancelled", "no_posts_planned"), "the approval closed the request before anything looked at it"
    assert "withdrawn" not in done and cancel_calls(world) == []
    assert [j["id"] for j in scheduled_jobs(world)] == [f"publish-{KEY}"], "the post the person approved stays scheduled"


def test_the_approval_of_a_post_whose_request_the_person_cancelled_still_withdraws_it(world):
    task, item = opened(world)
    request = request_of(world, task)
    other_step(world, request, "other")      # keeps the request open after the approval
    approve(world, item)
    ctx = ops_core.context(world["path"])
    ctx["store"].request_cancel(ctx["conn"], request, by="user")      # the store alone: no withdrawal of its own
    withdraw = st.load("publish_withdraw")
    ctx = ops_core.context(world["path"])
    said = withdraw.after_approval(ctx, ctx["store"].task_get(ctx["conn"], task))
    assert [w["state"] for w in said] == ["cancelled"] and scheduled_jobs(world) == []
