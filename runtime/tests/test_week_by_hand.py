"""A week that could not be prepared because the publisher is not connected, turned into a week published by hand (`retry --by-hand`: runtime/ops.py `retry`,
providers/store/sqlite.py `task_retry`, runtime/step_prepare_week.py). The world is test_prepare_week_manual.py's; the publisher resolves and its check says it is
not connected. Every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_week_by_hand.py
"""
from __future__ import annotations

from pathlib import Path

import pytest

import standin_tree as st
from standin_publisher import PUBLISHER
from test_prepare_week import SLOTS, approve, children, data_dir, decision_of, open_decisions, records, run_parent, run_week, store, week_task, write_week
from test_prepare_week_manual import NOW, set_clock, waiting
from test_publish_post import effect_publish, fire, ops, ops_core, ops_steps, posts, scheduled_jobs, steps, world  # noqa: F401  (the fixture)

ops_step_seams = st.load("ops_step_seams")
phrases = st.load("phrases")
refusal_note = st.load("refusal_note")
ops_waits = st.load("ops_waits")
ops_step_week = st.load("ops_step_week")
week_summary = st.load("week_summary")


class NotConnected:
    """A publisher that resolves, and whose check says it is not set up or its connection ended."""

    def __init__(self):
        self.seen = []

    def provider(self, platform):
        self.seen.append("provider")

    def check(self, platform):
        self.seen.append("check")
        raise ops_step_seams.StepServiceError("not_configured", "not connected")

    def preview(self, content, platform):
        self.seen.append("preview")
        raise AssertionError("a publisher that is not connected is asked for no dry run")


@pytest.fixture
def unconnected(world, monkeypatch):  # noqa: F811
    set_clock(monkeypatch, NOW)
    publisher = NotConnected()
    current = ops_step_seams.services
    monkeypatch.setattr(ops_step_seams, "services", lambda ctx: {**current(ctx), "publisher": publisher})
    world["publisher"] = publisher
    yield world


def task_row(world, task):
    s, conn = store(world)
    return s.task_get(conn, task)


def failed_week(world):
    write_week(world)
    task, request = week_task(world)
    out = run_parent(world, task)
    assert out["ok"] is False and out["code"] == "not_configured", out
    return task, request


def test_the_failed_step_says_the_account_is_not_connected_and_names_the_second_way(unconnected):
    task, _ = failed_week(unconnected)
    note = task_row(unconnected, task)["note"]
    assert phrases.en("BY_HAND_NOT_CONNECTED") in note and f"retry --task {task} --by-hand" in note
    said = refusal_note.note(task_row(unconnected, task), None, "pt-BR")
    assert phrases.TABLE["pt-BR"]["BY_HAND_NOT_CONNECTED"] in said and f"--task {task} --by-hand" in said
    assert "--by-hand" not in refusal_note.note(task_row(unconnected, task), None, "pt-BR", phone=True)


def test_retry_by_hand_ends_with_one_hand_over_a_post_and_no_decision(unconnected):
    task, request = failed_week(unconnected)
    before, args = list(unconnected["publisher"].seen), task_row(unconnected, task)["step_args"]
    out = ops.retry(unconnected["path"], task, by_hand=True, channel="terminal")
    assert out["state"] == "ready"
    row = task_row(unconnected, task)
    assert row["step_args"] == {**args, "manual": "yes"}
    assert row["note"] == phrases.en("BY_HAND_CHOSEN") and row["step_state"]["steps"] == {}      # it begins at `read`, not at the step that failed
    out = run_parent(unconnected, task)
    assert out["ok"] is True and out.get("done") is True, out
    assert unconnected["publisher"].seen == before      # no `check`, no `preview`, nothing asked at all
    assert [r["state"] for r in waiting(unconnected)] == ["waiting"] * len(SLOTS)
    assert open_decisions(unconnected) == [] and children(unconnected, request) == [] and scheduled_jobs(unconnected) == []
    assert task_row(unconnected, task)["step_state"]["steps"]["read"]["result"]["mode"] == "manual-chosen"


@pytest.mark.parametrize("channel", ["chat", "messaging", "mcp", None])
def test_by_hand_is_refused_outside_the_terminal_and_the_page(unconnected, channel):
    task, _ = failed_week(unconnected)
    before = task_row(unconnected, task)
    with pytest.raises(ops_core.OpsError):
        ops.retry(unconnected["path"], task, by_hand=True, channel=channel, sender="telegram:830461975213")
    with pytest.raises(ops_core.OpsError, match="in the terminal or on the page"):      # also where the channel's policy would let a plain retry through
        ops_waits.retry(ops_core.context(unconnected["path"]), task, True, channel)
    assert task_row(unconnected, task) == before


def test_by_hand_is_taken_from_the_page(unconnected):
    task, _ = failed_week(unconnected)
    assert ops.retry(unconnected["path"], task, by_hand=True, channel="page")["state"] == "ready"


@pytest.mark.parametrize("change", [
    "UPDATE tasks SET step_kind = 'attach-image' WHERE id = ?",
    "UPDATE tasks SET step_state = replace(step_state, '\"not_configured\"', '\"provider_failed\"') WHERE id = ?",
    "UPDATE tasks SET state = 'done' WHERE id = ?",
])
def test_by_hand_is_refused_for_a_task_that_does_not_wait_for_an_account(unconnected, change):
    task, _ = failed_week(unconnected)
    s, conn = store(unconnected)
    conn.execute(change, (task,))
    conn.commit()
    before = task_row(unconnected, task)
    with pytest.raises(ops_core.OpsError) as refused:
        ops.retry(unconnected["path"], task, by_hand=True, channel="terminal")
    assert str(refused.value) == phrases.en("BY_HAND_NOT_WAITING")
    assert task_row(unconnected, task) == before


def test_a_plain_retry_is_as_before(unconnected):
    task, _ = failed_week(unconnected)
    args = task_row(unconnected, task)["step_args"]
    assert ops.retry(unconnected["path"], task, channel="terminal")["state"] == "ready"
    row = task_row(unconnected, task)
    assert row["step_args"] == args and "manual" not in args and row["note"] is None and "read" in row["step_state"]["steps"]
    assert data_dir(unconnected) and ops_steps.run_step(unconnected["path"], task, unattended=True)["code"] == "not_configured"


def test_the_terminal_takes_the_flag(unconnected):
    cli = st.load("cli")
    task, _ = failed_week(unconnected)
    assert cli.run(["retry", "--project", unconnected["path"], "--task", str(task), "--by-hand"])["state"] == "ready"
    assert task_row(unconnected, task)["step_args"]["manual"] == "yes"


def test_a_week_whose_posts_already_had_a_task_is_handed_over_once_and_its_request_ends(world, monkeypatch):  # noqa: F811
    """The first run added the `week-post` tasks and failed after that; the next one found the account not connected. By hand, those tasks must not publish too."""
    set_clock(monkeypatch, NOW)
    write_week(world)
    task, request = week_task(world)
    decision = steps.add_task(*[ops_core.context(world["path"])[k] for k in ("store", "conn")], "design-decision", {"week": "2027-W41"}, key="decision",
                              title="Record the direction", text="Record it.", request_id=request, depends_on=["publish"])["task"]
    with monkeypatch.context() as broken:
        def refuse(self, cycle, record):
            raise ops_step_seams.StepServiceError("summary_refused", "no")
        broken.setattr(ops_step_week.WeekPosts, "summary", refuse)
        assert run_parent(world, task)["code"] == "summary_refused"
    assert [c["state"] for c in children(world, request)] == ["planned"] * len(SLOTS)
    current = ops_step_seams.services
    monkeypatch.setattr(ops_step_seams, "services", lambda ctx: {**current(ctx), "publisher": NotConnected()})
    assert run_parent(world, task)["code"] == "not_configured"
    ops.retry(world["path"], task, by_hand=True, channel="terminal")
    assert [c["state"] for c in children(world, request)] == ["cancelled"] * len(SLOTS)
    assert run_parent(world, task)["done"] is True
    assert [r["state"] for r in waiting(world)] == ["waiting"] * len(SLOTS)
    for child in children(world, request):      # a cancelled post's task cannot be run, so there is nothing to approve and nothing to schedule
        assert ops_steps.run_step(world["path"], child["id"], unattended=True)["ran"] is None
    assert open_decisions(world) == [] and scheduled_jobs(world) == []
    ops_steps.run_step(world["path"], decision, unattended=True)
    assert task_row(world, decision)["state"] == "done" and task_row(world, request)["state"] == "done"


def test_the_short_answer_about_the_state_says_the_whole_sentence_and_the_phone_has_no_command(unconnected):
    task, _ = failed_week(unconnected)
    row = task_row(unconnected, task)
    said = {**row, "note": refusal_note.note(row)}
    sentence = phrases.en("BY_HAND_NOT_CONNECTED")
    assert refusal_note.whole([said]) == {task: said["note"].rstrip(".")} and "--by-hand" in said["note"]
    assert refusal_note.whole([said], None, True) == {task: sentence.rstrip(".")}
    assert refusal_note.whole([{**row, "note": sentence}]) == {task: sentence.rstrip(".")}


def test_the_tasks_row_offers_by_hand_only_where_the_retry_takes_it(unconnected):
    task, _ = failed_week(unconnected)
    assert ops.task(unconnected["path"], task)["task"]["by_hand"] is True
    ops.retry(unconnected["path"], task, by_hand=True, channel="page")
    assert "by_hand" not in ops.task(unconnected["path"], task)["task"]


def test_by_hand_cancels_only_the_posts_of_its_own_step_when_a_request_has_two(unconnected):
    task, request = failed_week(unconnected)
    ctx = ops_core.context(unconnected["path"])
    add = lambda kind, key, args, after: steps.add_task(ctx["store"], ctx["conn"], kind, args, key=key, title=key, text="Do it.", request_id=request,  # noqa: E731
                                                        depends_on=after)["task"]
    other = add("prepare-week", "publish-two", {"week": "2027-W42", "platform": "linkedin"}, [])
    mine = add("week-post", "post-one", {"post": "docs/marketing/content/2027-10-11-launch.md", "platform": "linkedin"}, ["publish"])
    theirs = add("week-post", "post-two", {"post": "docs/marketing/content/2027-10-18-next.md", "platform": "linkedin"}, ["publish-two"])
    ops.retry(unconnected["path"], task, by_hand=True, channel="terminal")
    assert task_row(unconnected, mine)["state"] == "cancelled" and task_row(unconnected, theirs)["state"] == "planned"
    assert task_row(unconnected, other)["state"] != "cancelled"


# ---- a publisher that could not be asked at all (#1695): its program does not start, or gives no answer in time -------------------------------------
NO_START = "raise SystemExit({code})\n"      # a launcher that could not fetch the program's packages ends so, before one line of the program runs
NO_ANSWER = "import sys, time\nif '--check' in sys.argv: time.sleep(30)\n"


@pytest.fixture
def real(world, monkeypatch):  # noqa: F811
    """The world with the real PublisherReader over the stand-in publisher's file, which a test breaks."""
    set_clock(monkeypatch, NOW)
    write_week(world)
    yield world


def break_publisher(world, text):
    """The stand-in publisher with `text` before its first import: the file still names its platform, so it still resolves."""
    assert "\nimport " in PUBLISHER
    (world["provider"] / "standin.py").write_text(PUBLISHER.replace("\nimport ", "\n" + text + "import ", 1), encoding="utf-8")


@pytest.mark.parametrize("code", (1, 2))
def test_a_publisher_that_cannot_start_offers_the_week_by_hand_and_the_request_ends(real, code):
    break_publisher(real, NO_START.format(code=code))
    task, request = week_task(real)
    out = run_parent(real, task)
    assert out["ok"] is False and out["code"] == "not_asked", out
    row = task_row(real, task)
    said = refusal_note.note(row)
    assert phrases.en("BY_HAND_NOT_ASKED") in said and f"retry --task {task} --by-hand" in said and "auth.py" not in said
    assert phrases.TABLE["pt-BR"]["BY_HAND_NOT_ASKED"] in refusal_note.note(row, None, "pt-BR")
    assert refusal_note.whole([{**row, "note": said}], None, True) == {task: phrases.en("BY_HAND_NOT_ASKED").rstrip(".")}
    assert ops.task(real["path"], task)["task"]["by_hand"] is True
    ops.retry(real["path"], task, by_hand=True, channel="terminal")
    assert run_parent(real, task)["done"] is True
    assert task_row(real, request)["state"] == "done" and open_decisions(real) == [] and scheduled_jobs(real) == []


def test_a_publisher_that_gives_no_answer_offers_the_week_by_hand(real, monkeypatch):
    monkeypatch.setattr(ops_step_seams, "PUBLISHER_TIMEOUT", 2)
    break_publisher(real, NO_ANSWER)
    task, _ = week_task(real)
    assert run_parent(real, task)["code"] == "not_asked"


@pytest.mark.parametrize("code, word", ((1, "provider_failed"), (2, "refused")))
def test_a_publisher_that_starts_and_fails_stays_as_it_was(real, code, word):
    break_publisher(real, f"import sys\nraise SystemExit(0 if '--help' in sys.argv else {code})\n")
    task, _ = week_task(real)
    out = run_parent(real, task)
    assert out.get("code") == word, out
    with pytest.raises(ops_core.OpsError):
        ops.retry(real["path"], task, by_hand=True, channel="terminal")


def handed(world):
    """The keys of the posts handed over to the person, by the newest summary of a week published by hand."""
    [record] = [r for r in records(world) if r["mode"] != "publish"]
    return {p["key"] for p in record["posts"] if p["status"] == "handover"}


def by_hand(world, path, monkeypatch):
    """A second request for the same week that ends published by hand, by the path: a publisher that cannot start, or an account not connected."""
    if path == "not_started":
        break_publisher(world, NO_START.format(code=2))
    else:
        current = ops_step_seams.services
        monkeypatch.setattr(ops_step_seams, "services", lambda ctx: {**current(ctx), "publisher": NotConnected()})
    task, _ = week_task(world)
    assert run_parent(world, task)["code"] == ("not_asked" if path == "not_started" else "not_configured")
    ops.retry(world["path"], task, by_hand=True, channel="terminal")
    assert run_parent(world, task)["done"] is True
    return task


@pytest.mark.parametrize("path", ("not_started", "not_connected"))
@pytest.mark.parametrize("outcome", ("unknown_and_out", "withdrawn"))
def test_a_post_an_earlier_week_scheduled_is_not_handed_over_after_its_task_was_cancelled(real, monkeypatch, path, outcome):
    """Week 1 schedules one post: the answer of the call that sets the job is lost, the post goes out at its slot and the person rejects the decision
    that stayed open (the withdrawal is `not_cancelled`); or the job is set and then the request's post is withdrawn cleanly, which nothing records,
    so it is held back too. Week 2, by hand, hands over the other posts only."""
    run_week(real)
    first, *others = list(SLOTS)
    real_scheduler = effect_publish.Call.scheduler

    def lost(self, verb, args):
        answer = real_scheduler(self, verb, args)
        if verb == "schedule" and "--confirmed" in args:
            raise effect_publish.UnknownError("the scheduler did not answer")
        return answer

    item = decision_of(real, first)
    with monkeypatch.context() as broken:
        broken.setattr(effect_publish.Call, "scheduler", lost)
        with pytest.raises(ops_core.OpsError):
            approve(real, item)
    if outcome == "unknown_and_out":
        fire(real, key=first)
        assert len(posts(real)) == 1
    out = ops.reject(real["path"], item["id"], "no")
    assert out["withdrawn"][0]["state"] == ("not_cancelled" if outcome == "unknown_and_out" else "cancelled"), out
    for key in others:      # their cards are refused before any job was set: nothing holds them back
        ops.reject(real["path"], decision_of(real, key)["id"], "no")
    by_hand(real, path, monkeypatch)
    assert handed(real) == set(others)


@pytest.mark.parametrize("state", ("done", "waiting", "blocked"))
def test_a_post_with_a_task_that_may_have_reached_the_publisher_is_not_handed_over_and_the_others_are(real, monkeypatch, state):
    ctx = ops_core.context(real["path"])
    first, *others = list(SLOTS)
    other = steps.add_task(ctx["store"], ctx["conn"], "publish-post", {"post": f"docs/marketing/content/{first}.md", "platform": "linkedin"},
                           key="one", title="One post", text="Publish it.")["task"]
    s, conn = store(real)
    with conn:
        conn.execute("UPDATE tasks SET state = ? WHERE id = ?", (state, other))
    by_hand(real, "not_started", monkeypatch)
    assert handed(real) == set(others)


@pytest.mark.parametrize("state", ("done", "waiting", "blocked"))
def test_a_post_of_another_step_of_the_same_request_that_may_have_reached_the_publisher_is_not_handed_over(real, monkeypatch, state):
    """A request with two `prepare-week` steps of one week: the post task is the first one's, and the second is published by hand."""
    ctx = ops_core.context(real["path"])
    first, *others = list(SLOTS)
    task, request = week_task(real)
    mine = steps.add_task(ctx["store"], ctx["conn"], "week-post", {"post": f"docs/marketing/content/{first}.md", "platform": "linkedin"},
                          key="one", title="One post", text="Publish it.", request_id=request)["task"]
    s, conn = store(real)
    with conn:
        conn.execute("UPDATE tasks SET state = ? WHERE id = ?", (state, mine))
    break_publisher(real, NO_START.format(code=2))
    assert run_parent(real, task)["code"] == "not_asked"
    ops.retry(real["path"], task, by_hand=True, channel="terminal")
    assert run_parent(real, task)["done"] is True
    assert handed(real) == set(others)


@pytest.mark.parametrize("status", ("scheduled", "published"))
def test_a_post_the_calendar_says_was_handed_over_is_not_read_and_the_others_are_handed_over(real, monkeypatch, status):
    calendar = Path(real["path"]) / "docs" / "marketing" / "calendar.md"
    text = calendar.read_text(encoding="utf-8")
    assert "| drafted |" in text
    calendar.write_text(text.replace("| drafted |", f"| {status} |", 1), encoding="utf-8")
    by_hand(real, "not_started", monkeypatch)
    assert handed(real) == set(list(SLOTS)[1:])


def test_a_post_not_handed_over_is_not_said_to_have_a_card_still_open(real, monkeypatch):
    ctx = ops_core.context(real["path"])
    other = steps.add_task(ctx["store"], ctx["conn"], "publish-post", {"post": f"docs/marketing/content/{next(iter(SLOTS))}.md", "platform": "linkedin"},
                           key="one", title="One post", text="Publish it.")["task"]
    s, conn = store(real)
    with conn:
        conn.execute("UPDATE tasks SET state = 'done' WHERE id = ?", (other,))
    by_hand(real, "not_started", monkeypatch)
    [record] = [r for r in records(real) if r["mode"] != "publish"]
    keys = [key for key, _ in week_summary.lines(record)]
    assert "WEEK_SUMMARY_POST_MAY_GO_OUT" in keys and "WEEK_SUMMARY_POST_ALREADY_OPEN" not in keys


def test_the_program_is_not_started_again_for_an_account_that_is_not_connected(real):
    break_publisher(real, "import pathlib, sys\nif '--help' in sys.argv: pathlib.Path(__file__).with_name('helped').touch()\nraise SystemExit(3)\n")
    task, _ = week_task(real)
    assert run_parent(real, task)["code"] == "not_configured"
    assert not (real["provider"] / "helped").exists()
