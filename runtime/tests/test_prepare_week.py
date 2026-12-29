"""Tests of the step kind `prepare-week` and of `week-post` (runtime/step_prepare_week.py, runtime/step_week_post.py, runtime/week_document.py,
runtime/week_summary.py, `WeekPosts` of runtime/ops_step_seams.py, runtime/messaging_publish.py; package PB22): the posts of a week are listed from the
plan's calendar when the step runs, each is checked against the platform's limits, its slot and the token, and each accepted one gets its own task, which
prepares it exactly as `publish-post` does and opens its own decision. A week has no approval of its own: there is one decision and one hash per post, and
the approval of one schedules that one post. The world is test_publish_post.py's: a stand-in publisher and scheduler, the publishing skill's real script.
Every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_prepare_week.py
"""
from __future__ import annotations

import datetime
import json
from pathlib import Path

import pytest

import standin_tree as st
from test_channel_grants import accept
from test_channel_grants_publish import card_of, has_label  # noqa: F401
from test_publish_post import (COMMENT, KEY, PNG, SLOT_AT, ARGS, approve, calls, confirmed, content_file, effect_doc, effect_publish, mode, ops,  # noqa: F401
                               ops_core, ops_step_effects, ops_steps, posts, publish_job, publish_schedule, scheduled_jobs, sha, steps, world)
from test_publish_schedule import FakeBridge, cancel_calls, nothing_published  # noqa: F401

step_prepare_week = st.load("step_prepare_week")
step_week_post = st.load("step_week_post")
step_publish_post = st.load("step_publish_post")
ops_step_seams = st.load("ops_step_seams")
publish_withdraw = st.load("publish_withdraw")
week_document = st.load("week_document")
week_summary = st.load("week_summary")
messaging = st.load("messaging")
messaging_publish = st.load("messaging_publish")
cards = st.load("messaging_cards")
phrases = st.load("phrases")

WEEK = "2027-W41"
SLOTS = {"2027-10-11-launch": "2027-10-11T09:00:00-03:00", "2027-10-13-tips": "2027-10-13T09:00:00-03:00", "2027-10-15-recap": "2027-10-15T09:00:00-03:00"}
FIRST = {"2027-10-11-launch": "Launch day is here", "2027-10-13-tips": "Three tips for the week", "2027-10-15-recap": "What we learned this week"}
COMMENTS = {"2027-10-11-launch": None, "2027-10-13-tips": "Tip notes are at https://example.org/tips", "2027-10-15-recap": "Recap notes at https://example.org/recap"}
IMAGE_PATH = "docs/assets/cover.png"
EXPECTED_SUMMARY = ("The week of 2027-10-11 on linkedin: 3 posts.\n"
                    "Mon 09:00 UTC-03:00: Launch day is here. (image: no). Its approval card follows.\n"
                    "Wed 09:00 UTC-03:00: Three tips for the week. (image: no). Its approval card follows.\n"
                    "Fri 09:00 UTC-03:00: What we learned this week. (image: no). Its approval card follows.\n"
                    "Each post is approved on its own card, before its slot. Nothing is published without it.")
HEAD = "# Calendar\n\n- Network: linkedin\n- Rhythm: 3 posts a week\n- Topics: topics approved (2027-10-01)\n\n## Slots\n\n"
TABLE = "| # | When | Pillar | Language | Topic | Serves | Material and source | Approval | Content | Status |\n|---|---|---|---|---|---|---|---|---|---|\n"


def path_of(key):
    return f"docs/marketing/content/{key}.md"


def row(n, when, content, status="drafted"):
    return f"| {n} | {when} | product | en | topic {n} | goal | note | action | {content} | {status} |\n"


def write_calendar(world, rows=None, head=HEAD):
    rows = rows if rows is not None else [row(i + 1, slot, path_of(key)) for i, (key, slot) in enumerate(SLOTS.items())]
    file = Path(world["path"]) / "docs" / "marketing" / "calendar.md"
    file.write_text(head + TABLE + "".join(rows), encoding="utf-8")


def write_content(world, key, text=None, comment="default", image=None, slot=None, **more):
    comment = COMMENTS[key] if comment == "default" else comment
    text = text if text is not None else f"{FIRST[key]}.\n\nThe rest of the post, with a #tag."
    Path(world["path"], path_of(key)).write_text(content_file(text=text, comment=comment, image=image, slot=slot or SLOTS[key], **more), encoding="utf-8")


def write_week(world, **per_key):
    write_calendar(world)
    for key in SLOTS:
        write_content(world, key, **per_key.get(key, {}))


def project_file(world, rel, text):
    file = Path(world["path"]) / rel
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(text, encoding="utf-8")


def week_task(world, args=None):
    ctx = ops_core.context(world["path"])
    made = steps.add_task(ctx["store"], ctx["conn"], "prepare-week", args or {"week": WEEK, "platform": "linkedin"}, key="publish", title="Prepare the week",
                          text="Prepare it.")
    return made["task"], made["request"]


def store(world):
    ctx = ops_core.context(world["path"])
    return ctx["store"], ctx["conn"]


def children(world, request, kind="week-post"):
    s, conn = store(world)
    return [t for t in s.tasks_list(conn, request) if t.get("parent_id") == request and t.get("step_kind") == kind]


def open_decisions(world):
    s, conn = store(world)
    return s.pending_list(conn, "open")


def run_parent(world, task):
    s, conn = store(world)
    if s.task_get(conn, task)["state"] == "failed":
        s.task_retry(conn, task)
    return ops_steps.run_step(world["path"], task, unattended=True)


def failure_next(world, task):
    """What the person is told to do, in the task's own record: the answer of a step the platform started does not carry it (#1408)."""
    s, conn = store(world)
    return s.task_get(conn, task)["step_state"]["failure"]["next"]


def run_week(world, args=None):
    """The step, then each task it added: what the dispatcher does. Returns (task, request, the parent's answer)."""
    task, request = week_task(world, args)
    out = run_parent(world, task)
    for child in children(world, request):
        ops_steps.run_step(world["path"], child["id"], unattended=True)
    return task, request, out


def decision_of(world, key):
    s, conn = store(world)
    for item in open_decisions(world):
        if item["payload"]["effect"]["key"] == key:
            return item
    raise AssertionError(f"no open decision for {key}")


def data_dir(world):
    return ops_core.context(world["path"])["cfg"]["data_dir"]


def records(world, folder="pending"):
    where = Path(data_dir(world)) / "week-summaries" / folder
    return [json.loads(p.read_text()) for p in sorted(where.glob("*.json"))] if where.is_dir() else []


def deliver(world):
    bridge = FakeBridge({"id": "p1", "path": world["path"]})
    messaging_publish.Notices(bridge).deliver()
    return bridge


def dry_run_keys(world):
    keys = []
    for c in calls(world):
        argv = c["argv"]
        if "--dry-run" in argv and "--idempotency-key" in argv:
            keys.append(argv[argv.index("--idempotency-key") + 1])
    return keys


def fire_post(world, key):
    [job] = [j for j in scheduled_jobs(world) if j["id"] == f"publish-{key}"]
    slot = datetime.datetime.fromisoformat(SLOTS[key])
    code = publish_job.main(job["argv"][2:], now=slot)
    left = [j for j in scheduled_jobs(world) if j["id"] != job["id"]]
    (world["tree"] / "providers" / "scheduler" / "jobs.json").write_text(json.dumps(left), encoding="utf-8")
    return code


def jobs_of(world):
    return sorted(j["id"] for j in scheduled_jobs(world))


# --- the week is listed when the step runs, and each post has its own decision (AC-38, I4) ------------------------------------------------------


def test_ac_38_the_weeks_content_files_are_listed_when_the_step_runs_and_each_post_gets_one_decision(world):
    task, request = week_task(world)      # the task is added first: no file exists yet
    write_week(world)
    out = run_parent(world, task)
    assert out["ok"] is True and out["task_state"] == "done", json.dumps(out, default=str)
    s, conn = store(world)
    read = s.task_get(conn, task)["step_state"]["steps"]["read"]["result"]
    assert [p["key"] for p in read["posts"]] == list(SLOTS) and read["week"] == "2027-10-11" and read["mode"] == "publish"
    kids = children(world, request)
    assert len(kids) == 3 and {k["state"] for k in kids} == {"ready"}
    for kid in kids:
        assert ops_steps.run_step(world["path"], kid["id"], unattended=True)["task_state"] == "waiting"
    items = open_decisions(world)
    assert len(items) == 3 and all(i["kind"] == "effect" for i in items) and len({i["payload_sha256"] for i in items}) == 3
    assert sorted(i["payload"]["effect"]["key"] for i in items) == sorted(SLOTS)
    assert {i["task_id"] for i in items} == {k["id"] for k in kids}, "a decision of each child and none of the week's own task"
    assert confirmed(world) == [] and posts(world) == [] and scheduled_jobs(world) == []


def test_i4_a_post_that_is_refused_late_missing_or_after_the_token_has_no_task_and_no_decision(world):
    write_week(world, **{"2027-10-13-tips": {"text": "x" * 3001}})
    write_content(world, "2027-10-15-recap", slot="2026-01-05T09:00:00-03:00")
    task, request, out = run_week(world)
    assert out["ok"] is True
    assert [c["step_args"]["post"] for c in children(world, request)] == [path_of("2027-10-11-launch")]
    assert len(open_decisions(world)) == 1
    [record] = records(world)
    assert {p["key"]: p["status"] for p in record["posts"]} == {"2027-10-11-launch": "card", "2027-10-13-tips": "refused", "2027-10-15-recap": "late"}


def test_break_prepare_week_has_no_gate_and_opens_no_decision(world):
    assert steps.REGISTRY["prepare-week"].gates == {} and steps.REGISTRY["prepare-week"].stops == ()
    write_week(world)
    task, request, out = run_week(world)
    s, conn = store(world)
    assert s.pending_list(conn, "all", task) == []


def test_a_row_without_a_content_file_is_listed_as_missing(world):
    write_calendar(world, [row(1, SLOTS["2027-10-11-launch"], path_of("2027-10-11-launch")), row(2, SLOTS["2027-10-13-tips"], "")])
    write_content(world, "2027-10-11-launch")
    task, request, out = run_week(world)
    [record] = records(world)
    assert record["missing"] == [2] and len(children(world, request)) == 1
    [(chat, text, kw)] = deliver(world).sent
    assert "Calendar row 2: no content file yet" in text


def test_a_content_file_that_is_not_there_yet_is_missing_content_and_has_no_task(world):
    write_calendar(world)
    write_content(world, "2027-10-11-launch")
    task, request, out = run_week(world)
    assert out["ok"] is True and len(children(world, request)) == 1
    assert {p["key"]: p["status"] for p in records(world)[0]["posts"]}["2027-10-13-tips"] == "missing_content"
    [(chat, text, kw)] = deliver(world).sent
    assert "2027-10-13-tips: its content file is not there yet" in text


def test_a_calendar_of_another_network_fails_platform_differs(world):
    write_calendar(world, head=HEAD.replace("linkedin", "mastodon"))
    task, request, out = run_week(world)
    assert out["ok"] is False and out["code"] == "platform_differs" and children(world, request) == []


@pytest.mark.parametrize("line, code", [('LinkedIn, company page "Acme"', None), ("LinkedIn and Instagram", "platform_differs")])
def test_the_network_line_is_read_by_the_platforms_it_names(world, line, code):
    write_week(world)
    write_calendar(world, head=HEAD.replace("- Network: linkedin", f"- Network: {line}"))
    task, request, out = run_week(world)
    assert out.get("code") == code and out["ok"] is (code is None)
    assert bool(children(world, request)) is (code is None) and (code is None or failure_next(world, task) == st.load("phrases").en("WEEK_NETWORK_TWO").format(platform="linkedin"))


def test_a_missing_calendar_fails_and_says_who_writes_it(world):
    task, request, out = run_week(world)
    assert out["ok"] is False and out["code"] == "calendar_missing" and "mkt-content-plan" in failure_next(world, task)


def test_the_arguments_are_checked_when_the_task_is_planned_and_the_week_is_the_mondays_date():
    ok = steps.plan_task("prepare-week", {"week": "2027-W41", "platform": " LinkedIn "}, key="k", title="t", text="x")
    assert ok["args"] == {"week": "2027-10-11", "platform": "linkedin"}
    assert steps.plan_task("prepare-week", {"week": "2027-10-14", "platform": "linkedin"}, key="k", title="t", text="x")["args"]["week"] == "2027-10-11"
    for args in ({}, {"week": "2027-W41"}, {"platform": "linkedin"}, {"week": "2027-W41", "platform": "linkedin", "extra": 1}, {"week": "2027-W53", "platform": "linkedin"},
                 {"week": "soon", "platform": "linkedin"}, {"week": "2027-W41", "platform": "Linked In"}, {"week": "2027-W41", "platform": 5}, None):
        with pytest.raises(steps.StepFailure):
            steps.plan_task("prepare-week", args, key="k", title="t", text="x")


# --- the summary (AC-8, AC-4, REQ-5, REQ-6) -----------------------------------------------------------------------------------------------------


def test_ac_8_the_summary_has_one_row_per_post_with_slot_first_line_and_image_and_the_absent_inputs(world):
    write_week(world, **{"2027-10-13-tips": {"image": IMAGE_PATH}})
    Path(world["path"], IMAGE_PATH).write_bytes(PNG)
    run_week(world)
    bridge = deliver(world)
    assert bridge.logged == [] and len(bridge.sent) == 1
    [(chat, text, kw)] = bridge.sent
    assert chat == "telegram-1" and "actions" not in kw and "attachment" not in kw, "one message and no button: the summary approves nothing"
    assert text.count("Its approval card follows.") == 3
    for day, key in (("Mon", "2027-10-11-launch"), ("Wed", "2027-10-13-tips"), ("Fri", "2027-10-15-recap")):
        assert f"{day} 09:00 UTC-03:00: {FIRST[key]}" in text, text
    assert text.count("(image: yes)") == 1 and text.count("(image: no)") == 2
    assert "The week of 2027-10-11 on linkedin: 3 posts." in text
    assert "No trend scan was read for the week 2027-W41 (Monday 2027-10-11)." in text and "The recommendations that precede the week 2027-W41 (Monday 2027-10-11) were not read." in text
    assert "Each post is approved on its own card" in text
    assert records(world) == [] and len(records(world, "sent")) == 1, "the record moved to sent/"
    assert deliver(world).sent == [], "a summary is sent once"


def test_ac_4_with_trends_and_without_analytics_the_summary_says_the_previous_recommendations_were_not_read(world):
    write_week(world)
    project_file(world, "docs/marketing/trends.md", "# Trends\n\n- a trend\n")
    run_week(world)
    [(chat, text, kw)] = deliver(world).sent
    assert "were not read." in text and "2027-W41" in text and "No trend scan was read" not in text


def test_the_analytics_heading_is_what_makes_it_read_and_without_the_heading_it_is_still_said(world):
    write_week(world)
    project_file(world, "docs/marketing/trends.md", "# Trends\n")
    project_file(world, "docs/marketing/analytics.md", "# Analytics\n\n## Recommendations for next week\n\n- post at nine\n")
    run_week(world)
    [(chat, text, kw)] = deliver(world).sent
    assert "were not read" not in text and "No trend scan" not in text
    project_file(world, "docs/marketing/analytics.md", "# Analytics\n\n## Something else\n")
    run_week(world)
    [(chat, text, kw)] = deliver(world).sent
    assert "were not read." in text and "2027-W41" in text


def test_an_analysis_with_translated_headings_is_read(world):
    write_week(world)
    project_file(world, "docs/marketing/trends.md", "# Trends\n")
    project_file(world, "docs/marketing/analytics.md",
                 "# Analytics\n\n## Recomendações para a próxima semana\n1. Publicar na terça de manhã, como teste (log:7).\n")  # validate: allow english-only -- a translated analysis is the case under test
    run_week(world)
    [(chat, text, kw)] = deliver(world).sent
    assert "were not read" not in text, text


def test_a_translated_analysis_with_no_numbered_line_that_cites_the_log_is_still_not_read(world):
    write_week(world)
    project_file(world, "docs/marketing/trends.md", "# Trends\n")
    project_file(world, "docs/marketing/analytics.md",
                 "# Analytics\n\n1. A line before any section (log:1).\n\n## Semana 2\n\n| Post | Log |\n|---|---|\n| conta | log:7 |\n\n"
                 "## Recomendações para a próxima semana\n1. Publicar na terça de manhã.\n\n## Propostas\n- Parar a enquete (log:8).\n")  # validate: allow english-only -- a translated analysis is the case under test
    run_week(world)
    [(chat, text, kw)] = deliver(world).sent
    assert "were not read." in text and "2027-W41" in text, text


def test_an_analysis_with_the_english_heading_gives_the_same_summary_word_for_word(world):
    write_week(world)
    project_file(world, "docs/marketing/trends.md", "# Trends\n")
    project_file(world, "docs/marketing/analytics.md", "# Analytics\n\n## Recommendations for next week\n\n- post at nine\n")
    run_week(world)
    [(chat, text, kw)] = deliver(world).sent
    assert text == EXPECTED_SUMMARY


def test_the_summary_goes_only_to_the_senders_the_group_pending_is_permitted_for(world):
    write_week(world)
    run_week(world)
    bridge = FakeBridge({"id": "p1", "path": world["path"]})
    bridge.Ops.operations.permitted = staticmethod(lambda *a: False)
    try:
        messaging_publish.Notices(bridge).deliver()
    finally:
        bridge.Ops.operations.permitted = staticmethod(lambda *a: True)
    assert bridge.sent == [] and len(records(world)) == 1, "nobody may read what waits: the record stays pending"
    bridge = FakeBridge({"id": "p1", "path": world["path"]}, answers={"telegram-1": False})
    messaging_publish.Notices(bridge).deliver()
    assert len(bridge.sent) == 1 and len(records(world)) == 1, "a message that could not be sent is tried again"


def test_i8_a_record_that_fails_its_closed_form_is_never_sent_and_the_summary_code_approves_nothing(world):
    write_week(world)
    run_week(world)
    [pending] = list((Path(data_dir(world)) / "week-summaries" / "pending").glob("*.json"))
    broken = json.loads(pending.read_text())
    broken["posts"][0]["status"] = "approved"
    pending.write_text(json.dumps(broken), encoding="utf-8")
    assert deliver(world).sent == []
    import ast
    for name in ("week_summary.py", "week_document.py", "step_prepare_week.py", "step_week_post.py"):
        tree = ast.parse((st.REPO / "runtime" / name).read_text(encoding="utf-8"))
        assert not [n for n in ast.walk(tree) if isinstance(n, ast.Attribute) and n.attr in ("approve", "execute", "effect_done", "approval_add")], name
    text = (st.REPO / "runtime" / "messaging_publish.py").read_text(encoding="utf-8")
    assert ".approve" not in text and "execute" not in text


def test_attach_image_refusals_of_the_same_request_are_on_the_summary(world):
    write_week(world)
    task, request = week_task(world)
    s, conn = store(world)
    planted = {"post": path_of("2027-10-13-tips"), "image": "docs/assets/big.png", "limit": "image.max_bytes", "found": 9000, "allowed": 5000}
    # An attach-image task is planted directly: only its step state and kind matter to the service.
    now = "2027-10-01T00:00:00Z"
    conn.execute("INSERT INTO tasks (parent_id, key, step_kind, state, title, text, created_at, updated_at, step_state, agent) "
                 "VALUES (?, 'attach', 'attach-image', 'done', 't', 'x', ?, ?, ?, 'runtime')",
                 (request, now, now, json.dumps({"steps": {"attach": {"status": "done", "result": {"attached": [], "refused": [planted, {"post": "../etc", "limit": "x"}],
                                                                                                    "text_only": []}}}})))
    conn.commit()
    run_parent(world, task)
    [record] = records(world)
    assert record["attach_refused"] == [{"post": path_of("2027-10-13-tips"), "limit": "image.max_bytes", "found": 9000, "allowed": 5000}]
    [(chat, text, kw)] = deliver(world).sent
    assert f"The image of {path_of('2027-10-13-tips')} was not attached: image.max_bytes is 9000, allowed 5000." in text


# --- the token (REQ-17, AC-15) -----------------------------------------------------------------------------------------------------------------


def test_ac_15_a_token_expiring_before_the_third_slot_is_stated_and_the_third_post_gets_no_card(world):
    write_week(world)
    mode(world, check={"ready": True, "platform": "linkedin", "token_expires_at": "2027-10-14T12:00:00Z", "person_urn": "urn:li:person:standin"})
    task, request, out = run_week(world)
    assert out["ok"] is True
    assert sorted(c["step_args"]["post"] for c in children(world, request)) == [path_of("2027-10-11-launch"), path_of("2027-10-13-tips")]
    [record] = records(world)
    assert {p["key"]: p["status"] for p in record["posts"]}["2027-10-15-recap"] == "after_token"
    [(chat, text, kw)] = deliver(world).sent
    assert "The connection of the account that publishes ends on 2027-10-14, before the week's last post." in text and "The account's connection ends before this time: no card." in text
    assert "2027-10-15-recap" not in dry_run_keys(world), "the publisher was not asked about a post past the token"


def test_ac_15_an_expired_token_fails_the_step_after_a_summary_that_says_to_renew_and_opens_nothing(world):
    write_week(world)
    mode(world, check={"ready": True, "platform": "linkedin", "token_expires_at": "2020-01-01T00:00:00Z", "person_urn": "urn:li:person:standin"})
    task, request, out = run_week(world)
    assert out["ok"] is False and out["code"] == "not_configured" and "auth.py" in failure_next(world, task)
    s, conn = store(world)
    assert s.task_get(conn, task)["state"] == "failed" and children(world, request) == [] and open_decisions(world) == []
    [record] = records(world)
    assert record["token"] == {"problem": "not_configured"} and {p["status"] for p in record["posts"]} == {"not_configured"}
    [(chat, text, kw)] = deliver(world).sent
    assert "The account that publishes is not connected, or its connection ended. Connect it" in text and "No card: the account that publishes is not connected." in text
    assert dry_run_keys(world) == []
    mode(world)      # the person renewed the token, and starts the task again: it is checked again, not read as before
    again = run_parent(world, task)
    assert again["ok"] is True and len(children(world, request)) == 3


# --- the limits (AC-22, NFR-1) -----------------------------------------------------------------------------------------------------------------


def test_ac_22_a_post_over_3000_or_a_comment_over_1250_is_refused_before_any_card_with_the_limit_named(world):
    write_week(world, **{"2027-10-13-tips": {"text": "x" * 3001}, "2027-10-15-recap": {"comment": "y" * 1251}})
    task, request, out = run_week(world)
    assert out["ok"] is True
    assert [c["step_args"]["post"] for c in children(world, request)] == [path_of("2027-10-11-launch")]
    found = {p["key"]: p for p in records(world)[0]["posts"]}
    assert (found["2027-10-13-tips"]["reason"], found["2027-10-13-tips"]["found"], found["2027-10-13-tips"]["allowed"]) == ("post_characters", 3001, 3000)
    assert (found["2027-10-15-recap"]["reason"], found["2027-10-15-recap"]["found"], found["2027-10-15-recap"]["allowed"]) == ("comment_characters", 1251, 1250)
    assert set(dry_run_keys(world)) == {"2027-10-11-launch"}, "the publisher was never asked about the two"
    [(chat, text, kw)] = deliver(world).sent
    assert "the post has 3001 characters, more than 3000" in text and "the first comment has 1251 characters, more than 1250" in text
    assert "x" * 101 not in text and "y" * 30 not in text, "only the first line, cut, is on the summary"


def test_a_post_at_the_limits_is_prepared(world):
    write_week(world, **{"2027-10-13-tips": {"text": "x" * 3000, "comment": "y" * 1250}})
    task, request, out = run_week(world)
    assert len(children(world, request)) == 3


@pytest.mark.parametrize("change,reason", [({"status": "blocked: not approved"}, "blocked"), ({"slot": "no time here"}, "slot_unreadable")])
def test_a_blocked_post_or_one_with_no_readable_slot_is_refused_with_no_card(world, change, reason):
    write_week(world)
    if "status" in change:
        write_content(world, "2027-10-13-tips", status=change["status"])
    else:
        write_content(world, "2027-10-13-tips", slot=change["slot"])
    task, request, out = run_week(world)
    found = {p["key"]: p for p in records(world)[0]["posts"]}
    assert found["2027-10-13-tips"]["status"] == "refused" and found["2027-10-13-tips"]["reason"] == reason and len(children(world, request)) == 2


def test_a_key_the_publisher_already_holds_is_refused_and_not_asked_twice(world):
    write_week(world)
    ledger_file = world["provider"] / "standin-ledger.json"
    ledger_file.write_text(json.dumps({"entries": {"2027-10-13-tips": {"status": "published", "post_urn": "urn:li:share:1"}}}), encoding="utf-8")
    task, request, out = run_week(world)
    found = {p["key"]: p for p in records(world)[0]["posts"]}
    assert found["2027-10-13-tips"]["reason"] == "already_published" and len(children(world, request)) == 2


# --- the card of a post (AC-9, AC-11, AC-23, AC-29) --------------------------------------------------------------------------------------------


def test_ac_9_an_approval_with_any_other_hash_publishes_nothing_and_the_post_still_waits(world):
    write_week(world)
    run_week(world)
    first, second = decision_of(world, "2027-10-11-launch"), decision_of(world, "2027-10-13-tips")
    accept(world["path"], {"messaging": ["read", "approve-effect-publish"]})
    for channel in ("terminal", "page", "messaging"):
        for typed in (second["payload_sha256"], "0" * 64):
            with pytest.raises(ops_core.OpsError) as refused:
                ops.approve(world["path"], first["id"], sha256=typed, channel=channel, sender="telegram:830461975213" if channel == "messaging" else None)
            assert "nothing was approved" in str(refused.value), (channel, str(refused.value))
    assert scheduled_jobs(world) == [] and confirmed(world) == [] and posts(world) == []
    s, conn = store(world)
    assert s.pending_get(conn, first["id"])["status"] == "open"


def test_ac_11_a_text_only_post_card_has_the_whole_text_and_a_button_bound_to_its_hash_only_with_the_grant(world):
    write_week(world)
    run_week(world)
    item = decision_of(world, "2027-10-13-tips")
    full = ops.pending(world["path"], item["id"])
    assert full["effect_word"] == "publish" and full["effect_on_cards"] is True
    assert has_label(card_of(world, item)) is False and cards.EFFECT_LINE in card_of(world, item)["message"]["text"]
    accept(world["path"], {"messaging": ["read", "approve-effect-publish"]})
    card = card_of(world, item)
    assert has_label(card) is True
    assert FIRST["2027-10-13-tips"] in card["message"]["text"] and COMMENTS["2027-10-13-tips"] in card["message"]["text"]
    assert item["payload_sha256"] in json.dumps(card["message"]["actions"]) or item["payload_sha256"] in card["message"]["text"]


def test_ac_23_a_weeks_post_decision_reaches_the_card_on_the_next_notice_tick(world):
    assert messaging.DEFAULT_NOTICE_EVERY == 60
    write_week(world)
    run_week(world)
    accept(world["path"], {"messaging": ["read", "approve-effect-publish"]})
    items = [i for i in ops.pending(world["path"])["pending"] if i.get("kind") == "effect"]
    assert len(items) == 3, "the bridge's tick reads the pending decisions: all three are there at once"
    for item in items:
        assert has_label(card_of(world, item)) is True


def test_ac_29_three_posts_approved_third_then_first_are_published_at_their_slots_and_the_second_is_not(world):
    write_week(world)
    task, request, out = run_week(world)
    first, second, third = (decision_of(world, k) for k in SLOTS)
    approve(world, third)
    approve(world, first)
    assert jobs_of(world) == ["publish-2027-10-11-launch", "publish-2027-10-15-recap"]
    assert confirmed(world) == [] and posts(world) == []
    assert fire_post(world, "2027-10-11-launch") == 0 and fire_post(world, "2027-10-15-recap") == 0
    assert len(posts(world)) == 2 and len(confirmed(world)) == 2
    s, conn = store(world)
    assert s.pending_get(conn, second["id"])["status"] == "open" and "publish-2027-10-13-tips" not in jobs_of(world)
    listed = ops.pending(world["path"])["pending"]
    assert task not in {i.get("task_id") for i in listed}, "the week's own task has no decision"


def test_i2_a_post_of_a_week_is_prepared_exactly_as_a_single_post_is(world):
    write_week(world)
    task, request, out = run_week(world)
    [kid] = [k for k in children(world, request) if k["step_args"]["post"] == path_of("2027-10-11-launch")]
    ctx = ops_core.context(world["path"])
    single = steps.add_task(ctx["store"], ctx["conn"], "publish-post", {"post": path_of("2027-10-11-launch"), "platform": "linkedin"}, key="publish",
                            title="Publish", text="x")
    ops_steps.run_step(world["path"], single["task"])
    a, b = effect_doc(world, kid["id"]), effect_doc(world, single["task"])
    assert {**a, "task": 0} == {**b, "task": 0}
    kind, plain = steps.REGISTRY["week-post"], steps.REGISTRY["publish-post"]
    assert kind.executors["prepare"] is plain.executors["prepare"] is step_publish_post.prepare_post
    assert kind.gates["publish"].open is plain.gates["publish"].open is step_publish_post.open_post and kind.gates["publish"].redo == "prepare"
    assert kind.check is step_publish_post.check and plain.unattended is False and kind.unattended is True


# --- what changes after the preparation (break tests) ------------------------------------------------------------------------------------------


def test_break_content_changed_after_preparation_is_stale_and_schedules_nothing(world):
    write_week(world)
    task, request, out = run_week(world)
    item = decision_of(world, "2027-10-11-launch")
    write_content(world, "2027-10-11-launch", text="A different post entirely.")
    with pytest.raises(ops_core.OpsError) as stopped:
        approve(world, item)
    assert "is not the one the task read" in str(stopped.value) and scheduled_jobs(world) == []
    s, conn = store(world)
    [kid] = [k for k in children(world, request) if k["step_args"]["post"] == path_of("2027-10-11-launch")]
    assert s.task_get(conn, kid["id"])["state"] == "ready"


def test_break_image_bytes_changed_after_preparation_schedule_nothing(world):
    write_week(world, **{"2027-10-11-launch": {"image": IMAGE_PATH}})
    Path(world["path"], IMAGE_PATH).write_bytes(PNG)
    run_week(world)
    item = decision_of(world, "2027-10-11-launch")
    Path(world["path"], IMAGE_PATH).write_bytes(PNG + b" changed")
    with pytest.raises(ops_core.OpsError):
        approve(world, item)
    assert scheduled_jobs(world) == [] and confirmed(world) == []


def test_break_an_effect_file_edited_on_disk_is_not_the_approved_one(world):
    write_week(world)
    task, request, out = run_week(world)
    item = decision_of(world, "2027-10-11-launch")
    cfg = ops_core.context(world["path"])["cfg"]
    s, conn = store(world)
    [kid] = [k for k in children(world, request) if k["step_args"]["post"] == path_of("2027-10-11-launch")]
    file = Path(ops_step_effects.effect_dir(cfg, kid["id"], 0)) / "effect.json"
    doc = json.loads(file.read_text(encoding="ascii"))
    doc["text"] = "Buy now at a discount\n"
    file.write_text(json.dumps(doc), encoding="ascii")
    with pytest.raises(Exception):
        approve(world, item)
    assert scheduled_jobs(world) == [] and confirmed(world) == [] and posts(world) == []


def test_break_an_approval_after_the_slot_is_late_and_schedules_nothing(world, monkeypatch):
    write_week(world)
    run_week(world)
    item = decision_of(world, "2027-10-11-launch")
    monkeypatch.setattr(effect_publish, "now", lambda: SLOT_AT + datetime.timedelta(minutes=1))
    with pytest.raises(ops_core.OpsError) as late:
        approve(world, item)
    assert "Publish now, or at the next free slot of the week?" in str(late.value) or "has passed" in str(late.value)
    assert scheduled_jobs(world) == [] and confirmed(world) == []


def test_break_a_token_expired_at_approval_time_publishes_nothing(world):
    write_week(world)
    run_week(world)
    item = decision_of(world, "2027-10-11-launch")
    mode(world, check={"ready": True, "token_expires_at": "2020-01-01T00:00:00Z"})
    with pytest.raises(ops_core.OpsError) as refused:
        approve(world, item)
    assert "token has expired" in str(refused.value) and refused.value.code == 3
    s, conn = store(world)
    assert s.pending_get(conn, item["id"])["status"] == "open" and scheduled_jobs(world) == []


def test_break_a_late_slot_at_preparation_gets_no_card(world):
    write_week(world)
    write_content(world, "2027-10-11-launch", slot="2026-01-05T09:00:00-03:00")
    write_calendar(world, [row(1, "2027-10-11T09:00:00-03:00", path_of("2027-10-11-launch"))])
    task, request, out = run_week(world)
    assert out["ok"] is True and children(world, request) == [] and dry_run_keys(world) == []
    assert records(world)[0]["posts"][0]["status"] == "late"


# --- the service, the state, the brake ---------------------------------------------------------------------------------------------------------


def test_a_week_with_one_post_rejected_and_two_approved_is_done_and_the_two_jobs_stay(world):
    write_week(world)
    task, request, out = run_week(world)
    first, second, third = (decision_of(world, k) for k in SLOTS)
    approve(world, first)
    approve(world, third)
    ops.reject(world["path"], second["id"])
    s, conn = store(world)
    assert s.task_get(conn, request)["state"] == "done"
    assert jobs_of(world) == ["publish-2027-10-11-launch", "publish-2027-10-15-recap"]


def test_the_week_service_adds_only_week_posts_to_the_callers_own_request(world):
    write_week(world)
    ctx = ops_core.context(world["path"])
    unbound = ops_step_seams.WeekPosts(ctx)
    assert {n for n in dir(unbound) if not n.startswith("_")} == {"add", "added", "bound", "live", "refusals", "summary"}
    task, request = week_task(world)
    other = steps.add_task(ctx["store"], ctx["conn"], "publish-post", ARGS, key="publish", title="p", text="x")["task"]
    for caller in (None, other, task, 99999):      # no task at all; a publish-post task; a prepare-week task that is not running; no such task
        week = unbound if caller is None else unbound.bound(caller)
        with pytest.raises(ops_step_seams.StepServiceError) as refused:
            week.add(path_of("2027-10-11-launch"), "linkedin")
        assert refused.value.code == "refused"
    assert children(world, request) == []
    ctx["store"].step_task_move(ctx["conn"], task, state="running")
    week = unbound.bound(task)
    for bad in ("docs/other/x.md", "../x", 5):
        with pytest.raises(ops_step_seams.StepServiceError):
            week.add(bad, "linkedin")
    made = week.add(path_of("2027-10-11-launch"), "linkedin")
    assert made["added"] is True and made["state"] in ("planned", "ready")
    again = week.add(path_of("2027-10-11-launch"), "linkedin")
    assert again["added"] is False and again["task"] == made["task"]
    with pytest.raises(ops_step_seams.StepServiceError) as conflict:
        week.add(path_of("2027-10-11-launch"), "other")
    assert conflict.value.code == "post_conflict"
    [kid] = children(world, request)
    assert kid["parent_id"] == request and week.added() == [{"task": kid["id"], "key": kid["key"], "content": path_of("2027-10-11-launch"), "state": kid["state"]}]


def test_the_service_of_a_context_is_bound_to_the_task_that_runs(world):
    """The task id comes from the Context, never from an argument: a step of another kind that asks the `week` service gets a refusal, and the service
    of a running prepare-week task writes into that task's own request only."""
    write_week(world)
    ctx = ops_core.context(world["path"])
    other = steps.add_task(ctx["store"], ctx["conn"], "publish-post", ARGS, key="publish", title="p", text="x")["task"]
    task, request = week_task(world)
    ctx["store"].step_task_move(ctx["conn"], task, state="running")
    for_other = ops_steps._context(ctx, ctx["store"].task_get(ctx["conn"], other)).services["week"]
    with pytest.raises(ops_step_seams.StepServiceError):
        for_other.add(path_of("2027-10-11-launch"), "linkedin")
    with pytest.raises(TypeError):
        for_other.add(task, path_of("2027-10-11-launch"), "linkedin", "extra")
    with pytest.raises(ops_step_seams.StepServiceError) as again:      # a bound service cannot be bound to another task
        for_other.bound(task)
    assert again.value.code == "refused"
    mine = ops_steps._context(ctx, ctx["store"].task_get(ctx["conn"], task)).services["week"]
    assert mine.add(path_of("2027-10-11-launch"), "linkedin")["added"] is True
    assert [k["parent_id"] for k in children(world, request)] == [request]


def test_open_twice_adds_no_second_task(world, monkeypatch):
    write_week(world)
    real = ops_step_seams.WeekPosts.summary
    state = {"fail": True}

    def flaky(self, *args):
        if state["fail"]:
            state["fail"] = False
            raise ops_step_seams.StepServiceError("summary_refused")
        return real(self, *args)
    monkeypatch.setattr(ops_step_seams.WeekPosts, "summary", flaky)
    task, request = week_task(world)
    first = run_parent(world, task)
    assert first["ok"] is False and first["code"] == "summary_refused" and len(children(world, request)) == 3
    again = run_parent(world, task)
    assert again["ok"] is True and len(children(world, request)) == 3 and len(records(world)) == 1


def test_no_post_text_is_in_the_step_state(world):
    write_week(world, **{"2027-10-13-tips": {"text": "x" * 3001}})
    task, request, out = run_week(world)
    s, conn = store(world)
    state = json.dumps(s.task_get(conn, task)["step_state"])
    for needle in list(FIRST.values()) + [c for c in COMMENTS.values() if c] + ["The rest of the post", "xxxxxxxxxx"]:
        assert needle not in state, needle
    assert needle not in json.dumps(out, default=str)
    for kid in children(world, request):
        assert FIRST[kid["step_args"]["post"].rsplit("/", 1)[1][:-3]] not in json.dumps(s.task_get(conn, kid["id"])["step_state"])


def test_the_week_kinds_are_unattended_and_held_only_by_the_brake(world):
    write_week(world)
    task, request = week_task(world)
    ctx = ops_core.context(world["path"])
    row_ = ctx["store"].task_get(ctx["conn"], task)
    assert ops_steps.held_reason(ctx, row_) is None and ops_steps.held_reason(ctx, {"step_kind": "week-post"}) is None
    assert ops_steps.held_reason(ctx, {"step_kind": "publish-post"}) is not None, "a single post still starts by hand"
    ops_steps.set_steps_mode(world["path"], "stopped")
    assert ops_steps.held_reason(ops_core.context(world["path"]), row_) == "stopped"
    assert ops_steps.held_reason(ops_core.context(world["path"]), {"step_kind": "week-post"}) == "stopped"


def test_a_cancelled_week_request_withdraws_its_scheduled_posts(world):
    write_week(world)
    task, request, out = run_week(world)
    approve(world, decision_of(world, "2027-10-11-launch"))
    approve(world, decision_of(world, "2027-10-15-recap"))
    assert len(jobs_of(world)) == 2
    done = ops.cancel(world["path"], request, channel="page")
    assert sorted(w["job"] for w in done["withdrawn"]) == ["publish-2027-10-11-launch", "publish-2027-10-15-recap"]
    assert jobs_of(world) == [] and confirmed(world) == [] and posts(world) == []


def test_the_constants_agree():
    assert week_document.LEAD_SECONDS == publish_schedule.LEAD_SECONDS
    assert ops_step_seams.WEEK_CHILD_KIND == step_week_post.NAME == "week-post" and ops_step_seams.WEEK_PARENT_KIND == step_prepare_week.NAME == "prepare-week"
    assert ops_step_seams.ATTACH_KIND == st.load("step_attach_image").KIND.name
    assert "week-post" in publish_withdraw.STEP_KINDS and "publish-post" in publish_withdraw.STEP_KINDS and publish_withdraw.STEP_KIND == "publish-post"
    assert step_prepare_week.CHILD == {"publish": "week-post"} and week_document.MODES == ("publish", "manual-none", "manual-chosen")


def test_the_two_kinds_register_once_and_publish_post_is_not_registered_twice():
    names = steps.load_builtin()
    assert names.count("publish-post") == 1 and names.count("week-post") == 1 and names.count("prepare-week") == 1


# --- review of PR #1222 ------------------------------------------------------------------------------------------------------------------------


def test_a_retry_after_a_failed_open_reads_the_week_again_and_gives_a_post_that_is_now_late_no_card(world, monkeypatch):
    write_week(world)
    real = ops_step_seams.WeekPosts.add
    state = {"fail": True}

    def flaky(self, *args):
        if state["fail"]:
            state["fail"] = False
            raise ops_step_seams.StepServiceError("refused")
        return real(self, *args)
    monkeypatch.setattr(ops_step_seams.WeekPosts, "add", flaky)
    task, request = week_task(world)
    first = run_parent(world, task)
    assert first["ok"] is False and children(world, request) == []
    write_content(world, "2027-10-11-launch", slot="2026-01-05T09:00:00-03:00")      # the slot has passed since the first try
    again = run_parent(world, task)
    assert again["ok"] is True
    assert [k["key"] for k in children(world, request)] == [week_document.child_key(k) for k in SLOTS if k != "2027-10-11-launch"]
    [record] = records(world)
    assert {p["key"]: p["status"] for p in record["posts"]}["2027-10-11-launch"] == "late"


def test_a_second_preparation_of_a_week_opens_no_second_card_for_a_post_whose_card_is_open(world):
    write_week(world)
    task, request, out = run_week(world)
    assert out["ok"] is True and len(open_decisions(world)) == 3
    second, second_request = week_task(world)
    out = run_parent(world, second)
    assert out["ok"] is True and children(world, second_request) == [] and len(open_decisions(world)) == 3
    latest = records(world)[-1]
    assert [p["status"] for p in latest["posts"]] == ["already_open"] * 3
    assert [key for key, _ in week_summary.lines(latest)].count("WEEK_SUMMARY_POST_ALREADY_OPEN") == 3


def test_the_token_line_says_what_the_person_does_in_both_languages():
    for tag in ("en", "pt-BR"):
        table = json.loads((st.REPO / "runtime" / "phrases_parts" / f"pb22.{tag}.json").read_text(encoding="utf-8"))["table"]
        for sentence in (table["WEEK_SUMMARY_TOKEN"],):
            assert "this step" not in sentence and "este passo" not in sentence
        assert "again" in table["WEEK_SUMMARY_TOKEN"] or "de novo" in table["WEEK_SUMMARY_TOKEN"]
