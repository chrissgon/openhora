"""Tests of the list of projects over real stores (PAGE-SPEED, #1510): it starts no program, and a project that cannot be read is marked with a sentence of
its own while the others are whole. The shared stand-in tree of tests/standin_tree.py; no container, no model, no network.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_project_list.py
"""
from __future__ import annotations

import json
import os
import shutil
import sqlite3
import subprocess
import sys
import types
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # runtime/

import lab  # noqa: E402
import ops  # noqa: E402
import ops_core  # noqa: E402
import ops_models  # noqa: E402
import ops_reads  # noqa: E402
import plan  # noqa: E402
import service  # noqa: E402
import shell_kit  # noqa: E402
from test_effects import tree  # noqa: E402, F401  (the stand-in tree of test_effects.py)
from test_service import PORT, TOKEN, call  # noqa: E402

NAMES = ("garden-notes", "paper-boats", "candle-shop", "blue-kites", "corner-bakery")
BROKEN = "candle-shop"
PLANT = "SECRETWORD"      # what a damaged file holds: no answer and no log line may carry it


def no_program(*a, **k):
    pytest.fail(f"a program was started: {a[:1]}")


@pytest.fixture
def five(tree, tmp_path, monkeypatch):  # noqa: F811
    """Five accepted projects of the stand-in tree, each with a store of its own, behind the real service and the real operations."""
    given = json.loads((tree["project"] / "docs" / "workbench" / "runtime.json").read_text())
    projects = []
    for name in NAMES:
        folder = tmp_path / "many" / name
        shutil.copytree(tree["project"], folder)
        config = folder / "docs" / "workbench" / "runtime.json"
        config.write_text(json.dumps({**given, "sources_dir": str(tmp_path / f"sources-{name}"), "data_dir": str(tmp_path / f"data-{name}"), "store_db": str(tmp_path / f"data-{name}" / "tasks.sqlite")}))
        ops.accept_config(str(folder), ops.project_config.load(str(folder))["sha256"])
        projects.append({"id": service.project_id(str(folder)), "name": name, "path": str(folder)})
    lines = []
    svc = service.Service(ops, projects, TOKEN, PORT, None, log=lines.append)
    monkeypatch.setattr(subprocess, "Popen", no_program)
    for name in ("LIST_WAIT", "SIGNAL_WAIT"):      # these tests are about what is read, not when: a loaded machine makes no read late here (test_late_project.py)
        monkeypatch.setattr(shell_kit, name, 30.0)
    monkeypatch.setattr(lab, "image", no_program)
    return types.SimpleNamespace(svc=svc, projects=projects, lines=lines, tmp=tmp_path)


def listed(world) -> dict:
    status, _, body = call(world, "GET", "/api/v1/projects")
    assert status == 200, body
    return {entry["name"]: entry for entry in body["projects"]}


def config_of(world) -> Path:
    return world.tmp / "many" / BROKEN / "docs" / "workbench" / "runtime.json"


def store_of(world) -> Path:
    return world.tmp / f"data-{BROKEN}" / "tasks.sqlite"


# --- part A: no program ---------------------------------------------------------------------------------------------------------------------------


def test_the_list_of_five_projects_starts_no_program_and_asks_for_no_image(five):
    found = listed(five)
    assert [found[n]["config"]["accepted"] for n in NAMES] == [True] * 5 and all(found[n]["permissions"]["channel"] == "page" for n in NAMES)


def test_only_a_route_names_the_machines_image(tree, monkeypatch):  # noqa: F811
    path = str(tree["project"])
    ops.accept_config(path, ops.project_config.load(path)["sha256"])
    digest = "sha256:" + "0" * 64
    asked, entries = [], []
    monkeypatch.setattr(lab, "image", lambda: asked.append(1) or {"digest": digest})
    ops.config(path)
    assert asked == [], "the bands of `config` need no image"
    monkeypatch.setattr(ops_models, "route", lambda *a, entry=None, **k: entries.append(entry))
    ops_models.router_route(ops_core.context(path), ops_core._keys())
    assert entries[0]["evidence_images"] == [digest], "a route still compares the image"


def test_a_change_signal_of_a_store_that_cannot_be_opened_is_a_refusal_and_hides_no_other(five):
    store = store_of(five)
    for file in store.parent.glob("tasks.sqlite*"):
        file.unlink()
    store.mkdir()
    with pytest.raises(ops.OpsError) as refused:
        ops_reads.version(five.projects[2]["path"])
    assert "unable to open" not in str(refused.value)
    status, _, body = call(five, "GET", "/api/v1/versions")
    found = {p["name"]: body["versions"][p["id"]] for p in five.projects}
    assert status == 200 and set(found[BROKEN]) == {"error"} and all("version" in found[n] for n in NAMES if n != BROKEN)


# --- part B: a project that cannot be read ----------------------------------------------------------------------------------------------------------


def not_a_store(world):
    for file in store_of(world).parent.glob("tasks.sqlite*"):
        file.unlink()
    store_of(world).write_bytes(PLANT.encode() * 600)


def a_folder_for_a_store(world):
    for file in store_of(world).parent.glob("tasks.sqlite*"):
        file.unlink()
    store_of(world).mkdir()


def another_shape(world):
    con = sqlite3.connect(str(store_of(world)))
    table = next(iter(ops_core.store_module().EXPECTED_COLUMNS))
    con.execute(f"ALTER TABLE {table} ADD COLUMN {PLANT}")      # a store that says its version and has a table of another shape: its refusal has the code of a settings refusal
    con.commit()
    con.close()


def in_the_store(world, *statements):
    con = sqlite3.connect(str(store_of(world)), isolation_level=None)
    for statement in statements:
        con.execute(statement)
    con.close()


def a_row_holding(value):
    """A request whose list of dependencies is `value`, an SQL expression."""
    return lambda w: in_the_store(w, "INSERT INTO tasks (id, title, text, state, depends_on, created_at, updated_at) "
                                     f"VALUES (77, 't', 't', 'requested', {value}, '2026', '2026')")


def bad_value(world):
    config = config_of(world)
    config.write_text(json.dumps({**json.loads(config.read_text()), "area_agents": {PLANT: {"pack": "nope"}}}))


BREAK = {
    "the folder is gone": ("folder", lambda w: shutil.rmtree(w.tmp / "many" / BROKEN)),
    "the settings are not JSON": ("settings", lambda w: config_of(w).write_text('{"workbench": "' + PLANT)),
    "the settings are not text": ("settings", lambda w: config_of(w).write_bytes(b"\xff\xfe\x00" + PLANT.encode())),
    "the settings hold a wrong value": ("settings", bad_value),
    "the settings file is gone": ("settings", lambda w: config_of(w).unlink()),
    "the settings are nested past reading": ("settings", lambda w: config_of(w).write_text("[" * 100000)),
    "a path of the settings holds a zero byte": ("settings", lambda w: config_of(w).write_text(json.dumps({**json.loads(config_of(w).read_text()), "data_dir": f"/{PLANT}\0"}))),
    "the settings are a link that leads nowhere": ("settings", lambda w: (config_of(w).unlink(), config_of(w).symlink_to(w.tmp / PLANT))),
    "the store is not a store": ("store", not_a_store),
    "the store is a folder": ("store", a_folder_for_a_store),
    "a table of the store has another shape": ("store", another_shape),
    "a table the state is read from is gone": ("store", lambda w: in_the_store(w, "PRAGMA foreign_keys = OFF", "DROP TABLE tasks")),
    "a row of the store holds no JSON": ("store", a_row_holding(f"'{PLANT}'")),
    "a row of the store holds bytes that are no text": ("store", a_row_holding("x'ff'")),
    "a row of the store is nested past reading": ("store", a_row_holding("printf('%.100000c', '[')")),
    "the store's folder is a file": ("store", lambda w: ((w.tmp / "a-file").write_text("x"), config_of(w).write_text(json.dumps(
        {**json.loads(config_of(w).read_text()), "data_dir": str(w.tmp / "a-file"), "store_db": str(w.tmp / "a-file" / "tasks.sqlite")})))),
    "the store was made by a newer version": ("fault", lambda w: in_the_store(w, f"INSERT INTO schema_version VALUES (9999, 'x', '{PLANT}')")),
}


@pytest.mark.parametrize("name", BREAK)
def test_a_project_that_cannot_be_read_is_marked_and_the_others_are_whole(five, name):
    whole = listed(five)
    word, damage = BREAK[name]
    damage(five)
    found = listed(five)
    broken = found[BROKEN]
    assert list(found) == list(NAMES), "it keeps its place in the list"
    assert {n: found[n] for n in NAMES if n != BROKEN} == {n: whole[n] for n in NAMES if n != BROKEN}
    assert set(broken) == {"id", "name", "folder", "config", "problem", "message", "permissions"}
    assert (broken["config"], broken["problem"], broken["message"], broken["permissions"]) == ({"accepted": False}, word, shell_kit.UNREAD[word], None)
    assert PLANT not in json.dumps(broken) + "".join(five.lines)
    listed(five)
    said = [line for line in five.lines if "cannot be read" in line]
    assert len(said) == 1 and broken["id"] in said[0] and str(five.tmp) not in said[0], "said once while it repeats, by its place, with no path"
    status, _, body = call(five, "GET", "/api/v1/versions")
    assert status == 200 and body["versions"][broken["id"]].get("error") != "internal", "the change signal names it a refusal, not a fault of the service"


def test_a_locked_store_is_busy_and_comes_back(five, monkeypatch):
    monkeypatch.setattr(ops_core.context(five.projects[2]["path"])["store"], "BUSY_TIMEOUT_SECONDS", 0.05)
    holder = sqlite3.connect(str(store_of(five)), isolation_level=None)
    holder.execute("BEGIN IMMEDIATE")
    try:
        broken = listed(five)[BROKEN]
        assert (broken["problem"], broken["message"]) == ("busy", shell_kit.UNREAD["busy"])
    finally:
        holder.execute("ROLLBACK")
        holder.close()
    back = listed(five)[BROKEN]
    assert back["config"]["accepted"] and "problem" not in back and "message" not in back


def test_a_project_that_was_read_again_and_then_fails_again_is_said_again(five):
    config = config_of(five)
    whole = config.read_bytes()
    for damaged in (b"{", whole, b"{"):
        config.write_bytes(damaged)
        listed(five)
    assert len([line for line in five.lines if "cannot be read" in line]) == 2


def test_the_change_signal_answers_for_the_others_when_one_project_fails_in_a_way_nobody_expected(five, monkeypatch):
    real, broken = ops_reads.version, [True]

    def version(path):
        if broken[0] and path == five.projects[2]["path"]:
            raise RuntimeError(PLANT)
        return real(path)

    def asked():
        status, _, body = call(five, "GET", "/api/v1/versions")
        assert status == 200 and PLANT not in json.dumps(body) + "".join(five.lines)
        return {p["name"]: body["versions"][p["id"]] for p in five.projects}

    def said():
        return [line for line in five.lines if "change signal" in line]

    monkeypatch.setattr(ops, "version", version)
    found = asked()
    assert found[BROKEN] == {"error": "internal"} and all("version" in found[n] for n in NAMES if n != BROKEN)
    listed(five)      # a list that reads the project takes back nothing the change signal said
    asked()
    assert len(said()) == 1 and five.projects[2]["id"] in said()[0] and "RuntimeError at " in said()[0] and str(five.tmp) not in said()[0]
    for now in (False, True):
        broken[0] = now
        asked()
    assert len(said()) == 2, "said again after it answered"


def raising(error):
    def fail(*a, **k):
        raise error
    return fail


@pytest.mark.parametrize("module, name, error", ((ops_reads, "settings", KeyError), (ops, "status", KeyError), (ops, "status", ValueError)))
def test_a_fault_of_the_platform_is_not_said_as_damaged_work(five, monkeypatch, module, name, error):
    monkeypatch.setattr(module, name, raising(error(PLANT)))
    broken = listed(five)[BROKEN]
    assert (broken["problem"], broken["message"], broken["config"]) == ("fault", shell_kit.UNREAD["fault"], {"accepted": False})
    assert PLANT not in json.dumps(broken) + "".join(five.lines)


def test_a_store_that_no_provider_serves_is_a_fault_of_the_platform(five, monkeypatch):
    resolve = ops_core._load("workbench_provider_resolve", os.path.join(ops_core.ROOT, "providers", "resolve.py"))
    monkeypatch.setattr(resolve, "resolve", raising(resolve.Unresolved(PLANT)))
    found = listed(five)
    assert {entry["problem"] for entry in found.values()} == {"fault"}


def test_only_a_lock_is_busy_whatever_a_name_holds(five, monkeypatch):
    monkeypatch.setattr(ops, "status", raising(sqlite3.OperationalError("no such column: locked")))
    assert listed(five)[BROKEN]["problem"] == "store"


def test_settings_that_wait_to_be_accepted_are_no_problem_and_keep_the_command(five):
    with config_of(five).open("ab") as file:
        file.write(b" ")
    entry = listed(five)[BROKEN]
    assert entry["config"]["accepted"] is False and entry["config"]["sha256"] and "problem" not in entry
    assert entry["config"]["sha256"] in entry["message"] and entry["permissions"] is None


def test_settings_corrected_and_not_yet_accepted_after_a_mark_show_the_command(five):
    config = config_of(five)
    whole = config.read_bytes()
    config.write_bytes(b"{")
    assert listed(five)[BROKEN]["problem"] == "settings"
    config.write_bytes(whole + b" ")
    entry = listed(five)[BROKEN]
    assert "problem" not in entry and entry["config"]["sha256"] in entry["message"] and "accept-config" in entry["message"]


def test_settings_that_break_between_the_two_reads_of_the_list_are_said_of_the_settings(five, monkeypatch):
    real = ops.status

    def status(path):
        if path == five.projects[2]["path"]:
            config_of(five).write_bytes(b"{")
        return real(path)

    monkeypatch.setattr(ops, "status", status)
    broken = listed(five)[BROKEN]
    assert (broken["problem"], broken["message"], broken["config"]) == ("settings", shell_kit.UNREAD["settings"], {"accepted": False})


def test_the_list_reads_each_projects_settings_once_with_its_state_and_keeps_no_answer(five, monkeypatch):
    seen = []
    real = ops_reads.settings
    monkeypatch.setattr(ops_reads, "settings", lambda path: seen.append(path) or real(path))
    monkeypatch.setattr(ops, "config", lambda path: pytest.fail("the list read the router's bands"))
    listed(five)
    listed(five)
    assert sorted(seen) == sorted([p["path"] for p in five.projects] * 2)
    assert not [e for e in listed(five).values() if "problem" in e] and not five.lines      # `config` above fails in a reader's thread: it shows here


def test_the_plain_sentences_say_no_path_no_command_and_no_word_of_the_code():
    assert shell_kit.UNREAD["store"] == "The saved work of this project cannot be read. Work in it may not start until this is fixed."      # part of the damage lets work go on
    for sentence in shell_kit.UNREAD.values():
        assert not any(word in sentence.lower() for word in ("/", "`", "sqlite", "store", "json", "configuration", "error", "computer"))


# --- part B: the light read of the settings ---------------------------------------------------------------------------------------------------------


def test_the_light_read_of_the_settings_says_what_config_says_of_them_and_asks_nothing_about_the_models(five, monkeypatch):
    path = five.projects[2]["path"]
    monkeypatch.setattr(plan, "resolve_pack", lambda pack, root: [])      # `config` reads the packs for its bands, in a program of its own
    full = ops.config(path)
    monkeypatch.setattr(ops_models, "router_entry", lambda *a, **k: pytest.fail("the router's bands were read"))
    assert ops_reads.settings(path) == {"sha256": full["sha256"], "accepted": True, "channels": full["channels"]}
    with (Path(path) / "docs" / "workbench" / "runtime.json").open("ab") as file:
        file.write(b" ")
    again = ops_reads.settings(path)
    assert again["accepted"] is False and again["sha256"] != full["sha256"], "read now, an unaccepted file included"
