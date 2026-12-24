"""REFUSAL-NOTE-3 (#1391): why a post or a pull request was refused reaches a person on a messaging app whole and in their language, in the short answer about the state and on the card.

Offline, over the real operations layer and store; the publisher and the code provider are stand-ins.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_refusal_note_phone.py
"""
from __future__ import annotations

import json
import shutil
import string

import pytest

import standin_tree as st
from test_effects import gate_project, shown_gate, tree  # noqa: F401  (a fixture)
from test_messaging import FIXTURE
from test_publish_post import add, run_task, world  # noqa: F401  (a fixture)
from test_refusal_note import EN, HIDDEN, PT, cards, ops, phrases, refusal_note, said, speak, write

bridge, ledgers, ops_say, providers, shell_kit = (st.load(name) for name in ("messaging_bridge", "messaging_ledger", "ops_say", "messaging_provider", "shell_kit"))
SENDER = "830461975213"
SMALLEST = 1600      # the shortest message of the providers (whatsapp-twilio)
PLACE = "ValueError at step_x.py:12"


def rows(*notes, state="failed"):
    return [{"id": n, "state": state, "note": note} for n, note in enumerate(notes, 1)]


def reads(monkeypatch, tasks):
    monkeypatch.setattr(ops, "status", lambda project: {"requests": [{"id": 90, "title": "Posts", "state": "planned", "tasks": [{"title": "Post", **t} for t in tasks]}], "held": []})
    monkeypatch.setattr(ops, "progress", lambda project: {"progress": {"waiting_for_you": []}})


@pytest.mark.parametrize("cfg", [PT, EN])
def test_the_answer_about_the_state_says_a_refused_post_whole(world, cfg):  # noqa: F811
    speak(world["path"], cfg["language"])
    write(world, text=HIDDEN)
    run_task(world, add(world))
    want = said("HIDDEN_CHARACTERS_NEAR", cfg, words="Pay")
    for channel in ("messaging", "terminal", "page"):
        answer = ops_say.state_reply(world["path"], channel=channel)
        assert len(want) > ops_say.TITLE_CUT and want in answer and ".." not in answer, channel


@pytest.mark.parametrize("cfg", [PT, EN])
def test_a_phone_is_not_told_the_place_of_an_error_and_the_other_shells_are(monkeypatch, cfg):
    reads(monkeypatch, rows(said("RUN_UNEXPECTED", cfg, error=PLACE)))
    phone, terminal = (ops_say.state_reply("project", cfg=cfg, channel=channel) for channel in ("messaging", "terminal"))
    assert phrases.phone("RUN_UNEXPECTED_SHORT", cfg).rstrip(".") in phone and phrases.text("PHONE_WHERE", cfg) in phone and "step_x" not in phone and "ValueError" not in phone
    assert PLACE in terminal


def test_a_phone_is_given_the_link_of_the_page_when_the_project_has_one(monkeypatch):
    reads(monkeypatch, rows(said("RUN_UNEXPECTED", EN, error=PLACE)))
    cfg = {**EN, "messaging": {"page_url": "https://page.example/northwind"}}
    assert "https://page.example/northwind to see" in ops_say.state_reply("project", cfg=cfg, channel="messaging")


@pytest.mark.parametrize("cfg", [PT, EN])
def test_the_newest_three_are_whole_and_the_answer_fits_one_message(monkeypatch, cfg):
    every = {name: "w" * refusal_note.VALUE_MAX for key in refusal_note.POST for _b, name, _s, _c in string.Formatter().parse(phrases.text(key, cfg)) if name}
    longest = max((phrases.text(key, cfg, **every) for key in refusal_note.POST), key=len)
    assert "w" * refusal_note.VALUE_MAX in longest, "the longest one names the person's words"
    reads(monkeypatch, rows(*[longest] * 5))
    answer = ops_say.state_reply("project", cfg=cfg, channel="messaging")
    lines = [line for line in answer.split("\n") if longest[:40] in line]
    assert [longest.rstrip(".") in line for line in lines] == [False, False, True, True, True] and len(answer) <= SMALLEST


def test_any_other_note_is_cut_as_before(monkeypatch):
    other = "render: refused name -- " + "a long sentence of another step " * 6
    near = said("REFUSED_POST_MISSING", EN) + " And more words that no phrase of the table has, so this is another note."
    reads(monkeypatch, rows(other, near))
    answer = ops_say.state_reply("project", cfg=EN, channel="messaging")
    assert ops_say._short(other) in answer and ops_say._short(near) in answer and other not in answer and near not in answer
    assert refusal_note.whole(rows(said("REFUSED_POST_MISSING", EN), state="blocked"), EN) == {}, "only a failed task"


def make_bridge(case, tmp_path, monkeypatch):
    """The real bridge over the real operations layer, with the stand-in messenger; (bridge, project, what it sent)."""
    root, folder = tmp_path / "bench-messenger", tmp_path / "standin"
    (root / "providers" / "messenger").mkdir(parents=True)
    shutil.copy(st.REPO / "providers" / "resolve.py", root / "providers" / "resolve.py")
    shutil.copy(FIXTURE, root / "providers" / "messenger" / "standin.py")
    folder.mkdir()
    (folder / "caps.json").write_text(json.dumps({"buttons": True, "documents": True}))
    monkeypatch.setenv("STANDIN_DIR", str(folder))
    monkeypatch.setenv("OPENHORA_STATE_DIR", str(tmp_path / "state"))
    data = ops.config(case["path"])["data_dir"]
    project = {"id": shell_kit.project_id(case["path"]), "name": "northwind-shop", "path": case["path"], "data_dir": data}
    made = bridge.Bridge(ops, [project], providers.Messenger("telegram", root=str(root)), ledgers.Ledger(data, "telegram"), "telegram", [].append)
    return made, project, lambda: (folder / "sent.jsonl").read_text(encoding="utf-8")


@pytest.mark.parametrize("language, profile, want", [("pt-BR", None, PT), ("en", None, EN), ("en", "pt-BR", PT)])
def test_the_card_a_phone_gets_says_why_in_the_language_of_the_sender_and_keeps_its_hash(tree, tmp_path, monkeypatch, language, profile, want):  # noqa: F811
    case = gate_project(tree, gate=shown_gate(tree, HIDDEN))
    speak(case["path"], language, policies={"mine": {"groups": ["read"], **({"sentence_language": profile} if profile else {})}}, channels={"messaging": "mine"},
          messaging={"senders": {"telegram": [SENDER]}, "notices": "text", "page_url": None})
    made, project, sent = make_bridge(case, tmp_path, monkeypatch)
    item = ops.pending(case["path"], case["item"]["id"])      # as the bridge reads it: no channel, so the stored text
    assert made.send_card(project, made.settings(project), item, SENDER) is True
    text = "\n".join(str(json.loads(line)) for line in sent().splitlines())
    assert said("REFUSED_PR_NOT_OPENED", want) in text and said("REFUSED_PR_HIDDEN_NEAR", want, words="Pay").partition(". ")[0] in text
    assert ("The pull request was not opened" in text) is (want is EN)
    [card] = [c for c in made.ledger.data["cards"] if c["pending_id"] == item["id"]]
    assert card["content_sha256"] == cards.content_sha256(item), "a reply to the card is checked against the stored text"
