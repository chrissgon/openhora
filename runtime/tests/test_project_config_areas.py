"""Tests of the project key areas (runtime-reads T-rr-19, REQ-29, AC-41, EDGE-37): the areas a project declares, those with no
agent included. A fixed room's key (autonomy.RESERVED_AREAS) is refused in areas and as an area_agents key; the planning agent's
key is refused in areas only (runtime-reads decision 31). Every name below is invented. Offline: the stand-in tree
(runtime/tests/standin_tree.py).

Run: uv run --with pytest==9.1.1 pytest -q runtime/tests/test_project_config_areas.py
"""
from __future__ import annotations

import json

import pytest

import standin_tree as st

lab = st.load("lab")
ops = st.load("ops")
ops_core = st.load("ops_core")
autonomy = st.load("autonomy")
plan = st.load("plan")
project_config = st.load("project_config")

ROOMS = {"reception": "the Reception", "archive": "the Archive", "control": "the control room", "break": "the break room"}


@pytest.fixture
def tree(tmp_path, monkeypatch):
    built = st.build(tmp_path, monkeypatch, lab)
    monkeypatch.setattr(ops_core, "ROOT", str(built["tree"]))
    return built


def configure(tree, **extra) -> str:
    path = str(tree["project"])
    file = project_config.path(path)
    with open(file, encoding="utf-8") as f:
        good = json.load(f)
    for key in ("areas", "area_agents"):
        good.pop(key, None)
    with open(file, "w", encoding="utf-8") as f:
        json.dump({**good, **extra}, f)
    return path


def refused(path: str) -> str:
    with pytest.raises(project_config.ConfigError) as raised:
        project_config.load(path)
    return str(raised.value)


def test_the_reserved_area_names_are_the_four_fixed_rooms_and_never_planning():
    assert autonomy.RESERVED_AREAS == ("reception", "archive", "control", "break")
    assert autonomy.ROOM_NAMES == ROOMS
    assert plan.PLANNING == project_config.PLANNING_AGENT == "planning"
    assert "planning" not in autonomy.RESERVED_AREAS


def test_areas_is_a_known_key_and_absent_means_an_empty_list(tree):
    assert "areas" in project_config.TASK_RUNTIME_KEYS and "areas" not in project_config.FIRST_RUNTIME_KEYS
    assert project_config.load(configure(tree))["areas"] == []
    assert project_config.load(configure(tree, areas=[]))["areas"] == []


def test_areas_keeps_the_files_order_with_or_without_an_agent(tree):
    path = configure(tree, areas=["marketing", "design", "x" * 64],
                     area_agents={"planning": {"pack": "default"}, "marketing": {"pack": "default"}})
    cfg = project_config.load(path)
    assert cfg["areas"] == ["marketing", "design", "x" * 64]
    assert set(cfg["area_agents"]) == {"planning", "marketing"}


@pytest.mark.parametrize("bad", ["Design", "a_b", "a--b", "-a", "a b", "", "x" * 65, 5, None, ["design"]])
def test_an_item_that_is_not_an_area_name_is_refused_naming_it(tree, bad):
    message = refused(configure(tree, areas=["marketing", bad]))
    assert message.startswith("runtime.json areas: ") and repr(bad) in message and "is not an area name" in message


@pytest.mark.parametrize("bad", ["marketing", {"marketing": {}}, 3, True])
def test_areas_that_is_not_a_list_is_refused(tree, bad):
    assert refused(configure(tree, areas=bad)) == "runtime.json areas must be a list of area names"


def test_a_name_listed_twice_is_refused(tree):
    assert refused(configure(tree, areas=["design", "marketing", "design"])) == \
        "runtime.json areas: design is listed twice; list each area once"


@pytest.mark.parametrize("room", ["reception", "archive", "control", "break"])
def test_a_fixed_rooms_key_in_areas_is_refused_naming_the_item_and_the_room(tree, room):
    assert refused(configure(tree, areas=["marketing", room])) == (
        f"runtime.json areas: {room} is the room key of {ROOMS[room]}, a fixed room of the office; give the area another name")


@pytest.mark.parametrize("room", ["reception", "archive", "control", "break"])
def test_a_fixed_rooms_key_as_an_area_agents_key_is_refused_naming_the_item_and_the_room(tree, room):
    message = refused(configure(tree, area_agents={"marketing": {"pack": "default"}, room: {"pack": "default"}}))
    assert message == (f"runtime.json area agent {room}: that name is the room key of {ROOMS[room]}, a fixed room of the "
                       "office; give the agent another name")
    with pytest.raises(ValueError, match=f"area agent {room}: that name is the room key of"):
        autonomy.agents({room: {"pack": "default"}})


def test_planning_in_areas_is_refused_naming_the_reception_and_stays_a_valid_area_agents_key(tree):
    message = refused(configure(tree, areas=["planning"], area_agents={"planning": {"pack": "default"}}))
    assert message == ("runtime.json areas: planning is the planning agent's key, whose room is the Reception; it is never "
                       "an area (keep it in area_agents only)")
    cfg = project_config.load(configure(tree, area_agents={"planning": {"pack": "default"}}))
    assert set(cfg["area_agents"]) == {"planning"} and cfg["areas"] == []


def test_the_runtimes_own_name_is_refused_in_areas(tree):
    assert refused(configure(tree, areas=["runtime"])) == \
        "runtime.json areas: runtime is the runtime's own name, the owner of step tasks; give the area another name"


def test_a_refused_file_refuses_the_projects_reads_with_the_sentence(tree):
    # AC-41: a configuration whose areas holds reception, and one whose area_agents holds the key break
    for extra, sentence in (({"areas": ["reception"]}, "reception is the room key of the Reception"),
                            ({"area_agents": {"break": {"pack": "default"}}},
                             "area agent break: that name is the room key of the break room")):
        path = configure(tree, **extra)
        for call in (lambda: ops.config(path), lambda: ops.status(path)):
            with pytest.raises(ops.OpsError) as raised:
                call()
            assert raised.value.code == 3 and sentence in str(raised.value), extra


def test_a_file_with_areas_is_accepted_through_accept_config_like_every_key(tree):
    path = configure(tree, areas=["marketing", "design"])
    digest = project_config.load(path)["sha256"]
    assert ops.accept_config(path, digest)["accepted"] == digest
    assert ops.status(path)["config"]["sha256"] == digest
