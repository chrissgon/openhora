"""A no to the week's topics goes back to the plan, and an answer nobody reads is refused (runtime/ops_waits.py topics_no, providers/store topics_send_back).
The approval of a step is a yes or a no: its words are read only with a no, by the plan that runs again. Offline: the stand-in tree and its adapter, no model, no
platform and no provider is called; every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_topics_no.py
"""
from __future__ import annotations

import inspect
import json
import shutil
from pathlib import Path

import pytest

import phrase_kit as pk
import standin_tree as st
from test_channel_grants import accept
from test_messaging import FIXTURE, OPEN_POLICY, SENDER, decision, world as phone  # noqa: F401  (the bridge world of test_messaging.py)
from test_topics_card import CALENDAR, add, calendar, opened, pending_of, run_task, state_of, world  # noqa: F401

ops = st.load("ops")
ops_core = st.load("ops_core")
steps = st.load("steps")
bridge = st.load("messaging_bridge")
ops_interpret = st.load("ops_interpret")
turn_gate = st.load("turn_gate")
effect_topics = st.load("effect_topics")
ledgers = st.load("messaging_ledger")
providers = st.load("messaging_provider")
shell_kit = st.load("shell_kit")

WORDS = "Change the second topic: write about the migration instead."
SENDER_ID = "telegram:830461975213"


def senders(world, policy=("read", "talk", "answer", "reject-cancel")):
    """The chat may reject: the group is granted and the sender listed."""
    file = Path(world["path"], "docs", "workbench", "runtime.json")
    raw = json.loads(file.read_text())
    raw["messaging"] = {"senders": {"telegram": ["830461975213"]}, "notices": "text"}
    file.write_text(json.dumps(raw))
    accept(world["path"], {"messaging": list(policy)})


def context(world):
    return ops_core.context(world["path"])


def row(world, task_id):
    ctx = context(world)
    return ctx["store"].task_get(ctx["conn"], task_id)


def every_task(world, request):
    ctx = context(world)
    return {t["key"]: t for t in ctx["store"].tasks_list(ctx["conn"], request)}


def week(world):
    """A request as the weekly flow makes it: the plan (a skill that writes the calendar), the topics, the copy."""
    st.skill(world["tree"], "demo-plan", "docs/workbench/state.md", CALENDAR, area="marketing")
    ctx = context(world)
    items = [{"key": "plan", "skill": "demo-plan", "title": "Plan the week", "text": "Plan the week's posts.", "depends_on": []},
             steps.plan_task("topics-card", {}, key="topics", title="Approve the topics", text="Approve them.", depends_on=["plan"]),
             {"key": "copy", "skill": "demo-plan", "title": "Draft the posts", "text": "Draft them.", "depends_on": ["topics"]}]
    made = ctx["store"].request_add(ctx["conn"], title="The week", text="Plan and publish the week.", flow="demo", tasks=items)
    ids = {t["key"]: t["id"] for t in made["tasks"]}
    return made["request"], ids


def plan_runs(world, task_id) -> str:
    """The plan's task runs on the stand-in and is released; the prompt it was given."""
    out = ops.run_next(world["path"])
    assert out["status"] == "ok" and out["ran"] == task_id, out
    ops.release(world["path"], out["pending_id"])
    return (Path(out["run_dir"]) / "prompt.md").read_text(encoding="utf-8")


def asked(world):
    """(request, ids, the open approval of the topics)."""
    request, ids = week(world)
    plan_runs(world, ids["plan"])
    out = run_task(world, ids["topics"])
    assert out["task_state"] == "waiting", out
    return request, ids, pending_of(world, ids["topics"])[0]


def test_a_no_with_words_sends_the_plan_back_with_them_and_a_new_approval_follows(world):
    request, ids, item = asked(world)
    out = ops.reject(world["path"], item["id"], note=WORDS)
    assert out["topics_back"] is True and pk.said(out["next"], "TOPICS_SENT_BACK")
    assert [state_of(world, ids[k]) for k in ("plan", "topics", "copy")] == ["ready", "planned", "planned"]
    assert row(world, request)["state"] == "planned"
    with pytest.raises(ops.OpsError):      # the old approval is gone: its hash approves nothing
        ops.approve(world["path"], item["id"], sha256=item["payload_sha256"], channel="terminal")
    Path(world["path"], CALENDAR).write_text(calendar(topics=("tinykv 0.6 keeps zero dependencies", "The migration", "Schema in the prompt")), encoding="utf-8")
    prompt = plan_runs(world, ids["plan"])
    assert WORDS in prompt and "--- the user's answer 1 ---\n" + WORDS in prompt
    assert "> The week's topics were not approved." in prompt, "the plan is told what the words answer"
    assert state_of(world, ids["topics"]) == "ready"
    run_task(world, ids["topics"])
    again = pending_of(world, ids["topics"])
    assert len(again) == 1 and again[0]["id"] != item["id"] and again[0]["payload_sha256"] != item["payload_sha256"]
    ops.approve(world["path"], again[0]["id"], sha256=again[0]["payload_sha256"], channel="terminal")
    assert state_of(world, ids["topics"]) == "done"
    later = plan_runs(world, ids["copy"])
    assert "--- earlier question 1 ---\n> The week's topics were not approved." in later and WORDS in later


def test_two_noes_one_after_the_other_keep_the_week(world):
    request, ids, item = asked(world)
    ops.reject(world["path"], item["id"], note=WORDS)
    plan_runs(world, ids["plan"])
    run_task(world, ids["topics"])
    second = pending_of(world, ids["topics"])[0]
    ops.reject(world["path"], second["id"], note="And a shorter first topic.")
    assert [state_of(world, ids[k]) for k in ("plan", "topics")] == ["ready", "planned"] and row(world, request)["state"] == "planned"
    prompt = plan_runs(world, ids["plan"])
    assert WORDS in prompt and "And a shorter first topic." in prompt


@pytest.mark.parametrize("channel", ["terminal", "page", "messaging"])
@pytest.mark.parametrize("note", [None, "   "], ids=["no-note", "blank-note"])
def test_a_no_without_words_is_refused_and_changes_nothing(world, channel, note):
    senders(world)
    request, ids, item = asked(world)
    with pytest.raises(ops.OpsError) as refused:
        ops.reject(world["path"], item["id"], note=note, channel=channel, sender=SENDER_ID if channel == "messaging" else None)
    assert pk.said(str(refused.value).split("\n")[0], "TOPICS_NO_WORDS"), refused.value
    assert [p["id"] for p in pending_of(world, ids["topics"])] == [item["id"]]
    assert [state_of(world, ids[k]) for k in ("plan", "topics", "copy")] == ["done", "waiting", "planned"]




def test_a_no_to_the_topics_alone_in_their_request_closes_it(world):
    task, item = opened(world)
    request = row(world, task)["parent_id"]
    ops.reject(world["path"], item["id"])
    assert state_of(world, task) == "cancelled" and row(world, request)["state"] == "cancelled"


def test_with_no_plan_to_go_back_to_the_tasks_after_are_cancelled_and_the_request_closes(world):
    st.skill(world["tree"], "demo-other", "docs/workbench/state.md", "docs/business/icp.md")
    ctx = context(world)
    items = [{"key": "first", "skill": "demo-other", "title": "First", "text": "First.", "depends_on": []},
             steps.plan_task("topics-card", {}, key="topics", title="Approve the topics", text="Approve them.", depends_on=["first"]),
             {"key": "copy", "skill": "demo-other", "title": "Copy", "text": "Copy.", "depends_on": ["topics"]},
             {"key": "after", "skill": "demo-other", "title": "After", "text": "After.", "depends_on": ["copy"]}]
    made = ctx["store"].request_add(ctx["conn"], title="Odd", text="Odd.", flow="demo", tasks=items)
    ids = {t["key"]: t["id"] for t in made["tasks"]}
    plan_runs(world, ids["first"])
    run_task(world, ids["topics"])
    item = pending_of(world, ids["topics"])[0]
    ops.reject(world["path"], item["id"], note=WORDS)
    assert [state_of(world, ids[k]) for k in ("first", "topics", "copy", "after")] == ["done", "cancelled", "cancelled", "cancelled"]
    assert row(world, made["request"])["state"] == "cancelled"


def test_a_request_being_cancelled_takes_no_no(world):
    request, ids, item = asked(world)
    ctx = context(world)
    ctx["conn"].execute("UPDATE tasks SET stop_requested_at = '2026-12-10T08:00:00+00:00', stop_requested_by = 'user' WHERE id = ?", (request,))
    with pytest.raises(ops.OpsError):
        ops.reject(world["path"], item["id"], note=WORDS)
    assert [p["id"] for p in pending_of(world, ids["topics"])] == [item["id"]] and state_of(world, ids["plan"]) == "done"


# --- an answer nobody reads ------------------------------------------------------------------------------------------------------------------------


def waiting_step(world, word, payload):
    """A task that waits on an effect decision with `payload`, put there through the store."""
    task = add(world)
    ctx = context(world)
    ctx["store"].task_claim(ctx["conn"], task)
    moved = ctx["store"].step_task_move(ctx["conn"], task, state="waiting",
                                        pending={"kind": "effect", "title": word, "body": "Do it.", "payload_sha256": "a" * 64, "payload": payload})
    return task, moved["pending_id"]


@pytest.mark.parametrize("kind, word, key", [("topics-card", "topics", "STEP_ANSWER_TOPICS"), ("send-email", "send", "STEP_ANSWER_OTHER"),
                                             ("week-post", "publish", "STEP_ANSWER_OTHER"), ("calendar-event", "calendar", "STEP_ANSWER_OTHER")])
def test_an_answer_to_the_approval_of_a_step_is_refused_and_writes_nothing(world, kind, word, key):
    task, number = waiting_step(world, word, {"step": {"kind": kind, "step": "approval"}, "cycle": 0, "gate": word})
    before = pending_of(world, task)
    with pytest.raises(ops.OpsError) as refused:
        ops.answer(world["path"], number, "Please change the second one.")
    assert pk.said(str(refused.value).split("\n")[0], key), refused.value
    assert pending_of(world, task) == before and state_of(world, task) == "waiting"


def test_an_answer_to_the_real_topics_card_is_refused_on_the_terminal_too(world):
    task, item = opened(world)
    with pytest.raises(ops.OpsError) as refused:
        ops.answer(world["path"], item["id"], "Change the second topic.")
    assert pk.said(str(refused.value).split("\n")[0], "STEP_ANSWER_TOPICS") and state_of(world, task) == "waiting"


def test_an_answer_to_an_effect_of_a_skill_still_reaches_it(world):
    task, number = waiting_step(world, "push", {"gate": {"recovered": False}})
    ops.answer(world["path"], number, "Write the title again.")
    assert state_of(world, task) == "ready"


# --- the chat --------------------------------------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("result, key", [({"topics_back": True}, "TOPICS_SENT_BACK"), ({}, "REJECTED")], ids=["topics", "any-other"])
def test_the_chat_is_told_the_plan_will_redo_the_topics(phone, result, key):  # noqa: F811
    phone.config["channels"] = {"messaging": OPEN_POLICY}
    phone.items[1] = decision("effect", 1, title="Topics", body="Do it.", payload_sha256="a" * 64, payload={})
    phone.fake.answers["reject"] = result
    phone.bridge.tick()
    phone.say(f"/reject 1 {WORDS}")
    assert pk.said(phone.texts()[-1], key, **({"id": 1} if key == "REJECTED" else {})), phone.texts()[-1]


# --- found in review --------------------------------------------------------------------------------------------------------------------------


def test_a_no_placed_inside_the_write_of_a_yes_is_refused_and_the_yes_lands(world, monkeypatch):
    request, ids, item = asked(world)
    real, seen = effect_topics._write, {}

    def meanwhile(*args, **kwargs):
        if not seen:
            try:
                ops.reject(world["path"], item["id"], note=WORDS)
            except ops.OpsError as e:
                seen["no"] = str(e)
            else:
                seen["no"] = "taken"
        return real(*args, **kwargs)

    monkeypatch.setattr(effect_topics, "_write", meanwhile)
    ops.approve(world["path"], item["id"], sha256=item["payload_sha256"], channel="terminal")
    assert "being written" in seen["no"], seen
    assert [state_of(world, ids[k]) for k in ("plan", "topics")] == ["done", "done"]


def test_the_plan_that_is_sent_back_holds_no_slot_of_its_agent(world):
    request, ids, item = asked(world)
    ops.reject(world["path"], item["id"], note=WORDS)
    ctx = context(world)
    holders = [h["id"] for h in ctx["store"].task_slot_holders(ctx["conn"])]
    assert ids["plan"] not in holders, "nobody waits for it: with max_parallel 1 it would keep every other task of the agent out"


def between_world(world, middle):
    """plan -> middle -> topics: the plan is not a direct dependency of the topics."""
    st.skill(world["tree"], "demo-plan", "docs/workbench/state.md", CALENDAR, area="marketing")
    st.skill(world["tree"], "demo-other", "docs/workbench/state.md", "docs/business/icp.md")
    ctx = context(world)
    items = [{"key": "plan", "skill": "demo-plan", "title": "Plan", "text": "Plan.", "depends_on": []},
             {"key": "check", "skill": middle, "title": "Check", "text": "Check.", "depends_on": ["plan"]},
             steps.plan_task("topics-card", {}, key="topics", title="Approve the topics", text="Approve them.", depends_on=["check"])]
    made = ctx["store"].request_add(ctx["conn"], title="Odd", text="Odd.", flow="demo", tasks=items)
    ids = {t["key"]: t["id"] for t in made["tasks"]}
    plan_runs(world, ids["plan"])
    plan_runs(world, ids["check"])
    run_task(world, ids["topics"])
    return ids, pending_of(world, ids["topics"])[0]


def test_a_plan_further_back_is_found_and_what_stands_between_runs_again(world):
    ids, item = between_world(world, "demo-other")
    with pytest.raises(ops.OpsError) as refused:
        ops.reject(world["path"], item["id"])
    assert pk.said(str(refused.value).split("\n")[0], "TOPICS_NO_WORDS")
    ops.reject(world["path"], item["id"], note=WORDS)
    assert [state_of(world, ids[k]) for k in ("plan", "check", "topics")] == ["ready", "planned", "planned"]
    moves = [(c["from"], c["to"]) for c in ops.task_history(world["path"], ids["check"])["changes"]]
    assert moves[-1] == ("done", "planned"), moves
    plan_runs(world, ids["plan"])
    plan_runs(world, ids["check"])
    assert state_of(world, ids["topics"]) == "ready"


def test_one_no_is_one_answer_and_the_history_says_where_each_task_went(world):
    request, ids, item = asked(world)
    before = ops.progress(world["path"])["summary"]["decisions"]
    ops.reject(world["path"], item["id"], note=WORDS)
    after = ops.progress(world["path"])["summary"]["decisions"]
    assert after["answered"] - before["answered"] == 1 and after["rejected"] == before["rejected"]
    moves = lambda key: [(c["from"], c["to"]) for c in ops.task_history(world["path"], ids[key])["changes"]]
    assert moves("topics")[-1] == ("waiting", "planned")
    assert moves("plan")[-1] == ("done", "ready")
    plan_runs(world, ids["plan"])
    assert moves("plan")[-4:] == [("done", "ready"), ("ready", "running"), ("running", "waiting"), ("waiting", "done")]


# --- the no said in the chat ------------------------------------------------------------------------------------------------------------------

CHANGE = "Change the second topic: write about the migration instead."
PLAIN = "The second one should be about the migration."


ANSWER = {"kind": "answer", "error": None, "item": "i1", "need": "text"}


class Reading:
    """The interpreter's reading of a line, faked at its one call: `said` is the decision it gives (None: the call failed)."""

    def __init__(self, monkeypatch):
        self.said, self.lines = {"kind": "answer", "error": None, "item": "i1", "need": "text"}, []
        monkeypatch.setattr(ops_interpret, "enabled", lambda *a, **k: True)
        monkeypatch.setattr(turn_gate, "admit", lambda *a, **k: object())
        monkeypatch.setattr(ops_interpret, "_ask_model", self.ask)

    def ask(self, ctx, entry, line, *args, **kwargs):
        self.lines.append(line)
        return self.said


@pytest.fixture(autouse=True)
def reading(monkeypatch):
    return Reading(monkeypatch)


def chat(world, tmp_path, monkeypatch, policy=None):
    """The real bridge over the real operations, with the stand-in messenger: (say, texts, card message ids of the sender)."""
    root = tmp_path / "chat-bench"
    (root / "providers" / "messenger").mkdir(parents=True)
    shutil.copy(st.REPO / "providers" / "resolve.py", root / "providers" / "resolve.py")
    shutil.copy(FIXTURE, root / "providers" / "messenger" / "standin.py")
    folder = tmp_path / "chat-standin"
    folder.mkdir()
    monkeypatch.setenv("STANDIN_DIR", str(folder))
    monkeypatch.setenv("OPENHORA_STATE_DIR", str(tmp_path / "chat-state"))
    senders(world, *([policy] if policy else []))
    data = ops.config(world["path"])["data_dir"]
    project = {"id": shell_kit.project_id(world["path"]), "name": "studio", "path": world["path"], "data_dir": data}
    b = bridge.Bridge(ops, [project], providers.Messenger("telegram", root=str(root)), ledgers.Ledger(data, "telegram"), "telegram", [].append,
                      clock=lambda: "2026-12-10T08:00:00+00:00")

    def say(text, to=None):
        b.handle({"update_id": 1, "sender": "830461975213", "chat": "830461975213", "private": True, "text": text, "action": None, "action_ref": None,
                  "reply_to": to})
        for thread in list(b.threads):
            thread.join(20)

    texts = lambda: [s["message"]["text"] for s in (json.loads(line) for line in st.whole_lines(folder / "sent.jsonl"))]
    card = lambda number: [c for c in b.ledger.data["cards"] if c.get("pending_id") == number][-1]["message_id"]
    return b, say, texts, card


def test_after_a_bare_no_in_the_chat_the_change_said_next_is_the_note(world, tmp_path, monkeypatch):
    request, ids, item = asked(world)
    b, say, texts, card = chat(world, tmp_path, monkeypatch)
    b.tick()
    say("no")
    assert any(pk.said(t, "TOPICS_NO_WORDS") for t in texts()), texts()
    assert [p["id"] for p in pending_of(world, ids["topics"])] == [item["id"]]
    say(CHANGE)
    assert pk.said(texts()[-1], "TOPICS_SENT_BACK"), texts()
    assert [state_of(world, ids[k]) for k in ("plan", "topics")] == ["ready", "planned"]
    assert CHANGE in plan_runs(world, ids["plan"])


PRAISE = ["Great topics, go ahead with the week!", "Love it, thanks", "yes, all good",
          "Adorei, pode seguir com a semana",      # validate: allow english-only -- what a Portuguese speaker says of topics they like
          "What does the second topic mean?", "When will these be published?",
          "Troca a senha do wifi", "Muda o tom do e-mail da Ana"]      # validate: allow english-only -- Portuguese requests about something else


@pytest.mark.parametrize("line", PRAISE)
@pytest.mark.parametrize("replied", [True, False], ids=["a-reply", "a-plain-line"])
def test_with_no_bare_no_before_it_no_line_about_the_card_says_no(world, tmp_path, monkeypatch, line, replied):
    request, ids, item = asked(world)
    b, say, texts, card = chat(world, tmp_path, monkeypatch)
    b.tick()
    say(line, to=card(item["id"]) if replied else None)
    assert not any(pk.said(t, "TOPICS_SENT_BACK") for t in texts())
    assert state_of(world, ids["topics"]) == "waiting" and state_of(world, ids["plan"]) == "done"


@pytest.mark.parametrize("replied", [True, False], ids=["a-reply", "a-plain-line"])
def test_the_line_after_a_bare_no_is_the_note_whatever_its_words(world, tmp_path, monkeypatch, replied):
    request, ids, item = asked(world)
    b, say, texts, card = chat(world, tmp_path, monkeypatch)
    b.tick()
    say("no")
    say("The second one is weak, prefer the migration.", to=card(item["id"]) if replied else None)
    assert pk.said(texts()[-1], "TOPICS_SENT_BACK"), texts()
    assert "prefer the migration" in plan_runs(world, ids["plan"])


def test_a_note_is_asked_once(world, tmp_path, monkeypatch):
    request, ids, item = asked(world)
    b, say, texts, card = chat(world, tmp_path, monkeypatch)
    b.tick()
    say("no")
    say("hello", to=card(item["id"]))      # a greeting is code's own: not the note, and the question is spent
    say(PLAIN, to=card(item["id"]))
    assert not any(pk.said(t, "TOPICS_SENT_BACK") for t in texts()), texts()
    assert state_of(world, ids["plan"]) == "done"


def test_a_yes_after_a_bare_no_approves(world, tmp_path, monkeypatch):
    request, ids, item = asked(world)
    b, say, texts, card = chat(world, tmp_path, monkeypatch, policy=["read", "talk", "answer", "reject-cancel", "approve-effect-topics"])
    b.tick()
    say("no")
    say("yes")
    assert state_of(world, ids["topics"]) == "done" and not any(pk.said(t, "TOPICS_SENT_BACK") for t in texts())


def test_with_two_cards_waiting_the_note_is_about_the_card_that_was_asked(world, tmp_path, monkeypatch):
    request, ids, item = asked(world)
    other, second = waiting_step(world, "send", {"step": {"kind": "send-email", "step": "approval"}, "cycle": 0, "gate": "send"})
    b, say, texts, card = chat(world, tmp_path, monkeypatch)
    b.tick()
    say("no", to=card(item["id"]))
    say(PLAIN, to=card(second))
    assert state_of(world, ids["topics"]) == "waiting" and state_of(world, other) == "waiting"
    say(PLAIN, to=card(item["id"]))
    assert pk.said(texts()[-1], "TOPICS_SENT_BACK") and state_of(world, ids["topics"]) == "planned"
    assert state_of(world, other) == "waiting"


def test_a_sender_who_may_not_say_no_is_asked_for_no_note(world, tmp_path, monkeypatch):
    request, ids, item = asked(world)
    b, say, texts, card = chat(world, tmp_path, monkeypatch, policy=["read", "talk", "answer"])
    b.tick()
    say("no", to=card(item["id"]))
    say(CHANGE, to=card(item["id"]))
    assert state_of(world, ids["topics"]) == "waiting" and not any(pk.said(t, "TOPICS_SENT_BACK") for t in texts())


def test_with_several_plans_further_back_a_no_is_refused_and_only_a_cancel_ends_the_week(world):
    st.skill(world["tree"], "demo-plan", "docs/workbench/state.md", CALENDAR, area="marketing")
    st.skill(world["tree"], "demo-other", "docs/workbench/state.md", "docs/business/icp.md")
    ctx = context(world)
    skills = [("first", "demo-plan", []), ("second", "demo-plan", ["first"]), ("check", "demo-other", ["second"])]
    items = [{"key": k, "skill": s, "title": k, "text": k, "depends_on": d} for k, s, d in skills]
    items.append(steps.plan_task("topics-card", {}, key="topics", title="Approve the topics", text="Approve them.", depends_on=["check"]))
    made = ctx["store"].request_add(ctx["conn"], title="Odd", text="Odd.", flow="demo", tasks=items)
    ids = {t["key"]: t["id"] for t in made["tasks"]}
    for key in ("first", "second", "check"):
        plan_runs(world, ids[key])
    run_task(world, ids["topics"])
    number = pending_of(world, ids["topics"])[0]["id"]
    for note in (None, WORDS):
        with pytest.raises(ops.OpsError) as refused:
            ops.reject(world["path"], number, note=note)
        assert pk.said(str(refused.value).split("\n")[0], "TOPICS_NO_WORDS") and f'cancel --id {made["request"]}' in str(refused.value)
    assert state_of(world, ids["topics"]) == "waiting" and row(world, made["request"])["state"] == "planned"
    ops.cancel(world["path"], made["request"])
    assert state_of(world, ids["topics"]) == "cancelled" and row(world, made["request"])["state"] == "cancelled"


def test_after_a_bare_no_a_line_read_as_a_cancel_cancels_as_a_cancel_does_and_starts_no_run(world, tmp_path, monkeypatch, reading):
    request, ids, item = asked(world)
    b, say, texts, card = chat(world, tmp_path, monkeypatch, policy=["read", "talk", "answer", "reject-cancel"])
    b.tick()
    say("no")
    reading.said = {"kind": "op", "error": None, "op": "cancel", "args": {}, "spans": {}}
    say("cancel the week", to=card(item["id"]))
    assert reading.lines == ["cancel the week"]
    assert state_of(world, ids["plan"]) == "done", "no run is started"
    assert not any(pk.said(t, "TOPICS_SENT_BACK") for t in texts())
    say("yes")      # the question of a cancel, as a cancel asked in words has
    assert row(world, request)["state"] == "cancelled", texts()


@pytest.mark.parametrize("failed", [None, {"kind": "clarify", "error": "E_JSON", "why": "invalid"}], ids=["no-answer", "not-read"])
def test_a_line_nobody_read_changes_nothing_and_the_question_is_asked_again(world, tmp_path, monkeypatch, reading, failed):
    request, ids, item = asked(world)
    b, say, texts, card = chat(world, tmp_path, monkeypatch)
    b.tick()
    say("no")
    reading.said = failed
    before = len(texts())
    say(CHANGE)
    assert any(pk.said(t, "TOPICS_NO_WORDS") for t in texts()[before:]), texts()[before:]
    assert state_of(world, ids["topics"]) == "waiting" and state_of(world, ids["plan"]) == "done"
    reading.said = ANSWER
    say(CHANGE)      # the card was sent again with the question: the next line is the note
    assert pk.said(texts()[-1], "TOPICS_SENT_BACK"), texts()


def test_a_cancel_of_another_request_is_no_note_and_cancels_nothing_here(world, tmp_path, monkeypatch, reading):
    request, ids, item = asked(world)
    b, say, texts, card = chat(world, tmp_path, monkeypatch)
    b.tick()
    say("no")
    reading.said = {"kind": "op", "error": None, "op": "cancel", "args": {"request_id": request + 99}, "spans": {}}
    say("please drop the other one", to=card(item["id"]))
    assert state_of(world, ids["topics"]) == "waiting" and row(world, request)["state"] == "planned"


NOT_THE_NOTE = [      # the lines of the review, each with what a reading of it gives; none of them answers the question
    ("forget it", {"kind": "none"}), ("deixa pra la", {"kind": "none"}),      # validate: allow english-only -- a Portuguese way of giving up
    ("Actually they are fine, go ahead", {"kind": "none"}), ("What can I change?", {"kind": "question"}), ("status", {"kind": "op", "op": "status"}),
    ("thanks", {"kind": "none"}), ("Troca a senha do wifi", {"kind": "route"}),      # validate: allow english-only -- a Portuguese request about something else
    ("hmm", {"kind": "clarify", "why": "model"}), ("off with it all", {"kind": "op", "op": "cancel", "args": {}})]


@pytest.mark.parametrize("line, read", NOT_THE_NOTE, ids=[line for line, _read in NOT_THE_NOTE])
def test_a_line_that_does_not_answer_the_question_is_never_the_note(world, tmp_path, monkeypatch, reading, line, read):
    request, ids, item = asked(world)
    b, say, texts, card = chat(world, tmp_path, monkeypatch)
    b.tick()
    say("no")
    reading.said = {"error": None, **read}
    say(line, to=card(item["id"]))
    assert not any(pk.said(t, "TOPICS_SENT_BACK") for t in texts()), texts()
    assert state_of(world, ids["topics"]) == "waiting" and state_of(world, ids["plan"]) == "done"


def test_the_question_ends_after_an_hour_and_when_another_card_is_sent(world, tmp_path, monkeypatch, reading):
    request, ids, item = asked(world)
    now = ["2026-12-10T08:00:00+00:00"]
    b, say, texts, card = chat(world, tmp_path, monkeypatch)
    b.clock = lambda: now[0]
    b.tick()
    say("no")
    now[0] = "2026-12-10T09:00:01+00:00"
    say(CHANGE, to=card(item["id"]))
    assert state_of(world, ids["topics"]) == "waiting" and reading.lines == []
    say("no", to=card(item["id"]))
    waiting_step(world, "send", {"step": {"kind": "send-email", "step": "approval"}, "cycle": 0, "gate": "send"})
    b.tick()
    say(CHANGE, to=card(item["id"]))
    assert state_of(world, ids["topics"]) == "waiting" and reading.lines == []


def test_a_sender_the_interpreter_does_not_read_gets_the_question_again(world, tmp_path, monkeypatch, reading):
    request, ids, item = asked(world)
    b, say, texts, card = chat(world, tmp_path, monkeypatch)
    b.tick()
    say("no")
    monkeypatch.setattr(ops_interpret, "enabled", lambda *a, **k: False)
    before = len(texts())
    say(CHANGE)
    assert any(pk.said(t, "TOPICS_NO_WORDS") for t in texts()[before:]) and reading.lines == []
    assert state_of(world, ids["topics"]) == "waiting"


def test_the_question_is_the_one_open_item_the_reading_is_given(world, tmp_path, monkeypatch, reading):
    seen = []
    monkeypatch.setattr(ops_interpret, "_ask_model", lambda ctx, entry, line, sender, admission, frame=None, fallback=None: seen.append(frame) or ANSWER)
    request, ids, item = asked(world)
    b, say, texts, card = chat(world, tmp_path, monkeypatch)
    b.tick()
    say("no")
    say(CHANGE)
    assert [(i["id"], i["kind"], i["need"], sorted(i)) for i in seen[0]["items"]] == [("i1", "router-question", "text", ["age_s", "id", "kind", "need"])]


def _card_gates() -> list:
    """(kind, step, word) of every step approval whose card is one that offered "answer with what to change"."""
    steps.load_builtin()
    return sorted((name, step, gate.word) for name, kind in steps.REGISTRY.items() for step, gate in kind.gates.items()
                  if gate.word in ("publish", "write", "send"))


def test_the_cards_that_offered_an_answer_are_the_steps_of_these_gates():
    assert {word for _, _, word in _card_gates()} == {"publish", "write", "send"}
    effects = st.load("effects")
    for word in ("publish", "write", "send"):      # no skill's own gate opens one of these cards, and that is the one that takes an answer
        assert effects.module_for(word).GATE is False


@pytest.mark.parametrize("kind, step, word", _card_gates())
def test_an_answer_to_each_of_these_cards_is_refused(world, kind, step, word):
    task, number = waiting_step(world, word, {"step": {"kind": kind, "step": step}, "cycle": 0, "gate": word})
    with pytest.raises(ops.OpsError) as refused:
        ops.answer(world["path"], number, "Please change it.")
    assert pk.said(str(refused.value).split("\n")[0], "STEP_ANSWER_OTHER") and state_of(world, task) == "waiting"


OFFERS = {"publish_document": "Or reject it: nothing is scheduled or published until you approve.",
          "write_document": "Or reject it: nothing is written until you approve.",
          "output_document": "Or reject it: nothing is written until you approve.",
          "send_document": "You can also reject it: nothing is sent until you approve."}


@pytest.mark.parametrize("name", sorted(OFFERS))
def test_no_card_of_a_step_offers_an_answer(name):
    source = inspect.getsource(st.load(name).body)
    assert OFFERS[name] in source.replace('"\n              "', "") and "answer with what to change" not in source.lower()


def test_the_mail_card_and_the_busy_line_offer_no_answer():
    phrases = st.load("phrases")
    assert phrases.text("CARD_MAIL_ONCE").endswith("You can also reject it: nothing is sent until you approve.")
    assert phrases.text("CARD_MAIL_ONCE", {"language": "pt-BR"}) == (
        "Ele é enviado uma vez só, mesmo que você aprove este mesmo pedido de aprovação de novo. "  # validate: allow english-only -- an approved Portuguese sentence
        "Você também pode rejeitar: nada é enviado até você aprovar.")  # validate: allow english-only -- an approved Portuguese sentence
    assert st.load("ops_step_effects").RESOLVE_BUSY == "is being written; wait for the write to finish, then reject it"
