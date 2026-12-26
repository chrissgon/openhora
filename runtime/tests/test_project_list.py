"""Tests of the list of projects over real stores (PAGE-SPEED, #1510): it starts no program, and a store that cannot be
opened hides no other project from the change signal. The shared stand-in tree of tests/standin_tree.py; no container, no model, no network.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_project_list.py
"""
from __future__ import annotations

import json
import shutil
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
from test_effects import tree  # noqa: E402, F401  (the stand-in tree of test_effects.py)
from test_service import PORT, TOKEN, call  # noqa: E402

NAMES = ("garden-notes", "paper-boats", "candle-shop", "blue-kites", "corner-bakery")
BROKEN = "candle-shop"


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
    monkeypatch.setattr(plan, "resolve_pack", lambda pack, root: [])      # one interpreter for each pack, kept per process until a file of the checkout changes
    monkeypatch.setattr(subprocess, "Popen", no_program)
    monkeypatch.setattr(lab, "image", no_program)
    return types.SimpleNamespace(svc=svc, projects=projects, lines=lines, tmp=tmp_path)


def listed(world) -> dict:
    status, _, body = call(world, "GET", "/api/v1/projects")
    assert status == 200, body
    return {entry["name"]: entry for entry in body["projects"]}


def store_of(world) -> Path:
    return world.tmp / f"data-{BROKEN}" / "tasks.sqlite"


# --- no program ---------------------------------------------------------------------------------------------------------------------------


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


# --- part B: the light read of the settings ---------------------------------------------------------------------------------------------------------


def test_the_light_read_of_the_settings_says_what_config_says_of_them_and_asks_nothing_about_the_models(five, monkeypatch):
    path = five.projects[2]["path"]
    full = ops.config(path)
    monkeypatch.setattr(ops_models, "router_entry", lambda *a, **k: pytest.fail("the router's bands were read"))
    assert ops_reads.settings(path) == {"sha256": full["sha256"], "accepted": True, "channels": full["channels"]}
    with (Path(path) / "docs" / "workbench" / "runtime.json").open("ab") as file:
        file.write(b" ")
    again = ops_reads.settings(path)
    assert again["accepted"] is False and again["sha256"] != full["sha256"], "read now, an unaccepted file included"
