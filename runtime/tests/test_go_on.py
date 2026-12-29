"""A task that a limit stopped, and the person who has it go on from its unfinished files (runtime/go_on.py; TASK-GO-ON). The code skill is stood in by the
stand-in adapter, which writes files and then ends badly while the file `die` is there. Offline; every name is invented; no model call.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_go_on.py
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

import standin_tree as st
from test_effects import CODE
from test_money_stop import PRICE, count
from test_send_back import IMPLEMENT, REVIEW, flow, git, go, opened, prompt_of, start, states, tasks, tree  # noqa: F401  (tree: the fixture)
from test_sender_profiles import OWNER_KEY, POLICIES, SENDERS, STAFF_KEY, accept
from test_token_budget_stop import REACHED, meters

changeset = st.load("changeset")
go_on = st.load("go_on")
lab = st.load("lab")
ops = st.load("ops")
ops_core = st.load("ops_core")
ops_runs = st.load("ops_runs")
ops_task_run = st.load("ops_task_run")
phrases = st.load("phrases")
refusal_note = st.load("refusal_note")

WORK = "echo v2 > src/app.py; echo 'def half(' > src/new.py\n"
SEE = "cat src/app.py > $1/saw; ls src >> $1/saw; echo '_done = 1' > src/last.py\n"
OFFER = " " + phrases.en("GO_ON_OFFER")
PT = {"language": "pt-BR"}


def script(tree, n: int, text: str, skill: str = IMPLEMENT) -> None:  # noqa: F811
    (tree["adapter"] / f"{skill}.{n}.sh").write_text(text)


def dies(tree, how: str = "exit 1") -> None:  # noqa: F811
    """While `die` is there, a start ends badly after it wrote its files."""
    adapter = tree["adapter"] / "run-prompt.sh"
    text = adapter.read_text()
    if "$here/die" not in text:
        adapter.write_text(text.rstrip() + '\nif [ -f "$here/die" ]; then . "$here/die"; fi\n')
    (tree["adapter"] / "die").write_text(f'cp "$here/raw.json" "$out/raw.json" 2>/dev/null; {how}\n')


def lives(tree) -> None:  # noqa: F811
    (tree["adapter"] / "die").unlink()


def stopped(tree, monkeypatch, work: str = WORK, steps=(("one", IMPLEMENT, []), ("two", "demo-code", ["one"])), **more) -> tuple:  # noqa: F811
    """A request whose first task was stopped at its limit in tokens after it wrote `work`: (path, request, the task's id, what the run said)."""
    script(tree, 1, work)
    script(tree, 2, SEE)
    dies(tree)
    meters(monkeypatch, REACHED)
    path, request = start(tree, flow(tree, "p", list(steps)), **more)
    out = ops.run_next(path)
    lives(tree)
    assert out["status"] == "failed", out
    return path, request, tasks(path, request)["one"]["id"], out


def choose(path: str, task_id: int, **more) -> dict:
    return ops.retry(path, task_id, channel="terminal", go_on=True, **more)


def saw(tree) -> list:  # noqa: F811
    return (tree["adapter"] / "saw").read_text().split()


def refused(path: str, task_id: int) -> str:
    with pytest.raises(ops_core.OpsError) as raised:
        choose(path, task_id)
    assert ops.task(path, task_id)["task"]["state"] == "failed", "nothing changed"
    return str(raised.value)


# --- what the person reads, and the first choice ---


def test_a_stop_offers_the_two_ways_and_puts_nothing_in_the_project(tree, monkeypatch):  # noqa: F811
    path, request, one, out = stopped(tree, monkeypatch)
    row = ops.task(path, one)["task"]
    assert row["note"] == out["failure"]["reason"] + OFFER and row["go_on"] == {"files": 2}
    assert (tree["project"] / "src" / "app.py").read_text() == "v1\n" and not (tree["project"] / "src" / "new.py").exists() and opened(path) == []
    said = refusal_note.note(row, PT, "pt-BR")
    assert said.endswith(" " + phrases.text("GO_ON_OFFER", PT)) and phrases.en("GO_ON_OFFER") not in said and said.startswith("Esta tarefa")  # validate: allow english-only -- the person's language
    assert refusal_note.whole([{**row, "note": said}], PT, phone=True)[one] == said.rstrip("."), "a phone says it whole"


def test_a_retry_starts_from_zero_and_says_nothing_of_the_files(tree, monkeypatch):  # noqa: F811
    path, request, one, _out = stopped(tree, monkeypatch)
    ops.retry(path, one)
    ops.run_next(path)
    assert saw(tree) == ["v1", "app.py"] and "unfinished" not in prompt_of(tree, IMPLEMENT, 2)
    assert "RUN_WENT_ON" not in json.dumps([i["payload"].get("notes") for i in opened(path)])


# --- going on ---


@pytest.mark.parametrize("mode", ["autonomous", "supervised"])
def test_going_on_gives_the_files_and_the_warning_and_the_result_waits_in_every_mode(tree, monkeypatch, mode):  # noqa: F811
    path, request, one, _out = stopped(tree, monkeypatch, mode=mode)
    choose(path, one)
    go(path)
    assert saw(tree) == ["v2", "app.py", "new.py"]
    prompt = prompt_of(tree, IMPLEMENT, 2)
    assert f"{go_on.UNFINISHED_LINE}\n- src/app.py\n- src/new.py\n" in prompt and ops_runs.RESUMED_LINE not in prompt
    assert states(path, request) == {"one": "waiting", "two": "planned"}
    card = opened(path)[0]
    made = card["payload"]["changeset"]
    assert made["went_on"] == 2 and made["blocked"] is False and ["RUN_WENT_ON", {"count": "2"}] in card["payload"]["notes"]
    assert phrases.en("RUN_WENT_ON").format(count=2) in card["body"]
    assert phrases.text("RUN_WENT_ON", PT, count="2") in refusal_note.decision(card, PT, "pt-BR")["body"]
    assert sorted(f["path"] for f in changeset.load(card["payload"]["run_dir"])["files"]) == ["src/app.py", "src/last.py", "src/new.py"]
    if mode == "autonomous":      # the step after it is an ordinary one
        ops.release(path, card["id"])
        go(path)
        assert set(states(path, request).values()) == {"done"}


def test_the_work_still_waits_after_the_person_answered_its_card(tree, monkeypatch):  # noqa: F811
    path, request, one, _out = stopped(tree, monkeypatch)
    script(tree, 3, "echo more > src/more.py\n")
    choose(path, one)
    go(path)
    ops.answer(path, opened(path)[0]["id"], "One more file, please.")
    go(path)
    assert states(path, request)["one"] == "waiting" and opened(path)[0]["payload"]["changeset"]["went_on"] == 2
    assert go_on.UNFINISHED_LINE not in prompt_of(tree, IMPLEMENT, 3), "a run that ended took their place"


def test_a_second_stop_keeps_both_and_the_choice_is_asked_again(tree, monkeypatch):  # noqa: F811
    path, request, one, _out = stopped(tree, monkeypatch)
    script(tree, 2, "echo more > src/more.py\n")
    script(tree, 3, SEE)
    script(tree, 4, SEE)
    dies(tree)
    meters(monkeypatch, REACHED)
    choose(path, one)
    ops.run_next(path)
    lives(tree)
    assert ops.task(path, one)["task"]["go_on"] == {"files": 3} and opened(path) == []
    choose(path, one)
    ops.run_next(path)
    assert saw(tree) == ["v2", "app.py", "more.py", "new.py"]


def test_a_second_stop_that_added_nothing_still_offers_the_first_files(tree, monkeypatch):  # noqa: F811
    path, request, one, _out = stopped(tree, monkeypatch)
    script(tree, 2, "true\n")
    dies(tree)
    meters(monkeypatch, REACHED)
    choose(path, one)
    ops.run_next(path)
    assert ops.task(path, one)["task"]["go_on"] == {"files": 2}


def test_a_choice_is_used_once_and_a_plain_retry_takes_it_back(tree, monkeypatch):  # noqa: F811
    path, request, one, _out = stopped(tree, monkeypatch)
    choose(path, one)
    ctx = ops_core.context(path)
    (tree["project"] / "src" / "app.py").write_text("mine\n")      # before the start: it is refused, and no model was called
    out = ops.run_next(path)
    assert out["failure"] == {"kind": "internal", "reason": phrases.en("GO_ON_PROJECT_CHANGED")} and not (tree["adapter"] / "saw").exists()
    row = ops.task(path, one)["task"]
    assert refusal_note.note(row, PT, "pt-BR") == phrases.text("GO_ON_PROJECT_CHANGED", PT)
    assert not ctx["store"].cursor_get(ctx["conn"], go_on.CURSOR.format(one))
    git(tree["project"], "checkout", "src/app.py")
    choose(path, one)
    ctx["conn"].execute("UPDATE tasks SET state = 'failed' WHERE id = ?", (one,))
    ctx["conn"].commit()
    ops.retry(path, one)
    ops.run_next(path)
    assert saw(tree) == ["v1", "app.py"]


# --- what may not go on ---


@pytest.mark.parametrize("change", ["edited", "committed", "created"])
def test_the_project_changed_in_a_file_of_the_work(tree, monkeypatch, change):  # noqa: F811
    path, request, one, _out = stopped(tree, monkeypatch)
    if change == "created":      # a file git does not know yet, at the place of a new one of the work
        (tree["project"] / "src" / "new.py").write_text("mine\n")
    else:
        (tree["project"] / "src" / "app.py").write_text("mine\n")
        if change == "committed":
            git(tree["project"], "commit", "-qam", "m")
    assert refused(path, one) == phrases.en("GO_ON_PROJECT_CHANGED")


def test_the_project_changed_elsewhere(tree, monkeypatch):  # noqa: F811
    path, request, one, _out = stopped(tree, monkeypatch)
    (tree["project"] / "other.txt").write_text("x\n")
    git(tree["project"], "add", "-A")
    git(tree["project"], "commit", "-qm", "m")
    choose(path, one)
    ops.run_next(path)
    assert saw(tree) == ["v2", "app.py", "new.py"]


def test_a_stored_file_that_changed_is_refused(tree, monkeypatch):  # noqa: F811
    path, request, one, out = stopped(tree, monkeypatch)
    (Path(out["run_dir"]) / "changeset" / "files" / "src" / "new.py").write_text("other")
    assert refused(path, one) == phrases.en("GO_ON_NOT_READABLE") and "go_on" not in ops.task(path, one)["task"]


def test_a_task_with_no_unfinished_files_is_not_started_from_zero_in_their_place(tree, monkeypatch):  # noqa: F811
    path, request, one, _out = stopped(tree, monkeypatch, work="true\n")
    row = ops.task(path, one)["task"]
    assert "go_on" not in row and OFFER not in row["note"]
    assert refused(path, one) == phrases.en("GO_ON_NOT_READABLE")


def test_a_key_a_setting_and_a_protected_file_never_go_on(tree, monkeypatch):  # noqa: F811
    key = "sk-ant-" + "api03-" + "A" * 40
    path, request, one, out = stopped(tree, monkeypatch, WORK + f"echo 'K={key}' > src/key.py; mkdir -p .h kept; echo x > .h/settings.json; echo x > kept/x.txt\n",
                                      protected_paths=["kept/**"])
    left = go_on._newest(ops.task(path, one)["runs"])[1]
    assert [f["path"] for f in left["files"]] == ["src/app.py", "src/new.py"] and {"src/key.py", "kept/x.txt"} <= {r["path"] for r in left["refused"]}
    choose(path, one)
    ops.run_next(path)
    prompt = prompt_of(tree, IMPLEMENT, 2)
    assert saw(tree) == ["v2", "app.py", "new.py"] and "src/key.py: credential format" in prompt and "kept/x.txt: protected path" in prompt and key not in prompt


def test_nothing_else_reads_the_files(tree, monkeypatch):  # noqa: F811
    path, request, one, out = stopped(tree, monkeypatch)
    ctx = ops_core.context(path)
    found = changeset.load(out["run_dir"])
    assert found["unfinished"] and found["blocked"] and not found["kept"] and ops_task_run._request_run_dirs(ctx, request) == []


def test_a_review_that_was_stopped_is_not_offered(tree, monkeypatch):  # noqa: F811
    script(tree, 1, "echo v2 > src/app.py\n")
    script(tree, 1, "mkdir -p docs/engineering/reviews; echo half > docs/engineering/reviews/change.md\n", skill=REVIEW)
    path, request = start(tree, flow(tree, "p", [("code", IMPLEMENT, []), ("review", REVIEW, ["code"])]), mode=None)
    ops.run_next(path)
    ops.release(path, opened(path)[0]["id"])
    dies(tree)
    meters(monkeypatch, REACHED)
    out = ops.run_next(path)
    assert (Path(out["run_dir"]) / "cwd" / "docs" / "engineering" / "reviews" / "change.md").exists(), "it had left half a review"
    row = ops.task(path, tasks(path, request)["review"]["id"])["task"]
    assert row["state"] == "failed" and "go_on" not in row and OFFER not in row["note"]


# --- the other limits ---


def test_the_second_step_goes_on_from_its_own_files_and_the_work_of_the_first(tree, monkeypatch):  # noqa: F811
    script(tree, 1, "echo first > src/first.py\n")
    script(tree, 2, "echo v2 > src/app.py\n")
    script(tree, 3, SEE)
    path, request = start(tree, flow(tree, "p", [("a", IMPLEMENT, []), ("b", IMPLEMENT, ["a"])]), mode=None)
    ops.run_next(path)
    ops.release(path, opened(path)[0]["id"])
    dies(tree)
    meters(monkeypatch, REACHED)
    ops.run_next(path)
    lives(tree)
    choose(path, tasks(path, request)["b"]["id"])
    ops.run_next(path)
    assert saw(tree) == ["v2", "app.py", "first.py"]


def test_a_stop_by_time_is_said_in_a_sentence_and_keeps_the_last_start(tree):  # noqa: F811
    for n in (1, 2, 3):
        script(tree, n, WORK + f"echo {n} > src/n.py\n")
    script(tree, 4, "cat src/n.py > $1/saw\n")
    dies(tree, "sleep 30")
    name = flow(tree, "p", [("one", IMPLEMENT, [])])
    file = tree["tree"] / "flows" / "p.json"
    data = json.loads(file.read_text())
    data["tasks"][0]["timeout_seconds"] = 1
    file.write_text(json.dumps(data))
    path, request = start(tree, name)
    out = ops.run_next(path)
    lives(tree)
    one = tasks(path, request)["one"]
    assert out["failure"] == {"kind": "timeout", "reason": phrases.en("TASK_TIME_STOPPED")} and one["note"] == phrases.en("TASK_TIME_STOPPED") + OFFER
    assert refusal_note.note(one, PT, "pt-BR") == phrases.text("TASK_TIME_STOPPED", PT) + " " + phrases.text("GO_ON_OFFER", PT)
    choose(path, one["id"])
    ops.run_next(path)
    assert saw(tree) == ["3"]


@pytest.mark.parametrize("kind", ["dollars", "day", "set aside"])
def test_a_stop_by_money_keeps_the_files_of_the_last_start(tree, monkeypatch, kind):  # noqa: F811
    script(tree, 1, WORK)
    script(tree, 2, SEE)
    dies(tree)
    real = lab.reference
    monkeypatch.setattr(lab, "reference", lambda model=None: {**real(model), "task_ceiling_usd": 1.0})
    monkeypatch.setattr(lab, "upstream_prices", lambda model: {"m": PRICE})
    budget = 0.37 if kind == "day" else None
    monkeypatch.setattr(ops_runs, "_budget", lambda *a, **k: budget)
    # set aside: the tool failed under the limit, and too little was left for another start
    meters(monkeypatch, count(budget or 1.0, refused=0 if kind == "set aside" else 1, cache_write=247500 if kind == "set aside" else 260000))
    path, request = start(tree, flow(tree, "p", [("one", IMPLEMENT, [])]))
    out = ops.run_next(path)
    lives(tree)
    one = tasks(path, request)["one"]
    assert one["note"].endswith(OFFER), out["failure"]
    monkeypatch.setattr(ops_runs, "_budget", lambda *a, **k: None)
    choose(path, one["id"])
    ops.run_next(path)
    assert saw(tree) == ["v2", "app.py", "new.py"]


@pytest.mark.parametrize("kind", ["provider", "person"])
def test_a_stop_that_is_no_limit_offers_nothing(tree, monkeypatch, kind):  # noqa: F811
    for n in (1, 2, 3):
        script(tree, n, WORK)
    dies(tree)
    kit = lab.load()
    if kind == "person":
        monkeypatch.setattr(kit, "write_meter", lambda out, box: kit.STOPPING.set())
    path, request = start(tree, flow(tree, "p", [("one", IMPLEMENT, [])]))
    try:
        ops.run_next(path)
    finally:
        kit.STOPPING.clear()
    row = ops.task(path, tasks(path, request)["one"]["id"])["task"]
    assert row["state"] in ("failed", "blocked") and "go_on" not in row and OFFER not in (row["note"] or "")


# --- the form of the choice ---


def test_the_two_choices_have_one_form(tree, monkeypatch):  # noqa: F811
    path, request, one, _out = stopped(tree, monkeypatch)
    for channel in (None, "mcp"):
        with pytest.raises(ops_core.OpsError, match="--go-on is done"):
            ops.retry(path, one, channel=channel, go_on=True)
    with pytest.raises(ops_core.OpsError, match="not both"):
        choose(path, one, by_hand=True)
    two = tasks(path, request)["two"]["id"]
    with pytest.raises(ops_core.OpsError, match="only a failed or a blocked task is retried"):
        choose(path, two)
    assert ops.task(path, one)["task"]["state"] == "failed"


def test_when_the_money_of_the_request_ran_out_nothing_is_kept(tree, monkeypatch):  # noqa: F811
    """That stop asks the person for more money, and a yes starts the task from zero: two ways at once would not be clear."""
    money = st.load("request_money")
    monkeypatch.setattr(ops_task_run, "_money_of", lambda *a: {"left": 1.0, "given": 1.0, "hold": None, "usual": None})
    for name in ("record", "sent", "open_decision"):
        monkeypatch.setattr(money, name, lambda *a, **k: None)
    monkeypatch.setattr(money, "ran_out", lambda *a, **k: True)
    path, request, one, out = stopped(tree, monkeypatch)
    row = ops.task(path, one)["task"]
    assert row["note"] == phrases.en("REQUEST_MONEY_STOPPED") and "go_on" not in row
    assert not (Path(out["run_dir"]) / "changeset").exists() and refused(path, one) == phrases.en("GO_ON_NOT_READABLE")


def test_the_terminal_makes_the_choice(tree, monkeypatch, capsys):  # noqa: F811
    path, request, one, _out = stopped(tree, monkeypatch)
    assert st.load("cli").main(["retry", "--project", path, "--task", str(one), "--go-on"]) == 0
    assert json.loads(capsys.readouterr().out)["state"] == "ready"
    ops.run_next(path)
    assert saw(tree) == ["v2", "app.py", "new.py"]


# --- the work of the other steps ---


def two_steps_apart(tree, monkeypatch) -> tuple:  # noqa: F811
    """Two code steps that do not depend on each other: the first is stopped at its limit, the second ends after it. (path, request, the first's id)."""
    path, request, one, _out = stopped(tree, monkeypatch, steps=(("one", IMPLEMENT, []), ("two", "demo-code", [])))
    assert ops.task(path, one)["task"]["go_on"] == {"files": 2}, "until the other step ends, the choice is there"
    go(path)
    assert states(path, request) == {"one": "failed", "two": "done"}
    return path, request, one


def test_going_on_never_throws_away_what_another_step_finished(tree, monkeypatch):  # noqa: F811
    path, request, one = two_steps_apart(tree, monkeypatch)
    assert refused(path, one) == phrases.en("GO_ON_OTHER_WORK")
    ops.retry(path, one)      # from zero: the work of the other step stays
    go(path)
    dirs = ops_task_run._request_run_dirs(ops_core.context(path), request)
    assert {"other1.txt", "src/last.py"} <= {f["path"] for f in changeset.newest(dirs)["files"]}


def test_nothing_goes_on_offering_a_choice_that_is_gone(tree, monkeypatch):  # noqa: F811
    path, request, one = two_steps_apart(tree, monkeypatch)
    row = ops.task(path, one)["task"]
    listed = next(t for r in ops.status(path, channel="terminal")["requests"] for t in r["tasks"] if t["id"] == one)
    stuck = json.dumps(ops.progress(path, channel="terminal"))
    said = st.load("ops_say").state_reply(path)
    assert "go_on" not in row and row["note"] and phrases.en("GO_ON_OFFER") not in row["note"] + listed["note"] + stuck + said
    assert tasks(path, request)["one"]["note"].endswith(OFFER), "the stored note is as it was: only what is read changes"


def test_a_start_whose_choice_was_made_before_the_other_step_ended_is_refused(tree, monkeypatch):  # noqa: F811
    path, request, one, _out = stopped(tree, monkeypatch, steps=(("one", IMPLEMENT, []), ("two", "demo-code", [])))
    choose(path, one)
    two = tasks(path, request)["two"]["id"]
    ops.run_task(path, two)
    for item in opened(path):
        ops.release(path, item["id"])
    out = ops.run_task(path, one)
    assert out["failure"] == {"kind": "internal", "reason": phrases.en("GO_ON_OTHER_WORK")} and not (tree["adapter"] / "saw").exists()
    row = ops.task(path, one)["task"]
    assert refusal_note.note(row, PT, "pt-BR") == phrases.text("GO_ON_OTHER_WORK", PT)


@pytest.mark.parametrize("what", ["link", "broken link", "folder"])
def test_a_link_or_a_folder_at_the_place_of_a_new_file_is_a_change_of_the_project(tree, monkeypatch, what):  # noqa: F811
    path, request, one, _out = stopped(tree, monkeypatch)
    place = tree["project"] / "src" / "new.py"
    if what == "folder":
        place.mkdir()
    else:
        place.symlink_to("app.py" if what == "link" else "nowhere.py")
    assert refused(path, one) == phrases.en("GO_ON_PROJECT_CHANGED")


@pytest.mark.parametrize("kind", ["a pull request", "a gate that code cannot carry out"])
def test_a_step_with_a_gate_that_was_stopped_is_not_offered(tree, monkeypatch, kind):  # noqa: F811
    """It ends in an approval and leaves no work of its own. The change is closed to the step of a pull request, so nothing of it could be kept there;
    a gate of no kind has only this rule."""
    if kind != "a pull request":
        monkeypatch.setattr(ops_task_run, "_effect_kind", lambda gate, requires: None)
    script(tree, 1, "echo v2 > src/app.py\n")
    path, request = start(tree, flow(tree, "p", [("code", IMPLEMENT, []), ("pull-request", "demo-gate", ["code"])]), mode=None, code=CODE)
    ops.run_next(path)
    ops.release(path, opened(path)[0]["id"])
    adapter = tree["adapter"] / "run-prompt.sh"
    text = adapter.read_text()
    line = 'echo "$TMPDIR" > "$out/gate-tmpdir.txt"'
    assert line in text
    adapter.write_text(text.replace(line, line + '; echo changed > "$cwd/src/app.py"'))      # it had begun to change the work
    dies(tree)
    meters(monkeypatch, REACHED)
    out = ops.run_next(path)
    assert out["status"] == "failed" and (Path(out["run_dir"]) / "cwd" / "src" / "app.py").read_text() == "changed\n"
    row = ops.task(path, tasks(path, request)["pull-request"]["id"])["task"]
    assert "go_on" not in row and OFFER not in row["note"] and not (Path(out["run_dir"]) / "changeset").exists()
    assert refused(path, row["id"]) == phrases.en("GO_ON_NOT_READABLE")


# --- the page and the phone (package 2) ---


def on_a_phone(tree, monkeypatch) -> tuple:  # noqa: F811
    path, request, one, _out = stopped(tree, monkeypatch, language="pt-BR")
    accept(path, policies=POLICIES, messaging={"senders": SENDERS})
    git(tree["project"], "commit", "-qam", "settings")
    return path, one


def test_a_phone_shows_the_line_that_goes_on_and_takes_it(tree, monkeypatch):  # noqa: F811
    path, one = on_a_phone(tree, monkeypatch)
    said = st.load("ops_say").state_reply(path, channel="messaging", sender=OWNER_KEY)
    assert phrases.text("GO_ON_OFFER", PT) + f"\n/retry {one} go-on \u2014 " + phrases.text("GO_ON_LABEL", PT) in said
    assert "go-on" not in st.load("ops_say").state_reply(path, channel="messaging", sender=STAFF_KEY), "a person who may not retry is not shown the line"
    ops.say(path, f"/retry {one} go-on", channel="messaging", sender=STAFF_KEY)
    assert ops.task(path, one)["task"]["state"] == "failed"
    out = ops.say(path, f"/Retry {one} go-on", channel="messaging", sender=OWNER_KEY)
    assert json.loads(out["reply"])["state"] == "ready"
    ops.run_next(path)
    assert saw(tree) == ["v2", "app.py", "new.py"]


def test_a_refusal_is_said_on_the_phone_in_the_persons_language(tree, monkeypatch):  # noqa: F811
    path, one = on_a_phone(tree, monkeypatch)
    (tree["project"] / "src" / "app.py").write_text("mine\n")
    out = ops.say(path, f"/retry {one} go-on", channel="messaging", sender=OWNER_KEY)
    assert phrases.text("GO_ON_PROJECT_CHANGED", PT) in out["reply"]


def test_a_model_client_never_makes_the_choice(tree, monkeypatch):  # noqa: F811
    path, request, one, _out = stopped(tree, monkeypatch)
    reply = ops.say(path, f"/retry {one} go-on", channel="mcp")["reply"]
    assert reply.startswith("error: ") and ops.task(path, one)["task"]["state"] == "failed"
    assert json.loads(ops.say(path, f"/retry {one} go-on", channel="page")["reply"])["state"] == "ready"


@pytest.mark.parametrize("line, found", [("/retry 12", {"task_id": 12}), ("/retry 12 go-on", {"task_id": 12, "go_on": True}), ("/retry 12 --go-on", {"task_id": 12, "go_on": True}),
                                         ("/retry 12 by-hand", None), ("/retry go-on", None), ("/retry 12 go-on now", None), ("/retry 12 goon", None)])
def test_the_line_of_the_conversation_names_the_choice_in_one_way(line, found):
    assert st.load("operations").parse_chat(line) == (None if found is None else ("retry", found))


def test_the_line_of_the_phone_goes_when_the_choice_is_gone(tree, monkeypatch):  # noqa: F811
    path, request, one = two_steps_apart(tree, monkeypatch)
    for channel, sender in (("messaging", OWNER_KEY), (None, None)):
        assert "go-on" not in st.load("ops_say").state_reply(path, channel=channel, sender=sender)
    assert phrases.en("GO_ON_OTHER_WORK") in ops.say(path, f"/retry {one} go-on")["reply"]
