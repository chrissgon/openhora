"""A line of a conversation opens no approval that replaces the text of a file (issue 1506, decided 2026-12-29).

Whatever the words, when the conversation's model reads a line as `file-replace`, no approval is opened and the person gets one sentence (IX_NO_FILE_REPLACE). One test for each door a
line had to this act: the fixed wording, free words, a file the project does not hold (nothing is searched), a correction of another read, a line after a question of another act, a
question left open from before the update, the writes' own entry, a line about a waiting card of a replacement, and "can you do it?". The typed operation and a new file from a line
stay. Over the real operations layer and the stand-in services of test_files_write.py; a stand-in answers what the model reads. Every name is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_no_file_replace_from_a_line.py
"""
from __future__ import annotations

import json

import pytest

import phrase_kit as pk
import standin_tree as st
from test_file_create_seed import OWNER_KEY, PT, card, forget, op, say, setup  # noqa: F401
from test_files_write import GOOGLE, MICROSOFT, seed_drive, world  # noqa: F401  (the files world)

drafts = st.load("drafts")
ops = st.load("ops")
ops_core = st.load("ops_core")
ops_natural = st.load("ops_natural")
ops_natural_writes = st.load("ops_natural_writes")
phrases = st.load("phrases")

NEW = "aberto aos s\u00e1bados"
FIXED = "troca o texto do arquivo cv por: " + NEW
ENGLISH = "replace the text of the file cv with: " + NEW
FREE = "o arquivo cv est\u00e1 errado, coloca isto no lugar: " + NEW


def reads_replace(file="cv"):
    return op({"file": file, "content": NEW}, "file-replace")


def effects(world):  # noqa: F811
    return [p for p in ops.pending(world["path"])["pending"] if p.get("kind") == "effect"]


def refused(world, out):  # noqa: F811
    assert pk.said(out["reply"], "IX_NO_FILE_REPLACE", PT), out["reply"]
    assert not out.get("resend") and effects(world) == [] and drafts.count() == 0


@pytest.mark.parametrize("line", [FIXED, ENGLISH, FREE], ids=["fixed", "fixed-en", "free"])
def test_a_line_read_as_a_replacement_opens_no_approval(world, monkeypatch, line):  # noqa: F811
    seed_drive(world)
    setup(world, monkeypatch, reads_replace())
    refused(world, say(world, line))


def test_a_file_the_project_does_not_hold_is_not_searched_nor_asked_about(world, monkeypatch):  # noqa: F811
    seed_drive(world)
    setup(world, monkeypatch, reads_replace("passaporte"))
    refused(world, say(world, "troca o texto do arquivo passaporte por: " + NEW))


def test_a_line_that_says_no_to_what_came_before_opens_no_approval(world, monkeypatch):  # noqa: F811
    seed_drive(world)
    setup(world, monkeypatch, reads_replace())
    refused(world, say(world, "n\u00e3o, " + FIXED))


def test_a_line_after_the_question_of_a_new_file_opens_no_approval(world, monkeypatch):  # noqa: F811
    seed_drive(world)
    setup(world, monkeypatch, op({"name": "compras.txt", "content": NEW}))
    asked = say(world, "cria um arquivo compras.txt com: " + NEW)
    assert pk.said(asked["reply"], "NW_ASK_ACCOUNT", PT)
    setup(world, monkeypatch, reads_replace())
    refused(world, say(world, FIXED))


def test_a_question_left_open_from_before_the_update_opens_no_approval(world, monkeypatch):  # noqa: F811
    """The draft of "which file?" as the earlier code left it: its answer opens nothing."""
    seed_drive(world)
    setup(world, monkeypatch, reads_replace())
    ctx = ops_core.context(world["path"])
    state = ops_natural_writes.new_state(ctx, {"op": "file-replace", "family": "files", "slots": {"words": "cv", "content": NEW}}, FIXED)
    state.update(need="file", slot="file", options=[{"value": "cv", "label": "cv"}], sentence_key="IX_ASK_AGAIN", fields={})
    ops_natural_writes._keep("messaging", OWNER_KEY, state)
    refused(world, say(world, "1"))


def test_the_entry_of_the_writes_opens_no_approval(world, monkeypatch):  # noqa: F811
    seed_drive(world)
    setup(world, monkeypatch, reads_replace())
    ctx = ops_core.context(world["path"])
    reply = ops_natural_writes.open_line(world["path"], ctx, FIXED, "messaging", OWNER_KEY, {}, hint="file-replace")
    assert pk.said(reply, "IX_NO_FILE_REPLACE", PT) and effects(world) == []


def test_a_line_about_a_waiting_replacement_card_opens_no_second_one(world, monkeypatch):  # noqa: F811
    seed_drive(world)
    setup(world, monkeypatch, reads_replace())
    started = ops.file_replace(world["path"], "google", "cv", content="# CV\n")
    item = ops.pending(world["path"], started["pending"])
    before = len(effects(world))
    got = ops.card_revise(world["path"], started["pending"], item["payload_sha256"], "muda o texto para: " + NEW, channel="messaging", sender=OWNER_KEY)
    assert got == {"say": phrases.text("RV_NOT_REVISABLE", ops_core.context(world["path"])["cfg"]), "resend": None}
    out = say(world, "muda o texto para: " + NEW)
    assert not out.get("resend") and len(effects(world)) == before


def test_asked_whether_it_can_be_done_the_person_is_told_the_same(world, monkeypatch):  # noqa: F811
    seed_drive(world)
    setup(world, monkeypatch, json.dumps({"v": 1, "kind": "question", "about": "can", "op": "file-replace"}))
    refused(world, say(world, "voc\u00ea consegue trocar o texto de um arquivo?"))


def test_the_typed_operation_and_a_new_file_from_a_line_stay(world, monkeypatch):  # noqa: F811
    seed_drive(world)
    setup(world, monkeypatch, op({"name": "compras.txt", "content": NEW}), accounts={"google": GOOGLE})
    created = say(world, "cria um arquivo compras.txt com: " + NEW)
    assert "compras.txt" in card(world, created)
    assert ops.file_replace(world["path"], "google", "cv", content=NEW)["pending"]
