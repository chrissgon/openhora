"""A review that asks for changes sends the work back once (issue #1449): a repair task, then the same review task again. Offline: the code and
review skills are stood in by the stand-in adapter, which writes the files a test chose. Every name below is invented. No model call.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_send_back.py
"""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

import standin_tree as st
from test_effects import CODE, answers
from test_refusal_note import speak
from test_sender_profiles import POLICIES, SENDERS, STAFF_KEY, accept

autonomy = st.load("autonomy")
lab = st.load("lab")
ops = st.load("ops")
ops_core = st.load("ops_core")
ops_send_back = st.load("ops_send_back")
ops_waits = st.load("ops_waits")
phrases = st.load("phrases")
plan = st.load("plan")

REVIEW, IMPLEMENT, REFACTOR = "eng-code-review", "eng-implement", "eng-refactor"      # real names: the roles name them
FILE = "docs/engineering/reviews/change.md"
FLOWS = ("build-feature", "fix-bug", "improve-code")
FOUND = "the invented group is left out"
TABLE = ("| # | Severity | Perspective | Location | Evidence | Problem and impact | Fix |\n|---|---|---|---|---|---|---|\n"
         "| 1 | {severity} | edge cases | {where} | v1 | " + FOUND + " | add it |")


def page(verdict: str, where: str = "src/app.py:1", severity: str = "high", more: str = "") -> str:
    finding = TABLE.format(severity=severity, where=where)
    return f"# Code review: change\n\n- Owner: {REVIEW}\n\n## Findings\n{finding}\n{more}\n## Verdict\n{verdict}\nConditions: 1\n"


def agents(mode: str, **more) -> dict:
    return {"code": {"pack": "code", "mode": mode, "max_runs_per_day": 60, "max_usd_per_day": 9.0, **more}}


@pytest.fixture
def tree(tmp_path, monkeypatch):
    built = st.build(tmp_path, monkeypatch, lab)
    monkeypatch.setattr(ops_core, "ROOT", str(built["tree"]))
    monkeypatch.setattr(plan, "resolve_pack", lambda pack, root: [REVIEW, IMPLEMENT, REFACTOR, "demo-code", "demo-gate"])
    st.skill(built["tree"], REVIEW, "docs/workbench/state.md", "docs/engineering/reviews/<change>.md", area="engineering")
    for name in (IMPLEMENT, REFACTOR):
        st.skill(built["tree"], name, "docs/workbench/state.md, docs/engineering/reviews/<change>.md", "", area="engineering")
    adapter = built["adapter"] / "run-prompt.sh"
    text = adapter.read_text()
    staged = "".join(f'[ -d "$cwd/.h/skills/{n}" ] && skill={n}\n' for n in (REVIEW, IMPLEMENT, REFACTOR))
    text = text.replace("n=1; while", staged + "n=1; while", 1)
    text = text.replace('case "$skill" in\n  demo-asks)', f'''case "$skill" in
  {REVIEW}|{IMPLEMENT}|{REFACTOR}) cp "$prompt" "$here/prompt-$skill.$n"; cp "$cwd/src/app.py" "$here/app-$skill.$n"; f="$here/$skill.$n.sh"; [ -f "$f" ] && (cd "$cwd" && sh "$f" "$here")
     if [ -f "$here/$skill.$n.reply" ]; then cp "$here/$skill.$n.reply" "$out/response.md"; else echo "The work is done." > "$out/response.md"; fi ;;
  demo-asks)''', 1)
    adapter.write_text(text)
    (built["adapter"] / "code.sh").write_text("echo n$1 > other$1.txt\n")
    return built


def flow_of(tree, name: str, gate: bool = False, limits: dict | None = None) -> str:
    """The shipped flow with every skill stood in: the code steps and the review by their real names, the rest by demo-code."""
    tasks = []
    for t in json.loads((st.REPO / "flows" / f"{name}.json").read_text())["tasks"]:
        skill = t["skill"] if t["skill"] in (REVIEW, IMPLEMENT, REFACTOR) else "demo-gate" if gate and t["key"] == "pull-request" else "demo-code"
        one = {"key": t["key"], "skill": skill, "title": t["title"], "text": "do it.", "depends_on": t.get("depends_on") or []}
        if t.get("milestone"):
            one["milestone"] = True
        if skill in (IMPLEMENT, REFACTOR):
            one.update(limits or {})
        tasks.append(one)
    (tree["tree"] / "flows" / f"p-{name}.json").write_text(json.dumps({"flow": f"p-{name}", "title": "P", "tasks": tasks}))
    return f"p-{name}"


def flow(tree, name: str, tasks: list) -> str:
    (tree["tree"] / "flows" / f"{name}.json").write_text(json.dumps({"flow": name, "title": name, "tasks": [
        {"key": key, "skill": skill, "title": key, "text": "do it.", "depends_on": after} for key, skill, after in tasks]}))
    return name


def reviews(tree, n: int, text: str, name: str = "change.md", extra: str = "") -> None:
    """The n-th review run writes `text` as its review file."""
    (tree["adapter"] / f"r{n}.md").write_text(text)
    (tree["adapter"] / f"{REVIEW}.{n}.sh").write_text(f'mkdir -p docs/engineering/reviews; cp "$1/r{n}.md" "docs/engineering/reviews/{name}"\n{extra}\n')


def git(project, *args) -> str:
    return subprocess.run(["git", "-c", "user.name=D", "-c", "user.email=d@example.test", "-c", "commit.gpgsign=false", "-C", str(project), *args],
                          check=True, capture_output=True, text=True).stdout


def start(tree, name: str, mode: str | None = "autonomous", ignored_docs: bool = False, language: str = "en", approve: bool = True, caps: dict | None = None, **more):
    project = tree["project"]
    (project / "src").mkdir(exist_ok=True)
    (project / "src" / "app.py").write_text("v1\n")
    (project / ".gitignore").write_text(".workbench-local/\n" + ("docs/\n" if ignored_docs else ""))
    speak(str(project), language, **({"area_agents": agents(mode, **(caps or {}))} if mode else {}), **more)
    git(project, "init", "-q")
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "s")
    path = str(project)
    request = ops.request(path, "Add the page for every group.", title="Invented")["request"]
    pending = ops.route(path, request, name)["pending_id"]
    if approve:
        ops.approve(path, pending, ops.pending(path, pending)["payload"]["plan_sha256"])
    return path, request


def go(path: str, rounds: int = 14) -> list:
    log = []
    for _ in range(rounds):
        out = ops.dispatch(path)
        log += [("released", x["task_id"], x["by"], x.get("sent_back")) for x in out["released"]]
        log += [("ran", x.get("skill"), x.get("ending") or x.get("failure")) for x in out["ran"]]
        if not out["ran"] and not out["released"]:
            break
    return log


def tasks(path: str, request: int) -> dict:
    ctx = ops_core.context(path)
    return {t["key"]: t for t in ops_core._stored(ctx, ctx["store"].tasks_list, request) if t["key"]}


def states(path: str, request: int) -> dict:
    return {key: t["state"] for key, t in tasks(path, request).items()}


def state_of(path: str, request: int) -> str:
    ctx = ops_core.context(path)
    return ops_core._stored(ctx, ctx["store"].task_get, request)["state"]


def opened(path: str) -> list:
    return [ops.pending(path, i["id"]) for i in ops.pending(path)["pending"]]


def review_card(path: str, key: str = "review"):
    ids = {i["task_id"]: i for i in opened(path) if i["kind"] == "review"}
    ctx = ops_core.context(path)
    return next((i for task_id, i in ids.items() if ops_core._stored(ctx, ctx["store"].task_get, task_id)["key"] == key), None)


def release_all(path: str, rounds: int = 20) -> None:
    """Everything a person does without sending anything back: release every review that waits."""
    for _ in range(rounds):
        go(path)
        waiting = [i for i in opened(path) if i["kind"] == "review"]
        if not waiting:
            return
        ops.release(path, waiting[0]["id"])


def until_review(path: str, rounds: int = 12) -> dict:
    """Release what comes before the review (a mode that leaves it to the person) until its card is open."""
    for _ in range(rounds):
        go(path)
        found = review_card(path)
        if found:
            return found
        ops.release(path, opened(path)[0]["id"])
    raise AssertionError("no review card")


def refused(path: str, pending_id: int, **kw) -> str:
    with pytest.raises(ops_core.OpsError) as raised:
        ops.release(path, pending_id, send_back=True, **kw)
    return str(raised.value)


def repairing(tree, name: str = "fix-bug", mode: str = "autonomous", second: str = "approve", repair: str = "echo repaired >> src/app.py",
              first: str | None = None, gate: bool = False, limits: dict | None = None, **more):
    """A project whose first review asks for changes; the repair is the second eng-implement run (the first for improve-code)."""
    (tree["adapter"] / "code.sh").write_text('echo n$1 > other$1.txt\n')
    for n in (1,):
        (tree["adapter"] / f"{IMPLEMENT}.{n}.sh").write_text("echo v2 > src/app.py\n" if name != "improve-code" else repair + "\n")
    (tree["adapter"] / f"{REFACTOR}.1.sh").write_text("echo v2 > src/app.py\n")
    if name != "improve-code":
        (tree["adapter"] / f"{IMPLEMENT}.2.sh").write_text(repair + "\n")
    reviews(tree, 1, first or page("request changes"))
    reviews(tree, 2, page(second))
    path, request = start(tree, flow_of(tree, name, gate=gate, limits=limits), mode, **more)
    return path, request


def repair_number(name: str) -> int:
    return 1 if name == "improve-code" else 2


def prompt_of(tree, skill: str, n: int) -> str:
    return (tree["adapter"] / f"prompt-{skill}.{n}").read_text()


# --- the round ---


@pytest.mark.parametrize("name", FLOWS)
def test_a_mode_sends_the_work_back_once_and_the_second_review_reads_the_repaired_code(tree, name):
    path, request = repairing(tree, name)
    log = go(path)
    rows = tasks(path, request)
    repair = rows["review-repair-1"]
    assert repair["skill"] == IMPLEMENT and repair["title"] == "Fix what the review found" and repair["agent"] == "code"
    assert repair["state"] == "done" and rows["review"]["state"] == "done", states(path, request)
    assert ("released", rows["review"]["id"], "mode:autonomous", repair["id"]) in log
    assert rows["review"]["depends_on"][-1] == repair["id"] and len([k for k in rows if "-repair-" in k]) == 1
    assert (tree["adapter"] / f"app-{REVIEW}.2").read_text().split()[-1] == "repaired"      # the second review reads the repaired code
    assert ops_send_back.SECOND_LOOK in prompt_of(tree, REVIEW, 2) and ops_send_back.SECOND_LOOK not in prompt_of(tree, REVIEW, 1)
    text = prompt_of(tree, IMPLEMENT, repair_number(name))
    assert ops_send_back.REPAIR_TEXT in text and f"> | 1 | high | edge cases | src/app.py:1 | v1 | {FOUND} | add it |" in text
    ctx = ops_core.context(path)
    sent = [p for p in ops_core._stored(ctx, ctx["store"].pending_list, "resolved") if p["resolution"] == "sent_back"]
    assert [p["resolved_by"] for p in sent] == ["mode:autonomous"]


def test_who_starts_the_round_in_each_mode():
    """The table of the modes, on the rule itself: the person in `stopped`, `supervised` and on a milestone review; by itself else, with proof or consent."""
    card = {"kind": "review", "payload": {"ending": "done", "verdict": "request changes", "send_back": "auto"}}
    facts = {mode: autonomy.facts("code", autonomy.agents({"code": {"pack": "code", "mode": mode}}), [], __import__("datetime").datetime.now(
        __import__("datetime").timezone.utc)) for mode in ("stopped", "supervised", "milestones", "autonomous", "autonomous-with-policy")}
    for mode, f in facts.items():
        for milestone in (False, True):
            task = {"key": "review", "skill": REVIEW, "milestone": int(milestone)}
            own = mode in ("autonomous", "autonomous-with-policy") or (mode == "milestones" and not milestone)
            for proven, consent in ((True, False), (False, True)):
                assert autonomy.review_action(task, card, f, proven, False, consent) == ("send-back" if own else "hold"), (mode, milestone)
            assert autonomy.review_action(task, card, f, False, False, False) == "hold", mode
    task, f = {"key": "review", "skill": REVIEW, "milestone": 0}, facts["autonomous"]
    for payload in ({"send_back": "person"}, {}, {"send_back": "auto", "verdict": None}):      # never a release, and never by itself
        card_ = {"kind": "review", "payload": {**card["payload"], **payload}}
        if payload.get("send_back") != "auto":
            card_["payload"].pop("send_back")
            card_["payload"].update(payload)
        assert autonomy.review_action(task, card_, f, True, False) == "hold", payload
    assert autonomy.review_action(task, {"kind": "review", "payload": {"ending": "done", "verdict": "approve"}}, f, True, False) == "release"


@pytest.mark.parametrize("mode, sent", [("supervised", False), ("milestones", True), ("autonomous-with-policy", True)])
def test_the_mode_decides_in_a_whole_run(tree, mode, sent):
    path, request = repairing(tree, mode=mode)
    card = None
    if mode == "supervised":
        card = until_review(path)
    for _ in range(6 if not card else 0):      # what a mode leaves to the person (the milestones) is released by the person
        go(path)
        if "review-repair-1" in states(path, request):
            break
        ops.release(path, opened(path)[0]["id"])
    assert ("review-repair-1" in states(path, request)) is sent, states(path, request)
    if not sent:
        assert card["payload"]["send_back"] == "auto" and "sent_back" in card["actions"]


def test_a_repair_of_a_milestone_step_waits_for_the_person(tree):
    path, request = repairing(tree, "improve-code", "milestones", repair="echo repaired >> src/app.py")
    release = lambda: [ops.release(path, i["id"]) for i in opened(path)]
    for _ in range(4):      # options and refactor are milestones: the person releases them
        go(path)
        if "review-repair-1" in states(path, request):
            break
        release()
    go(path)
    rows = tasks(path, request)
    assert rows["review-repair-1"]["milestone"] == 1 and rows["review-repair-1"]["state"] == "waiting", states(path, request)
    release()
    go(path)
    assert states(path, request)["review"] == "done"


def test_a_review_that_changed_code_waits_for_the_person(tree):
    path, request = repairing(tree)
    reviews(tree, 1, page("request changes"), extra="echo sneaky >> src/app.py")
    go(path)
    card = review_card(path)
    assert card["payload"]["send_back"] == "person" and states(path, request)["review"] == "waiting"
    assert [n[0] for n in card["payload"]["notes"]] == ["REVIEW_ASKS_CHANGES", "REVIEW_MAY_GO_BACK"]


def test_code_an_earlier_run_of_the_review_changed_is_never_sent_back_by_itself(tree):
    path, request = repairing(tree)
    reviews(tree, 1, page("request changes"), extra="echo sneaky >> src/app.py")
    reviews(tree, 2, page("request changes", more="second look\n"))      # this run edits no code
    go(path)
    ops.answer(path, review_card(path)["id"], "Look again.")
    go(path)
    card = review_card(path)
    assert card["payload"]["verdict"] == "request changes" and card["payload"]["send_back"] == "person", card["payload"]
    assert [n[0] for n in card["payload"]["notes"]] == ["REVIEW_ASKS_CHANGES", "REVIEW_MAY_GO_BACK"] and "review-repair-1" not in states(path, request)


def held_card(tree, path: str, request: int) -> None:
    """The review's card waits for the person: it may be sent back by them alone, and its note promises nothing."""
    card = review_card(path)
    assert card["payload"]["send_back"] == "person", card["payload"]
    assert phrases.en("REVIEW_ASKS_CHANGES_AUTO") not in card["body"] and "REVIEW_ASKS_CHANGES" in [n[0] for n in card["payload"]["notes"]]
    assert "review-repair-1" not in states(path, request)


def test_a_review_with_an_open_question_promises_no_round(tree):
    path, request = repairing(tree)
    (tree["adapter"] / f"{REVIEW}.1.reply").write_text("The review is written.\n\n1. Which group? Recommended: all, because the request says so.\n")
    go(path)
    assert review_card(path)["payload"]["ending"] == "draft_with_questions"
    held_card(tree, path, request)


def test_a_review_whose_work_leaves_an_earlier_try_out_promises_no_round(tree, monkeypatch):
    task_run = st.load("ops_task_run")
    real = task_run._left_out

    def left(absent, made, start, base=()):
        if any(f["path"] == FILE for f in made["files"]):      # the review's run alone
            return [{"path": "src/x.py", "state": "not in your copy", "had": None}]
        return real(absent, made, start, base)

    monkeypatch.setattr(task_run, "_left_out", left)
    path, request = repairing(tree)
    go(path)
    assert review_card(path)["payload"]["changeset"]["left_out"]
    held_card(tree, path, request)


def test_a_review_whose_own_file_was_left_out_promises_no_round(tree, monkeypatch):
    real = lab.run_skill

    def written_meanwhile(skill, *args, **kwargs):
        result = real(skill, *args, **kwargs)
        if skill == REVIEW:
            other = tree["project"] / FILE
            other.parent.mkdir(parents=True, exist_ok=True)
            other.write_text("written by someone else\n")
        return result

    monkeypatch.setattr(lab, "run_skill", written_meanwhile)
    path, request = repairing(tree, ignored_docs=True)
    go(path)
    assert review_card(path)["payload"]["not_placed"] == [FILE]
    held_card(tree, path, request)


def test_a_review_that_is_a_mandatory_milestone_promises_no_round(tree):
    manifest_file = tree["tree"] / "skills" / REVIEW / "evals" / "runtime-manifest.json"
    manifest_file.write_text(json.dumps({**json.loads(manifest_file.read_text()), "mandatory_milestone": True}))
    path, request = repairing(tree)
    for _ in range(6):
        go(path)
        if review_card(path):
            break
        ops.release(path, opened(path)[0]["id"])
    assert review_card(path)["payload"]["mandatory_milestone"] is True
    held_card(tree, path, request)


def test_a_review_that_left_only_an_ignored_file_is_sent_back_by_the_mode(tree):
    path, request = repairing(tree)
    reviews(tree, 1, page("request changes"), extra="mkdir -p .workbench-local/c; echo x > .workbench-local/c/a")
    go(path)
    assert "review-repair-1" in states(path, request)


@pytest.mark.parametrize("where, severity, sent", [
    ("`src/app.py:1-3`", "blocking", True), ("./src/app.py:1", "high", True), ("src/app.py", "high", False), ("-", "high", False),
    ("src/other.py:4", "high", False), ("src/app.py:1", "low", False), ("src/app.py:1", "medium", False)])
def test_only_a_finding_on_a_line_of_the_change_starts_the_round(tree, where, severity, sent):
    path, request = repairing(tree, first=page("request changes", where, severity))
    go(path)
    assert ("review-repair-1" in states(path, request)) is sent, states(path, request)
    if not sent:
        assert review_card(path)["payload"]["send_back"] == "person"


def test_a_second_review_that_asks_again_waits_and_the_person_may_send_it_back(tree):
    path, request = repairing(tree)
    reviews(tree, 2, page("request changes", more="second look\n"))      # a file that changed, so its verdict is read
    reviews(tree, 3, page("approve"))
    (tree["adapter"] / f"{IMPLEMENT}.3.sh").write_text("echo again >> src/app.py\n")
    go(path)
    card = review_card(path)
    assert card["payload"]["verdict"] == "request changes" and [k for k in states(path, request) if "-repair-" in k] == ["review-repair-1"]
    assert card["payload"]["send_back"] == "person" and states(path, request)["review"] == "waiting"
    assert states(path, request)["pull-request"] == "planned"
    out = ops.release(path, card["id"], send_back=True)
    assert out["repair_id"] and out["message"] == phrases.text("SENT_BACK", ops_core.context(path)["cfg"], id=card["id"])
    go(path)
    rows = states(path, request)
    assert rows["review-repair-2"] == "done" and rows["review"] == "done", rows


@pytest.mark.parametrize("verdict", ["maybe", "approve\nrequest changes"])
def test_a_verdict_that_cannot_be_read_is_sent_back_only_by_the_person(tree, verdict):
    path, request = repairing(tree, first=page(verdict))
    go(path)
    card = review_card(path)
    assert card["payload"]["verdict"] is None and card["payload"]["send_back"] == "person"
    assert [n[0] for n in card["payload"]["notes"]] == ["REVIEW_NOT_READ", "REVIEW_MAY_GO_BACK"] and states(path, request)["review"] == "waiting"
    ops.release(path, card["id"], send_back=True)
    assert states(path, request)["review-repair-1"] == "ready"


def test_the_verdict_is_read_from_this_review_alone(tree):
    name = flow(tree, "two", [("a", IMPLEMENT, []), ("a-review", REVIEW, ["a"]), ("b", IMPLEMENT, ["a-review"]), ("b-review", REVIEW, ["b"])])
    (tree["adapter"] / f"{IMPLEMENT}.1.sh").write_text("echo v2 > src/app.py\n")
    (tree["adapter"] / f"{IMPLEMENT}.2.sh").write_text("echo v3 > src/app.py\n")
    reviews(tree, 1, page("approve"), name="a.md")
    reviews(tree, 2, page("request changes"), name="b.md")
    reviews(tree, 3, page("approve"), name="b.md")
    (tree["adapter"] / f"{IMPLEMENT}.3.sh").write_text("echo v4 > src/app.py\n")
    path, request = start(tree, name)
    go(path)
    rows = states(path, request)
    assert rows["a-review"] == "done" and rows["b-review"] == "done" and "b-review-repair-1" in rows and "a-review-repair-1" not in rows, rows


def test_a_plan_that_did_not_say_it_waits_for_the_person(tree, monkeypatch):
    monkeypatch.setattr(plan, "repairable", lambda made: False)
    path, request = repairing(tree)
    go(path)
    assert review_card(path)["payload"]["send_back"] == "person" and "review-repair-1" not in states(path, request)


@pytest.mark.parametrize("language", ["en", "pt-BR"])
def test_no_code_writer_before_the_review_or_no_agent_for_the_repair_is_never_offered(tree, monkeypatch, language):
    reviews(tree, 1, page("request changes"))
    name = flow(tree, "alone", [("plan", "demo-code", []), ("review", REVIEW, ["plan"])])
    path, request = start(tree, name, language=language)
    go(path)
    card = review_card(path)
    assert "send_back" not in card["payload"] and "sent_back" not in card["actions"]
    assert refused(path, card["id"]) == phrases.text("NOT_SENT_BACK", ops_core.context(path)["cfg"], number=card["id"])
    assert states(path, request) == {"plan": "done", "review": "waiting"}


def test_no_agent_for_the_repair_is_never_offered(tree, monkeypatch):
    monkeypatch.setattr(plan, "resolve_pack", lambda pack, root: [REVIEW, REFACTOR, "demo-code"])
    (tree["adapter"] / f"{REFACTOR}.1.sh").write_text("echo v2 > src/app.py\n")
    reviews(tree, 1, page("request changes"))
    name = flow(tree, "r", [("change", REFACTOR, []), ("review", REVIEW, ["change"])])
    path, request = start(tree, name)
    go(path)
    card = review_card(path)
    assert "send_back" not in card["payload"]
    refused(path, card["id"])


def test_the_repair_gets_the_review_as_data_with_its_verdict_when_cut_and_the_limits_of_the_step(tree):
    row = "| %d | high | edge cases | src/app.py:%d | e | " + "x" * 300 + " | f |\n"
    more = "".join(row % (n, n) for n in range(2, 300))
    path, request = repairing(tree, first=page("request changes", more=more), limits={"max_cost_usd": 0.5, "timeout_seconds": 900})
    go(path)
    repair = tasks(path, request)["review-repair-1"]
    assert (repair["max_cost_usd"], repair["timeout_seconds"]) == (0.5, 900) and repair["draft_passes"] is None and not repair["sources"]
    assert tasks(path, request)["review"]["max_cost_usd"] is None
    text = repair["text"]
    assert text.startswith(ops_send_back.REPAIR_TEXT) and ops_send_back.LEFT_OUT in text
    assert "> ## Verdict" in text and "> request changes" in text and "| 299 |" in text and "| 2 |" not in text
    assert all(line.startswith("> ") or line == ops_send_back.LEFT_OUT for line in text[len(ops_send_back.REPAIR_TEXT):].splitlines() if line)
    assert len(text.encode("utf-8")) < ops_send_back.FINDINGS_MAX + len(ops_send_back.REPAIR_TEXT) + 200


def test_review_files_that_git_ignores_still_reach_the_repair(tree):
    path, request = repairing(tree, ignored_docs=True)
    go(path)
    assert FOUND in tasks(path, request)["review-repair-1"]["text"]


# --- why the work does not go back by itself (FINDINGS 5) ---


def noted_no_line(card: dict) -> None:
    assert card["payload"]["send_back"] == "person", card["payload"]
    assert [n[0] for n in card["payload"]["notes"]] == ["REVIEW_ASKS_CHANGES", "REVIEW_NO_LINE", "REVIEW_MAY_GO_BACK"], card["payload"]["notes"]
    assert card["body"].startswith(phrases.en("REVIEW_ASKS_CHANGES") + "\n\n" + phrases.en("REVIEW_NO_LINE") + "\n\n")


@pytest.mark.parametrize("first", [
    page("request changes").replace("## Findings", "## Achados"),
    page("request changes").replace("Severity", "Gravidade").replace("Location", "Local"),
    page("request changes", severity="alta"),
    page("request changes", where="src/app.py")], ids=["heading", "columns", "severity", "no line"])
def test_the_card_says_why_the_work_does_not_go_back_by_itself(tree, first):
    path, request = repairing(tree, first=first)
    go(path)
    assert "review-repair-1" not in states(path, request) and states(path, request)["review"] == "waiting"
    noted_no_line(review_card(path))


def test_the_note_is_a_run_note_said_in_the_person_s_language(tree):
    refusal_note = st.load("refusal_note")
    assert "REVIEW_NO_LINE" in refusal_note.RUN and "REVIEW_NO_LINE" not in refusal_note.ASKING
    path, _request = repairing(tree, first=page("request changes", where="src/app.py"), language="pt-BR")
    go(path)
    cfg = ops_core.context(path)["cfg"]
    assert phrases.text("REVIEW_NO_LINE", cfg) in refusal_note.decision(review_card(path), cfg)["body"]


def test_a_review_in_the_right_form_goes_back_with_no_such_note(tree):
    path, request = repairing(tree)
    go(path)
    ctx = ops_core.context(path)
    cards = ops_core._stored(ctx, ctx["store"].pending_list, "resolved")
    assert "review-repair-1" in states(path, request)
    assert not [p for p in cards if "REVIEW_NO_LINE" in [n[0] for n in (p.get("payload") or {}).get("notes") or []]]


@pytest.mark.parametrize("kept_by", ["plan", "second round", "changed code", "open question"])
def test_a_card_that_waits_for_another_reason_does_not_say_it(tree, monkeypatch, kept_by):
    bad = page("request changes", where="src/app.py")
    if kept_by == "plan":
        monkeypatch.setattr(plan, "repairable", lambda made: False)
    path, request = repairing(tree, first=None if kept_by == "second round" else bad)
    if kept_by == "second round":
        reviews(tree, 2, page("request changes", where="src/app.py", more="second look\n"))
    elif kept_by == "changed code":
        reviews(tree, 1, bad, extra="echo sneaky >> src/app.py")
    elif kept_by == "open question":
        (tree["adapter"] / f"{REVIEW}.1.reply").write_text("The review is written.\n\n1. Which group? Recommended: all, because the request says so.\n")
    go(path)
    card = review_card(path)
    assert card["payload"]["verdict"] == "request changes" and card["payload"]["send_back"] == "person", card["payload"]
    assert "REVIEW_NO_LINE" not in [n[0] for n in card["payload"]["notes"]]


def test_a_repair_that_fails_after_the_person_sent_it_does_not_say_it_again(tree):
    path, request = repairing(tree, first=page("request changes", where="src/app.py"))
    go(path)
    card = review_card(path)
    noted_no_line(card)
    break_repair(tree)
    ops.release(path, card["id"], send_back=True)
    go(path)
    again = review_card(path)
    assert [n[0] for n in again["payload"]["notes"]] == ["REVIEW_REPAIR_FAILED", "REVIEW_MAY_GO_BACK"], again["payload"]["notes"]


# --- a repair that does not finish ---


def break_repair(tree) -> None:
    """The repair run fails (the adapter exits), as long as the file `broken` is there."""
    adapter = tree["adapter"] / "run-prompt.sh"
    adapter.write_text(adapter.read_text().replace(
        "n=1; while", f'[ "$skill" = {IMPLEMENT} ] && [ -f "$here/broken" ] && grep -q "A review of this request" "$prompt" && {{ echo no >&2; exit 5; }}\nn=1; while', 1))
    (tree["adapter"] / "broken").write_text("")


def failed_repair(tree, **more):
    path, request = repairing(tree, **more)
    break_repair(tree)
    go(path)
    return path, request


@pytest.mark.parametrize("then", ["release", "send back again"])
def test_a_failed_repair_gives_the_review_back_and_the_request_can_still_end(tree, then):
    path, request = failed_repair(tree)
    rows = tasks(path, request)
    assert rows["review-repair-1"]["state"] == "cancelled" and rows["review"]["state"] == "waiting", states(path, request)
    assert rows["review-repair-1"]["id"] not in rows["review"]["depends_on"]
    card = review_card(path)
    assert card["payload"]["send_back"] == "person" and [n[0] for n in card["payload"]["notes"]] == ["REVIEW_REPAIR_FAILED", "REVIEW_MAY_GO_BACK"]
    assert card["body"].startswith(phrases.en("REVIEW_REPAIR_FAILED")) and phrases.en("REVIEW_ASKS_CHANGES_AUTO") not in card["body"]
    (tree["adapter"] / "broken").unlink()
    if then == "release":
        ops.release(path, card["id"])
    else:
        reviews(tree, 2, page("approve"))
        ops.release(path, card["id"], send_back=True)
    release_all(path)
    assert states(path, request)["review"] == "done" and state_of(path, request) == "done", states(path, request)
    if then == "send back again":
        assert states(path, request)["review-repair-2"] == "done"


def test_a_failed_repair_keeps_the_note_of_a_document_that_waits(tree):
    documents = tree["project"] / "docs/engineering/reviews"
    documents.mkdir(parents=True)
    (documents / "change.md").write_text("the person's own text\n")      # the run may not write over it (#1486)
    path, request = failed_repair(tree, ignored_docs=True)
    card = review_card(path)
    assert [n[0] for n in card["payload"]["notes"]] == ["REVIEW_REPAIR_FAILED", "REVIEW_MAY_GO_BACK", "RUN_DOCUMENTS_WAIT"], card["payload"]["notes"]
    assert (documents / "change.md").read_text() == "the person's own text\n"
    ops.release(path, card["id"])
    assert (documents / "change.md").read_text() != "the person's own text\n"


@pytest.mark.parametrize("long", [False, True])
def test_a_failed_repair_keeps_the_list_its_card_promises_at_the_end(tree, monkeypatch, long):
    held = tree["project"] / "checks/cases.json"
    held.parent.mkdir(parents=True)
    held.write_text(json.dumps({"case": "AKIA" + "Q" * 16}))      # a text in a credential's format, built at run time
    path, request = repairing(tree)
    if long:      # the reply fills the card: it is the reply that is cut, never the list
        ctx = ops_core.context(path)
        monkeypatch.setattr(ctx["store"], "BODY_MAX", 400)
    break_repair(tree)
    go(path)
    card = review_card(path)
    assert [n[0] for n in card["payload"]["notes"]] == ["REVIEW_REPAIR_FAILED", "REVIEW_MAY_GO_BACK", "RUN_FILES_WITH_A_KEY"]
    assert card["body"].rstrip().endswith("\n\n- not given to this task: checks/cases.json") and card["body"].count("- not given to this task") == 1
    assert not long or len(card["body"].encode("utf-8")) == 400


@pytest.mark.parametrize("verb", ["run_next", "dispatch"])
def test_a_project_with_no_area_agents_gets_its_review_back(tree, verb):
    path, request = repairing(tree, mode=None)
    for _ in range(12):
        if (ops.run_next(path) or {}).get("ran") is None:
            if review_card(path):
                break
            ops.release(path, opened(path)[0]["id"])
    card = review_card(path)
    assert card["payload"]["send_back"] == "auto"      # no mode here: the person sends it back
    ops.release(path, card["id"], send_back=True)
    ctx = ops_core.context(path)
    repair = tasks(path, request)["review-repair-1"]
    ctx["store"].task_claim(ctx["conn"], repair["id"])
    ctx["store"].task_fail_orphans(ctx["conn"], [repair["id"]], [], "killed")
    getattr(ops, verb)(path)
    assert states(path, request)["review"] == "waiting" and states(path, request)["review-repair-1"] == "cancelled"
    assert review_card(path)["id"] != card["id"]


@pytest.mark.parametrize("how", ["asks", "changes nothing"])
def test_a_repair_that_asks_or_was_stopped_never_leads_to_the_pull_request(tree, how):
    path, request = repairing(tree, repair="true")
    if how == "asks":
        (tree["adapter"] / f"{IMPLEMENT}.2.reply").write_text("Nothing was written yet\n\n1. Which group? Recommended: all, because the request says so.\n")
    go(path)
    rows = states(path, request)
    assert rows["review-repair-1"] == "waiting" and rows["review"] == "planned" and rows["pull-request"] == "planned", rows


def test_a_repair_that_was_stopped_waits_for_retry(tree):
    path, request = repairing(tree, mode="supervised")
    card = until_review(path)
    ops.release(path, card["id"], send_back=True)
    ctx = ops_core.context(path)
    repair = tasks(path, request)["review-repair-1"]
    ctx["store"].task_claim(ctx["conn"], repair["id"])
    ctx["store"].task_stop(ctx["conn"], repair["id"], by="user")
    ctx["store"].task_stopped(ctx["conn"], repair["id"])
    go(path)
    assert states(path, request)["review-repair-1"] == "blocked" and states(path, request)["pull-request"] == "planned"
    ops.retry(path, repair["id"])
    release_all(path)
    assert states(path, request)["review"] == "done"


# --- waits, caps, refusals, races ---


def test_a_repair_and_its_review_wait_for_no_other_request():
    def row(i, key, skill, state="planned", depends=()):
        return {"id": i, "parent_id": 1, "key": key, "skill": skill, "state": state, "depends_on": list(depends)}
    rows = [{"id": 1, "parent_id": None, "state": "planned", "after_request": None},
            row(2, "review", REVIEW, depends=[3]), row(3, "review-repair-1", IMPLEMENT, "ready"), row(4, "docs", IMPLEMENT, depends=[2]),
            row(5, "roof-repair-plan", IMPLEMENT), row(6, "roof-repair-2", IMPLEMENT)]
    candidates = {n["ref"]: n["candidate"] for n in ops_waits._graph(rows)[0]}
    assert candidates == {2: False, 3: False, 4: True, 5: True, 6: True}


def test_the_day_cap_holds_the_repair(tree):
    path, request = repairing(tree, caps={"max_runs_per_day": 4})      # root-cause, tests, implement, review
    go(path)
    assert "review-repair-1" in states(path, request), (states(path, request), ops.dispatch(path)["held"])
    repair = tasks(path, request)["review-repair-1"]
    assert repair["state"] == "ready", states(path, request)
    held = ops.dispatch(path)["held"]
    assert [h["why"] for h in held if h["task_id"] == repair["id"]] == ["cap: runs per day"], held


def test_a_refused_send_back_is_held_and_the_round_goes_on(tree, monkeypatch):
    real = ops_send_back.send_back

    def refuse(*a, **kw):
        raise ops_core.OpsError("refused for the test")

    monkeypatch.setattr(ops_send_back, "send_back", refuse)
    path, request = repairing(tree)
    go(path)
    card = review_card(path)
    out = ops.dispatch(path)
    assert {"task_id": card["task_id"], "pending_id": card["id"], "why": "refused for the test"} in out["held"]
    assert card["id"] in [i["id"] for i in opened(path)]
    monkeypatch.setattr(ops_send_back, "send_back", real)
    go(path)
    assert states(path, request)["review"] == "done"


@pytest.mark.parametrize("first", ["send back", "answer", "release", "cancel"])
def test_the_first_choice_stored_wins(tree, first):
    path, request = repairing(tree, mode="supervised")
    card = until_review(path)
    {"send back": lambda: ops.release(path, card["id"], send_back=True), "answer": lambda: ops.answer(path, card["id"], "Look again."),
     "release": lambda: ops.release(path, card["id"]), "cancel": lambda: ops.cancel(path, request)}[first]()
    before = states(path, request)
    refused(path, card["id"])
    if first == "send back":
        with pytest.raises(ops_core.OpsError):
            ops.release(path, card["id"])
    assert states(path, request) == before


def test_a_cancelled_request_cancels_the_review_the_repair_and_the_pull_request(tree):
    path, request = repairing(tree, mode="supervised")
    ops.release(path, until_review(path)["id"], send_back=True)
    ops.cancel(path, request)
    go(path)
    rows = states(path, request)
    assert {rows["review"], rows["review-repair-1"], rows["pull-request"]} == {"cancelled"}, rows


@pytest.mark.parametrize("when", ["before", "after"])
def test_a_crash_around_the_write_loses_nothing_and_repeats_nothing(tree, monkeypatch, when):
    path, request = repairing(tree)
    ctx = ops_core.context(path)
    fails = {"left": 1}
    module, name = (ctx["store"], "review_send_back") if when == "before" else (ops_waits, "settled")
    real = getattr(module, name)

    def crash(*a, **kw):
        if fails["left"] and (when == "before" or "repair_id" in (a[1] if len(a) > 1 else {})):
            fails["left"] -= 1
            raise RuntimeError("crash")
        return real(*a, **kw)

    monkeypatch.setattr(module, name, crash)
    with pytest.raises(RuntimeError):
        go(path)
    go(path)
    rows = tasks(path, request)
    assert rows["review"]["state"] == "done" and [k for k in rows if "-repair-" in k] == ["review-repair-1"], states(path, request)


# --- the pull request ---


def test_the_pull_request_card_covers_the_repaired_content_and_waits(tree):
    path, request = repairing(tree, gate=True, code=CODE)
    answers(tree, base_commit=git(tree["project"], "rev-parse", "HEAD").strip(), branch_exists=False)
    go(path)
    effects = [i for i in opened(path) if i["kind"] == "effect"]
    assert len(effects) == 1 and effects[0]["payload_sha256"], [(i["kind"], i["title"]) for i in opened(path)]
    content = Path(effects[0]["payload"]["changeset_dir"]) / "files" / "src" / "app.py"
    assert content.read_text().split()[-1] == "repaired"


def test_the_terminal_sends_back(tree, capsys):
    path, request = repairing(tree, mode="supervised")
    card = until_review(path)
    cli = st.load("cli")
    assert cli.main(["release", "--project", path, "--id", str(card["id"]), "--send-back"]) == 0
    assert states(path, request)["review-repair-1"] == "ready" and '"message"' in capsys.readouterr().out


# --- what the repair is given, and who may send it ---


def test_the_findings_hold_no_credential_and_no_hidden_character(tmp_path):
    token = "gh" + "p_" + "a" * 36      # built at run time: no credential-shaped literal in the repository
    (tmp_path / "cwd").mkdir()
    (tmp_path / "cwd" / "r.md").write_text(f"the key is {token}\nse\u200ben\n", encoding="utf-8")
    text = ops_send_back.findings({"payload": {"run_dir": str(tmp_path), "review_files": ["r.md"]}, "body": ""})
    assert token not in text and "\u200b" not in text and "> seen" in text and "> <line removed" in text


def test_the_repair_keeps_the_model_the_language_and_web_off_of_the_code_step(tree):
    path, request = repairing(tree, mode="supervised")
    card = until_review(path)
    ctx = ops_core.context(path)
    ctx["conn"].execute("UPDATE tasks SET model = 'demo-model', language = 'es', web_off = 1 WHERE id = ?", (tasks(path, request)["implement"]["id"],))
    ctx["conn"].commit()
    ops.release(path, card["id"], send_back=True)
    repair = tasks(path, request)["review-repair-1"]
    assert (repair["model"], repair["language"], bool(repair["web_off"])) == ("demo-model", "es", True)


def test_a_second_repair_that_fails_gives_back_what_the_last_review_said(tree):
    path, request = repairing(tree)
    reviews(tree, 2, page("request changes", more="second look\n"))
    adapter = tree["adapter"] / "run-prompt.sh"      # only the third implement run fails
    adapter.write_text(adapter.read_text().replace(
        "n=1; while", f'[ "$skill" = {IMPLEMENT} ] && [ -f "$here/broken" ] && {{ echo no >&2; exit 5; }}\nn=1; while', 1))
    go(path)
    second = review_card(path)
    (tree["adapter"] / "broken").write_text("")
    ops.release(path, second["id"], send_back=True)
    go(path)
    card = review_card(path)
    assert [n[0] for n in card["payload"]["notes"]] == ["REVIEW_REPAIR_FAILED", "REVIEW_MAY_GO_BACK"] and card["payload"]["run_dir"] == second["payload"]["run_dir"]


@pytest.mark.parametrize("who", ["a sender without release", "no sender"])
def test_sending_back_from_a_messaging_app_needs_the_right_to_release(tree, who):
    path, request = repairing(tree, mode="supervised")
    card = until_review(path)
    accept(path, policies=POLICIES, channels={"messaging": "staff"}, messaging={"senders": SENDERS})
    with pytest.raises(ops_core.OpsError):
        ops.release(path, card["id"], send_back=True, channel="messaging", sender=STAFF_KEY if who != "no sender" else None)
    assert "review-repair-1" not in states(path, request) and review_card(path)["status"] == "open"


def test_a_sibling_that_ran_on_the_review_s_edit_does_not_hide_it(tree):
    name = flow(tree, "side", [("change", IMPLEMENT, []), ("review", REVIEW, ["change"]), ("side", IMPLEMENT, ["change"])])
    (tree["adapter"] / f"{IMPLEMENT}.1.sh").write_text("echo v2 > src/app.py\n")
    (tree["adapter"] / f"{IMPLEMENT}.2.sh").write_text("echo side > side.txt\n")
    reviews(tree, 1, page("request changes"), extra="echo sneaky >> src/app.py")
    reviews(tree, 2, page("request changes", more="second look\n"))
    path, request = start(tree, name, caps={"max_parallel": 3})
    go(path)
    assert states(path, request) == {"change": "done", "review": "waiting", "side": "done"}      # the sibling started from the review's edit
    ops.answer(path, review_card(path)["id"], "Look again.")
    go(path)
    card = review_card(path)
    assert card["payload"]["verdict"] == "request changes" and card["payload"]["send_back"] == "person", card["payload"]
    assert "review-repair-1" not in states(path, request)


def test_an_older_run_folder_that_is_gone_ends_the_review_s_run_and_leaves_it_to_the_person(tree):
    path, request = repairing(tree, first=page("request changes", "-"))
    reviews(tree, 2, page("request changes", more="second look\n"))
    go(path)
    first = review_card(path)
    ctx = ops_core.context(path)
    run = ctx["store"].task_runs_list(ctx["conn"], tasks(path, request)["implement"]["id"])[0]
    shutil.rmtree(run["run_dir"])
    ops.answer(path, first["id"], "Look again.")
    go(path)
    card = review_card(path)
    assert card and card["id"] != first["id"] and card["payload"]["send_back"] == "person", states(path, request)


def test_a_review_whose_change_set_is_blocked_is_never_sent_back(tree):
    path, request = repairing(tree, mode="supervised")
    card = until_review(path)
    ctx = ops_core.context(path)
    payload = json.loads(ctx["conn"].execute("SELECT payload FROM pending_decisions WHERE id = ?", (card["id"],)).fetchone()[0])
    payload["changeset"]["blocked"] = True
    ctx["conn"].execute("UPDATE pending_decisions SET payload = ? WHERE id = ?", (json.dumps(payload), card["id"]))
    ctx["conn"].commit()
    refused(path, card["id"])
    assert "review-repair-1" not in states(path, request)


def test_the_findings_are_the_card_s_reply_when_the_run_wrote_no_review_file(tmp_path):
    text = ops_send_back.findings({"payload": {"run_dir": str(tmp_path), "review_files": []}, "body": "The reply names the fault."})
    assert text == "> The reply names the fault."


def test_a_blocked_set_is_never_what_a_review_is_held_against(tmp_path):
    changeset = st.load("changeset")

    def stored(name: str, task: int, blocked: bool) -> str:
        folder = tmp_path / name / changeset.FOLDER
        folder.mkdir(parents=True)
        made = {"files": [], "removed": [name], "sha256": changeset.canonical_sha256([], [name]), "task": task, "blocked": blocked}
        (folder / changeset.JSON_FILE).write_text(json.dumps(made), encoding="utf-8")
        return str(tmp_path / name)

    old, bad, mine = stored("old", 1, False), stored("bad", 2, True), stored("mine", 3, False)
    assert [(s["removed"], before["removed"]) for s, before in changeset.of_task([mine, bad, old], 3)] == [(["mine"], ["old"])]
    assert changeset.of_task([mine], 3)[0][1] is None and changeset.of_task([old], 3) == []


@pytest.mark.parametrize("verdict, key, title", [("request changes", "REVIEW_ASKS_CHANGES", "TITLE_REVIEW_CHANGES"), ("maybe", "REVIEW_NOT_READ", "TITLE_REVIEW_NOT_CLEAR")])
def test_the_card_names_every_answer_it_takes_and_its_title_says_what_the_review_said(tree, monkeypatch, verdict, key, title):
    path, request = repairing(tree, first=page(verdict))
    (tree["adapter"] / f"{REVIEW}.1.reply").write_text("The review is written.\n\n1. Which group? Recommended: all, because the request says so.\n")
    go(path)
    card = review_card(path)
    assert "sent_back" in card["actions"] and card["payload"]["ending"] == "draft_with_questions"
    assert card["body"].startswith(phrases.en(key) + "\n\n" + phrases.en("REVIEW_MAY_GO_BACK") + "\n\n")
    assert card["title"] == phrases.en(title) and "draft" not in card["title"]
    refusal_note = st.load("refusal_note")
    with phrases.scope("pt-BR"):
        assert phrases.heading(card["title"]) == phrases.text(title)
        assert phrases.text("REVIEW_MAY_GO_BACK") in refusal_note.decision(card, {}, "pt-BR")["body"]
    assert refusal_note.unnoted(card).startswith("The review is written."), "no later run is given the card's own words"


def test_a_card_that_cannot_go_back_does_not_say_it(tree, monkeypatch):
    path, _request = repairing(tree)
    monkeypatch.setattr(ops_send_back, "offered", lambda *a, **k: None)
    go(path)
    card = review_card(path)
    assert "sent_back" not in card["actions"] and phrases.en("REVIEW_MAY_GO_BACK") not in card["body"] and card["title"] == phrases.en("TITLE_REVIEW_CHANGES")
