#!/usr/bin/env python3
"""A test reads the file a stand-in messenger appends to while it may still be writing: a line counts only when it is whole.

Every reader that is a function of a module is called here on a file that ends in half a line, as a slow writer leaves it. Offline, no model; invented text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_standin_whole_lines.py
"""
from __future__ import annotations

import json

import pytest

import test_messaging
import test_messaging_attach
import test_messaging_listen
import test_messaging_stop
from test_messaging import world  # noqa: F401

ONE = {"chat": "1", "message": {"text": "whole", "actions": []}}
TWO = {"chat": "1", "message": {"text": "long " * 4000, "actions": []}}


def write_part(path, cut):
    """The first line whole, then the second up to `cut` characters from its end."""
    line = json.dumps(TWO) + "\n"
    path.write_text(json.dumps(ONE) + "\n" + line[:len(line) - cut], encoding="utf-8")


@pytest.mark.parametrize("module", [test_messaging_attach, test_messaging_listen, test_messaging_stop])
def test_half_a_line_is_not_read_yet(module, tmp_path):
    path = tmp_path / "sent.jsonl"
    write_part(path, 5000)
    assert module.lines(path) == [ONE]
    write_part(path, 1)          # all but the newline
    assert module.lines(path) == [ONE]
    write_part(path, 0)
    assert module.lines(path) == [ONE, TWO]


def test_the_messages_of_the_bridge_world_are_whole_ones(world):  # noqa: F811
    write_part(world.standin / "sent.jsonl", 5000)
    assert world.texts() == ["whole"]
