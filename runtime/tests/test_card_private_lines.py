"""STATUS-PRIVATE-3 (#1426): every line of a card is either private (phrases.CARD_PRIVATE, CARD_PRIVATE_OWNER) or shown to every reader for a reason written here. A new line of a card
is in neither until somebody decides, and the first test fails. The card of a file moved to the trash shows the file's name and folder as the service holds them only to a reader
who may read the person's files (the group `read-files`).

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_card_private_lines.py
"""
from __future__ import annotations

import ast
import json
import re

import pytest

import standin_tree as st
from test_channel_grants_calendar import CAPS, cards
from test_file_trash import OWNER_KEY, PLAIN_KEY, approve, ctx_of, desk, operations, ops, phrases, say, started_of, world  # noqa: F401  (the world of the trash)

item_refs, ops_natural = st.load("item_refs"), st.load("ops_natural")
NAME, FOLDER = "openhora-mark.png", "Arquivos"
LINE = "Remova o arquivo openhora-ma do drive"      # only part of the name: the card also asks "is this the one?"

# The lines that carry a value and are shown to every reader, by the reason. A line without a value is a fixed sentence and needs none.
OPEN = {
    "the person's own account address, which says where the write lands": ("CARD_ACCOUNT", "CARD_BOX_CODE", "CARD_BOX_CODE_DRAFT", "CARD_FILE_OWNED", "CARD_MAIL_FROM_ACCOUNT"),
    "a place by the name the project's configuration or its source list gives it": ("CARD_BOX_MOVE", "CARD_CAL_CALENDAR", "CARD_FILE_FOLDER", "CARD_FILE_SOURCE", "CARD_TODO_LIST"),
    "what the request asks to write that is new, or a file of the project (decided in W1, W4a and CB-5)": (
        "CARD_CAL_TITLE", "CARD_CAL_WHERE", "CARD_CAL_NOTES", "CARD_CAL_AFTER_NOTES", "CARD_CAL_AFTER_WHEN", "CARD_CAL_AFTER_REMIND", "CARD_FILE_NAME", "CARD_FILE_TEXT", "CARD_FILE_PROJECT", "CARD_TODO_TITLE"),
    "a time, a count, a size, an id or a check code, and no words": (
        "CARD_BOX_ARCHIVE", "CARD_BOX_READ", "CARD_BOX_READ_AT", "CARD_BOX_SNAPSHOT", "CARD_BOX_TRASH_GMAIL", "CARD_BOX_TRASH_OUTLOOK", "CARD_BOX_UNREAD", "CARD_CAL_BASE",
        "CARD_CAL_BEFORE_REMIND", "CARD_CAL_BEFORE_WHEN", "CARD_CAL_CHANGE", "CARD_CAL_EVENT", "CARD_CAL_KEPT_REMIND", "CARD_CAL_KEPT_WHEN", "CARD_CAL_NOW_WHEN", "CARD_CAL_REMIND",
        "CARD_CAL_SERIES_SINCE", "CARD_CAL_SNAPSHOT", "CARD_CAL_WHEN", "CARD_FILE_BASE", "CARD_FILE_CODE_REPLACE", "CARD_FILE_CODE_TRASH", "CARD_FILE_HASH", "CARD_FILE_TRASH_MODIFIED",
        "CARD_FILE_TRASH_SIZE", "CARD_MAIL_ATTACHMENTS", "CARD_MAIL_COUNT", "CARD_MAIL_HASH", "CARD_TODO_DONE"),
    "the platform's own command": ("CARD_FILE_APPROVE", "CARD_MAIL_APPROVE"),
}
OPEN_FAMILY = "CARD_VIDEO_"      # the card of a video: the project's own work, nothing of the person's accounts


def test_every_line_of_a_card_that_carries_a_value_is_private_or_is_shown_for_a_reason():
    private = set(phrases.CARD_PRIVATE) | set(phrases.CARD_PRIVATE_OWNER)
    shown = [key for keys in OPEN.values() for key in keys]
    carries = {key for key, text in phrases.TABLE[phrases.DEFAULT].items() if phrases.CARD_FAMILY.fullmatch(key) and phrases._fields_of(text) and not key.startswith(OPEN_FAMILY)}
    assert len(shown) == len(set(shown)) and not set(shown) & private, "a line is in one list"
    assert carries - private == set(shown), "decide who may read the line: phrases.CARD_PRIVATE, or OPEN with the reason"


def test_every_key_a_builder_writes_is_in_the_table_the_first_test_reads():
    table = set(phrases.TABLE[phrases.DEFAULT])
    for path in sorted(st.RUNTIME.glob("*_document.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and re.fullmatch(r"CARD_[A-Z0-9_]*[A-Z0-9]", node.value):
                assert node.value in table, (path.name, node.value)


def test_the_name_and_the_folder_of_a_trash_are_shown_only_to_who_may_read_files(desk):  # noqa: F811
    card = started_of(desk, say(desk, LINE))["pending"]
    for channel, sender in (("mcp", None), ("messaging", PLAIN_KEY), ("messaging", None)):
        view = json.dumps(ops.pending(desk["path"], card, channel=channel, sender=sender), ensure_ascii=False)
        assert NAME not in view and FOLDER not in view and phrases.en("CARD_HIDDEN_NOTE_FILE") in view, (channel, sender)
    for channel, sender in (("terminal", None), ("page", None), ("messaging", OWNER_KEY)):
        view = json.dumps(ops.pending(desk["path"], card, channel=channel, sender=sender), ensure_ascii=False)
        assert NAME in view and FOLDER in view, (channel, sender)


def test_a_sender_who_may_read_files_and_not_the_mail_still_approves_the_trash(desk):  # noqa: F811
    done = approve(desk, started_of(desk, say(desk, LINE)), "messaging", OWNER_KEY)
    assert done["result"]["moved_to_trash"] is True


def test_the_phone_draws_the_trash_whole_for_who_reads_files_and_cut_for_the_others(desk):  # noqa: F811
    item = ops.pending(desk["path"], started_of(desk, say(desk, LINE))["pending"])
    built = {key: cards.build("office", item, CAPS, ops.config(desk["path"])["channels"], "text", None, operations=operations, sender=key) for key in (OWNER_KEY, PLAIN_KEY)}
    text = {key: card["message"]["text"] for key, card in built.items()}
    assert NAME in text[OWNER_KEY] and FOLDER in text[OWNER_KEY] and built[OWNER_KEY]["whole"] is True and built[OWNER_KEY]["approvable"] is True
    assert NAME not in text[PLAIN_KEY] and FOLDER not in text[PLAIN_KEY] and built[PLAIN_KEY]["approvable"] is False


def test_the_conversation_keeps_a_neutral_word_for_a_card_drawn_for_who_reads_files(desk):  # noqa: F811
    ctx = ctx_of(desk)
    assert ops_natural.keeps_private(ctx, "pending", "messaging", OWNER_KEY) is True and ops_natural.keeps_private(ctx, "pending", "messaging", PLAIN_KEY) is False
    for channel in ("terminal", "page", "chat", None):
        assert item_refs.private_groups(ctx, channel) == set(phrases.PRIVATE_GROUPS), channel
    assert item_refs.private_groups(ctx, "mcp") == set() and item_refs.private_groups(ctx, "messaging", OWNER_KEY) == {"read-files"}


def test_the_new_title_and_place_of_a_change_follow_the_title_the_calendar_holds():
    """"Add this to the title" writes the held title with the person's words added (ops_event_revise.py), so the new one tells the old one."""
    for word in ("TITLE", "WHERE"):
        assert {f"CARD_CAL_{part}_{word}" for part in ("BEFORE", "KEPT", "AFTER")} <= set(phrases.CARD_PRIVATE)
        assert phrases.private_group(f"CARD_CAL_AFTER_{word}") == "ask-mail"


@pytest.mark.parametrize("key", ["CARD_FILE_FOUND", "CARD_FILE_TRASH_NAME", "CARD_FILE_TRASH_FOLDER"])
def test_the_lines_of_a_trash_name_the_group_that_shows_them(key):
    assert phrases.private_group(key) == "read-files"
