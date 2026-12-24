"""The recording checklist (runtime/ops_media_checklist.py, package VQ-P10c): the operation `video-checklist` for the terminal and the page, the version guard that pins
the items to `CHECKLIST_VERSION`, and the bridge's helper that says whether a sender is due the checklist and records that it was sent. Offline, no model, no network;
every name and id is invented.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_media_checklist.py
"""
from __future__ import annotations

import hashlib
import json
import re

import pytest

import standin_tree as st
from media_kit import ops, ops_core, world  # noqa: F401
from test_attachments import accept
from test_media_animation import set_page

checklist = st.load("ops_media_checklist")
phrases = st.load("phrases")
IDENT, OTHER, THIRD = "4242424242", "5151515151", "6363636363"
SENDER, SECOND = f"telegram:{IDENT}", f"telegram:{OTHER}"
PINNED = {1: "3e6a6cd9517b74d26eeae4fc9648260cd423eb2a3e9a578f9929796356ae8aef", 2: "3a9ee954e96d71815f9737b26ab7da69a56188748c66975180b014b68f61c478"}      # the hash of the items in both languages, by version


def configure(world):
    """IDENT and OTHER hold the profile `studio` (with the group `media-phone`); THIRD holds `desk` (without it)."""
    accept(world["path"], policies={"studio": ["read", "answer", "media-phone"], "desk": ["read"]}, channels={"messaging": "desk"},
           messaging={"senders": {"telegram": [{"id": IDENT, "policy": "studio"}, {"id": OTHER, "policy": "studio"}, {"id": THIRD, "policy": "desk"}]}})


def refused(call, *args, **kwargs):
    with pytest.raises(ops_core.OpsError) as caught:
        call(*args, **kwargs)
    return caught.value


def cursors(world):
    ctx = ops_core.context(world["path"])
    return sorted(tuple(row) for row in ctx["conn"].execute("SELECT name, value FROM cursors").fetchall())


def items_hash():
    table = phrases.TABLE
    return hashlib.sha256(json.dumps([[table[tag][key] for key in checklist.ITEMS] for tag in ("en", "pt-BR")], ensure_ascii=False).encode("utf-8")).hexdigest()


# 1. the operation


def test_the_terminal_and_the_page_get_the_four_items_in_order_with_the_title_and_the_advice(world):
    shown = checklist.video_checklist(world["path"])
    assert set(shown) == {"version", "title", "items", "advice", "text"} and shown["version"] == checklist.CHECKLIST_VERSION
    assert shown["items"] == [phrases.text(key, {"language": "en"}) for key in checklist.ITEMS] and len(shown["items"]) == 4
    assert shown["title"] == phrases.text("VID_CHECKLIST_TITLE", {"language": "en"}) and shown["advice"] == phrases.text("VID_CHECKLIST_ADVICE", {"language": "en"})
    lines = shown["text"].split("\n")
    assert lines == [shown["title"], *(f"{n}. {item}" for n, item in enumerate(shown["items"], 1)), shown["advice"]]
    assert checklist.video_checklist(world["path"], "terminal") == shown and checklist.video_checklist(world["path"], "page") == shown
    assert ops.video_checklist(world["path"]) == shown


def test_a_project_in_portuguese_gets_the_portuguese_sentences(world):
    accept(world["path"], language="pt-BR")
    shown = checklist.video_checklist(world["path"])
    cfg = {"language": "pt-BR"}
    assert shown["items"] == [phrases.text(key, cfg) for key in checklist.ITEMS] and shown["title"] == phrases.text("VID_CHECKLIST_TITLE", cfg)
    assert shown["items"] != [phrases.text(key, {"language": "en"}) for key in checklist.ITEMS]


def test_any_other_channel_is_refused_and_a_page_without_the_media_group_is_refused(world):
    for channel in ("mcp", "messaging", "other"):
        assert refused(checklist.video_checklist, world["path"], channel).code == 1
    set_page(world, ["read"])
    refused(checklist.video_checklist, world["path"], "page")


def test_the_operation_writes_nothing_to_the_store(world):
    before = cursors(world)
    checklist.video_checklist(world["path"])
    checklist.video_checklist(world["path"], "page")
    assert cursors(world) == before


# 2. the version guard


def test_the_items_are_pinned_to_the_version(world):
    assert checklist.CHECKLIST_VERSION in PINNED, f"add the hash {items_hash()} of the items for the version {checklist.CHECKLIST_VERSION} to PINNED"
    assert items_hash() == PINNED[checklist.CHECKLIST_VERSION], \
        f"an item or the list changed: raise CHECKLIST_VERSION in runtime/ops_media_checklist.py and add the hash {items_hash()} for the new version to PINNED"


def test_a_planted_change_of_one_item_breaks_the_pin(monkeypatch):
    plain = items_hash()
    monkeypatch.setitem(phrases.TABLE["en"], "VID_CHECKLIST_FACE", phrases.TABLE["en"]["VID_CHECKLIST_FACE"] + " Really.")
    assert items_hash() != plain
    monkeypatch.undo()
    monkeypatch.setitem(phrases.TABLE["pt-BR"], "VID_CHECKLIST_LIGHT", "Outro texto.")
    assert items_hash() != plain


# 3. the helper


def test_the_helper_is_the_messaging_bridges_and_a_sender_without_the_group_is_refused(world):
    configure(world)
    for channel in (None, "terminal", "page", "mcp"):
        refused(checklist.video_phone_checklist, world["path"], channel, f"telegram:{IDENT}")
    refused(checklist.video_phone_checklist, world["path"], "messaging", f"telegram:{THIRD}")
    refused(checklist.video_phone_checklist, world["path"], "messaging", f"telegram:{THIRD}", mark=checklist.CHECKLIST_VERSION)
    assert cursors(world) == [] or all(not name.startswith(checklist.SENT) for name, _ in cursors(world))


def test_a_sender_is_due_until_the_mark_and_another_sender_is_still_due(world):
    configure(world)
    path = world["path"]
    first = checklist.video_phone_checklist(path, "messaging", SENDER)
    assert first == {"due": True, "version": checklist.CHECKLIST_VERSION, "keys": list(checklist.ITEMS)}
    assert checklist.video_phone_checklist(path, "messaging", SENDER, mark=checklist.CHECKLIST_VERSION) == {"due": False, "version": checklist.CHECKLIST_VERSION}
    assert checklist.video_phone_checklist(path, "messaging", SENDER)["due"] is False
    assert checklist.video_phone_checklist(path, "messaging", SECOND)["due"] is True


def test_a_mark_other_than_the_current_version_is_refused_and_writes_nothing(world):
    configure(world)
    before = cursors(world)
    for bad in (checklist.CHECKLIST_VERSION + 1, True, "1", 1.0, 0):
        assert refused(checklist.video_phone_checklist, world["path"], "messaging", SENDER, mark=bad).code == 2
    assert cursors(world) == before


def test_a_new_version_makes_the_sender_due_again(world, monkeypatch):
    configure(world)
    path = world["path"]
    checklist.video_phone_checklist(path, "messaging", SENDER, mark=checklist.CHECKLIST_VERSION)
    monkeypatch.setattr(checklist, "CHECKLIST_VERSION", checklist.CHECKLIST_VERSION + 1)
    assert checklist.video_phone_checklist(path, "messaging", SENDER)["due"] is True
    assert checklist.video_phone_checklist(path, "messaging", SENDER, mark=checklist.CHECKLIST_VERSION)["due"] is False


def test_the_cursor_name_is_the_prefix_and_32_hex_digits_and_holds_no_digit_run_of_the_id(world):
    configure(world)
    checklist.video_phone_checklist(world["path"], "messaging", SENDER, mark=checklist.CHECKLIST_VERSION)
    [(name, value)] = [row for row in cursors(world) if row[0].startswith(checklist.SENT)]
    assert re.fullmatch(r"video-checklist:sent:[0-9a-f]{32}", name) and value == str(checklist.CHECKLIST_VERSION)
    assert IDENT not in name and not re.search(r"[0-9]{10}", name)
