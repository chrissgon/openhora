"""Tests of the step kind `ask-and-wait` and the Friday numbers flow (package PB24: runtime/step_ask_and_wait.py, runtime/ask_document.py, runtime/ops_reply.py, the reply stop of
runtime/steps.py, `ops_runs._lapse_waits`, the store's `pending_lapse`, flows/social-numbers.json). The ledger and the chats are stand-ins, the clock is the test's, every name is invented
(Northwind), and no model, platform or provider is called.

What is held, by the issue's own cases: AC-19 (the message lists the past seven days' posts and asks for the numbers, never a screenshot), AC-20 (the typed answer and the CSV a listed sender
added reach the analysis, a screenshot stays a save-only hold, nothing of the answer is written to a file), AC-32 (a week with no post; the routine is Friday at 17:00), AC-41 (no answer: one
reminder after 24 hours, the closing notice after 24 more, then the task ends and nothing is asked again), AC-42 (the analysis starts with the answer and never without one) and AC-43 (the scan
lists no source and runs beside the ask), with EDGE-13, EDGE-14 and EDGE-23 as the edges of the answer, the lapse and the closing.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_ask_and_wait.py
"""
from __future__ import annotations

import ast
import datetime
import hashlib
import json
import os
from pathlib import Path

import pytest

import standin_tree as st
from sources_fixture import standin_convert

lab = st.load("lab")
ops = st.load("ops")
ops_core = st.load("ops_core")
ops_steps = st.load("ops_steps")
ops_runs = st.load("ops_runs")
ops_reply = st.load("ops_reply")
ops_seams = st.load("ops_step_seams")
ask_document = st.load("ask_document")
step_ask = st.load("step_ask_and_wait")
flow_files = st.load("flow_files")
flow_check = st.load("flow_check")
sources = st.load("sources")
steps = st.load("steps")
phrases = st.load("phrases")

PLATFORM = "example-network"
FRIDAY, SATURDAY, SUNDAY = "2026-12-18T20:00:00+00:00", "2026-12-19T20:00:00+00:00", "2026-12-20T20:00:00+00:00"
ACTOR = "messaging:telegram:default:830461975213"
CSV = "post,impressions,reactions\nnorthwind-1,4821,40\nnorthwind-2,900,12\n"


class Ledger:
    """The `published_posts` service as a test sees it: what the publisher's ledger holds, answered as the provider does (only what is not older than `since`)."""

    def __init__(self, posts=()):
        self.posts_held, self.calls, self.error = list(posts), [], None

    def posts(self, platform, since):
        self.calls.append((platform, since))
        if self.error:
            raise self.error
        return {"posts": [p for p in self.posts_held if p["published_at"] >= since[:19]], "undated": []}


def post(key, at):
    return {"idempotency_key": key, "post_url": f"https://social.example/p/{key}", "published_at": at}


class Notice:
    def __init__(self, reached=1):
        self.said, self.reached = [], reached

    def send(self, text):
        self.said.append(text)
        return self.reached


class Failure(Exception):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


@pytest.fixture
def world(tmp_path, monkeypatch):
    monkeypatch.setenv("WB_LOCAL_EVIDENCE_DIR", str(tmp_path / "evidence"))
    built = st.build(tmp_path, monkeypatch, lab)
    project = built["project"]
    monkeypatch.setattr(ops_core, "ROOT", str(built["tree"]))
    ops.accept_config(str(project), ops.project_config.load(str(project))["sha256"])
    ledger = Ledger([post("northwind-1", "2026-12-12T10:00:00+00:00"), post("northwind-2", "2026-12-16T09:00:00+00:00"), post("northwind-0", "2026-12-09T10:00:00+00:00")])
    notice, clock = Notice(), {"now": FRIDAY}
    real_services = ops_seams.services
    monkeypatch.setattr(ops_seams, "services", lambda ctx: {**real_services(ctx), "published_posts": ledger, "notice": notice})
    monkeypatch.setattr(ops_steps, "_now", lambda: clock["now"])
    monkeypatch.setattr(ops_reply, "_now", lambda: clock["now"])
    monkeypatch.setattr(ops_runs, "_now_iso", lambda: clock["now"])
    yield {**built, "path": str(project), "tmp": tmp_path, "ledger": ledger, "notice": notice, "clock": clock}


def ctx_of(world):
    return ops_core.context(world["path"])


def add(world, args=None):
    ctx = ctx_of(world)
    return steps.add_task(ctx["store"], ctx["conn"], "ask-and-wait", args or {"platform": PLATFORM}, key="ask", title="Ask", text="Ask.")["task"]


def add_flow(world):
    """The request of the flow: the scan, the ask, and the analysis that depends on it (the flow's own tasks, with the stand-in skills)."""
    ctx = ctx_of(world)
    made = ctx["store"].request_add(ctx["conn"], title="Friday", text="The routine's own request text.", flow="demo", tasks=[
        {"key": "scan", "skill": "demo-asks", "title": "Scan", "text": "Scan.", "depends_on": [], "milestone": False},
        {"key": "ask", "step": "ask-and-wait", "args": {"platform": PLATFORM}, "footprint": [], "title": "Ask", "text": "Ask.", "depends_on": []},
        {"key": "analyse", "skill": "demo-writes", "title": "Analyse", "text": "Analyse the numbers.", "depends_on": ["ask"], "milestone": True}])
    return {t["key"]: t["id"] for t in made["tasks"]}


def run(world, task, at=None):
    if at:
        world["clock"]["now"] = at
    ctx = ctx_of(world)
    if ctx["store"].task_get(ctx["conn"], task)["state"] == "failed":
        ctx["store"].task_retry(ctx["conn"], task)
    return ops_steps.run_step(world["path"], task)


def tick(world, at):
    world["clock"]["now"] = at
    return ops_runs._lapse_waits(ctx_of(world))


def state_of(world, task):
    ctx = ctx_of(world)
    return ctx["store"].task_get(ctx["conn"], task)["state"]


def open_of(world, task):
    ctx = ctx_of(world)
    return ctx["store"].pending_list(ctx["conn"], "open", task)


def all_of(world, task):
    ctx = ctx_of(world)
    return ctx["store"].pending_list(ctx["conn"], "all", task)


def step_of(world, task):
    ctx = ctx_of(world)
    return ctx["store"].task_get(ctx["conn"], task)["step_state"]


def asked(world, args=None):
    task = add(world, args)
    out = run(world, task)
    assert out["ok"] is True and out["task_state"] == "waiting", json.dumps(out, default=str)
    [item] = open_of(world, task)
    return task, item


def answer(world, item, text="impressions 4821, followers 9137", actor=ACTOR):
    return ops.answer(world["path"], item["id"], text, actor=actor)


# --- AC-19, AC-32: the message ---------------------------------------------------------------------------------------------------------


def test_ac19_the_message_lists_the_posts_of_the_past_seven_days_and_not_older_ones(world):
    task, item = asked(world)
    body = item["body"]
    assert "northwind-1 (2026-12-12): https://social.example/p/northwind-1" in body and "northwind-2 (2026-12-16)" in body and "northwind-0" not in body
    assert f"numbers of {PLATFORM} for the past 7 days" in body and "For each post, send the numbers" in body
    assert "followers and the account's impressions" in body and "Type the numbers, or send them as a CSV file or a spreadsheet." in body
    assert item["title"] == "This week's numbers" and item["payload"]["reply"] is True and item["payload"]["lapse_at"] == SATURDAY
    assert body.endswith(phrases.text("ASK_REPLY_LINE")) and state_of(world, task) == "waiting" and len(open_of(world, task)) == 1


def test_ac19_ac32_the_message_never_asks_for_a_screenshot_and_a_week_with_no_post_asks_only_for_the_account(world):
    _, full = asked(world)
    world["ledger"].posts_held = []
    _, empty = asked(world)
    for body in (full["body"], empty["body"]):
        assert not any(word in body.lower() for word in ("screenshot", "picture", "photo", "image"))
    assert "No post went out in the past 7 days." in empty["body"] and "followers and the account's impressions" in empty["body"]
    assert "For each post" not in empty["body"]


def test_the_message_is_said_in_the_projects_language(world):
    ctx = ctx_of(world)
    said = phrases.text("ASK_INTRO", {"language": "pt-BR"}, platform=PLATFORM)
    assert said.startswith("Envie os números") and said != phrases.text("ASK_INTRO", {"language": "en"}, platform=PLATFORM)
    assert set(phrases.TABLE["en"]) >= {k for k in phrases.TABLE["pt-BR"] if k.startswith("ASK_")}
    assert ctx["cfg"]["project"] == world["path"]


# --- AC-41: no answer ------------------------------------------------------------------------------------------------------------------


def test_ac41_no_answer_one_reminder_on_saturday_and_the_closing_notice_on_sunday_then_closed(world):
    task, first = asked(world)
    assert tick(world, "2026-12-19T19:59:59+00:00") == [] and state_of(world, task) == "waiting"
    assert tick(world, SATURDAY) == [first["id"]] and state_of(world, task) == "ready"
    run(world, task)
    [second] = open_of(world, task)
    assert second["id"] != first["id"] and second["body"].startswith(phrases.text("ASK_AGAIN")) and second["payload"]["lapse_at"] == SUNDAY
    assert world["notice"].said == []
    assert tick(world, SUNDAY) == [second["id"]]
    out = run(world, task)
    assert world["notice"].said == ["no numbers this week"] and out["nothing"] == "no_reply" and state_of(world, task) == "cancelled"
    assert open_of(world, task) == [] and len(all_of(world, task)) == 2
    result = step_of(world, task)["steps"]["reply"]["result"]
    assert result["answered"] is False and result["asks"] == 2
    assert tick(world, "2026-12-22T20:00:00+00:00") == [] and world["notice"].said == ["no numbers this week"] and len(all_of(world, task)) == 2


def test_ac41_an_answer_on_saturday_morning_ends_the_wait_with_no_reminder(world):
    task, item = asked(world)
    world["clock"]["now"] = "2026-12-19T13:00:00+00:00"
    answer(world, item)
    assert tick(world, SATURDAY) == [] and tick(world, SUNDAY) == []
    out = run(world, task)
    assert out["ok"] is True and state_of(world, task) == "done" and world["notice"].said == [] and len(all_of(world, task)) == 1
    assert step_of(world, task)["steps"]["reply"]["result"] == {"answered": True, "decision": item["id"], "asks": 1, "first": FRIDAY}


# --- AC-42, AC-20: the analysis -----------------------------------------------------------------------------------------------------------


def prompt_of(world, run_id):
    return (world["data"] / "task-runs" / str(run_id) / "prompt.md").read_text(encoding="utf-8")


def answered_flow(world, text="impressions 4821, followers 9137"):
    keys = add_flow(world)
    run(world, keys["ask"])
    [item] = open_of(world, keys["ask"])
    world["clock"]["now"] = "2026-12-19T13:00:00+00:00"
    answer(world, item, text)
    assert run(world, keys["ask"])["ok"] is True
    return keys, item


def test_ac42_analyse_starts_with_the_answer_as_its_request_text(world):
    keys, item = answered_flow(world)
    assert state_of(world, keys["analyse"]) == "ready"
    ran = ops.run_task(world["path"], keys["analyse"])
    prompt = prompt_of(world, ran["run_id"])
    assert "The person was asked, on the chat, for this week's numbers:" in prompt and "northwind-1 (2026-12-12)" in prompt
    assert "impressions 4821, followers 9137" in prompt and "The routine's own request text." not in prompt


def test_ac42_with_no_answer_analyse_is_never_started(world, monkeypatch):
    keys = add_flow(world)
    started = []
    real = lab.run_skill
    monkeypatch.setattr(lab, "run_skill", lambda *a, **k: started.append(k) or real(*a, **k))
    run(world, keys["ask"])
    for at in (SATURDAY, SUNDAY):
        tick(world, at)
        run(world, keys["ask"])
    assert state_of(world, keys["ask"]) == "cancelled" and state_of(world, keys["analyse"]) == "cancelled"
    ctx = ctx_of(world)
    request = ctx["store"].task_get(ctx["conn"], keys["ask"])["parent_id"]
    assert ctx["store"].task_get(ctx["conn"], keys["analyse"])["nothing_code"] == "no_reply"
    assert ctx["store"].task_get(ctx["conn"], request)["state"] == "planned", "the scan has not run yet: the request stays open"
    assert ops.dispatch(world["path"], wait=False)["lapsed"] == []
    nothing = ops.run_task(world["path"], keys["analyse"])
    assert nothing["ran"] is None and started == []
    assert state_of(world, keys["analyse"]) == "cancelled"


def attach(world, name, sender="830461975213", source=None, at=None, held_only=False):
    ctx = ctx_of(world)
    store = ctx["store"]
    digest = hashlib.sha256(f"{name}{sender}".encode()).hexdigest()
    row = store.attachment_add(ctx["conn"], platform="telegram", ref_sha256=digest, sender=sender, profile="default", name=name, declared_type=None, declared_bytes=10,
                               kind="text", sha256=digest, size=10, target=None, label=None)
    if not held_only:
        store.attachment_decide(ctx["conn"], row["id"], "added", source_id=source, version=1, decided_at=at)
    return row


def import_source(world, source_id):
    ctx = ctx_of(world)
    folder = world["tmp"] / "files"
    folder.mkdir(exist_ok=True)
    (folder / f"{source_id}.csv").write_text(CSV, encoding="utf-8")
    row = sources.register(ctx, source_id, "file", f"{source_id}.csv")
    return sources.import_version(ctx, row, str(folder / f"{source_id}.csv"), convert=standin_convert, label="import")


def test_ac20_the_text_and_the_csv_reach_analyse_and_the_screenshot_stays_a_save_only_hold(world):
    keys = add_flow(world)
    run(world, keys["ask"])
    [item] = open_of(world, keys["ask"])
    import_source(world, "numbers")
    import_source(world, "stranger")
    import_source(world, "early")
    attach(world, "early.csv", source="early", at="2026-12-18T10:00:00.000000Z")      # before the first question: not handed over
    attach(world, "numbers.csv", source="numbers", at="2026-12-19T09:00:00.000000Z")
    attach(world, "other.csv", sender="999000111", source="stranger", at="2026-12-19T09:30:00.000000Z")      # another listed sender's file
    attach(world, "chart.png", held_only=True)      # a screenshot: held, never a source
    world["clock"]["now"] = "2026-12-19T13:00:00+00:00"
    answer(world, item)
    run(world, keys["ask"])
    ran = ops.run_task(world["path"], keys["analyse"])
    assert [s["source"] for s in ran["sources"]] == ["numbers"]
    prompt = prompt_of(world, ran["run_id"])
    assert "converted.csv (source numbers, version 1)" in prompt and "chart.png" not in prompt and "stranger" not in prompt and "early" not in prompt
    ctx = ctx_of(world)
    assert [r["status"] for r in ctx["store"].attachments_list(ctx["conn"], ["held"])] == ["held"]


def tree_text(root, skip=()):
    for folder, _dirs, files in os.walk(root):
        if any(str(folder).startswith(str(s)) for s in skip):
            continue
        for name in files:
            path = Path(folder, name)
            if path.suffix in (".sqlite", ".db", "-wal", "-shm") or any(str(path).startswith(str(s)) for s in skip):
                continue
            try:
                yield path, path.read_bytes().decode("utf-8", "ignore")
            except OSError:
                continue


def test_limit_87_an_answer_to_a_reply_question_is_kept_only_with_its_decision_and_reaches_a_model_only_as_the_next_tasks_request_text(world):
    state_file = Path(world["path"], "docs", "workbench", "state.md")
    before = state_file.read_bytes()
    keys = add_flow(world)
    run(world, keys["ask"])
    [item] = open_of(world, keys["ask"])
    out = answer(world, item, "impressions 4821, followers 9137")
    assert out["state"]["written"] is False and state_file.read_bytes() == before
    run(world, keys["ask"])
    assert "4821" not in json.dumps(step_of(world, keys["ask"])) and "9137" not in json.dumps(step_of(world, keys["ask"]))
    ops.run_task(world["path"], keys["analyse"])
    skip = [world["data"] / "task-runs", world["db"].parent]
    for root in (Path(world["path"]), world["data"]):
        for path, text in tree_text(root, skip):
            assert "4821" not in text and "9137" not in text, path


def test_a_reply_to_the_question_that_lapsed_is_refused_with_one_line_that_points_to_the_new_one(world):
    task, first = asked(world)
    tick(world, SATURDAY)
    run(world, task)
    with pytest.raises(ops_core.OpsError) as refused:
        answer(world, first)
    assert refused.value.args[0] == phrases.text("ASK_STALE") and "\n" not in refused.value.args[0]
    [second] = open_of(world, task)
    answer(world, second)
    assert run(world, task)["ok"] is True


def test_a_late_reply_to_the_first_card_while_the_second_is_open_is_stale(world):
    task, first = asked(world)
    tick(world, SATURDAY)
    run(world, task)
    with pytest.raises(ops_core.OpsError) as refused:
        answer(world, first)
    assert refused.value.args[0] == phrases.text("ASK_STALE") and len(open_of(world, task)) == 1


def test_a_restart_between_the_closing_notice_and_the_end_of_the_step_sends_it_once(world):
    task, _ = asked(world)
    tick(world, SATURDAY)
    run(world, task)
    tick(world, SUNDAY)
    store = ctx_of(world)["store"]
    original = store.step_task_nothing

    def crashing(*args, **kwargs):
        raise RuntimeError("the process died after the send")
    store.step_task_nothing = crashing
    try:
        assert run(world, task)["code"] == "internal"
    finally:
        store.step_task_nothing = original
    assert world["notice"].said == ["no numbers this week"]
    out = run(world, task)
    assert world["notice"].said == ["no numbers this week"] and out["nothing"] == "no_reply"


def test_no_answer_closes_the_request_and_cancels_the_task_that_would_analyse_it(world):
    ctx = ctx_of(world)
    made = ctx["store"].request_add(ctx["conn"], title="Friday", text="x", flow="demo", tasks=[
        {"key": "ask", "step": "ask-and-wait", "args": {"platform": PLATFORM}, "footprint": [], "title": "Ask", "text": "Ask.", "depends_on": []},
        {"key": "analyse", "skill": "demo-writes", "title": "Analyse", "text": "Analyse.", "depends_on": ["ask"], "milestone": True}])
    keys = {t["key"]: t["id"] for t in made["tasks"]}
    for at in (None, SATURDAY, SUNDAY):
        if at:
            tick(world, at)
        run(world, keys["ask"])
    closed = ctx_of(world)["store"].task_get(ctx_of(world)["conn"], made["request"])
    assert (closed["state"], closed["nothing_code"]) == ("cancelled", "no_reply")
    assert state_of(world, keys["analyse"]) == "cancelled"


# --- AC-43: the flow -------------------------------------------------------------------------------------------------------------------


def test_ac43_the_scan_lists_no_source_and_runs_beside_the_ask(world):
    flow = flow_files.load("social-numbers", st.REPO)
    assert flow_check.check(flow, str(st.REPO))["ok"] is True and flow_files.sources_of(flow)["scan"] == []
    tasks = {t["key"]: t for t in flow["tasks"]}
    assert tasks["scan"]["max_cost_usd"] == 0.5 and tasks["scan"]["timeout_seconds"] == 600 and tasks["scan"]["depends_on"] == []
    assert tasks["ask"]["depends_on"] == [] and tasks["analyse"]["depends_on"] == ["ask"]
    local = datetime.datetime(2026, 12, 18, 17, 0, tzinfo=datetime.timezone(datetime.timedelta(hours=-3)))
    bound = flow_files.bind(flow, {"platform": PLATFORM}, local)["flow"]
    texts = {t["key"]: t["text"] for t in bound["tasks"]}
    assert "2026-12-18" in texts["scan"] and "2026-12-18" in texts["analyse"] and PLATFORM in texts["analyse"]
    assert {t["key"]: t for t in bound["tasks"]}["ask"]["args"] == {"platform": PLATFORM}


def test_ac43_a_failed_scan_leaves_the_ask_and_the_analysis_unaffected(world):
    keys = add_flow(world)
    ctx = ctx_of(world)
    ctx["conn"].execute("UPDATE tasks SET state = 'failed' WHERE id = ?", (keys["scan"],))
    assert state_of(world, keys["ask"]) == "ready" and run(world, keys["ask"])["ok"] is True


def test_ac43_the_analysis_is_done_before_monday_with_the_dates_of_that_friday(world):
    keys, _ = answered_flow(world)
    world["clock"]["now"] = "2026-12-19T13:05:00+00:00"
    ran = ops.run_task(world["path"], keys["analyse"])
    assert ran["ran"] == keys["analyse"] and state_of(world, keys["analyse"]) in ("done", "waiting")
    assert world["clock"]["now"] < "2026-12-21T11:00:00+00:00" and "2026-12-18" in ask_document.window(FRIDAY)[1]


def test_ac32_the_routine_is_friday_at_1700(world, monkeypatch):
    tree = world["tree"]
    st.skill(tree, "mkt-trend-scan", "docs/workbench/state.md", "docs/marketing/trends.md", area="marketing")
    st.skill(tree, "mkt-analytics", "docs/workbench/state.md", "docs/marketing/analytics.md", area="marketing")
    (tree / "flows" / "social-numbers.json").write_text((st.REPO / "flows" / "social-numbers.json").read_text(encoding="utf-8"), encoding="utf-8")
    made = ops.routine_create(world["path"], name="friday-numbers", flow="social-numbers", params=[f"platform={PLATFORM}"], every="week", weekday=5, at="17:00", model="m")
    assert made["content"]["schedule"]["every"] == "week" and made["content"]["schedule"]["weekday"] == 5 and made["content"]["schedule"]["at"] == "17:00"
    assert made["content"]["flow"]["name"] == "social-numbers"


# --- the edges ---------------------------------------------------------------------------------------------------------------------------


def test_edge_an_answer_after_the_closing_is_refused_and_starts_nothing(world):
    keys = add_flow(world)
    first = (run(world, keys["ask"]), open_of(world, keys["ask"])[0])[1]
    tick(world, SATURDAY)
    run(world, keys["ask"])
    second = open_of(world, keys["ask"])[0]
    tick(world, SUNDAY)
    run(world, keys["ask"])
    for item in (first, second):
        with pytest.raises(ops_core.OpsError) as refused:
            answer(world, item)
        assert refused.value.args[0] == phrases.text("ASK_CLOSED") and "newer" not in refused.value.args[0]
    assert state_of(world, keys["analyse"]) == "cancelled"


def test_edge_an_answer_that_races_the_lapse_wins_or_loses_whole(world):
    task, item = asked(world)
    ctx = ctx_of(world)
    ctx["store"].pending_resolve(ctx["conn"], item["id"], resolution="answered", by="user", answer="impressions 10")
    with pytest.raises(ctx["store"].StoreError):
        ctx["store"].pending_lapse(ctx["conn"], item["id"], now=SATURDAY)
    assert tick(world, SATURDAY) == []
    world["clock"]["now"] = FRIDAY
    other, second = asked(world)
    tick(world, SATURDAY)
    with pytest.raises(ops_core.OpsError):
        answer(world, second)
    run(world, other)
    assert open_of(world, other)[0]["body"].startswith(phrases.text("ASK_AGAIN"))


def test_the_kind_checks_its_args_and_the_publisher_failure_is_a_closed_word(world):
    for bad in ({}, {"platform": "Bad Name"}, {"platform": PLATFORM, "extra": 1}, {"platform": 3}):
        with pytest.raises(steps.StepFailure) as refused:
            step_ask.check(bad)
        assert refused.value.code == "bad_args"
    assert step_ask.check({"platform": " Example-Network "}) == {"platform": PLATFORM}
    world["ledger"].error = Failure("not_configured")
    task = add(world)
    assert run(world, task)["code"] == "not_configured"
    world["ledger"].error = Failure("anything else, with an address https://social.example/secret")
    task = add(world)
    out = run(world, task)
    assert out["code"] == "provider_failed" and "secret" not in json.dumps(out)


def test_notice_not_sent_when_no_listed_chat_can_be_told(world):
    world["notice"].reached = 0
    task, _ = asked(world)
    tick(world, SATURDAY)
    run(world, task)
    tick(world, SUNDAY)
    assert run(world, task)["code"] == "notice_not_sent"


# --- the structure ---------------------------------------------------------------------------------------------------------------------


def imports_of(path):
    tree = ast.parse(Path(path).read_text(encoding="utf-8"))
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module.split(".")[0])
    return names


def test_the_modules_import_only_what_they_may_and_name_no_effect_verb():
    assert imports_of(st.RUNTIME / "step_ask_and_wait.py") - {"__future__", "os", "re", "sys"} == {"ask_document", "phrases", "steps"}
    assert imports_of(st.RUNTIME / "ask_document.py") - {"__future__"} <= {"datetime", "sys"}
    for name in ("step_ask_and_wait.py", "ask_document.py"):
        text = (st.RUNTIME / name).read_text(encoding="utf-8")
        assert "--confirmed" not in text and "--dry-run" not in text and "subprocess" not in text


def test_the_publisher_reader_is_untouched_and_the_new_service_reads_with_one_verb(monkeypatch):
    public = lambda cls: {n for n in vars(cls) if not n.startswith("_")}
    assert public(ops_seams.PublisherReader) == {"provider", "check", "preview"} and public(ops_seams.ops_step_posts.PublishedPosts) == {"posts"}
    seen = []
    reader = ops_seams.PublishedPosts({}, "/tmp")
    monkeypatch.setattr(reader, "_provider", lambda platform: None)      # PB29: the provider is asked first; the hand ledger (test_ops_handover.py) is empty here
    monkeypatch.setattr(reader, "_hand", lambda platform, since: [])
    monkeypatch.setattr(reader, "_call", lambda platform, verb, args: seen.append((platform, verb, args)) or
                        {"posts": [post("k", "2026-12-16T09:00:00+00:00"), {"idempotency_key": 3}], "undated": ["u", 4]})
    assert reader.posts(PLATFORM, "2026-12-11T20:00:00+00:00") == {"posts": [post("k", "2026-12-16T09:00:00+00:00")], "undated": ["u"]}
    assert seen == [(PLATFORM, "posts", ["--platform", PLATFORM, "--since", "2026-12-11T20:00:00+00:00"])]


def test_the_reply_step_result_and_the_phrase_pairs_are_closed(world):
    task, item = asked(world)
    keys = set(step_of(world, task)["steps"]["reply"]["result"])
    assert keys == {"asks", "first"}
    en, pt = phrases.TABLE["en"], phrases.TABLE["pt-BR"]
    ask = {k for k in en if k.startswith("ASK_")}
    assert ask and ask <= set(pt) and all(phrases._fields_of(en[k]) == phrases._fields_of(pt[k]) for k in ask)
