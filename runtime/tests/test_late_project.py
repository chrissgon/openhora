"""A project whose store does not answer holds nobody else, and is not called busy while it is only slow (SERVICE-STARTS, #1532).

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_late_project.py
"""
from __future__ import annotations

import sqlite3
import threading
import time
from pathlib import Path

import pytest

from test_project_list import BROKEN, call, five, listed, tree  # noqa: F401  (`tree` and `five` are fixtures)

import ops  # noqa: E402
import ops_reads  # noqa: E402
import shell_kit  # noqa: E402


@pytest.fixture
def held(five, monkeypatch):  # noqa: F811
    """After `held.hold()` every read of the project waits, as at a locked store, and the list and the signal wait little; `held.error` is what a read raises when the gate opens."""
    five.gate, five.error, five.reads = threading.Event(), None, 0
    five.gate.set()
    mine = five.projects[2]["path"]
    for where, name in ((ops_reads, "settings"), (ops, "version")):
        real = getattr(where, name)

        def slow(path, real=real):
            if path == mine:
                five.reads += 1
                five.gate.wait(20)
                if five.error:
                    raise five.error
            return real(path)
        monkeypatch.setattr(where, name, slow)

    def hold():
        monkeypatch.setattr(shell_kit, "LIST_WAIT", 0.2)
        monkeypatch.setattr(shell_kit, "SIGNAL_WAIT", 0.2)
        five.gate.clear()
    five.hold = hold
    yield five
    five.gate.set()


def signal(world) -> dict:
    return call(world, "GET", "/api/v1/versions")[2]["versions"]


def test_the_list_and_the_signal_answer_with_the_last_known_and_the_others_fresh(held):
    before, number = listed(held), signal(held)
    held.hold()
    began = time.monotonic()
    assert listed(held) == before and signal(held) == number
    assert time.monotonic() - began < 10      # the gate holds for 20 s
    asked = held.reads
    for _ in range(3):
        listed(held)
    assert held.reads == asked      # one reader waits at the store, however many ask


def test_a_project_that_was_never_read_is_busy_and_not_whole(held):
    held.hold()
    entry = listed(held)[BROKEN]
    assert (entry["problem"], entry["permissions"], entry["config"]) == ("busy", None, {"accepted": False})
    assert signal(held)[held.projects[2]["id"]] == {"error": "busy"}


def test_the_mark_comes_when_the_wait_of_the_store_ends_and_goes_with_the_next_good_read(held):
    listed(held)
    held.hold()
    assert listed(held)[BROKEN].get("problem") is None
    held.error = sqlite3.OperationalError("database is locked")
    held.gate.set()
    until = time.monotonic() + 10
    while listed(held)[BROKEN].get("problem") != "busy" and time.monotonic() < until:
        time.sleep(0.02)
    assert listed(held)[BROKEN]["problem"] == "busy"
    held.error = None
    shell_kit.LIST_WAIT = 30.0      # (the fixture's monkeypatch puts it back)
    assert listed(held)[BROKEN].get("problem") is None


def test_an_answer_is_of_a_read_that_began_after_the_question():
    readers, value, gate = shell_kit.Readers(lambda line: None), [1], threading.Event()

    def read():
        seen = value[0]
        gate.wait(10)
        return seen
    first = []
    asker = threading.Thread(target=lambda: first.append(readers.ask({"p": read}, 10)))
    asker.start()
    time.sleep(0.1)
    value[0] = 2      # written after the first read began
    second = []
    other = threading.Thread(target=lambda: second.append(readers.ask({"p": read}, 10)))
    other.start()
    time.sleep(0.1)
    gate.set()
    asker.join(10), other.join(10)
    assert first[0]["p"] in (1, 2) and second == [{"p": 2}]


def test_a_read_that_faults_is_logged_and_does_not_hold_the_next():
    lines = []
    readers = shell_kit.Readers(lines.append)
    assert readers.ask({"p": lambda: 1 / 0}, 5) == {"p": None} and len(lines) == 1
    assert readers.ask({"p": lambda: 7}, 5) == {"p": 7}


def test_a_read_that_ends_the_thread_does_not_leave_the_project_unread_for_ever():
    lines = []
    readers = shell_kit.Readers(lines.append)

    def leaves():
        raise SystemExit(3)
    assert readers.ask({"p": leaves}, 5) == {"p": None} and len(lines) == 1
    assert readers.ask({"p": lambda: 7}, 5) == {"p": 7}


def test_one_thread_reads_a_project_however_many_ask_while_its_store_does_not_answer():
    readers, gate = shell_kit.Readers(lambda line: None), threading.Event()
    before = threading.active_count()
    for _ in range(200):
        readers.ask({"late": lambda: gate.wait(30), "quick": lambda: 1}, 0)
    assert threading.active_count() <= before + 2      # the reader of the late one, and at most the quick one's still ending
    gate.set()


def test_readers_that_wait_already_do_not_add_up_to_the_wait():
    """The wait of a question is its bound however many projects are late: a reader already held at its store is not waited for again before the next begins."""
    readers, gate = shell_kit.Readers(lambda line: None), threading.Event()
    reads = {number: (lambda: gate.wait(30)) for number in range(40)}
    readers.ask(reads, 0)
    time.sleep(shell_kit.NEXT_READ * 2)
    began = time.monotonic()
    assert readers.ask(reads, 0.1) == {number: None for number in range(40)}
    took = time.monotonic() - began
    gate.set()
    assert took < 1


def test_a_fault_past_the_reads_marks_that_project_and_is_not_said_as_busy(five):  # noqa: F811
    broken = five.projects[2]

    with (Path(broken["path"]) / "docs" / "workbench" / "runtime.json").open("ab") as file:
        file.write(b" ")      # its hash is its own now: `more` picks it
    own = ops_reads.settings(broken["path"])["sha256"]

    def more(found):
        if found["sha256"] == own:
            raise KeyError("SECRETWORD")
        return {"permissions": None}
    for _ in range(2):
        entry = {e["name"]: e for e in five.svc.projects_list(more)["projects"]}[BROKEN]
        assert (entry["problem"], entry["message"], entry["config"]) == ("fault", shell_kit.UNREAD["fault"], {"accepted": False})
    assert len(five.lines) == 1 and "SECRETWORD" not in five.lines[0]
