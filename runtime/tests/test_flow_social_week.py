"""Tests of the flow file flows/social-week.json (PB23): the week's posts from the plan to their preparation, its chain and its dependencies, the
agent that owns each task, the rules of scripts/validate.py it must pass, and the week it prepares: the one after the ISO week of the day it runs,
on any day, in any zone, across a year boundary and across a daylight-saving change. Offline; the packs and the skills are the repository's own.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_flow_social_week.py
"""
from __future__ import annotations

import copy
import datetime
import importlib.util
import json
import re
import zoneinfo
from pathlib import Path

import pytest

import standin_tree as st
from test_ops_flows import web_skill, world, write_flow  # noqa: F401  (the fixture and the helper of the flows' tests)
from test_steps_gate import local_imports

flow_files = st.load("flow_files")
flow_check = st.load("flow_check")
plan = st.load("plan")
skill_meta = st.load("skill_meta")
steps = st.load("steps")
ops = st.load("ops")
ops_core = st.load("ops_core")
ROOT = str(st.REPO)
steps.load_builtin()

CHAIN = [
    ("plan", "mkt-content-plan", []),
    ("topics", "topics-card", ["plan"]),
    ("copy", "mkt-social-copy", ["topics"]),
    ("brief", "design-brief", ["copy"]),
    ("render", "design-execute", ["brief"]),
    ("attach", "attach-image", ["render"]),
    ("publish", "prepare-week", ["attach"]),
    ("decision", "design-decision", ["publish"]),
]
PASSING = ("plan", "copy", "render")
PARAMS = {"platform": "linkedin"}
BRT = datetime.timezone(datetime.timedelta(hours=-3), "BRT")


def pack(name):
    return plan.resolve_pack(name, ROOT)


def load():
    return flow_files.load("social-week", ROOT)


def bound(now, params=PARAMS):
    return flow_files.bind(load(), params, now)


def test_ac_1_the_flow_checks_clean_and_lists_the_chain_in_order(capsys):
    assert flow_files.main(["--check", "social-week"]) == 0
    assert json.loads(capsys.readouterr().out)["problems"] == {}
    flow = load()
    assert "social-week" in flow_files.names(ROOT) and flow["title"]
    assert [(t["key"], t.get("skill") or t["step"], t["depends_on"]) for t in flow["tasks"]] == CHAIN
    assert flow["params"] == {"platform": {"description": flow["params"]["platform"]["description"], "type": "text"},
                              "manual": {"description": flow["params"]["manual"]["description"], "type": "text", "default": "no"}}
    assert not [n for n, s in flow["params"].items() if s["type"] == "file"]
    assert all(t["milestone"] is False for t in flow["tasks"])


def test_the_plan_of_the_flow_puts_each_skill_with_the_content_or_the_design_agent():
    agents = {"content": pack("content"), "design": pack("design")}
    assert plan.agent_of("mkt-content-plan", agents) == "content" and plan.agent_of("mkt-social-copy", agents) == "content"
    assert plan.agent_of("design-brief", agents) == "design" and plan.agent_of("design-execute", agents) == "design"
    tasks = plan.from_flow(bound(datetime.datetime(2038, 10, 11, 8, 0, tzinfo=BRT))["flow"], ROOT, pack("content") + pack("design"))
    by_key = {t["key"]: t for t in tasks}
    assert [k for k, t in by_key.items() if t.get("draft_passes")] == list(PASSING)
    assert (by_key["plan"]["max_cost_usd"], by_key["plan"]["timeout_seconds"]) == (0.6, 900)
    assert (by_key["copy"]["max_cost_usd"], by_key["copy"]["timeout_seconds"]) == (1.5, 1800)
    assert (by_key["brief"]["max_cost_usd"], by_key["brief"]["timeout_seconds"]) == (1.2, 1500)
    assert (by_key["render"]["max_cost_usd"], by_key["render"]["timeout_seconds"]) == (1.5, 1800)
    assert "draft_passes" not in by_key["brief"] and all("max_cost_usd" not in by_key[k] for k in ("topics", "attach", "publish", "decision"))
    assert by_key["publish"]["step"] == "prepare-week" and by_key["decision"]["step"] == "design-decision"


def test_the_flow_passes_the_dependency_rule_and_the_validator():
    flow = load()
    info = {}
    for task in flow["tasks"]:
        if "skill" not in task:
            continue
        folder = st.REPO / "skills" / task["skill"]
        meta = skill_meta.declared(str(folder))
        info[task["skill"]] = {"inputs": meta["inputs"], "outputs": meta["outputs"],
                               "skill_md": (folder / "SKILL.md").read_text(encoding="utf-8")}
    assert flow_files.dependency_problems(flow, info) == []
    spec = importlib.util.spec_from_file_location("validate_under_social_week_test", st.REPO / "scripts" / "validate.py")
    validate = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(validate)
    report = validate.Report()
    skills = []
    for folder in sorted((st.REPO / "skills").iterdir()):
        if (folder / "SKILL.md").is_file():
            meta = skill_meta.declared(str(folder))
            skills.append({"name": folder.name, "where": f"skills/{folder.name}", "inputs": meta["inputs"],
                           "outputs": meta["outputs"], "updates": meta["updates"]})
    validate.check_flows(skills, report, ROOT)
    assert report.errors == []


def test_each_skill_task_names_the_file_it_writes_and_none_names_a_skill_or_a_tool():
    raw = (st.REPO / "flows" / "social-week.json").read_text(encoding="utf-8")
    assert re.search(r"/Users/|/home/(?!demo\b)|\.workbench-local", raw) is None
    terms_file = st.REPO / ".private-terms"
    if terms_file.is_file():      # git-ignored; absent on CI and on other machines, as for scripts/validate.py
        for line in terms_file.read_text(encoding="utf-8").splitlines():
            term = line.strip()
            if not term or term.startswith(("#", "!")):
                continue
            assert re.compile(term[3:] if term.startswith("re:") else re.escape(term), re.I).search(raw) is None, "a private term appears in the flow file"
    text = {t["key"]: t["text"] for t in load()["tasks"]}
    assert "docs/marketing/calendar.md" in text["plan"] and "docs/marketing/calendar.md" in text["copy"]
    assert "docs/marketing/content/<post>.md" in text["copy"]
    assert "docs/design/briefs/social-{next_week}.md" in text["brief"] and "docs/marketing/content/<post>.md" in text["brief"]
    assert "docs/design/briefs/social-{next_week}.md" in text["render"] and "docs/design/results/social-{next_week}.md" in text["render"]
    assert "docs/design/results/social-{next_week}.md" in text["decision"]
    assert "{week}" not in raw.replace("{next_week}", "")      # the flow uses {week} nowhere
    for task in json.loads(raw)["tasks"]:
        if "skill" in task:
            assert re.search(r"(?<![\w/-])" + re.escape(task["skill"]) + r"(?![\w-]|\.md)", task["text"]) is None      # no skill named
        assert re.search(r"\b(claude|anthropic|opus|sonnet|haiku|gpt|figma|cursor|codex)\b", task["text"], re.I) is None
    assert "record" not in json.dumps([t.get("args") for t in json.loads(raw)["tasks"]])      # the record form is never in a flow file (I-8)


def test_no_title_or_text_of_the_flow_speaks_of_a_chat():
    """A project may have no chat: a task's title and text, which a person or a model reads, name none."""
    flow = json.loads((st.REPO / "flows" / "social-week.json").read_text(encoding="utf-8"))
    said = [flow["title"], *(t[k] for t in flow["tasks"] for k in ("title", "text"))]
    assert [text for text in said if re.search(r"\bchat", text, re.I)] == []


def test_the_flow_leaves_the_words_on_an_image_to_the_brief():
    """A sentence of the flow is read as the person's own request and would win over the project's documents: the flow says nothing of the words."""
    text = {t["key"]: t["text"] for t in load()["tasks"]}["brief"]
    assert "own words" not in text and "the post's text" not in text and "post block" not in text
    assert "The direction is the one a decision of the person or, without one, a brand document gives for the post images, written as chosen; when none gives it, ask" in text


def test_the_flow_sets_no_text_size_of_its_own():
    text = {t["key"]: t["text"] for t in load()["tasks"]}["brief"]
    assert "A text size the project decided for its post images holds, whatever it is; a size recorded for another piece does not hold here." in text
    assert "thirtieth" not in text and re.search(r"\d\s?px", text) is None


def test_the_render_uses_the_code_prototype_unless_another_tool_was_asked_for():
    text = {t["key"]: t["text"] for t in load()["tasks"]}["render"]
    assert "with the code prototype as the tool, unless the person or the project asked for another" in text
    assert "image generator" not in text


def test_the_words_of_copy_and_publish_hold_for_a_week_published_by_hand():
    """With manual=yes no approval card opens and no post is approved."""
    flow = json.loads((st.REPO / "flows" / "social-week.json").read_text(encoding="utf-8"))
    tasks = {t["key"]: t for t in flow["tasks"]}
    assert "each post is approved" not in tasks["copy"]["text"]
    assert "by hand" in tasks["publish"]["text"] and "approval" not in tasks["publish"]["title"]


def test_i_12_a_monday_firing_prepares_the_next_week():
    got = bound(datetime.datetime(2038, 10, 11, 8, 0, tzinfo=BRT))
    tasks = {t["key"]: t for t in got["flow"]["tasks"]}
    assert tasks["topics"]["args"] == {"week": "2038-10-18", "platform": "linkedin"}
    assert tasks["attach"]["args"] == {"platform": "linkedin", "week": "2038-W42"}
    assert tasks["publish"]["args"] == {"week": "2038-W42", "platform": "linkedin", "manual": "no"}
    assert tasks["decision"]["args"] == {"week": "2038-W42"}
    for key in ("brief", "render"):
        assert "social-2038-W42" in tasks[key]["text"] and "2038-W41" not in tasks[key]["text"]
    assert "the planning date is today, 2038-10-11" in tasks["plan"]["text"] and "the start date is 2038-10-18" in tasks["plan"]["text"]
    assert "2038-W41" not in json.dumps(got["flow"]) and not flow_files.placeholders(got["flow"])
    assert got["bound"]["dates"]["week"] == "2038-W41" and got["bound"]["dates"]["next_week"] == "2038-W42"


def test_a_week_published_by_hand_is_said_with_the_parameter_manual():
    got = bound(datetime.datetime(2038, 10, 11, 8, 0, tzinfo=BRT), {**PARAMS, "manual": "yes"})
    assert {t["key"]: t for t in got["flow"]["tasks"]}["publish"]["args"]["manual"] == "yes"


@pytest.mark.parametrize("now", [datetime.datetime(2038, 10, 14, 15, 0, tzinfo=BRT), datetime.datetime(2038, 10, 17, 23, 30, tzinfo=BRT)])
def test_i_12_a_firing_by_hand_on_another_weekday_prepares_the_week_after_its_own(now):
    got = bound(now)
    tasks = {t["key"]: t for t in got["flow"]["tasks"]}
    assert tasks["topics"]["args"] == {"week": "2038-10-18", "platform": "linkedin"} and tasks["publish"]["args"]["week"] == "2038-W42"
    assert f"the planning date is today, {now.date().isoformat()}" in tasks["plan"]["text"] and "the start date is 2038-10-18" in tasks["plan"]["text"]


@pytest.mark.parametrize("day, monday, week", [
    ((2038, 12, 27), "2039-01-03", "2039-W01"), ((2026, 12, 21), "2026-12-28", "2026-W53"),
    ((2026, 12, 31), "2027-01-04", "2027-W01"), ((2027, 1, 3), "2027-01-04", "2027-W01")])
def test_i_12_a_firing_near_a_year_boundary_uses_the_iso_year(day, monday, week):
    got = bound(datetime.datetime(*day, 8, 0, tzinfo=BRT))
    tasks = {t["key"]: t for t in got["flow"]["tasks"]}
    assert tasks["topics"]["args"] == {"week": monday, "platform": "linkedin"} and tasks["attach"]["args"]["week"] == week
    assert f"social-{week}" in tasks["brief"]["text"] and f"social-{week}" in tasks["render"]["text"]
    assert f"the start date is {monday}" in tasks["plan"]["text"]


@pytest.mark.parametrize("zone, when, monday, week, name", [
    ("Europe/Berlin", (2038, 10, 31, 2, 30), "2038-11-01", "2038-W44", "CEST"),
    ("Europe/Berlin", (2038, 11, 1, 8, 0), "2038-11-08", "2038-W45", "CET"),
    ("America/New_York", (2038, 3, 15, 8, 0), "2038-03-22", "2038-W12", "EDT")])
def test_i_12_a_firing_across_a_daylight_saving_change_names_the_same_week(zone, when, monday, week, name):
    now = datetime.datetime(*when, tzinfo=zoneinfo.ZoneInfo(zone))
    got = bound(now)
    assert got["bound"]["dates"]["next_monday"] == monday and got["bound"]["dates"]["next_week"] == week
    assert got["bound"]["dates"]["zone"].startswith(name)
    assert {t["key"]: t for t in got["flow"]["tasks"]}["publish"]["args"]["week"] == week


def test_the_plan_card_names_the_prepared_week(world, monkeypatch):
    ops_flows = st.load("ops_flows")
    monkeypatch.setattr(ops_flows, "now", lambda: datetime.datetime(2038, 10, 11, 8, 0, tzinfo=BRT))
    write_flow(world, "social-week-probe", {"flow": "social-week-probe", "title": "Probe", "params": {"platform": {"description": "p"}},
                                            "tasks": [{"key": "a", "skill": "demo-writes", "title": "A on {platform}", "text": "do {next_week} from {next_monday}."}]})
    rid = ops.request(world["path"], "Prepare the week.", title="Week")["request"]
    opened = ops.route(world["path"], rid, flow="social-week-probe", params=["platform=linkedin"])["pending_id"]
    ctx = ops_core.context(world["path"])
    item = ctx["store"].pending_get(ctx["conn"], opened)
    assert "Dates: today 2038-10-11, week 2038-W41, in the time zone BRT (UTC-03:00). Next week 2038-W42, from 2038-10-18." in item["body"]
    assert item["payload"]["tasks"][0]["text"] == "do 2038-W42 from 2038-10-18."


def test_ac_5_a_scan_task_with_a_source_before_the_plan_is_a_finding_and_is_not_saved(world):
    # on the repository's own skills: the trend scan requires the web, so a source given to it is a finding
    data = json.loads((st.REPO / "flows" / "social-week.json").read_text(encoding="utf-8"))
    data["tasks"].insert(0, {"key": "scan", "skill": "mkt-trend-scan", "title": "Scan", "text": "Scan the trends on {platform}.",
                             "sources": ["weekly-notes"], "depends_on": [], "milestone": False})
    data["tasks"][1]["depends_on"] = ["scan"]
    data["flow"] = "social-week-scan"
    flow = flow_files.normalise(data, "social-week-scan", ROOT)
    found = flow_check.check(flow, ROOT)
    assert found["ok"] is False and [f["task"] for f in found["findings"]] == ["scan"] and found["findings"][0]["sources"] == ["weekly-notes"]
    clean = copy.deepcopy(data)
    clean["tasks"][0].pop("sources")
    assert flow_check.check(flow_files.normalise(clean, "social-week-scan", ROOT), ROOT)["ok"] is True
    # saved as a project flow of the stand-in world: refused, and nothing is written
    web_skill(world["tree"], "mkt-trend-scan", "docs/workbench/state.md", "docs/marketing/trends.md")
    saved = {"flow": "social-week-scan", "title": "Scan, then plan", "tasks": [
        {"key": "scan", "skill": "mkt-trend-scan", "title": "Scan", "text": "Scan.", "sources": ["weekly-notes"]},
        {"key": "plan", "skill": "demo-writes", "title": "Plan", "text": "Plan.", "depends_on": ["scan"]}]}
    write_flow(world, "social-week-scan", saved)
    before = (world["project"] / "docs" / "workbench" / "flows" / "social-week-scan.json").read_bytes()
    with pytest.raises(ops_core.OpsError, match="the flow check refuses this flow.*weekly-notes"):
        ops.flow_save(world["path"], "social-week-scan-copy", flow="social-week-scan")
    assert not (world["project"] / "docs" / "workbench" / "flows" / "social-week-scan-copy.json").exists()
    assert (world["project"] / "docs" / "workbench" / "flows" / "social-week-scan.json").read_bytes() == before


def test_ac_18_no_task_of_the_flow_reads_a_mailbox_or_a_platform_page():
    flow = load()
    for task in flow["tasks"]:
        if "step" in task:
            kind = steps.kind_of(task["step"])
            assert kind.networked is False, task["key"]
            module = st.REPO / "runtime" / f"step_{task['step'].replace('-', '_')}.py"
            names = local_imports(module)
            assert not [n for n in names if n.startswith(("mail", "mailbox"))] and not names & {"send_document", "effects"}, (task["key"], names)
        else:
            requires = skill_meta.declared(str(st.REPO / "skills" / task["skill"]))["requires"]
            assert not [r for r in requires if r.startswith(("integration:mail", "publisher:"))], (task["key"], requires)
        assert re.search(r"e-mail|email|inbox|direct message|notification", task["text"], re.I) is None, task["key"]
