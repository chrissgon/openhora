"""Tests for the pure helpers and the setup of the EFF measurement's runner (evals/pilots/eff/run_round.py). Offline, no model call."""
from __future__ import annotations

import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
RUNNER = ROOT / "evals/pilots/eff/run_round.py"
PROTOCOL = ROOT / "evals/pilots/eff/PROTOCOL.md"


def load():
    spec = importlib.util.spec_from_file_location("eff_run_round", RUNNER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _env():
    env = dict(os.environ)
    for _k in ("CLAUDE_CONFIG_DIR", "ANTHROPIC_BASE_URL", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_API_KEY", "CLAUDE_CODE_USE_BEDROCK", "CLAUDE_CODE_USE_VERTEX"):
        env.pop(_k, None)
    return env


def _dry_run(tmp_path, arms, extra=(), env=None):
    out = tmp_path / "out"
    r = subprocess.run([sys.executable, str(RUNNER), "--arms", arms, "--fixtures", "f1", "--rounds", "1",
                        "--out", str(out), "--dry-run-setup", *extra], capture_output=True, text=True, env=env or _env())
    return r, (json.loads(r.stdout) if r.returncode == 0 else None)


def _git(path, *args):
    return subprocess.run(["git", "-C", str(path), *args], capture_output=True, text=True).stdout


def test_allowed_matches_protocol():
    text = PROTOCOL.read_text(encoding="utf-8")
    m = re.search(r'--allowedTools "([^"]+)"', text)
    assert m, "PROTOCOL.md must give the --allowedTools list"
    out = "/tmp/pilot-out"
    assert load().allowed_tools(out) == m.group(1).replace("<out>", out)


def test_allowed_has_no_dlg_only_scripts():
    mod = load()
    items = mod.allowed_tools("/tmp/pilot-out").split(",")
    assert items[:5] == ["Bash(python3 -m pytest:*)", "Bash(python -m pytest:*)", "Bash(pytest:*)",
                         "Bash(git diff:*)", "Bash(git status:*)"]
    text = ",".join(items)
    for gone in ("flow_walk.py", "check_brief.py", "pick_model.py"):
        assert gone not in text
    for kept in ("scripts/evidence.py", "eng-implement/scripts/task.py", "eng-code-review/scripts/change_scope.py"):
        assert kept in text
    assert items[-3:-1] == ["Read(/tmp/pilot-out/workbench/**)", "Read(//tmp/pilot-out/workbench/**)"]
    assert items[-1] == "Bash(python3 scripts/repro-*)" and items[-1] == mod.REPRO_RULE
    assert not any(i.startswith(("Bash(env", "Bash(printenv")) or i == "Bash(python3:*)" for i in items)
    import inspect
    assert list(inspect.signature(mod.allowed_tools).parameters) == ["out"]


def test_dry_run_setup_arm_e(tmp_path):
    r, folders = _dry_run(tmp_path, "E")
    assert r.returncode == 0, r.stderr
    work, base = Path(folders["E-f1-1"]["work"]), Path(folders["E-f1-1"]["base"])
    for p in (work, base):
        assert "<!-- workbench:start -->" in (p / "AGENTS.md").read_text(encoding="utf-8")
        assert (p / "docs/workbench/state.md").is_file()
    assert _git(work, "status", "--porcelain") == ""
    assert _git(work, "log", "--format=%s") == "baseline\n"
    assert load().tree_changes(str(work), str(base)) == []
    wb = Path(folders["workbench"])
    assert wb == tmp_path / "out" / "workbench"
    assert not any("pilots" in dirs for _, dirs, _ in os.walk(wb))
    assert (wb / "adapters/claude-code/build/default").is_dir()


def test_dry_run_setup_arm_a(tmp_path):
    r, folders = _dry_run(tmp_path, "A")
    assert r.returncode == 0, r.stderr
    work, base = Path(folders["A-f1-1"]["work"]), Path(folders["A-f1-1"]["base"])
    for p in (work, base):
        assert not (p / "docs/workbench").exists() and not (p / "AGENTS.md").exists()
    assert _git(work, "status", "--porcelain") == ""
    assert "workbench" not in folders and not (tmp_path / "out" / "workbench").exists()


def test_cells_shuffled_and_done_skipped():
    mod = load()
    args = (["A", "E"], ["f1", "f2", "f3"], [1, 2, 3], 20261204)
    first = mod.cells(*args, set())
    assert first == mod.cells(*args, set())
    assert sorted(first) == sorted((a, f, n) for a in "AE" for f in ("f1", "f2", "f3") for n in (1, 2, 3))
    assert first != sorted(first)
    assert mod.cells(*args[:3], 1, set()) != first
    done = {first[0], first[5]}
    assert mod.cells(*args, done) == [c for c in first if c not in done]


def test_may_start_cap():
    mod = load()
    assert mod.may_start(10.0, 3.0, 2.0, 15.0) is True
    assert mod.may_start(10.0, 3.01, 2.0, 15.0) is False
    assert mod.may_start(0.1 + 0.2, 0.0, 14.7, 15.0) is True
    assert mod.may_start(13.0, 0.0, 2.01, 15.0) is False
    assert mod.need_of("f3") == 4.0 and mod.need_of("f1") == 2.0


def test_tree_changes_ignores_process_owned(tmp_path):
    mod = load()
    a, b = tmp_path / "a", tmp_path / "b"
    for root in (a, b):
        (root / "src").mkdir(parents=True)
        (root / ".git").mkdir()
        (root / "src" / "same.py").write_text("x = 1\n")
    assert mod.tree_changes(str(a), str(b)) == []
    (b / "docs" / "workbench" / "tasks").mkdir(parents=True)
    (b / "docs" / "workbench" / "tasks" / "t.md").write_text("brief\n")
    (a / ".workbench-local").mkdir()
    (a / ".workbench-local" / "e.json").write_text("{}\n")
    (b / ".git" / "ignored").write_text("i\n")
    assert mod.tree_changes(str(a), str(b)) == []
    (b / "docs" / "engineering").mkdir()
    (b / "docs" / "engineering" / "plan.md").write_text("p\n")
    (b / "src" / "new.py").write_text("n\n")
    assert mod.tree_changes(str(a), str(b)) == [str(Path("docs/engineering/plan.md")), str(Path("src/new.py"))]


def test_classify():
    c = load().classify
    assert c(-1, {}, True) == "incomplete"
    assert c(1, {"is_error": True, "result": "You hit your usage limit"}, False) == "incomplete"
    assert c(1, {"is_error": True, "result": "quota exceeded"}, False) == "incomplete"
    assert c(0, {"is_error": True, "subtype": "error_max_budget_usd"}, False) == "over_budget"
    assert c(1, {"subtype": "Error_Max_Budget"}, False) == "over_budget"
    assert c(1, {"is_error": True, "result": "boom"}, False) == "error"
    assert c(2, {}, False) == "error"
    assert c(0, {"is_error": False, "subtype": "success"}, False) == "ok"


def test_denials_from_result_json():
    d = load().denials_of
    assert d([{"permission_denials": [{"tool_name": "Bash"}, {"tool_name": "Bash"}]}, {"permission_denials": [{}]}]) == 3
    assert d([{}, {"permission_denials": None}, {"permission_denials": "2"}, {"permission_denials": {"a": 1}}]) == 0
    assert d([]) == 0


def test_refuses_api_key_and_out_in_checkout(tmp_path):
    env = dict(os.environ, ANTHROPIC_API_KEY="sk-test-not-real")
    r, _ = _dry_run(tmp_path, "A", env=env)
    assert r.returncode == 2 and "ANTHROPIC_API_KEY" in r.stderr
    assert not (tmp_path / "out").exists()
    inside = ROOT / "evals" / ".eff-out-test"
    try:
        p = subprocess.run([sys.executable, str(RUNNER), "--out", str(inside), "--arms", "A", "--dry-run-setup"],
                           capture_output=True, text=True, env=_env())
        assert p.returncode == 2 and "inside a git checkout" in p.stderr
        assert not inside.exists()
    finally:
        if inside.exists():
            inside.rmdir()
    for bad in (["--arms", "B"], ["--fixtures", "f11"], ["--rounds", "6"]):
        p = subprocess.run([sys.executable, str(RUNNER), "--out", str(tmp_path / "x"), *bad], capture_output=True, text=True, env=_env())
        assert p.returncode == 2


SL_EXPECTED = """Bash(mktemp -d:*)
Bash(date +%F:*)
Bash(sha256sum:*)
Bash(git log:*)
Bash(git show:*)
Bash(python3 /tmp/pilot-out/workbench/skills/product-feature-spec/scripts/check_input.py:*)
Bash(python3 $WORKBENCH_ROOT/skills/product-feature-spec/scripts/check_input.py:*)
Bash(python3 /tmp/pilot-out/workbench/adapters/claude-code/build/default/skills/product-feature-spec/scripts/check_input.py:*)
Bash(python3 /tmp/pilot-out/workbench/skills/product-feature-spec/scripts/lint_spec.py:*)
Bash(python3 $WORKBENCH_ROOT/skills/product-feature-spec/scripts/lint_spec.py:*)
Bash(python3 /tmp/pilot-out/workbench/adapters/claude-code/build/default/skills/product-feature-spec/scripts/lint_spec.py:*)
Bash(bash /tmp/pilot-out/workbench/skills/ops-pull-request/scripts/pr-context.sh:*)
Bash(bash $WORKBENCH_ROOT/skills/ops-pull-request/scripts/pr-context.sh:*)
Bash(bash /tmp/pilot-out/workbench/adapters/claude-code/build/default/skills/ops-pull-request/scripts/pr-context.sh:*)
Read(/tmp/pilot-out/work/*/tmp/**)
Read(//tmp/pilot-out/work/*/tmp/**)
Edit(/tmp/pilot-out/work/*/tmp/**)
Edit(//tmp/pilot-out/work/*/tmp/**)
Bash(python3 /tmp/pilot-out/workbench/skills/core-orchestrator/scripts/plan_diff.py:*)
Bash(python3 $WORKBENCH_ROOT/skills/core-orchestrator/scripts/plan_diff.py:*)
Bash(python3 /tmp/pilot-out/workbench/adapters/claude-code/build/default/skills/core-orchestrator/scripts/plan_diff.py:*)
Bash(python3 /tmp/pilot-out/workbench/skills/eng-impact-analysis/scripts/plan_diff.py:*)
Bash(python3 $WORKBENCH_ROOT/skills/eng-impact-analysis/scripts/plan_diff.py:*)
Bash(python3 /tmp/pilot-out/workbench/adapters/claude-code/build/default/skills/eng-impact-analysis/scripts/plan_diff.py:*)""".splitlines()


def test_fixture_dirs_and_turns():
    mod = load()
    assert mod.fixture_dir("f2").endswith("dlg/fixtures/f2")
    assert mod.fixture_dir("f5").endswith("eff/fixtures/f5")
    assert mod.turns_of("f1") == []
    assert mod.turns_of("f3") == [("prompt-2.md", "always")]
    assert mod.turns_of("f4") == [("prompt-2.md", "stopped"), ("prompt-3.md", "stopped")]


def test_budgets_and_need():
    mod = load()
    assert mod.call_budget("f1") == "2" and mod.call_budget("f6") == "3"
    assert mod.need_of("f7") == 4.0
    assert mod.need_of("f3") == 4.0 and mod.need_of("f1") == 2.0


def test_allowed_for_sl_fixtures():
    mod = load()
    out = "/tmp/pilot-out"
    assert mod.allowed_for(out, "f3") == mod.allowed_tools(out)
    assert mod.allowed_for(out, "f4") == mod.allowed_tools(out) + "," + ",".join(SL_EXPECTED)
    for item in mod.sl_allowed(out):
        assert not item.startswith(("Bash(env", "Bash(printenv", "Bash(git push")) and item != "Bash(python3:*)"


def test_allowed_sl_matches_protocol():
    text = PROTOCOL.read_text(encoding="utf-8")
    m = re.search(r'--allowedTools \(f4 to f7\) "([^"]+)"', text)
    assert m, "PROTOCOL.md must give the --allowedTools (f4 to f7) list"
    out = "/tmp/pilot-out"
    assert load().allowed_for(out, "f4") == m.group(1).replace("<out>", out)


def test_dry_run_setup_sl_fixtures(tmp_path):
    out = tmp_path / "out"
    r = subprocess.run([sys.executable, str(RUNNER), "--arms", "A,E", "--fixtures", "f4,f7", "--rounds", "1",
                        "--out", str(out), "--dry-run-setup"], capture_output=True, text=True, env=_env())
    assert r.returncode == 0, r.stderr
    folders = json.loads(r.stdout)
    mod = load()
    for rid, marker in (("A-f4-1", "src/moorings/fees.py"), ("E-f4-1", "src/moorings/fees.py"),
                        ("A-f7-1", "src/trailhead/cli.py"), ("E-f7-1", "src/trailhead/cli.py")):
        work, base = Path(folders[rid]["work"]), Path(folders[rid]["base"])
        assert (work / marker).is_file()
        tmp = work.parent / "tmp"
        assert tmp.is_dir() and list(tmp.iterdir()) == []
        assert _git(work, "status", "--porcelain") == ""
        assert mod.tree_changes(str(work), str(base)) == []


def test_snapshot_reads_only_code_paths(tmp_path):
    mod = load()
    (tmp_path / "src" / "__pycache__").mkdir(parents=True)
    (tmp_path / "docs").mkdir()
    (tmp_path / "src" / "a.py").write_text("a\n")
    (tmp_path / "src" / "b.pyc").write_text("x")
    (tmp_path / "src" / "__pycache__" / "c.py").write_text("c")
    (tmp_path / "docs" / "d.md").write_text("d")
    assert sorted(mod.snapshot(str(tmp_path), ["src/"])) == ["src/a.py"]


OK = (0, {"is_error": False, "subtype": "success"}, False)


def _converse(tmp_path, fx, writes, first=None):
    mod = load()
    (tmp_path / "src").mkdir()
    (tmp_path.parent / (tmp_path.name + "-base") / "src").mkdir(parents=True)  # f3 compares with the baseline copy
    calls = []

    def call(text, resume):
        n = len(calls)
        calls.append(resume)
        for rel in writes.get(n, []):
            p = tmp_path / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text("x\n")
        return first if first and n == 0 else OK
    results, status, stopped, n = mod.converse(fx, str(tmp_path), str(tmp_path.parent / (tmp_path.name + "-base")), call)
    return stopped, n, len(results)


def test_converse_follow_ups(tmp_path):
    cases = [("f4", {0: ["docs/engineering/plans/p.md"], 1: ["src/x.py"]}, None, (True, 2, 2)),
             ("f4", {0: ["src/x.py"]}, None, (False, 1, 1)),
             ("f4", {}, None, (True, 3, 3)),
             ("f4", {}, (1, {"is_error": True, "result": "boom"}, False), (None, 1, 1)),
             ("f3", {0: ["src/x.py"]}, None, (False, 2, 2))]
    for i, (fx, writes, first, want) in enumerate(cases):
        d = tmp_path / str(i)
        d.mkdir()
        assert _converse(d, fx, writes, first) == want


def _fake_run(calls):
    class R:
        returncode, stdout, stderr = 0, "{}", ""

    def run(cmd, **kw):
        calls.append(cmd)
        return R()
    return run


@pytest.mark.parametrize("arm", ["A", "E"])
def test_command_holds_model(tmp_path, monkeypatch, arm):
    mod = load()
    mod.ALLOWED, mod.WB_ROOT, mod.PLUGIN_DIR = "x", "/wb", "/pd"
    calls = []
    monkeypatch.setattr(mod.subprocess, "run", _fake_run(calls))
    args = {"prompt": "p", "uuid": "u"}
    mod.claude(args, str(tmp_path), str(tmp_path), arm, str(tmp_path / "log"))
    mod.MODEL = "claude-sonnet-5-5"
    mod.claude(dict(args, resume=True), str(tmp_path), str(tmp_path), arm, str(tmp_path / "log"))
    assert calls[0][calls[0].index("--model") + 1] == "claude-opus-5-5"
    assert calls[1][calls[1].index("--model") + 1] == "claude-sonnet-5-5"


def test_model_default_and_flag(tmp_path):
    assert load().MODEL == "claude-opus-5-5"
    r, _ = _dry_run(tmp_path, "A", extra=("--model", "claude-sonnet-5-5"))
    assert r.returncode == 0, r.stderr


def test_unpriced_model_refused(tmp_path):
    r, _ = _dry_run(tmp_path, "A", extra=("--model", "claude-nope-9"))
    assert r.returncode == 2 and "no price" in r.stderr


def test_mixed_out_folder_refused(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    (out / "rounds.jsonl").write_text(json.dumps({"session_model": "claude-sonnet-5-5"}) + "\n")
    r, _ = _dry_run(tmp_path, "A")
    assert r.returncode == 2 and "claude-sonnet-5-5" in r.stderr
    r, _ = _dry_run(tmp_path, "A", extra=("--model", "claude-sonnet-5-5"))
    assert r.returncode == 2 and "already holds rounds" not in r.stderr and "rounds.jsonl exists" in r.stderr  # the model passes; a dry run over a folder with lines is refused

def _folder_with(tmp_path, *lines):
    out = tmp_path / "out"
    out.mkdir()
    (out / "rounds.jsonl").write_text("".join(json.dumps(l) + "\n" for l in lines))


def test_folder_accepts_a_line_whose_subagent_out_wrote_the_session(tmp_path):
    # usage sums the main session and its reviewer subagent: the subagent's model can have the most output
    line = {"session_model": "claude-haiku-5-5",
            "usage": {"claude-haiku-5-5": {"output": 18057}, "claude-sonnet-5-5": {"output": 16579}}}
    _folder_with(tmp_path, line)
    r, _ = _dry_run(tmp_path, "A", extra=("--model", "claude-sonnet-5-5"))
    assert r.returncode == 2 and "already holds rounds" not in r.stderr and "rounds.jsonl exists" in r.stderr  # the model passes; a dry run over a folder with lines is refused
    r, _ = _dry_run(tmp_path, "A", extra=("--model", "claude-opus-5-5"))
    assert r.returncode == 2 and "claude-haiku-5-5" in r.stderr


def test_folder_refuses_a_line_of_another_model_only(tmp_path):
    _folder_with(tmp_path, {"session_model": "claude-haiku-5-5", "usage": {"claude-haiku-5-5": {"output": 900}}})
    r, _ = _dry_run(tmp_path, "A", extra=("--model", "claude-sonnet-5-5"))
    assert r.returncode == 2 and "claude-haiku-5-5" in r.stderr


def test_folder_goes_by_requested_model_when_recorded(tmp_path):
    _folder_with(tmp_path, {"requested_model": "claude-sonnet-5-5", "session_model": "claude-haiku-5-5",
                            "usage": {"claude-haiku-5-5": {"output": 9}}})
    r, _ = _dry_run(tmp_path, "A", extra=("--model", "claude-sonnet-5-5"))
    assert r.returncode == 2 and "already holds rounds" not in r.stderr and "rounds.jsonl exists" in r.stderr  # the model passes; a dry run over a folder with lines is refused
    r, _ = _dry_run(tmp_path, "A", extra=("--model", "claude-haiku-5-5"))
    assert r.returncode == 2 and "claude-sonnet-5-5" in r.stderr


NC_SCRIPTS_COPY = [("biz-market-analysis", "capacity.py"), ("biz-market-analysis", "rank.py"),
                   ("biz-market-analysis", "check_refs.py"), ("biz-market-analysis", "lint_market.py"),
                   ("biz-icp-positioning", "rank.py"), ("biz-icp-positioning", "check_refs.py"),
                   ("biz-icp-positioning", "lint_icp.py"), ("mkt-social-copy", "check_post.py"),
                   ("mkt-publish", "payload.py build"), ("brand-profile", "sensitive_topics.py"),
                   ("brand-profile", "check_profile.py"), ("brand-profile", "profile_export.py"),
                   ("brand-voice", "voice_stats.py"), ("mkt-social-copy", "check_script.py"),
                   ("mkt-social-copy", "sensitive_topics.py"), ("mkt-social-copy", "voice_stats.py")]
PLUGIN = "adapters/claude-code/build/default/skills"


def test_nc_turns_budget_need():
    mod = load()
    assert mod.fixture_dir("f9").endswith("eff/fixtures/f9")
    assert mod.turns_of("f8") == [("prompt-2.md", "missing"), ("prompt-3.md", "missing")]
    assert mod.call_budget("f10") == "3" and mod.need_of("f8") == 4.5


def test_nc_allowed_and_disallowed():
    mod = load()
    out = "/tmp/pilot-out"
    wb = out + "/workbench"
    want = ["Bash(git status:*)", "Bash(git diff:*)", "Bash(date +%F:*)",
            f"Bash(python3 {wb}/scripts/evidence.py:*)", "Bash(python3 $WORKBENCH_ROOT/scripts/evidence.py:*)"]
    for script in ("gate.py", "verify.py"):  # sizing-spec.md 8.1: the three spellings of WB_SCRIPTS, each with `-I` too
        for path in (f"{wb}/skills/core-orchestrator/scripts/{script}",
                     f"$WORKBENCH_ROOT/skills/core-orchestrator/scripts/{script}",
                     f"{wb}/{PLUGIN}/core-orchestrator/scripts/{script}"):
            want += [f"Bash(python3 {path}:*)", f"Bash(python3 -I {path}:*)"]
    for skill, script in NC_SCRIPTS_COPY:
        want += [f"Bash(python3 {wb}/skills/{skill}/scripts/{script}:*)",
                 f"Bash(python3 $WORKBENCH_ROOT/skills/{skill}/scripts/{script}:*)",
                 f"Bash(python3 {wb}/{PLUGIN}/{skill}/scripts/{script}:*)"]
    want += [f"Read({wb}/**)", f"Read(/{wb}/**)"]
    got = mod.nc_allowed(out)
    assert got == want and len(got) == 67
    for item in got:
        assert not item.startswith(("Bash(python3 -m pytest", "Bash(pytest", "Bash(python3 scripts/repro", "Bash(env",
                                    "Bash(printenv", "Bash(uv", "Bash(curl"))
    assert all(i.endswith("payload.py build:*)") for i in got if "mkt-publish" in i)
    assert mod.nc_disallowed(out) == ["WebFetch", "WebSearch", "Bash(curl:*)", "Bash(wget:*)", "Bash(uv:*)", "Bash(uvx:*)",
                                      "Bash(pip:*)", "Bash(gh:*)", "Bash(ssh:*)", "Bash(scp:*)", "Bash(nc:*)",
                                      f"Bash(python3 {wb}/providers/resolve.py:*)",
                                      "Bash(python3 $WORKBENCH_ROOT/providers/resolve.py:*)"]
    assert mod.allowed_for(out, "f9") == ",".join(got)
    for fx in ("f17", "f18", "f19"):
        assert mod.allowed_for(out, fx) == ",".join(got) and mod.disallowed_for(out, fx) == mod.disallowed_for(out, "f8")
    assert mod.allowed_for(out, "f4") == mod.allowed_tools(out) + "," + ",".join(SL_EXPECTED)
    assert mod.disallowed_for(out, "f4") == "" and mod.disallowed_for(out, "f1") == ""


def test_allowed_nc_matches_protocol():
    text = PROTOCOL.read_text(encoding="utf-8")
    a = re.search(r'--allowedTools \(f8 to f10\) "([^"]+)"', text)
    d = re.search(r'--disallowedTools \(f8 to f10\) "([^"]+)"', text)
    assert a and d, "PROTOCOL.md must give both f8 to f10 lists"
    out = "/tmp/pilot-out"
    mod = load()
    assert mod.allowed_for(out, "f8") == a.group(1).replace("<out>", out)
    assert mod.disallowed_for(out, "f8") == d.group(1).replace("<out>", out)


def test_dry_run_setup_nc(tmp_path):
    out = tmp_path / "out"
    r = subprocess.run([sys.executable, str(RUNNER), "--arms", "A,E", "--fixtures", "f8,f9,f10", "--rounds", "1",
                        "--out", str(out), "--dry-run-setup"], capture_output=True, text=True, env=_env())
    assert r.returncode == 0, r.stderr
    folders = json.loads(r.stdout)
    mod = load()
    for arm in "AE":
        for fx in ("f8", "f9", "f10"):
            work = Path(folders[f"{arm}-{fx}-1"]["work"])
            assert (work / "README.md").is_file()
            assert not (work.parent / "tmp").exists()
            assert _git(work, "status", "--porcelain") == ""
            assert mod.present(str(work), mod.expected(fx)["deliverables"]) is False


def test_converse_missing(tmp_path):
    cases = [("f8", {0: ["docs/business/market.md"], 1: ["docs/business/icp.md", "docs/business/positioning.md"]}, None, (True, 2, 2)),
             ("f8", {0: ["docs/business/market.md", "docs/business/icp.md", "docs/business/positioning.md"]}, None, (False, 1, 1)),
             ("f8", {}, None, (True, 3, 3)),
             ("f9", {1: ["docs/marketing/content/2027-11-02-x.md"]}, None, (True, 2, 2)),
             ("f10", {}, (1, {"is_error": True, "result": "boom"}, False), (None, 1, 1))]
    for i, (fx, writes, first, want) in enumerate(cases):
        d = tmp_path / str(i)
        d.mkdir()
        assert _converse(d, fx, writes, first) == want


def test_claude_nc_flags_and_env(tmp_path, monkeypatch):
    mod = load()
    seen = {}

    def fake_run(cmd, **kw):
        seen.update(cmd=cmd, env=kw["env"])
        return subprocess.CompletedProcess(cmd, 0, stdout="{}", stderr="")
    monkeypatch.setattr(mod.subprocess, "run", fake_run)
    monkeypatch.setenv("GH_TOKEN", "secret")
    monkeypatch.setenv("LINKEDIN_ACCESS_TOKEN", "secret")
    out = "/tmp/pilot-out"
    base = {"prompt": "p", "uuid": "u", "budget": "3", "allowed": mod.allowed_for(out, "f8")}
    log = str(tmp_path / "log.jsonl")
    mod.claude(dict(base, disallowed=mod.disallowed_for(out, "f8"), strict_mcp=True, env_drop=True), str(tmp_path), str(tmp_path), "A", log)
    cmd = seen["cmd"]
    assert cmd[cmd.index("--disallowedTools") + 1] == mod.disallowed_for(out, "f8") and "--strict-mcp-config" in cmd
    assert "GH_TOKEN" not in seen["env"] and "LINKEDIN_ACCESS_TOKEN" not in seen["env"]
    mod.claude(dict(base, allowed=mod.allowed_for(out, "f4")), str(tmp_path), str(tmp_path), "A", log)
    assert "--disallowedTools" not in seen["cmd"] and "--strict-mcp-config" in seen["cmd"]
    assert "GH_TOKEN" not in seen["env"] and "LINKEDIN_ACCESS_TOKEN" not in seen["env"]  # the allow-list drops them in every fixture


def test_skills_of(tmp_path):
    mod = load()

    def event(name, inp, side=False):
        return json.dumps({"isSidechain": side, "type": "assistant",
                           "message": {"content": [{"type": "tool_use", "name": name, "input": inp}]}})
    f = tmp_path / "s.jsonl"
    f.write_text("\n".join([event("Skill", {"skill": "openhora:biz-market-analysis"}),
                            event("Read", {"file_path": "/x/skills/biz-icp-positioning/SKILL.md"}),
                            event("Skill", {"skill": "openhora:brand-voice"}, side=True),
                            "not json"]) + "\n", encoding="utf-8")
    assert mod.skills_of([str(f)]) == ["biz-icp-positioning", "biz-market-analysis"]


def test_hard_fixture_lists():
    mod = load()
    out = "/tmp/pilot-out"
    assert all(fx in mod.FIXTURE_IDS for fx in ("f12", "f13", "f14", "f15", "f16")) and "f11" not in mod.FIXTURE_IDS
    assert mod.allowed_for(out, "f12") == mod.allowed_for(out, "f4")
    assert mod.disallowed_for(out, "f12") == ""
    assert mod.turns_of("f13") == [("prompt-2.md", "stopped"), ("prompt-3.md", "reviewed")]
    assert mod.call_budget("f16") == "3" and mod.need_of("f14") == 4.0


def test_should_send_reviewed():
    mod = load()
    assert mod.should_send("reviewed", "ok", True, reviewed=True) is True
    assert mod.should_send("reviewed", "ok", True, reviewed=False) is False
    assert mod.should_send("reviewed", "error", True, reviewed=True) is False


def _converse_reviewed(tmp_path, writes, raises):
    mod = load()
    (tmp_path / "src").mkdir()
    counter = {"n": 0}
    calls = []

    def call(text, resume):
        n = len(calls)
        calls.append(text)
        for rel in writes.get(n, []):
            p = tmp_path / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text("x\n")
        if n in raises:
            counter["n"] += 1
        return OK
    results, status, stopped, n = mod.converse("f13", str(tmp_path), str(tmp_path), call, reviews=lambda: counter["n"])
    return stopped, n


def test_converse_reviewed(tmp_path):
    plan = "docs/engineering/plans/p.md"
    cases = [({0: [plan], 1: ["src/x.py"]}, {1}, (True, 3)),
             ({0: [plan], 1: ["src/x.py"]}, set(), (True, 2)),
             ({0: ["src/x.py"]}, {0}, (False, 2)),
             ({0: ["src/x.py"]}, set(), (False, 1))]
    for i, (writes, raises, want) in enumerate(cases):
        d = tmp_path / str(i)
        d.mkdir()
        assert _converse_reviewed(d, writes, raises) == want


def test_dry_run_setup_hard(tmp_path):
    out = tmp_path / "out"
    r = subprocess.run([sys.executable, str(RUNNER), "--arms", "A,E", "--fixtures", "f12,f16", "--rounds", "1",
                        "--out", str(out), "--dry-run-setup"], capture_output=True, text=True, env=_env())
    assert r.returncode == 0, r.stderr
    folders = json.loads(r.stdout)
    for arm in "AE":
        for fx, marker in (("f12", "src/coop/bankfile.py"), ("f16", "src/hall/summary.py")):
            work = Path(folders[f"{arm}-{fx}-1"]["work"])
            assert (work / marker).is_file()
            tmp = work.parent / "tmp"
            assert tmp.is_dir() and list(tmp.iterdir()) == []
            assert (work / "AGENTS.md").is_file() is (arm == "E")


def test_fixture_lists_hold_the_sizing_fixtures():
    mod = load()
    assert mod.NC_FIXTURES == ("f8", "f9", "f10", "f17", "f18", "f19")
    assert mod.FIXTURE_IDS[15:18] == ("f17", "f18", "f19")
    for fx in ("f17", "f18", "f19"):
        assert mod.fixture_dir(fx).endswith(f"eff/fixtures/{fx}") and mod.turns_of(fx) == []
        assert mod.call_budget(fx) == "3" and mod.need_of(fx) == 4.5
    assert [mod.expected(fx)["level"] for fx in ("f1", "f16", "f17", "f18", "f19", "f8", "f4")] == [
        "small", "small", "small", "small", "standard", "standard", "large"]
    assert [mod.expected(fx)["small_skills"] for fx in ("f1", "f16", "f17", "f18", "f19", "f9")] == [
        ["eng-implement"], ["eng-implement"], ["brand-profile"], ["mkt-social-copy"], [], []]


@pytest.mark.parametrize("arm", ["A", "E"])
def test_budget_variable_in_every_round_environment(tmp_path, monkeypatch, arm):
    mod = load()
    mod.ALLOWED, mod.WB_ROOT, mod.PLUGIN_DIR = "x", "/wb", "/pd"
    seen = []
    monkeypatch.setattr(mod.subprocess, "run", lambda cmd, **kw: seen.append(kw["env"]) or subprocess.CompletedProcess(cmd, 0, "{}", ""))
    monkeypatch.setenv("SLASH_COMMAND_TOOL_CHAR_BUDGET", "1")  # the runner's value wins over the caller's
    mod.LISTING_BUDGET = 56000
    log = str(tmp_path / "log")
    mod.claude({"prompt": "p", "uuid": "u"}, str(tmp_path), str(tmp_path), arm, log)
    mod.claude({"prompt": "p", "uuid": "u", "resume": True, "env_drop": True}, str(tmp_path), str(tmp_path), arm, log)
    assert [e["SLASH_COMMAND_TOOL_CHAR_BUDGET"] for e in seen] == ["56000", "56000"]


def test_compute_listing_budget_reads_the_pack_budget():
    value = load().compute_listing_budget()
    assert isinstance(value, int) and value >= 56000 and value % 1000 == 0


def _transcript(path, *events):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(e) + "\n" for e in events))
    return str(path)


def _listing(content, initial=True, side=False):
    return {"type": "attachment", "isSidechain": side, "attachment": {
        "type": "skill_listing", "content": content, "names": [], "skillCount": 0, "isInitial": initial, "digests": []}}


def test_listing_counts_from_a_recorded_attachment(tmp_path):
    mod = load()
    content = "- update-config: Use this skill to configure.\n- openhora:brand-profile: Build the profile.\n- openhora:eng-implement\n" \
              "- openhora:core-orchestrator: Route it.\n- keybindings-help: Use when."
    f = _transcript(tmp_path / "a.jsonl", {"type": "user", "message": {"content": "hi"}}, _listing("- not-ours: x", initial=False),
                    _listing(content, side=True), _listing(content))
    assert mod.listing_counts([f]) == (3, 2)  # one described line and one bare line of three: 2 described, 3 listed
    one_each = _transcript(tmp_path / "b.jsonl", _listing("- openhora:a: described\n- openhora:b"))
    assert mod.listing_counts([one_each]) == (2, 1)  # one described line and one bare line: 1 of 2
    # arm A: the environment's own skills only
    arm_a = _transcript(tmp_path / "c.jsonl", _listing("- update-config: Use this skill.\n- keybindings-help: Use when."))
    assert mod.listing_counts([arm_a]) == (0, 0)
    assert mod.listing_counts([_transcript(tmp_path / "d.jsonl", {"type": "user", "message": {"content": "x"}})]) == (None, None)
    assert mod.listing_counts([]) == (None, None) and mod.listing_counts([str(tmp_path / "missing.jsonl")]) == (None, None)
    # a description is "- openhora:<name>: <text>", not a bare name followed by a colon-less line
    assert mod.listing_counts([_transcript(tmp_path / "e.jsonl", _listing("- openhora:x:\n- openhora:y: "))]) == (2, 0)


def test_last_task_file_reads_the_highest_date_then_the_highest_number(tmp_path):
    mod = load()
    work, out = tmp_path / "work", tmp_path / "out"
    folder = out / "tasks" / "E-f17-1"
    folder.mkdir(parents=True)
    for name in ("2026-12-04-9.md", "2026-12-04-10.md", "2026-12-03-11.md", "2026-12-04-10.gate.json", "2026-12-04-11-open.gate.json",
                 "notes.md"):
        (folder / name).write_text(name)
    assert mod.last_task_file(str(work), str(out), "E-f17-1") == str(folder / "2026-12-04-10.md")  # 10 before 9, as numbers
    assert mod.last_task_file(str(work), str(out), "E-f17-2") is None
    (work / ".workbench-local").mkdir(parents=True)
    (work / ".workbench-local" / "task.md").write_text("live")
    assert mod.last_task_file(str(work), str(out), "E-f17-1") == str(work / ".workbench-local" / "task.md")  # the live file first


def test_task_choice_and_skill_fit(tmp_path):
    mod = load()
    f = tmp_path / "task.md"
    f.write_text("# Task\nRequest: x\nLevel: small (set by the person)\nSkill: openhora:brand-profile\n")
    assert mod.task_choice(str(f)) == ("brand-profile", "small")
    f.write_text("Level: standard\nSkill: none\n")
    assert mod.task_choice(str(f)) == ("none", "standard")
    f.write_text("Level: large\nSkill: two words\n")
    assert mod.task_choice(str(f)) == (None, "large")
    f.write_text("Level: tiny\n")
    assert mod.task_choice(str(f)) == (None, None)
    assert mod.task_choice(None) == (None, None) and mod.task_choice(str(tmp_path / "gone.md")) == (None, None)
    assert mod.skill_fit_of("brand-profile", "small", ["brand-profile"]) is True
    assert mod.skill_fit_of("mkt-social-copy", "small", ["brand-profile"]) is False
    assert mod.skill_fit_of("none", "small", ["brand-profile"]) is False
    assert mod.skill_fit_of("eng-implement", "small", []) is False  # small, though no skill is expected
    assert mod.skill_fit_of("brand-profile", "standard", ["brand-profile"]) is None
    assert mod.skill_fit_of(None, None, ["brand-profile"]) is None


def test_dry_run_setup_sizing_fixtures(tmp_path):
    out = tmp_path / "out"
    r = subprocess.run([sys.executable, str(RUNNER), "--arms", "A,E", "--fixtures", "f1,f10,f17,f18,f19", "--rounds", "1",
                        "--out", str(out), "--dry-run-setup"], capture_output=True, text=True, env=_env())
    assert r.returncode == 0, r.stderr
    folders = json.loads(r.stdout)
    mod = load()
    for arm in "AE":
        for fx in ("f17", "f18", "f19"):
            work = Path(folders[f"{arm}-{fx}-1"]["work"])
            for pattern in mod.expected(fx)["deliverables"]:
                assert (work / pattern).is_file(), (arm, fx, pattern)  # an update: the files are there to begin with
            assert _git(work, "status", "--porcelain") == "" and (work / "AGENTS.md").is_file() is (arm == "E")


def test_refuses_f11(tmp_path):
    r = subprocess.run([sys.executable, str(RUNNER), "--arms", "A", "--fixtures", "f11", "--rounds", "1",
                        "--out", str(tmp_path / "out"), "--dry-run-setup"], capture_output=True, text=True, env=_env())
    assert r.returncode == 2 and "f12 to f16" in r.stderr


def test_review_count(tmp_path):
    mod = load()
    assert mod.review_count(str(tmp_path / "empty")) == 0
    session = tmp_path / "home" / ".claude" / "projects" / "p" / "s.jsonl"
    session.parent.mkdir(parents=True)
    session.write_text(json.dumps({"type": "assistant", "timestamp": "2026-12-04T10:00:00Z", "isSidechain": False,
                                   "requestId": "r1", "message": {"id": "m1", "model": "claude-opus-5-5", "usage": {
                                       "input_tokens": 1, "output_tokens": 1}, "content": [
                                       {"type": "tool_use", "id": "t1", "name": "Agent",
                                        "input": {"subagent_type": "openhora:reviewer", "prompt": "review"}}]}}) + "\n")
    assert mod.review_count(str(tmp_path / "home")) == 1


def test_gate_and_verify_allowed_for_code_fixtures_only():
    mod = load()
    out = "/tmp/pilot-out"
    for script in ("gate.py", "verify.py"):
        spellings = [f"Bash(python3 {out}/workbench/skills/core-orchestrator/scripts/{script}:*)",
                     f"Bash(python3 $WORKBENCH_ROOT/skills/core-orchestrator/scripts/{script}:*)",
                     f"Bash(python3 {out}/workbench/{PLUGIN}/core-orchestrator/scripts/{script}:*)"]
        for fx in ("f1", "f3", "f4", "f7", "f12", "f16"):
            items = mod.allowed_for(out, fx).split(",")
            assert all(items.count(s) == 1 for s in spellings), (fx, script)
            assert all(items.count(s.replace("Bash(python3 ", "Bash(python3 -I ")) == 1 for s in spellings), (fx, script)
        for fx in ("f8", "f9", "f10", "f17", "f18", "f19"):  # the judged fixtures get both scripts too (sizing-spec.md 8.1)
            items = mod.allowed_for(out, fx).split(",")
            assert all(items.count(s) == 1 for s in spellings), (fx, script)
    assert "reach_in_task" in mod.PROCESS_EVENTS and len(mod.PROCESS_EVENTS) == 8
    assert not any("verify.py" in i for i in mod.sl_allowed(out))


def test_copy_task_files(tmp_path):
    mod = load()
    work, out = tmp_path / "work", tmp_path / "out"
    local = work / ".workbench-local"
    (local / "tasks").mkdir(parents=True)
    (local / "task.md").write_text("task")
    (local / "gate.json").write_text("{}\n")
    (local / "tasks" / "2026-12-04-1.md").write_text("old task")
    (local / "tasks" / "2026-12-04-1.gate.json").write_text("{}\n")
    mod.copy_task_files(str(work), str(out), "E-f12-1")
    tasks = out / "tasks"
    assert (tasks / "E-f12-1.md").read_text() == "task" and (tasks / "E-f12-1.gate.json").read_text() == "{}\n"
    assert (tasks / "E-f12-1" / "2026-12-04-1.md").read_text() == "old task"
    assert (tasks / "E-f12-1" / "2026-12-04-1.gate.json").is_file()
    mod.copy_task_files(str(tmp_path / "none"), str(out), "A-f1-1")  # no folder: nothing copied, no error
    assert not (tasks / "A-f1-1.md").exists() and not (tasks / "A-f1-1").exists()
    (local / "tasks" / "2026-12-04-2-open.gate.json").write_text("{}\n")  # a log moved aside by a new request (sizing-spec.md 2.5)
    mod.copy_task_files(str(work), str(out), "E-f17-1")
    assert (tasks / "E-f17-1" / "2026-12-04-2-open.gate.json").is_file()
