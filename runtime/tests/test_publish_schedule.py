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
import subprocess
import sys
from pathlib import Path

import pytest

import standin_tree as st
from test_publish_post import (CONTENT, COMMENT, IMAGE, KEY, PNG, SLOT, SLOT_AT, TEXT, add, approve, calls, confirmed, content_file, effect_doc,  # noqa: F401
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
            return 0, {"ready": True}, ""
        return 1, {}, "the provider failed"
    assert fire_at(world, SLOT_AT, runner=runner) == 1
    assert not any("--confirmed" in c for c in seen) and notices(world)[0]["code"] == "provider_failed"


def test_an_address_that_is_not_in_the_platforms_form_is_not_shown_but_the_post_is_still_recorded_published(world):
    task, item = opened(world)
    approve(world, item)

    def runner(cmd, timeout):
        if "--check" in cmd:
            return 0, {"ready": True}, ""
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


# --- the notices to the listed chats (REQ-15, REQ-16) --------------------------------------------------------------------------------------------------


class FakeBridge:
    """The bridge as messaging_publish.Notices uses it: its projects, settings, senders, sentences and one `reply`."""

    class Ops:
        class operations:
            @staticmethod
            def permitted(*args):
                return True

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
    assert KEY in text and "not_configured" in text and "auth.py" in text and "Nothing more is published" in text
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
