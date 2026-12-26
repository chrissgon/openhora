"""A run with the web receives only its skill's declared documents (L3), so it is told when other files of the project stayed out: the prompt says how many and
the person's card says it once, never on an approval card. The web skills are stand-ins run by the stand-in adapter. Every name below is invented. No model call.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_run_notes.py
"""
from __future__ import annotations

import json

import pytest

import standin_tree as st
from test_effects import git
from test_refusal_note import speak
from test_refusal_note_phone import make_bridge

lab = st.load("lab")
ops = st.load("ops")
ops_core = st.load("ops_core")
ops_runs = st.load("ops_runs")
phrases = st.load("phrases")
plan = st.load("plan")
SENDER = "830461975213"
workcopy = st.load("workcopy")
path_rule = st.load("path_rule")
REVIEW = st.load("autonomy").REVIEW_SKILL
ASKED = "one decision is yours"


def with_web(folder):
    text = (folder / "SKILL.md").read_text(encoding="utf-8")
    old = "  requires: [" if "  requires: [i" in text else "  requires: []"
    new = "  requires: [search:web, " if old.endswith("[") else "  requires: [search:web]"
    (folder / "SKILL.md").write_text(text.replace(old, new), encoding="utf-8")


@pytest.fixture
def world(tmp_path, monkeypatch):
    built = st.build(tmp_path, monkeypatch, lab)
    tree = built["tree"]
    with_web(st.skill(tree, "demo-web", "docs/workbench/state.md", "docs/business/web-market.md"))
    with_web(tree / "skills" / "demo-design")
    with_web(st.skill(tree, REVIEW, "docs/workbench/state.md", "docs/engineering/reviews/<change>.md", area="engineering"))
    for name, skill in (("web-demo", "demo-web"), ("local-demo", "demo-writes"), ("review-web-demo", REVIEW), ("gate-web-demo", "demo-design")):
        (tree / "flows" / f"{name}.json").write_text(json.dumps({"flow": name, "title": "Demo", "tasks": [
            {"key": "one", "skill": skill, "title": "One", "text": "do it."}]}), encoding="utf-8")
    monkeypatch.setattr(ops_core, "ROOT", str(tree))
    monkeypatch.setattr(plan, "resolve_pack", lambda pack, root: ["demo-web", "demo-writes", "demo-design", REVIEW])
    real, prompts = lab.run_skill, []

    def run(skill, prompt, *args, **kwargs):
        prompts.append(prompt)
        return real(skill, prompt, *args, **kwargs)
    monkeypatch.setattr(lab, "run_skill", run)
    current = lab.standing

    def standing(skill):    # the pair was measured with the web, as the real skills that require it are
        found = current(skill)
        found["models"]["m"]["web_measured"] = True
        return found
    monkeypatch.setattr(lab, "standing", standing)
    project = str(built["project"])
    ops.accept_config(project, ops.project_config.load(project)["sha256"])
    adapter = built["adapter"] / "run-prompt.sh"      # the web skill writes its declared output, so that its run ends `done`
    script = adapter.read_text(encoding="utf-8").replace('n=1; while', f'[ -d "$cwd/.h/skills/demo-web" ] && skill=demo-web\n[ -d "$cwd/.h/skills/{REVIEW}" ] && skill={REVIEW}\nn=1; while').replace('case "$skill" in\n  demo-asks)', f'''case "$skill" in
  {REVIEW}) mkdir -p "$cwd/docs/engineering/reviews"; printf '## Verdict\\nrequest changes\\n' > "$cwd/docs/engineering/reviews/invented.md"; echo "The review is written." > "$out/response.md" ;;
  demo-web) if [ -f "$here/ask" ]; then printf 'Nothing was written yet: one decision is yours.\\n\\n1. Which country? Recommended: yours.\\n' > "$out/response.md"; exit 0; fi; mkdir -p "$cwd/docs/business"; echo "# Market" > "$cwd/docs/business/web-market.md"; echo "The market is written." > "$out/response.md" ;;
  demo-asks)''')
    adapter.write_text(script, encoding="utf-8")
    return {**built, "path": project, "prompts": prompts}


def other_files(project):
    """A git checkout with two files of code and a document, one more document outside git, and a credential file, which no run receives."""
    for rel in ("src/app.py", "src/lib.py", "docs/notes.md", ".env"):
        (project / rel).parent.mkdir(parents=True, exist_ok=True)
        (project / rel).write_text("invented\n", encoding="utf-8")
    git(project, "init", "-q")
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "start")
    (project / "docs" / "draft.md").write_text("invented\n", encoding="utf-8")


def ran(world, flow):
    path = world["path"]
    ops.request(path, "Invented request.", flow)
    out = ops.run_next(path)
    assert out["status"] == "ok", out
    return out, ops.pending(path, out["pending_id"])


def test_a_web_run_is_told_that_files_were_left_out(world):
    other_files(world["project"])
    out, item = ran(world, "web-demo")
    assert out["routing"]["web"] is True
    assert ops_runs.UNSEEN_PARAGRAPH.format(n=4) in world["prompts"][-1]      # app.py, lib.py, notes.md and draft.md; never .env or AGENTS.md
    assert item["payload"]["notes"] == [["RUN_FILES_NOT_SEEN", {}]]
    assert item["body"].startswith(phrases.en("RUN_FILES_NOT_SEEN") + "\n\n")


@pytest.mark.parametrize("flow, files", [("web-demo", False), ("local-demo", True)])
def test_no_notice_when_nothing_was_left_out_or_without_the_web(world, flow, files):
    if files:
        other_files(world["project"])
    out, item = ran(world, flow)
    assert out["routing"]["web"] is (flow == "web-demo")
    assert "This run can reach the web" not in world["prompts"][-1]
    assert "notes" not in item["payload"] and phrases.en("RUN_FILES_NOT_SEEN") not in item["body"]


def test_an_approval_card_never_carries_the_notice(world):
    other_files(world["project"])
    (world["adapter"] / "design-gate").write_text("", encoding="utf-8")
    out, item = ran(world, "gate-web-demo")
    assert (out["ending"], out["routing"]["web"]) == ("gate", True)
    assert "This run can reach the web" in world["prompts"][-1]
    assert "notes" not in item["payload"] and phrases.en("RUN_FILES_NOT_SEEN") not in item["body"]


def web_card(world, tmp_path, monkeypatch, line: str) -> tuple:
    """The review card of a web run that was told of files left out, sent to a phone, and `line` sent back as a reply to it."""
    other_files(world["project"])
    out, item = ran(world, "web-demo")
    assert item["kind"] == "review" and item["payload"]["notes"] == [["RUN_FILES_NOT_SEEN", {}]]
    speak(world["path"], "en", policies={"mine": {"groups": ["read", "talk", "answer"]}}, channels={"messaging": "mine"},
          messaging={"senders": {"telegram": [SENDER]}, "notices": "text", "page_url": None})
    made, project, _sent = make_bridge({"path": world["path"]}, tmp_path, monkeypatch)
    assert made.send_card(project, made.settings(project), item, SENDER) is True
    [card] = [c for c in made.ledger.data["cards"] if c["pending_id"] == item["id"]]
    made.handle({"kind": "reply", "sender": SENDER, "chat": SENDER, "text": line, "reply_to": card["message_id"], "private": True, "update_id": 1})
    return made, card


def test_the_notice_only_tells_a_reply_to_its_card_is_no_answer(world, tmp_path, monkeypatch):
    made, card = web_card(world, tmp_path, monkeypatch, "Say it again, with more detail.")
    assert made.noted_review(card) is False
    item = ops.pending(world["path"], card["pending_id"])
    assert (item["status"], item["answer"]) == ("open", None)


def test_the_notice_holds_no_release_a_mode_would_make(world):
    other_files(world["project"])
    speak(world["path"], "en", area_agents={"code": {"pack": "code", "mode": "autonomous", "max_runs_per_day": 20, "max_usd_per_day": 5.0}})
    request = ops.request(world["path"], "Invented request.", title="Invented")["request"]
    pending = ops.route(world["path"], request, "web-demo")["pending_id"]
    ops.approve(world["path"], pending, ops.pending(world["path"], pending)["payload"]["plan_sha256"])
    out = ops.dispatch(world["path"])
    assert [r["by"] for r in out["released"]] == ["mode:autonomous"], out


def test_a_web_run_goes_on_and_says_nothing_when_git_cannot_list_the_files(world):
    other_files(world["project"])
    (world["project"] / ".git" / "index").write_bytes(b"not an index")
    _out, item = ran(world, "web-demo")
    assert "This run can reach the web" not in world["prompts"][-1] and "notes" not in item["payload"]


def asked_on_the_web(world):
    """A web run that stopped to ask and was told of files left out."""
    other_files(world["project"])
    (world["adapter"] / "ask").write_text("", encoding="utf-8")
    return ran(world, "web-demo")[1]


def test_a_question_card_keeps_the_notice(world):
    item = asked_on_the_web(world)
    assert item["kind"] == "question" and item["body"].startswith(phrases.en("RUN_FILES_NOT_SEEN") + "\n\n")


@pytest.mark.parametrize("language", ["en", "pt-BR"])
def test_the_list_of_pending_on_a_phone_says_the_question_and_not_the_notice(world, tmp_path, monkeypatch, language):
    item = asked_on_the_web(world)
    made, project, _sent = make_bridge({"path": world["path"]}, tmp_path, monkeypatch)
    line = made.pending_line(project, {"id": item["id"], "kind": "question", "title": item["title"]}, {"notices": "text", "language": language})
    assert ASKED in line, line
    for notice in (phrases.en("RUN_FILES_NOT_SEEN"), phrases.text("RUN_FILES_NOT_SEEN", {"language": language})):
        assert notice[:30] not in line, line


def test_the_next_run_after_an_answer_is_not_given_the_notice_as_its_own_words(world):
    item = asked_on_the_web(world)
    ops.answer(world["path"], item["id"], "The invented one.")
    assert ops.run_next(world["path"])["status"] == "ok"
    prompt = world["prompts"][-1]
    assert ASKED in prompt and "The invented one." in prompt and phrases.en("RUN_FILES_NOT_SEEN") not in prompt


def test_a_review_note_comes_before_the_notice(world):
    other_files(world["project"])
    _out, item = ran(world, "review-web-demo")
    assert item["payload"]["notes"] == [["REVIEW_ASKS_CHANGES", {}], ["RUN_FILES_NOT_SEEN", {}]]
    assert item["body"].startswith(phrases.en("REVIEW_ASKS_CHANGES") + "\n\n" + phrases.en("RUN_FILES_NOT_SEEN") + "\n\n")


def test_the_count_leaves_out_the_runtimes_own_folders_and_the_instructions_file(world):
    """Even for a skill that declares them: the drop, the sources' copies, a recording's words and AGENTS.md are never counted."""
    project = world["project"]
    own = [f"{folder}/one.txt" for folder in (path_rule.DROP_DIR, path_rule.SOURCES_DIR, path_rule.RECORDING_DIR)]
    for rel in own:
        (project / rel).parent.mkdir(parents=True, exist_ok=True)
        (project / rel).write_text("invented\n", encoding="utf-8")
    git(project, "init", "-q")
    git(project, "add", "-A")
    git(project, "commit", "-q", "-m", "start")
    cfg = ops.project_config.load(str(project))
    declared = ["AGENTS.md", "docs/workbench/state.md", *own]
    assert workcopy._undeclared(str(project.resolve()), declared, cfg, set(), {"docs/workbench/state.md"}) == 0
