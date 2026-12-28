"""An error nobody expected in the messaging bridge's loop says its type and its place, never its message (RUN-OUT-3, #1496).

Three places in runtime/messaging_bridge.py gave the last line of the traceback, cut at its first colon, as if it were the type. Of a message of several lines,
which can quote a comment, a document or an answer, that was a line of the message. Each test plants an error with such a message and looks for its words in the
log, in the standard error, in what was sent and in every file written. Offline, no model; invented words.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_messaging_errors_without_words.py
"""
from __future__ import annotations

import pytest

from test_effects import tree  # noqa: F401  (the stand-in tree fixture)
from test_sender_profiles import OWNER
from test_sender_profiles_bridge import configure, lab  # noqa: F401  (the lab fixture)

PHRASE = "the purple heron owes the baker nine lanterns"
MESSAGE = f"could not read the answer\n{PHRASE}"      # the words are the LAST line, and hold no colon: what the old line of the log was made of


def broken(*_args, **_kwargs):
    raise ValueError(MESSAGE)


def nowhere(lab, capsys):  # noqa: F811
    """The words are in no line of the log, not on the standard error or output, in nothing that was sent and in no file under the test's folder."""
    out, err = capsys.readouterr()
    for where, text in (("the log", "\n".join(lab.log)), ("standard error", err), ("standard output", out), ("what was sent", "\n".join(lab.texts()))):
        assert PHRASE not in text, where
    for file in lab.tmp.rglob("*"):
        if file.is_file() and not file.is_symlink():
            assert PHRASE.encode() not in file.read_bytes(), str(file)


def one_line(lab, start):  # noqa: F811
    """The one line of the log that begins with `start`: it says the type, then the file and the line of the call that raised."""
    found = [line for line in lab.log if line.startswith(start)]
    assert len(found) == 1, lab.log
    assert found[0].startswith(start + "ValueError at ") and "test_messaging_errors_without_words.py:" in found[0] and "\n" not in found[0]


def test_an_update_that_breaks_says_its_type_and_place_and_the_sender_is_told_as_before(lab, monkeypatch, capsys):  # noqa: F811
    configure(lab, [{"id": OWNER, "policy": "owner"}])
    lab.bridge.settings(lab.bridge.projects[0])      # the bridge tells only a sender it has read in a configuration
    monkeypatch.setattr(lab.bridge, "handle", broken)
    lab.bridge.handle_safely({"update_id": 1, "sender": OWNER, "chat": OWNER, "private": True, "text": "good morning", "action": None, "reply_to": None})
    one_line(lab, "an update failed: ")
    assert len(lab.texts(OWNER)) == 1, "the listed sender is told that the line may not be finished"
    nowhere(lab, capsys)


def test_a_look_at_the_waiting_lines_that_breaks_says_its_type_and_place(lab, monkeypatch, capsys):  # noqa: F811
    monkeypatch.setattr(lab.bridge, "drain", broken)
    lab.bridge.drain_safely()
    one_line(lab, "the waiting lines could not be looked at: ")
    nowhere(lab, capsys)


def test_a_chat_that_cannot_be_told_of_the_stop_says_the_type_and_place(lab, monkeypatch, capsys):  # noqa: F811
    monkeypatch.setattr(lab.bridge, "reply", broken)
    lab.bridge.tell_stopped(OWNER, lab.bridge.projects[0])
    one_line(lab, "a waiting line's chat could not be told of the stop: ")
    nowhere(lab, capsys)


@pytest.mark.parametrize("call", ["drain_safely", "job_ended"])
def test_the_loop_goes_on_after_a_look_that_broke(lab, monkeypatch, call):  # noqa: F811
    monkeypatch.setattr(lab.bridge, "drain", broken)
    getattr(lab.bridge, call)(*(({},) if call == "job_ended" else ()))      # it returns: nothing is raised to the loop
