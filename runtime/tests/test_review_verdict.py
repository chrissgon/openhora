"""Code reads the review's verdict (runtime/endings.py review_verdict): a review that does not approve waits for the person, and its card says so in the
person's language. The review skill is stood in by the stand-in adapter, which writes the review file a test chose. Every name below is invented. No model call.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_review_verdict.py
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

import standin_tree as st
from test_changeset import git
from test_changeset_unread import break_difference
from test_effects import gate_project, shown_gate, tree as gate_tree  # noqa: F401  (a fixture)
from test_refusal_note import speak
from test_refusal_note_phone import make_bridge

autonomy = st.load("autonomy")
endings = st.load("endings")
lab = st.load("lab")
ops = st.load("ops")
ops_core = st.load("ops_core")
phrases = st.load("phrases")
plan = st.load("plan")

SKILL = "eng-code-review"      # the real name: the role names it, and the stand-in tree holds an invented folder of it
SENDER = "830461975213"
REVIEW = "docs/engineering/reviews/invented-change.md"
AGENTS = {"code": {"pack": "code", "mode": "autonomous", "max_runs_per_day": 20, "max_usd_per_day": 5.0}}


def page(verdict: str) -> str:
    return f"# Code review: invented change\n\n- Owner: {SKILL}\n\n## Verdict\n{verdict}\nConditions: none\n"


def test_only_the_templates_place_and_words_are_read():
    for word in endings.VERDICTS:
        assert endings.review_verdict([page(word)]) == word
    for written in ("**Request changes.**", "_request changes_.", "`request changes`", "\n\n  REQUEST CHANGES  "):
        assert endings.review_verdict([page(written)]) == "request changes", written
    fenced = "```markdown\n## Verdict\nrequest changes\n```\n"
    assert endings.review_verdict([fenced + page("approve")]) == "approve"
    unread = (
        "# Review\n\nI would approve this.\n",                       # no heading
        "# Review\n\n**Verdict**: approve\n\napprove\n",              # another place
        page("approve") + "\n## Verdict\napprove\n",                  # two headings
        page("approve") + "\n### Verdict\nrequest changes\n",
        page("approve") + "\n## Verdict:\nrequest changes\n",
        page("approve") + "\n# **VERDICT:**\nrequest changes\n",
        "### Verdict\napprove\n",                                     # not the template's place
        page("aprovar"),                                              # translated
        page("approved"),                                             # a synonym
        page("approve, but fix the first finding"),
        page("<approve | approve with changes | request changes>"),
        "# Review\n\n## Verdict\n",
        fenced,
        "",
    )
    for text in unread:
        assert endings.review_verdict([text]) is None, text
    assert endings.review_verdict([]) is None
    assert endings.review_verdict([page("approve"), page("request changes")]) == "request changes"
    assert endings.review_verdict([page("approve"), page("approve with changes")]) == "approve with changes"
    assert endings.review_verdict([page("request changes"), "no heading"]) is None


def test_a_second_verdict_word_that_says_something_else_makes_the_verdict_unreadable():
    for written in ("approve\nrequest changes", "approve\n\n**Request changes.**", "request changes\napprove",
                    "approve\napprove with changes", "approve\n\n### Later\n\nrequest changes"):
        assert endings.review_verdict([page(written)]) is None, written
    for written in ("approve\nThe finding that said request changes was fixed.", "approve\nI would not request changes",
                    "approve\n**Approve.**", "approve\n\n```\nrequest changes\n```",
                    "approve\n\n## The choices\n\nrequest changes"):
        assert endings.review_verdict([page(written)]) == "approve", written


def test_a_second_verdict_word_behind_the_marks_of_a_list_a_quote_a_heading_or_a_table_is_read():
    for later in ("- request changes", "* request changes", "+ request changes", "1. request changes", "2) request changes",
                  "> request changes", "> - **Request changes.**", "### Request changes", "## Request changes",
                  "| request changes |", "| Other | request changes |", "request changes:", "**Request changes**:",
                  "**Request changes:**"):
        assert endings.review_verdict([page("approve\n" + later)]) is None, later
    for later in ("- approve", "> Approve:", "- the finding said request changes", "Follow-ups: none", "| file | line |"):
        assert endings.review_verdict([page("approve\n" + later)]) == "approve", later


def test_the_three_words_are_those_of_the_skills_template():
    text = (st.REPO / "skills" / autonomy.REVIEW_SKILL / "SKILL.md").read_text(encoding="utf-8")
    values = re.search(r"^## Verdict\n<([^>]+)>$", text, re.MULTILINE).group(1)
    assert tuple(values.split(" | ")) == endings.VERDICTS and autonomy.PASSING == endings.VERDICTS[:2]
    flows = [json.loads(p.read_text(encoding="utf-8")) for p in sorted((st.REPO / "flows").glob("*.json"))]
    texts = [t["text"] for flow in flows for t in flow["tasks"] if t.get("skill") == autonomy.REVIEW_SKILL]
    assert len(texts) == 3
    for said in texts:
        assert f"`{endings.VERDICT_HEADING}`" in said and "approve, approve with changes, or request changes." in said


@pytest.fixture
def tree(tmp_path, monkeypatch):
    built = st.build(tmp_path, monkeypatch, lab)
    monkeypatch.setattr(ops_core, "ROOT", str(built["tree"]))
    monkeypatch.setattr(plan, "resolve_pack", lambda pack, root: [SKILL, "demo-code"])
    st.skill(built["tree"], SKILL, "docs/workbench/state.md", "docs/engineering/reviews/<change>.md", area="engineering")
    adapter = built["adapter"] / "run-prompt.sh"
    script = adapter.read_text(encoding="utf-8")
    script = script.replace('n=1; while', f'[ -d "$cwd/.h/skills/{SKILL}" ] && skill={SKILL}\nn=1; while').replace('case "$skill" in\n  demo-asks)', f'''case "$skill" in
  {SKILL}) mkdir -p "$cwd/docs/engineering/reviews"; cp "$here/review.md" "$cwd/{REVIEW}"; echo "The review is written." > "$out/response.md" ;;
  demo-asks)''')
    adapter.write_text(script, encoding="utf-8")
    (built["tree"] / "flows" / "review-demo.json").write_text(json.dumps({"flow": "review-demo", "title": "Review demo", "tasks": [
        {"key": "review", "skill": SKILL, "title": "Review", "text": "review the change."},
        {"key": "after", "skill": "demo-code", "title": "After", "text": "go on.", "depends_on": ["review"]}]}), encoding="utf-8")
    speak(str(built["project"]), "en", area_agents=AGENTS)
    return built


def reviewed(tree, verdict: str) -> tuple:
    """(path, what dispatch did, the review's pending decision as stored) after one round of the two tasks."""
    path = str(tree["project"])
    (tree["adapter"] / "review.md").write_text(page(verdict), encoding="utf-8")
    request = ops.request(path, "Invented request.", title="Invented")["request"]
    pending = ops.route(path, request, "review-demo")["pending_id"]
    ops.approve(path, pending, ops.pending(path, pending)["payload"]["plan_sha256"])
    out = ops.dispatch(path)
    item = ops.task(path, out["ran"][0]["task_id"])["pending"][0]
    return path, out, ops.pending(path, item["id"])


def test_a_dispatched_review_that_asks_for_changes_stops_the_next_task(tree):
    path, out, item = reviewed(tree, "request changes")
    assert [r["ending"] for r in out["ran"]] == ["done"] and out["released"] == []
    assert st.calls(tree["adapter"]) == [f"{SKILL} 1"]
    assert item["kind"] == "review" and item["payload"]["verdict"] == "request changes" and item["payload"]["notes"] == [["REVIEW_ASKS_CHANGES", {}]]
    assert item["body"].startswith(phrases.en("REVIEW_ASKS_CHANGES") + "\n\n")
    ops.release(path, item["id"])      # the person may release it anyway
    after = ops.dispatch(path)
    assert [r["status"] for r in after["ran"]] == ["ok"] and st.calls(tree["adapter"])[1:] == ["demo-code 1"]


def test_a_dispatched_review_that_approves_is_released_as_before(tree):
    _path, out, item = reviewed(tree, "approve with changes")
    assert [r["by"] for r in out["released"]] == ["mode:autonomous"] and st.calls(tree["adapter"]) == [f"{SKILL} 1", "demo-code 1"]
    assert item["payload"]["verdict"] == "approve with changes" and "notes" not in item["payload"]


def test_an_answer_runs_only_the_review_again(tree):
    path, _out, item = reviewed(tree, "maybe")
    assert item["payload"]["verdict"] is None and item["payload"]["notes"] == [["REVIEW_NOT_READ", {}]]
    ops.answer(path, item["id"], "Say clearly whether you approve.")
    (tree["adapter"] / "review.md").write_text(page("request changes"), encoding="utf-8")
    assert ops.dispatch(path)["released"] == [] and st.calls(tree["adapter"]) == [f"{SKILL} 1", f"{SKILL} 2"]


@pytest.mark.parametrize("verdict, key", [("request changes", "REVIEW_ASKS_CHANGES"), ("maybe", "REVIEW_NOT_READ")])
def test_the_sentence_is_in_the_persons_language_and_the_stored_text_in_english(tree, tmp_path, monkeypatch, verdict, key):
    path, _out, stored = reviewed(tree, verdict)
    speak(path, "pt-BR", policies={"mine": {"groups": ["read"]}}, channels={"messaging": "mine"},
          messaging={"senders": {"telegram": [SENDER]}, "notices": "text", "page_url": None})
    english, said = phrases.en(key) + "\n\n", phrases.text(key, {"language": "pt-BR"}) + "\n\n"
    assert said != english and stored["body"].startswith(english)
    want = said + stored["body"][len(english):]
    for channel in ("terminal", "page", "chat"):
        assert ops.pending(path, stored["id"], channel=channel)["body"] == want, channel
    assert ops.pending(path, stored["id"], channel="messaging", sender=f"telegram:{SENDER}")["body"] == want
    assert ops.pending(path, stored["id"])["body"] == stored["body"] == ops.pending(path, stored["id"], channel="mcp")["body"]
    made, project, sent = make_bridge({"path": path}, tmp_path, monkeypatch)
    assert made.send_card(project, made.settings(project), ops.pending(path, stored["id"]), SENDER) is True
    card = str([json.loads(line) for line in sent().splitlines()])
    assert said.strip() in card and english.strip() not in card


def replied(tree, tmp_path, monkeypatch, line: str) -> tuple:
    """A review that was not read, its card sent to a phone, and `line` sent back as a reply to the card."""
    path, out, stored = reviewed(tree, "maybe")
    speak(path, "pt-BR", policies={"mine": {"groups": ["read", "talk", "answer"]}}, channels={"messaging": "mine"},
          messaging={"senders": {"telegram": [SENDER]}, "notices": "text", "page_url": None})
    made, project, _sent = make_bridge({"path": path}, tmp_path, monkeypatch)
    assert made.send_card(project, made.settings(project), ops.pending(path, stored["id"]), SENDER) is True
    [card] = [c for c in made.ledger.data["cards"] if c["pending_id"] == stored["id"]]
    made.handle({"kind": "reply", "sender": SENDER, "chat": SENDER, "text": line, "reply_to": card["message_id"], "private": True, "update_id": 1})
    return path, out, stored


@pytest.mark.parametrize("line", ["Say clearly whether you approve.", "ok", "sim", "approve", "no",
                                  "libera o acesso do cliente no texto", "release the lock in the code before merging",
                                  "skip it in the footer", "cancela o botao do rodape"])
def test_a_reply_to_the_card_on_a_messaging_app_answers_the_review(tree, tmp_path, monkeypatch, line):
    path, _out, stored = replied(tree, tmp_path, monkeypatch, line)
    item = ops.pending(path, stored["id"])
    assert (item["status"], item["resolution"], item["answer"]) == ("resolved", "answered", line)
    (tree["adapter"] / "review.md").write_text(page("request changes"), encoding="utf-8")
    assert ops.dispatch(path)["released"] == [] and st.calls(tree["adapter"]) == [f"{SKILL} 1", f"{SKILL} 2"]


@pytest.mark.parametrize("line", [
    "release", "Release it anyway.", "cancel", "cancel the request", "cancel request 1", "release 2",
    "liberar", "Liberar assim mesmo!", "cancelar", "cancelar o pedido", "cancela", "libera o 2"])
def test_a_reply_that_says_another_choice_of_the_card_is_no_answer(tree, tmp_path, monkeypatch, line):
    said = []
    monkeypatch.setattr(st.load("messaging_bridge").Bridge, "say", lambda self, project, chat, text: said.append(text))
    path, _out, stored = replied(tree, tmp_path, monkeypatch, line)
    heard = [] if line in ("cancel", "cancela") else [line]      # a bare cancel is about the card's request and no model reads it (CARD-CANCEL); this sender may not cancel, so nothing is asked
    assert said == heard and ops.pending(path, stored["id"])["status"] == "open" and st.calls(tree["adapter"]) == [f"{SKILL} 1"]


def unread(tree, monkeypatch) -> None:
    """The project becomes a repository, so the review makes a change set, and taking the difference fails."""
    project = tree["project"]
    (project / ".gitignore").write_text(".workbench-local/\n", encoding="utf-8")
    for args in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "start"]):
        git(project, *args)
    ops.accept_config(str(project), ops.project_config.load(str(project))["sha256"])
    break_difference(monkeypatch, "timeout")


@pytest.mark.parametrize("verdict", ["request changes", "maybe"])
def test_a_review_whose_changes_could_not_be_read_says_only_that(tree, monkeypatch, verdict):
    unread(tree, monkeypatch)
    _path, out, item = reviewed(tree, verdict)
    assert out["released"] == [] and "error" in item["payload"]["changeset"]
    assert item["payload"]["notes"] == [["RUN_WORK_NOT_READ", {}]]
    assert phrases.en("REVIEW_ASKS_CHANGES") not in item["body"] and phrases.en("REVIEW_NOT_READ") not in item["body"]


@pytest.mark.parametrize("line", ["Do it again.", "sim"])
def test_a_reply_to_the_card_of_unread_work_on_a_messaging_app_answers_it(tree, tmp_path, monkeypatch, line):
    unread(tree, monkeypatch)
    path, _out, stored = replied(tree, tmp_path, monkeypatch, line)
    item = ops.pending(path, stored["id"])
    assert stored["payload"]["notes"] == [["RUN_WORK_NOT_READ", {}]]
    assert (item["status"], item["resolution"], item["answer"]) == ("resolved", "answered", line)


def test_an_effect_card_never_carries_a_note(gate_tree, monkeypatch):  # noqa: F811
    monkeypatch.setattr(autonomy, "REVIEW_SKILL", "demo-gate")      # a review skill with a gate: its run reaches an effect card, whose text is what is approved
    case = gate_project(gate_tree, gate=shown_gate(gate_tree))
    item = case["item"]
    assert item["kind"] == "effect" and "notes" not in item["payload"]
    assert item["payload_sha256"] in item["body"] and phrases.en("REVIEW_NOT_READ") not in item["body"]
    assert ops.pending(case["path"], item["id"], channel="page")["body"] == item["body"]
