"""One damaged project stops no entry (SERVICE-STARTS, #1532): the local service, the MCP mode and the messaging bridge start and serve the others, and a path that is
no project is refused. Real stores, made-up projects; no container, no model, no network.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_service_starts.py
"""
from __future__ import annotations

import io
import json
import os
import stat
import subprocess
import threading
import time

import pytest

from test_project_list import BREAK, BROKEN, PLANT, call, config_of, five, listed, store_of, tree  # noqa: F401  (`tree` and `five` are fixtures)

from test_service import PORT, TOKEN  # noqa: E402
import known_projects  # noqa: E402
import mcp  # noqa: E402
import messaging  # noqa: E402
import ops  # noqa: E402
import service  # noqa: E402

PROGRAM = subprocess.Popen      # `five` forbids programs for the list; `config`, which the start reads, runs the repository's own script of the packs
GONE = ("the folder is gone", "the settings file is gone")      # nothing of the project is left to see: only the memory of an earlier start tells it from a mistyped path


class Quiet:
    """An app nobody writes to; its second look ends the bridge, so one notice period has passed."""

    def __init__(self, stop):
        self.stop, self.looks = stop, 0

    def capabilities(self):
        return {"max_text": 4000}

    def receive(self, offset, timeout):
        self.looks += 1
        if self.looks == 2:
            self.stop.set()
        return {"updates": [], "next_offset": offset}


@pytest.fixture
def start(five, monkeypatch):  # noqa: F811
    """start(entry, paths) -> (exit code, log lines): the entry runs over the real operations and is stopped at once. `start.looked` is what the service answered."""
    checked = []
    monkeypatch.setattr(subprocess, "Popen", PROGRAM)
    monkeypatch.setattr(ops, "service_check", lambda path, dispatch_every=0: checked.append(path) or {})

    def run(entry, paths):
        lines, stop = [], threading.Event()
        if entry == "service":
            def ready(svc):
                run.service, run.token_file = svc, svc.token_file
                five.svc, svc.port, svc.token = svc, PORT, TOKEN      # `call` asks with these
                stop.set()
            return service.serve(paths, port=0, poll_every=0, dispatch_every=None, stop=stop, out=io.StringIO(), log=lines.append, ready=ready), lines
        if entry == "mcp":
            read, write = os.pipe()
            os.close(write)
            with os.fdopen(read, "rb") as stdin:
                return mcp.serve(paths, stdin=stdin, stdout=io.StringIO(), log=lines.append), lines
        return messaging.serve(paths, "telegram", messenger=Quiet(stop), log=lines.append, stop=stop, out=io.StringIO(), state_dir=os.environ["OPENHORA_STATE_DIR"]), lines
    run.checked = checked
    os.makedirs(os.environ["OPENHORA_STATE_DIR"], mode=0o700, exist_ok=True)
    return run


def paths_of(world):
    return [p["path"] for p in world.projects]


def ids_of(world):
    return {p["name"]: p["id"] for p in world.projects}


@pytest.mark.parametrize("name", BREAK)
@pytest.mark.parametrize("entry", ["service", "mcp"])
def test_the_entry_starts_with_one_damaged_project_and_says_it_once(five, start, entry, name):  # noqa: F811
    word, damage = BREAK[name]
    assert start(entry, paths_of(five))[0] == 0      # a good start first: the projects are known from here on
    damage(five)
    code, lines = start(entry, paths_of(five))
    assert code == 0
    about = [line for line in lines if line.startswith(f"project {ids_of(five)[BROKEN]} cannot be read ({word})")]
    row_only = name.startswith("a row of the store") or name == "a table the state is read from is gone"      # the settings are read well, and the list finds the damage later
    assert len(about) == (0 if row_only else 1), lines
    assert PLANT not in " ".join(lines)
    if entry == "service":
        found = listed(five)
        assert {n: e.get("problem") for n, e in found.items()} == {**dict.fromkeys(ids_of(five)), BROKEN: word}
        assert all(e["config"]["accepted"] for n, e in found.items() if n != BROKEN)


@pytest.mark.parametrize("name", [n for n, (word, _) in BREAK.items() if word in ("folder", "settings")])
def test_the_bridge_starts_with_the_settings_of_one_project_damaged(five, start, name):  # noqa: F811
    """The damages of the settings only: a damaged store still ends the bridge's loop, until the bridge sets a project aside (part C of the issue)."""
    assert start("bridge", paths_of(five))[0] == 0      # the projects are known from here on
    BREAK[name][1](five)
    code, lines = start("bridge", paths_of(five))
    assert code == 0, lines


@pytest.mark.parametrize("entry", ["service", "mcp", "bridge"])
def test_a_path_that_is_no_project_is_refused_at_once(five, start, entry, capsys):  # noqa: F811
    folder = five.tmp / "holiday-photos"
    folder.mkdir()
    for wrong in (five.tmp / "gardn-notes", folder):
        assert start(entry, [*paths_of(five), str(wrong)])[0] == 3
        assert str(wrong) in capsys.readouterr().err


@pytest.mark.parametrize("name", GONE)
@pytest.mark.parametrize("entry", ["service", "mcp", "bridge"])
def test_a_folder_never_read_before_is_not_taken_for_a_project(five, start, entry, name):  # noqa: F811
    BREAK[name][1](five)
    assert start(entry, paths_of(five))[0] == 3
    known_projects.add([ids_of(five)[BROKEN]], lambda line: None)
    assert start(entry, paths_of(five))[0] == 0


def test_the_memory_holds_ids_only_and_a_damaged_one_is_no_reason_to_stop(five, start):  # noqa: F811
    assert start("mcp", paths_of(five) * 2)[0] == 0
    file = os.path.join(os.environ["OPENHORA_STATE_DIR"], known_projects.FILE)
    held = json.loads(open(file, encoding="utf-8").read())
    assert held == {"version": 1, "ids": list(ids_of(five).values())}
    assert stat.S_IMODE(os.stat(file).st_mode) == 0o600
    for damage in (b"{", b"[]", b"\xff", b'{"ids": 3}'):
        open(file, "wb").write(damage)
        code, lines = start("mcp", paths_of(five))
        assert code == 0 and any("known projects could not be read" in line for line in lines)


def test_the_token_goes_to_the_state_folder_when_the_first_project_is_the_damaged_one(five, start):  # noqa: F811
    first = [five.projects[2]["path"], five.projects[0]["path"]]
    start("service", first)
    usual = start.token_file
    assert usual == str(five.tmp / f"data-{BROKEN}" / service.TOKEN_NAME)
    whole = config_of(five).read_bytes()
    config_of(five).write_text("{")
    start("service", first)
    assert start.token_file == os.path.join(os.environ["OPENHORA_STATE_DIR"], f"service-{ids_of(five)[BROKEN]}.token") and not os.path.exists(start.token_file)
    config_of(five).write_bytes(whole)
    start("service", first)
    assert start.token_file == usual


def test_nothing_of_a_damaged_project_is_granted(five, start):  # noqa: F811
    config_of(five).write_text("{")
    start("service", paths_of(five))
    assert listed(five)[BROKEN]["permissions"] is None
    status, _, _ = call(five, "GET", f"/api/v1/projects/{ids_of(five)[BROKEN]}/pending")
    assert status != 200
    server = mcp.Server(ops, five.projects, lambda line: None, 0)
    server.projects = [five.projects[2]]
    assert server.granted() == set()


def test_a_project_repaired_while_the_service_runs_is_checked_then_and_needs_no_new_start(five, start, monkeypatch):  # noqa: F811
    monkeypatch.setattr(service, "CHECK_AGAIN", 0.05)
    whole = config_of(five).read_bytes()
    config_of(five).write_text("{")
    stop, ready = threading.Event(), threading.Event()
    run = threading.Thread(target=service.serve, args=(paths_of(five),), kwargs={"port": 0, "poll_every": 0, "stop": stop, "out": io.StringIO(), "log": lambda line: None,
                                                                                 "ready": lambda svc: (setattr(five, "svc", svc), setattr(svc, "port", PORT), setattr(svc, "token", TOKEN), ready.set())})
    run.start()
    try:
        assert ready.wait(20) and five.projects[2]["path"] not in start.checked and len(start.checked) == 4
        config_of(five).write_bytes(whole)
        until = time.monotonic() + 10
        while five.projects[2]["path"] not in start.checked and time.monotonic() < until:
            time.sleep(0.02)
        assert start.checked.count(five.projects[2]["path"]) == 1
        assert listed(five)[BROKEN].get("problem") is None
    finally:
        stop.set()
        run.join(20)
    assert not run.is_alive()
