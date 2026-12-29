"""Tests of the limit of a team request in the settings (issue #1032, package 1): the key `team_limit` of runtime/project_config.py and its widening
(runtime/policy_widening.py, `accept-config`). The key is read, checked and accepted; no request starts by it yet. Offline, invented names.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_team_limit_config.py
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

import standin_tree as st

lab = st.load("lab")
ops = st.load("ops")
ops_core = st.load("ops_core")
policy_widening = st.load("policy_widening")
project_config = st.load("project_config")

LIMIT = {"agents": ["marketing"], "skills": ["demo-asks"], "max_usd_per_request": 10}
AGENTS = {name: {"pack": name, "enabled": True, "mode": "supervised"} for name in ("marketing", "brand")}


@pytest.fixture
def world(tmp_path, monkeypatch):
    monkeypatch.setenv("WB_LOCAL_EVIDENCE_DIR", str(tmp_path / "evidence"))
    built = st.build(tmp_path, monkeypatch, lab)
    monkeypatch.setattr(ops_core, "ROOT", str(built["tree"]))
    return str(built["project"])


def write(project, limit=None, **keys):
    """The project's file with two area agents and, when `limit` is given, the key team_limit (else without it)."""
    path = Path(project_config.path(project))
    raw = {k: v for k, v in json.loads(path.read_text(encoding="utf-8")).items() if k != "team_limit"}
    raw.update(area_agents=AGENTS, **keys)
    if limit is not None:
        raw["team_limit"] = limit
    path.write_text(json.dumps(raw), encoding="utf-8")
    return project


def items(project):
    return [f"{i['place']}:{i['group']}" for i in ops.config(project)["widening"]]


def accept(project):
    shown = ops.config(project)
    return ops.accept_config(project, shown["sha256"], widen=shown["widening_sha256"])


def plain_accept(project):
    return ops.accept_config(project, ops.config(project)["sha256"])


def record(project):
    ctx = ops_core.context(project, check_config=False)
    return ops_core._stored(ctx, ctx["store"].cursor_get, policy_widening.TEAM_LIMIT)


# --- the key


def test_no_key_is_no_limit_and_nothing_to_widen(world):
    assert project_config.load(write(world))["team_limit"] is None
    accept(world)
    assert items(world) == []


def test_a_limit_is_read_as_written_with_a_repeated_name_once(world):
    limit = {"agents": ["brand", "marketing", "brand"], "skills": ["demo-writes", "demo-asks"], "max_usd_per_request": 0.05}
    assert project_config.load(write(world, limit))["team_limit"] == {
        "agents": ["brand", "marketing"], "skills": ["demo-writes", "demo-asks"], "max_usd_per_request": 0.05}
    assert project_config.load(write(world, {**limit, "max_usd_per_request": 100}))["team_limit"]["max_usd_per_request"] == 100


@pytest.mark.parametrize("limit,said", [
    ([], "must be an object"),
    ("all", "must be an object"),
    ({}, "needs the keys"),
    ({k: v for k, v in LIMIT.items() if k != "agents"}, "needs the keys"),
    ({k: v for k, v in LIMIT.items() if k != "skills"}, "needs the keys"),
    ({k: v for k, v in LIMIT.items() if k != "max_usd_per_request"}, "needs the keys"),
    ({**LIMIT, "max_usd": 1}, "unknown key 'max_usd'"),
    ({**LIMIT, "agents": []}, "agents must be a list"),
    ({**LIMIT, "agents": "marketing"}, "agents must be a list"),
    ({**LIMIT, "agents": [1]}, "agents must be a list"),
    ({**LIMIT, "agents": ["sales"]}, "'sales' is not an agent of area_agents"),
    ({**LIMIT, "skills": []}, "skills must be a list"),
    ({**LIMIT, "skills": "demo-asks"}, "skills must be a list"),
    ({**LIMIT, "skills": ["all"]}, "'all' is not a skill of the workbench"),
    ({**LIMIT, "skills": ["*"]}, "is not a skill of the workbench"),
    ({**LIMIT, "skills": ["demo-nothing"]}, "'demo-nothing' is not a skill of the workbench"),
    ({**LIMIT, "skills": ["../skills/demo-asks"]}, "is not a skill of the workbench"),
    ({**LIMIT, "max_usd_per_request": 0.04}, "a number from 0.05 to 100"),
    ({**LIMIT, "max_usd_per_request": 100.01}, "a number from 0.05 to 100"),
    ({**LIMIT, "max_usd_per_request": 0}, "a number from 0.05 to 100"),
    ({**LIMIT, "max_usd_per_request": "10"}, "a number from 0.05 to 100"),
    ({**LIMIT, "max_usd_per_request": True}, "a number from 0.05 to 100"),
    ({**LIMIT, "max_usd_per_request": float("nan")}, "a number from 0.05 to 100"),
])
def test_a_bad_value_refuses_the_file(world, limit, said):
    with pytest.raises(project_config.ConfigError) as why:
        project_config.load(write(world, limit))
    assert "runtime.json team_limit" in str(why.value) and said in str(why.value)


def test_an_imported_skill_is_refused_by_name(world, tmp_path):
    imported = {"home": str(tmp_path / "imported"), "skills": {"outside-skill": {}}}
    with pytest.raises(project_config.ConfigError, match="outside-skill is an imported skill"):
        project_config.load(write(world, {**LIMIT, "skills": ["outside-skill"]}, imported_skills=imported))


# --- the widening


def test_a_new_limit_stops_without_the_hash_of_what_it_widens(world):
    write(world)
    accept(world)
    write(world, LIMIT)
    assert items(world) == ["settings:team_limit=agents:marketing;skills:demo-asks;max_usd=10"]
    with pytest.raises(ops.OpsError) as why:
        plain_accept(world)
    assert ("a request starts without waiting for you when it uses only marketing and demo-asks, and can use up to 10 dollars. "
            "Publishing, sending, deleting and paying still ask for your approval") in str(why.value)
    assert ops.config(world)["accepted"] is False
    accept(world)
    assert ops.config(world)["accepted"] is True and items(world) == []


@pytest.mark.parametrize("more", [{"agents": ["marketing", "brand"]}, {"skills": ["demo-asks", "demo-writes"]}, {"max_usd_per_request": 10.5}])
def test_one_more_agent_one_more_skill_or_a_higher_amount_stops_too(world, more):
    write(world, LIMIT)
    accept(world)
    write(world, {**LIMIT, **more})
    assert len(items(world)) == 1
    with pytest.raises(ops.OpsError):
        plain_accept(world)
    accept(world)
    assert items(world) == []


def test_another_agent_in_the_place_of_one_is_a_widening(world):
    write(world, LIMIT)
    accept(world)
    write(world, {**LIMIT, "agents": ["brand"]})
    assert len(items(world)) == 1


@pytest.mark.parametrize("less", [{"agents": ["brand"]}, {"skills": ["demo-asks"]}, {"max_usd_per_request": 2.5}, {}, None])
def test_less_of_anything_or_no_key_needs_no_second_hash(world, less):
    big = {"agents": ["marketing", "brand"], "skills": ["demo-asks", "demo-writes"], "max_usd_per_request": 10}
    write(world, big)
    accept(world)
    write(world, None if less is None else {**big, **less})
    assert items(world) == []
    plain_accept(world)
    assert ops.config(world)["accepted"] is True


def test_a_limit_taken_out_and_written_again_is_shown_again(world):
    write(world, LIMIT)
    accept(world)
    write(world)
    plain_accept(world)
    write(world, LIMIT)
    assert len(items(world)) == 1


def test_a_project_accepted_before_the_record_existed_is_shown_the_limit():
    cfg = {"team_limit": {"agents": ["marketing"], "skills": ["demo-asks"], "max_usd_per_request": 1}}
    for nothing in (None, "", "not json", '{"v":2,"limit":null}', '{"v":1,"limit":{"agents":1}}'):
        assert [i["place"] for i in policy_widening.team_limit_widening(nothing, cfg)] == ["settings"], nothing
    assert policy_widening.team_limit_widening(policy_widening.dump_team_limit(cfg, "key"), cfg, "key") == []


def test_the_record_of_a_very_long_limit_fits_a_cursor():
    cfg = {"team_limit": {"agents": [f"agent-{n:02d}" for n in range(20)], "skills": [f"a-skill-with-a-long-name-{n:03d}" for n in range(150)],
                          "max_usd_per_request": 100}}
    assert len(policy_widening.dump_team_limit(cfg, "key").encode("utf-8")) <= 4096


def test_the_refusal_of_a_later_change_carries_the_hash_accept_config_takes(world):
    write(world, LIMIT)
    accept(world)
    write(world, LIMIT, text_limit=12000)          # another widening: the limit already accepted is not listed again
    shown = ops.config(world)["widening_sha256"]
    with pytest.raises(ops_core.NotAccepted) as why:
        ops_core.context(world)
    assert shown in str(why.value) and "a request starts without waiting" not in str(why.value)


# --- who records


def test_a_mode_set_and_accepted_never_records_a_limit_nobody_was_shown(world):
    write(world)
    accept(world)
    write(world, LIMIT)
    ctx = ops_core.context(world, check_config=False)          # the file is the accepted one and its limit was never listed
    ops_core._stored(ctx, ctx["store"].cursor_set, project_config.ACCEPTED, ctx["cfg"]["sha256"])
    before = record(world)
    ops.set_mode(world, "marketing", "milestones", accept=True, channel="terminal")
    assert ops.config(world)["accepted"] is True
    assert record(world) == before and len(items(world)) == 1
