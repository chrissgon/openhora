"""A project whose store does not answer holds nobody else, and is not called busy while it is only slow (SERVICE-STARTS, #1532).

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_late_project.py
"""
from __future__ import annotations

import sqlite3
import threading
import time
from pathlib import Path

import pytest

from test_mcp import result_of, tool
from test_project_list import BROKEN, call, five, listed, tree  # noqa: F401  (`tree` and `five` are fixtures)

import mcp  # noqa: E402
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
    again = listed(held)
    again[BROKEN].pop("late", None)
    assert again == before and signal(held) == number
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


def stuck(number: int) -> tuple:
    """`number` reads that do not end, and the gate that ends them."""
    gate = threading.Event()
    return {n: (lambda: gate.wait(30)) for n in range(number)}, gate


def test_many_late_projects_do_not_make_the_wait_longer():
    reads, gate = stuck(40)
    began = time.monotonic()
    assert shell_kit.Readers(lambda line: None).ask(reads, 0.1) == {n: None for n in range(40)}
    took = time.monotonic() - began
    gate.set()
    assert took < 1      # 40 paces of 0.05 s would be 2 s


def test_the_wait_counts_from_the_question_and_not_from_the_last_read_begun():
    reads, gate = stuck(40)
    began = time.monotonic()
    shell_kit.Readers(lambda line: None).ask(reads, 4)
    took = time.monotonic() - began
    gate.set()
    assert 3.9 < took < 5.5


def test_quick_reads_go_one_after_the_other(monkeypatch):
    monkeypatch.setattr(shell_kit, "NEXT_READ", 5.0)
    lock, running, most = threading.Lock(), [0], [0]

    def read():
        with lock:
            running[0] += 1
            most[0] = max(most[0], running[0])
        time.sleep(0.01)
        with lock:
            running[0] -= 1
        return 1
    assert set(shell_kit.Readers(lambda line: None).ask({n: read for n in range(5)}, 60).values()) == {1} and most == [1]


def test_a_reader_is_a_daemon_so_that_a_read_that_hangs_holds_no_stop():
    assert shell_kit.Readers(lambda line: None).ask({"p": lambda: threading.current_thread().daemon}, 5) == {"p": True}


def test_a_thread_that_cannot_start_leaves_the_project_readable(monkeypatch):
    readers, real = shell_kit.Readers(lambda line: None), threading.Thread.start

    def refused(thread):
        monkeypatch.setattr(threading.Thread, "start", real)
        raise RuntimeError("no more threads")
    monkeypatch.setattr(threading.Thread, "start", refused)
    with pytest.raises(RuntimeError):
        readers.ask({"p": lambda: 7}, 5)
    assert readers.ask({"p": lambda: 7}, 5) == {"p": 7}


def test_a_fault_does_not_keep_the_answer_of_before():
    readers = shell_kit.Readers(lambda line: None)
    assert readers.ask({"p": lambda: 7}, 5) == {"p": 7}
    assert readers.ask({"p": lambda: 1 / 0}, 5) == {"p": None}


def test_a_log_that_fails_leaves_the_project_readable():
    def log(line):
        raise OSError(28, "No space left on device")
    readers = shell_kit.Readers(log)
    assert readers.ask({"p": lambda: 1 / 0}, 5) == {"p": None}
    assert readers.ask({"p": lambda: 7}, 5) == {"p": 7}


def test_the_signal_comes_back_after_a_read_whose_log_failed(five, monkeypatch):  # noqa: F811
    real, broken = ops.version, [True]

    def version(path):
        if broken[0] and path == five.projects[2]["path"]:
            raise PermissionError(13, "no")
        return real(path)

    def log(line):
        if broken[0]:
            raise OSError(28, "No space left on device")
    monkeypatch.setattr(ops, "version", version)
    five.svc.log = five.svc.readers.log = log
    signal(five)
    broken[0] = False
    assert "version" in signal(five)[five.projects[2]["id"]]


def test_the_signal_waits_its_own_wait(held, monkeypatch):
    signal(held)
    held.hold()
    monkeypatch.setattr(shell_kit, "LIST_WAIT", 30.0)
    began = time.monotonic()
    signal(held)
    assert time.monotonic() - began < 10


def test_only_an_entry_of_an_older_read_says_that_it_is_late(held):
    assert not [e for e in listed(held).values() if "late" in e]
    held.hold()
    found = listed(held)
    assert found[BROKEN]["late"] is True
    held.gate.set()
    shell_kit.LIST_WAIT = 30.0      # (the fixture's monkeypatch puts it back)
    assert not [e for e in listed(held).values() if "late" in e]


def test_a_read_that_runs_too_long_is_busy_and_shows_no_rights_of_before(held, monkeypatch):
    before = listed(held)[BROKEN]
    signal(held)
    held.hold()
    assert listed(held)[BROKEN]["permissions"] == before["permissions"] is not None
    assert "version" in signal(held)[held.projects[2]["id"]]
    monkeypatch.setattr(shell_kit, "OLD_AFTER", 0.3)
    time.sleep(0.4)
    entry = listed(held)[BROKEN]
    assert (entry["problem"], entry["permissions"], entry["config"]) == ("busy", None, {"accepted": False}) and "late" not in entry
    assert signal(held)[held.projects[2]["id"]] == {"error": "busy"}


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


def test_a_slow_store_that_answers_is_never_busy_however_long_its_reader_runs(monkeypatch):
    monkeypatch.setattr(shell_kit, "OLD_AFTER", 1.0)
    readers, reads = shell_kit.Readers(lambda line: None), {"p": lambda: time.sleep(0.2) or 7}
    assert readers.ask(reads, 10) == {"p": 7}
    until = time.monotonic() + 2.5      # one reader, one read after the other, well past OLD_AFTER
    while time.monotonic() < until:
        assert readers.ask(reads, 0) == {"p": 7}
        time.sleep(0.01)


def test_every_asker_is_woken_when_a_read_ends():
    readers, gates, got = shell_kit.Readers(lambda line: None), {key: threading.Event() for key in "ab"}, {}
    askers = {key: threading.Thread(target=lambda key=key: got.update(readers.ask({key: lambda: gates[key].wait(30)}, 20))) for key in "ab"}
    for asker in askers.values():
        asker.start()
        time.sleep(0.3)
    gates["b"].set()      # the second to wait: a wake of one asker alone would be the first's
    askers["b"].join(10)
    woken = not askers["b"].is_alive()
    gates["a"].set()
    askers["a"].join(10)
    assert woken and got == {"a": True, "b": True}


def test_an_answer_of_a_read_that_began_after_the_question_is_not_late_while_the_next_read_runs():
    readers, gates, begun = shell_kit.Readers(lambda line: None), [threading.Event(), threading.Event()], []

    def read():
        begun.append(1)
        number = len(begun)
        gates[number - 1].wait(30)
        return number
    out = {name: (set(), []) for name in ("first", "second")}
    askers = {name: threading.Thread(target=lambda name=name: out[name][1].append(readers.ask({"p": read}, 20, out[name][0]))) for name in out}
    for asker in askers.values():
        asker.start()
        time.sleep(0.2)
    gates[0].set()
    askers["first"].join(10)      # the reader is in its second read now
    gates[1].set()
    askers["second"].join(10)
    assert out == {"first": (set(), [{"p": 1}]), "second": (set(), [{"p": 2}])}


def test_the_projects_tool_of_the_mcp_mode_says_late_too(held):
    server = mcp.Server(held.svc.ops, held.projects, log=lambda line: None)

    def projects():
        return {e["name"]: e for e in result_of(tool(server, "projects"))["projects"]}
    assert "late" not in projects()[BROKEN]
    held.hold()
    assert projects()[BROKEN]["late"] is True
