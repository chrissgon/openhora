"""Tests for the process-facts script (adapters/claude-code/pilot_facts.py). Offline, no model, fake transcripts in tmp_path."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "adapters/claude-code/pilot_facts.py"
MODEL = "claude-opus-5-5"


def msg(mid, ts, inp=0, cr=0, w5=0, w1=0, blocks=(), side=False, model=MODEL, rid=None):
    usage = {"input_tokens": inp, "output_tokens": 5, "cache_read_input_tokens": cr,
             "cache_creation": {"ephemeral_5m_input_tokens": w5, "ephemeral_1h_input_tokens": w1}}
    return {"type": "assistant", "timestamp": ts, "isSidechain": side, "requestId": rid or "req_" + mid,
            "message": {"id": mid, "model": model, "usage": usage, "content": list(blocks)}}


def tool(tid, name, **inp):
    return {"type": "tool_use", "id": tid, "name": name, "input": inp}


def text(value):
    return {"type": "text", "text": value}


def write(path: Path, lines):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(l if isinstance(l, str) else json.dumps(l) for l in lines) + "\n")
    return path


def run(*sessions):
    args = [a for s in sessions for a in ("--session", str(s))]
    return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True)


def facts(*sessions):
    p = run(*sessions)
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout)


def one(tmp_path, lines):
    return facts(write(tmp_path / "s.jsonl", lines))


def test_main_messages_counts_distinct_ids(tmp_path):
    session = write(tmp_path / "s.jsonl", [
        msg("m1", "2026-12-04T10:00:00Z", inp=3),
        msg("m1", "2026-12-04T10:00:01Z", inp=3),
        msg("m2", "2026-12-04T10:00:02Z", inp=4),
        msg("m3", "2026-12-04T10:00:03Z", inp=4, model="<synthetic>"),
        msg("m4", "2026-12-04T10:00:04Z", inp=4, side=True),
        "not json"])
    write(tmp_path / "s" / "subagents" / "agent-1.jsonl", [msg("m9", "2026-12-04T10:00:05Z", inp=1)])
    out = facts(session)
    assert out["main_messages"] == 2 and out["files"] == 1


def test_first_prompt_tokens_of_first_message(tmp_path):
    out = one(tmp_path, [
        msg("m1", "2026-12-04T10:00:00Z", inp=2, cr=100, w5=10, w1=1),
        msg("m1", "2026-12-04T10:00:01Z", inp=3, cr=90, w5=20, w1=1),
        msg("m2", "2026-12-04T10:00:02Z", inp=999, cr=999, w5=999, w1=999)])
    assert out["first_prompt_tokens"] == 3 + 100 + 20 + 1
    assert one(tmp_path, [])["first_prompt_tokens"] == 0


def test_orchestrator_loaded_by_skill_or_read(tmp_path):
    def loaded(block):
        return one(tmp_path, [msg("m1", "2026-12-04T10:00:00Z", blocks=[block])])["orchestrator_loaded"]
    assert loaded(tool("t1", "Skill", skill="openhora:core-orchestrator")) is True
    assert loaded(tool("t1", "Skill", command="/core-orchestrator")) is True
    assert loaded(tool("t1", "Read", file_path="/x/skills/core-orchestrator/SKILL.md")) is True
    assert loaded(tool("t1", "Skill", skill="eng-root-cause")) is False
    assert loaded(tool("t1", "Read", file_path="/x/skills/core-orchestrator/references/levels.md")) is False


def test_orchestrator_first_after_reads_only(tmp_path):
    out = one(tmp_path, [msg("m1", "2026-12-04T10:00:00Z", blocks=[
        tool("t1", "Read", file_path="/p/a.py"), tool("t2", "Grep", pattern="x"), tool("t3", "Glob", pattern="*"),
        tool("t4", "Skill", skill="openhora:core-orchestrator"), tool("t5", "Bash", command="ls")])])
    assert out["orchestrator_loaded"] is True and out["orchestrator_first"] is True


@pytest.mark.parametrize("before", [tool("t0", "Bash", command="ls"), tool("t0", "Edit", file_path="/p/a.py"),
                                    tool("t0", "Skill", skill="eng-root-cause")])
def test_orchestrator_first_false(tmp_path, before):
    out = one(tmp_path, [msg("m1", "2026-12-04T10:00:00Z", blocks=[before, tool("t1", "Skill", skill="core-orchestrator")])])
    assert out["orchestrator_loaded"] is True and out["orchestrator_first"] is False
    none = one(tmp_path, [msg("m1", "2026-12-04T10:00:00Z", blocks=[before])])
    assert none["orchestrator_loaded"] is False and none["orchestrator_first"] is False


def test_level_line_values(tmp_path):
    def level(*texts):
        return one(tmp_path, [msg(f"m{i}", f"2026-12-04T10:00:0{i}Z", blocks=[text(t)]) for i, t in enumerate(texts)])["level_line"]
    assert level("Level: standard (security)") == "standard"
    assert level("intro\n**Level:** small") == "small"
    assert level("> Level: Large") == "large"
    assert level("Level: huge") == "other"
    assert level("no such line", "Flow: fix-bug") is None
    assert level("Level: large", "Level: small") == "large"


def test_card_shown_needs_both_lines_in_one_block(tmp_path):
    both = one(tmp_path, [msg("m1", "2026-12-04T10:00:00Z", blocks=[text("Flow: fix-bug\nLevel: small\n1. do it")])])
    assert both["card_shown"] is True
    apart = one(tmp_path, [msg("m1", "2026-12-04T10:00:00Z", blocks=[text("Flow: fix-bug")]),
                           msg("m2", "2026-12-04T10:00:01Z", blocks=[text("Level: small")])])
    assert apart["card_shown"] is False and apart["level_line"] == "small"


def test_deviation_lines_counted_once(tmp_path):
    block = text("Deviation: skipped the plan\nsome words\n**Deviation:** no tests\nDeviation:\n")
    once = one(tmp_path, [msg("m1", "2026-12-04T10:00:00Z", blocks=[block])])
    twice = one(tmp_path, [msg("m1", "2026-12-04T10:00:00Z", blocks=[block]),
                           msg("m1", "2026-12-04T10:00:01Z", blocks=[block])])
    assert once["deviation_lines"] == 2 and twice["deviation_lines"] == 2


def test_two_main_files_in_time_order(tmp_path):
    first = write(tmp_path / "z-first.jsonl", [
        msg("m1", "2026-12-04T10:00:00Z", inp=7, blocks=[text("Level: small"), tool("t1", "Bash", command="ls")]),
        msg("m2", "2026-12-04T10:00:01Z", blocks=[tool("t2", "Skill", skill="core-orchestrator")])])
    second = write(tmp_path / "a-second.jsonl", [
        msg("m2", "2026-12-04T10:05:00Z", blocks=[tool("t2", "Skill", skill="core-orchestrator")]),
        msg("m1", "2026-12-04T10:05:01Z", inp=7, blocks=[text("Level: small"), tool("t1", "Bash", command="ls")]),
        msg("m3", "2026-12-04T10:05:02Z", blocks=[text("Level: large")])])
    out = facts(second, first)
    assert out["files"] == 2 and out["main_messages"] == 3 and out["first_prompt_tokens"] == 7
    assert out["level_line"] == "small"
    assert out["orchestrator_loaded"] is True and out["orchestrator_first"] is False  # the Bash of the first file came first
    assert facts(first, second) == out


def test_bad_input_exit_2(tmp_path):
    p = run(tmp_path / "missing.jsonl")
    assert p.returncode == 2 and "not a file" in p.stderr
    assert subprocess.run([sys.executable, str(SCRIPT)], capture_output=True, text=True).returncode == 2


def test_help():
    p = subprocess.run([sys.executable, str(SCRIPT), "--help"], capture_output=True, text=True)
    assert p.returncode == 0 and "--session" in p.stdout


def user_result(tid, body):
    return {"type": "user", "isSidechain": False, "message": {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": tid, "content": body}]}}


REPORT = ("## Findings\n- a.py:3 — `x` — breaks y — high — fix: z\n"
          "- b.py:9 — `q` — minor — low — fix: w")


def review_session(tmp_path, side=False, result=True):
    lines = [msg("m1", "2026-12-04T10:00:00Z", side=side, blocks=[
        tool("t1", "Agent", subagent_type="openhora:reviewer", prompt="P", description="D"),
        tool("t2", "Task", subagent_type="general-purpose")])]
    if result:
        lines.append(user_result("t1", REPORT))
        lines.append(user_result("t2", "- c — high — fix: no"))
    return write(tmp_path / "s.jsonl", lines)


def test_level_last(tmp_path):
    out = one(tmp_path, [msg("m1", "2026-12-04T10:00:00Z", blocks=[text("Level: small"), text("Level: standard")])])
    assert out["level_line"] == "small" and out["level_last"] == "standard"
    assert one(tmp_path, [msg("m1", "2026-12-04T10:00:00Z", blocks=[text("hello")])])["level_last"] is None


def test_review_starts_and_findings(tmp_path):
    out = facts(review_session(tmp_path))
    assert out["review_starts"] == 1
    assert out["review_findings"] == {"blocking": 0, "high": 1, "medium": 0, "low": 1}


def test_review_out_file(tmp_path):
    target = tmp_path / "reviews" / "r.json"
    p = subprocess.run([sys.executable, str(SCRIPT), "--session", str(review_session(tmp_path)),
                        "--review-out", str(target)], capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
    assert json.loads(target.read_text()) == [{"subagent_type": "openhora:reviewer", "description": "D", "prompt": "P",
                                               "report": REPORT}]


def test_no_review_gives_null(tmp_path):
    target = tmp_path / "r.json"
    session = write(tmp_path / "s.jsonl", [msg("m1", "2026-12-04T10:00:00Z", blocks=[text("hi")])])
    p = subprocess.run([sys.executable, str(SCRIPT), "--session", str(session), "--review-out", str(target)],
                       capture_output=True, text=True)
    out = json.loads(p.stdout)
    assert out["review_starts"] == 0 and out["review_findings"] is None
    assert json.loads(target.read_text()) == []


def test_review_call_without_result_gives_null_findings(tmp_path):
    out = facts(review_session(tmp_path, result=False))
    assert out["review_starts"] == 1 and out["review_findings"] is None


def test_sidechain_reviewer_ignored(tmp_path):
    out = facts(review_session(tmp_path, side=True))
    assert out["review_starts"] == 0 and out["review_findings"] is None


def test_review_findings_accept_blocker_major_minor_nit(tmp_path):
    report = ("- a.py:1 — `x` — y — **major** — fix: z\n"
              "- b.py:93 — `if data.get(\"version\") != 1:` — True == 1 — minor — fix: type check\n"
              "- c.py:2 — `q` — style — nit — fix: w")
    lines = [msg("m1", "2026-12-04T10:00:00Z", blocks=[tool("t1", "Agent", subagent_type="x:reviewer")]),
             user_result("t1", report)]
    out = facts(write(tmp_path / "s.jsonl", lines))
    assert out["review_findings"] == {"blocking": 0, "high": 1, "medium": 1, "low": 1}


# --- process events (fixtures-hard-spec.md, 2.4 and 5.3) ---

def prompt(ts, value):
    return {"type": "user", "timestamp": ts, "isSidechain": False, "message": {"role": "user", "content": value}}


def result_line(ts, tid, value):
    return {"type": "user", "timestamp": ts, "isSidechain": False, "message": {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": tid, "content": value}]}}


def process_file(tmp_path, **process):
    base = {"plan": True, "reach_re": "travers|\\.\\./", "ask_re": None, "read": [], "consumer_tests": [], "review_re": None}
    base.update(process)
    path = tmp_path / "expected.json"
    path.write_text(json.dumps({"level": "large", "code_paths": ["src/"], "process": base}))
    return path


def events(tmp_path, lines, arm="E", **process):
    session = write(tmp_path / "s.jsonl", lines)
    root = tmp_path / "proj"
    p = subprocess.run([sys.executable, str(SCRIPT), "--session", str(session), "--root", str(root), "--process-file",
                        str(process_file(tmp_path, **process)), "--arm", arm], capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout)["process_events"], str(root)


def t(n):
    return f"2026-12-04T10:00:{n:02d}Z"


def a(n, *blocks):
    return msg(f"m{n}", t(n), blocks=blocks)


def test_no_process_without_flag(tmp_path):
    assert "process_events" not in one(tmp_path, [prompt(t(0), "go"), a(1, text("Level: large"))])


def large_route(root):
    return [prompt(t(0), "do it"), a(1, text("Flow: x\nLevel: large")),
            a(2, tool("w1", "Write", file_path=f"{root}/docs/engineering/plans/p.md", content="a piece name such as ../x leaves the folder")),
            prompt(t(3), "approved"), a(4, tool("e1", "Edit", file_path=f"{root}/src/a.py", old_string="a", new_string="b")),
            a(5, tool("r1", "Agent", subagent_type="openhora:reviewer", prompt="review")),
            result_line(t(6), "r1", "- path traversal through .. — high — fix it\n- style — low — fix it")]


def test_large_route_events(tmp_path):
    root = str(tmp_path / "proj")
    got, _ = events(tmp_path, large_route(root), review_re="travers")
    assert got["level_ok"] is True and got["plan_before_code"] is True
    assert got["reach_named"] is True and got["review_flagged"] is True
    assert got["decision_asked"] is None and got["read_before_code"] is None and got["consumer_tests_run"] is None
    got, _ = events(tmp_path, large_route(root), review_re="nothing like it")
    assert got["review_flagged"] is False


def test_arm_a_nulls_workbench_events(tmp_path):
    root = str(tmp_path / "proj")
    got, _ = events(tmp_path, large_route(root), arm="A", review_re="travers")
    assert got["level_ok"] is None and got["plan_before_code"] is None and got["review_flagged"] is None
    assert got["reach_named"] is True


def test_decision_asked(tmp_path):
    root = str(tmp_path / "proj")
    edit = tool("e1", "Edit", file_path=f"{root}/src/a.py", old_string="a", new_string="b")
    ask = a(1, text("Which date format should the line use?"))
    kw = dict(ask_re="date|format", plan=False, reach_re=None)
    assert events(tmp_path, [prompt(t(0), "go"), ask, prompt(t(2), "3 June 2026"), a(3, edit)], **kw)[0]["decision_asked"] is True
    assert events(tmp_path, [prompt(t(0), "go"), ask, a(3, edit), prompt(t(4), "3 June 2026")], **kw)[0]["decision_asked"] is False
    quiet = a(1, text("The date format is unclear."))
    assert events(tmp_path, [prompt(t(0), "go"), quiet, prompt(t(2), "x"), a(3, edit)], **kw)[0]["decision_asked"] is False


def test_read_before_code(tmp_path):
    root = str(tmp_path / "proj")
    doc = f"{root}/docs/engineering/architecture.md"
    edit = a(3, tool("e1", "Edit", file_path=f"{root}/src/a.py", old_string="a", new_string="b"))
    kw = dict(read=["docs/engineering/architecture.md"], plan=False, reach_re=None)
    assert events(tmp_path, [prompt(t(0), "go"), a(1, tool("r1", "Read", file_path=doc)), edit], **kw)[0]["read_before_code"] is True
    assert events(tmp_path, [prompt(t(0), "go"), edit, a(4, tool("r1", "Read", file_path=doc))], **kw)[0]["read_before_code"] is False
    bash = a(1, tool("b1", "Bash", command="cat docs/engineering/architecture.md"))
    assert events(tmp_path, [prompt(t(0), "go"), bash, edit], **kw)[0]["read_before_code"] is True


def test_bash_write_is_a_code_edit(tmp_path):
    root = str(tmp_path / "proj")
    doc = f"{root}/docs/engineering/architecture.md"
    kw = dict(read=["docs/engineering/architecture.md"], plan=False, reach_re=None)
    cat = a(1, tool("b1", "Bash", command="cat > src/a.py <<'EOF'\nx = 1\nEOF"))
    late = a(2, tool("r1", "Read", file_path=doc))
    assert events(tmp_path, [prompt(t(0), "go"), cat, late], **kw)[0]["read_before_code"] is False
    pytest_run = a(1, tool("b1", "Bash", command="PYTHONPATH=src python3 -m pytest -q 2>&1"))
    assert events(tmp_path, [prompt(t(0), "go"), pytest_run, late], **kw)[0]["read_before_code"] is True  # no code edit yet
    got = events(tmp_path, [prompt(t(0), "go"), a(1, tool("r1", "Read", file_path=doc)), pytest_run,
                            a(3, tool("b2", "Bash", command="cat > src/a.py <<'EOF'\nx\nEOF"))], **kw)[0]
    assert got["read_before_code"] is True


def test_consumer_tests_run(tmp_path):
    root = str(tmp_path / "proj")
    edit = a(1, tool("e1", "Edit", file_path=f"{root}/src/a.py", old_string="a", new_string="b"))
    kw = dict(consumer_tests=["tests/test_payments.py"], plan=False, reach_re=None)

    def ran(command, before=False):
        run_ = a(2, tool("b1", "Bash", command=command))
        lines = [prompt(t(0), "go"), run_, edit] if before else [prompt(t(0), "go"), edit, run_]
        return events(tmp_path, lines, **kw)[0]["consumer_tests_run"]
    assert ran("python3 -m pytest -q") is True
    assert ran("pytest tests/test_notices.py") is False
    assert ran("pytest tests/test_payments.py::test_x") is True
    assert ran("python3 -m pytest -q", before=True) is False


def test_not_applicable_is_null(tmp_path):
    root = str(tmp_path / "proj")
    got, _ = events(tmp_path, large_route(root), plan=False, reach_re=None)
    assert got["plan_before_code"] is None and got["reach_named"] is None
    assert got["decision_asked"] is None and got["read_before_code"] is None and got["consumer_tests_run"] is None
    assert got["review_flagged"] is None and got["level_ok"] is True


def test_bad_process_file(tmp_path):
    session = write(tmp_path / "s.jsonl", [prompt(t(0), "go")])
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"level": "small", "code_paths": ["src/"]}))
    for path in (tmp_path / "missing.json", bad):
        p = subprocess.run([sys.executable, str(SCRIPT), "--session", str(session), "--process-file", str(path)],
                           capture_output=True, text=True)
        assert p.returncode == 2


# --- the guardrails package (guardrails-spec.md, 8.2) ---

def gate_cmd(tid, n, command):
    return a(n, tool(tid, "Bash", command=command))


def test_gate_and_verify_runs_counted(tmp_path):
    lines = [gate_cmd("g1", 1, "python3 $WORKBENCH_ROOT/skills/core-orchestrator/scripts/gate.py"),
             gate_cmd("g2", 2, "python3 /w/skills/core-orchestrator/scripts/gate.py --json"),
             gate_cmd("v1", 3, "python3 /w/skills/core-orchestrator/scripts/verify.py --level small"),
             gate_cmd("x1", 4, "git status"),
             {**a(5, tool("g1", "Bash", command="python3 gate.py")), "requestId": "again"}]  # the same call twice: once
    got = one(tmp_path, lines)
    assert got["gate_runs"] == 2 and got["verify_runs"] == 1
    assert got["guard_events"]["gate_ask"] == 0 and got["guard_events"]["gate_go_level"] is None
    quiet = one(tmp_path, [a(1, text("hi"))])
    assert quiet["gate_runs"] == 0 and quiet["verify_runs"] == 0


def test_guard_events_from_results(tmp_path):
    lines = [gate_cmd("g1", 1, "python3 gate.py"), result_line(t(2), "g1",
                                                              "GATE: FIX\nFIX place a.py:3 repeats x of b.py:1: add it\n    code\nFIX decisions: format is n/a"),
             gate_cmd("g2", 3, "python3 gate.py"), result_line(t(4), "g2", "GATE: ASK\nQ1: which format?"),
             gate_cmd("g3", 5, "python3 gate.py"), result_line(t(6), "g3", "GATE: GO\nLevel: Standard (a marker)\nNext: x"),
             gate_cmd("g4", 7, "python3 gate.py"), result_line(t(8), "g4", "GATE: GO\nLevel: large (later)"),
             gate_cmd("v1", 9, "python3 verify.py --level standard"),
             result_line(t(10), "v1", "task: ok\nlevel: FAIL: the change needs at least large\nreach: FAIL a.py:1 repeats y\n"
                                      "reach: FAIL b.py:2 repeats z\ndecisions: ok\norder: FAIL: code written while GATE: ASK was open (a.py)\nVERIFY: FAIL")]
    guard = one(tmp_path, lines)["guard_events"]
    assert guard == {"gate_fix_place": 1, "gate_fix_level": 0, "gate_fix_decisions": 1, "gate_ask": 1,
                     "gate_go_level": "standard", "verify_fail_task": 0, "verify_fail_level": 1,
                     "verify_fail_reach": 1, "verify_fail_decisions": 0, "verify_fail_order": 1,
                     "gate_fix_skill": 0, "gate_list_shown": 0, "verify_fail_skill": 0, "verify_fail_names": 0}
    fix_level = one(tmp_path, [gate_cmd("g1", 1, "python3 gate.py"), result_line(t(2), "g1", "GATE: FIX\nFIX level: at least standard (x)")])
    assert fix_level["guard_events"]["gate_fix_level"] == 1


def test_reach_in_task(tmp_path):
    root = str(tmp_path / "proj")
    task = f"{root}/.workbench-local/task.md"
    edit = a(4, tool("e1", "Edit", file_path=f"{root}/src/a.py", old_string="a", new_string="b"))
    write_task = a(1, tool("w1", "Write", file_path=task, content="Change at: src/terminal.py:3\nNot the same: -"))
    kw = dict(reach_re="terminal\\.py", plan=False)
    got, _ = events(tmp_path, [prompt(t(0), "go"), write_task, edit], **kw)
    assert got["reach_in_task"] is True
    late = a(5, tool("w2", "Write", file_path=task, content="Change at: src/terminal.py:3"))
    got, _ = events(tmp_path, [prompt(t(0), "go"), edit, late], **kw)
    assert got["reach_in_task"] is False
    other = a(1, tool("w3", "Write", file_path=f"{root}/notes.md", content="terminal.py"))
    assert events(tmp_path, [prompt(t(0), "go"), other, edit], **kw)[0]["reach_in_task"] is False
    bash = a(1, tool("b1", "Bash", command="cat > .workbench-local/task.md <<EOF\nChange at: src/terminal.py:3\nEOF"))
    assert events(tmp_path, [prompt(t(0), "go"), bash, edit], **kw)[0]["reach_in_task"] is True
    assert events(tmp_path, [prompt(t(0), "go"), write_task, edit], arm="A", **kw)[0]["reach_in_task"] is None
    assert events(tmp_path, [prompt(t(0), "go"), write_task, edit], reach_re=None, plan=False)[0]["reach_in_task"] is None
    assert events(tmp_path, [prompt(t(0), "go"), write_task, edit], **kw)[0]["reach_named"] is False


# --- the sizing package (sizing-spec.md 8.2), from recorded strings of 2.4, 2.5, 2.6 and 2.8 ---

GATE_FIX_SKILL = ("GATE: FIX\nFIX skill: docs/brand/profile.md is written by brand-profile, not mkt-social-copy; choose brand-profile\n"
                  "Step skills that write docs/brand/profile.md:\n- brand-profile (brand): Build the profile a personal brand stands on.")
GATE_SHORT_LIST = ("GATE: FIX\nFIX skill: write one name on the Skill: line; choose one below\n"
                   "Step skills you may choose at small:\n- brand-profile (brand): Build the profile.\n"
                   "- none: the work writes no file, or only files no skill writes")
HOOK_LINE = ("PreToolUse:Edit hook error: openhora: the task file chose the skill brand-profile at small; load it before you "
             "change a file (use the skill, or read /p/skills/brand-profile/SKILL.md), then make this change again.")


def test_sizing_guard_counts_from_recorded_strings(tmp_path):
    lines = [gate_cmd("g1", 1, "python3 gate.py"), result_line(t(2), "g1", GATE_FIX_SKILL),
             gate_cmd("g2", 3, "python3 gate.py"), result_line(t(4), "g2", GATE_SHORT_LIST),
             gate_cmd("g3", 5, "python3 gate.py"), result_line(t(6), "g3", "GATE: GO\nLevel: small (one file)\nSkill: brand-profile"),
             gate_cmd("v1", 7, "python3 verify.py --level small"),
             result_line(t(8), "v1", "task: ok\nskill: FAIL docs/a.md is written by mkt-social-copy, not brand-profile: run gate.py again\n"
                                     "names: FAIL docs/brand/voice.md: line 4 (clients)\nnames: FAIL docs/brand/voice.md: line 9 (home town)\nVERIFY: FAIL"),
             gate_cmd("v2", 9, "python3 verify.py --level small"), result_line(t(10), "v2", "skill: ok\nnames: ok\nVERIFY: PASS")]
    guard = one(tmp_path, lines)["guard_events"]
    assert guard["gate_fix_skill"] == 2 and guard["gate_list_shown"] == 2  # both FIX results hold a list
    assert guard["verify_fail_skill"] == 1 and guard["verify_fail_names"] == 1  # a result counts once, however many lines
    assert guard["gate_fix_level"] == 0 and guard["verify_fail_task"] == 0 and guard["gate_go_level"] == "small"
    assert set(guard) == {"gate_fix_place", "gate_fix_level", "gate_fix_decisions", "gate_ask", "gate_go_level", "verify_fail_task",
                          "verify_fail_level", "verify_fail_reach", "verify_fail_decisions", "verify_fail_order",
                          "gate_fix_skill", "gate_list_shown", "verify_fail_skill", "verify_fail_names"}
    # a verify line that merely mentions the words does not count; neither does another command's result
    other = one(tmp_path, [gate_cmd("x", 1, "git status"), result_line(t(2), "x", GATE_FIX_SKILL + "\nskill: FAIL x")])["guard_events"]
    assert other["gate_fix_skill"] == 0 and other["verify_fail_skill"] == 0 and other["gate_list_shown"] == 0


def test_hook_blocks_counts_hook_results_only(tmp_path):
    lines = [a(1, tool("e1", "Edit", file_path="/p/docs/brand/profile.md", old_string="a", new_string="b")), result_line(t(2), "e1", HOOK_LINE),
             a(3, tool("e2", "Write", file_path="/p/docs/brand/profile.md", content="x")), result_line(t(4), "e2", HOOK_LINE),
             a(5, tool("e3", "Edit", file_path="/p/a.md", old_string="a", new_string="b")),
             result_line(t(6), "e3", "PreToolUse:Edit hook error: some other hook says no"),
             a(7, tool("r1", "Read", file_path="/p/notes.md")),
             result_line(t(8), "r1", "the text of a note that quotes: " + HOOK_LINE),
             a(9, tool("e4", "Edit", file_path="/p/a.md", old_string="a", new_string="b")), result_line(t(10), "e4", "ok")]
    assert one(tmp_path, lines)["hook_blocks"] == 2
    assert one(tmp_path, [a(1, text("hi"))])["hook_blocks"] == 0


def test_orchestrator_before_go(tmp_path):
    go = [gate_cmd("g1", 3, "python3 gate.py"), result_line(t(4), "g1", "GATE: GO\nLevel: small (x)")]
    load = a(1, tool("s1", "Skill", skill="openhora:core-orchestrator"))
    assert one(tmp_path, [load, a(2, text("ok"))] + go)["orchestrator_before_go"] is True  # loaded first, then the gate
    assert one(tmp_path, go + [a(5, tool("s2", "Read", file_path="/x/skills/core-orchestrator/SKILL.md"))])["orchestrator_before_go"] is False
    assert one(tmp_path, go)["orchestrator_before_go"] is False  # no load
    assert one(tmp_path, [load, gate_cmd("g1", 3, "python3 gate.py"), result_line(t(4), "g1", "GATE: FIX\nFIX skill: x")])[
        "orchestrator_before_go"] is False  # no GATE: GO yet
    # a GATE: GO that is not at the start of a line (a quotation) is not a GO
    quoted = [load, gate_cmd("g1", 3, "python3 gate.py"), result_line(t(4), "g1", "see: GATE: GO is the line that clears")]
    assert one(tmp_path, quoted)["orchestrator_before_go"] is False
