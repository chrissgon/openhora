"""Tests for the stage 2 additions of the EFF measurement (EFF minimal, issue #1126): the options of run_round.py, the
first-call split of pilot_facts.py, and the new fields, `validate` and `keep` of rounds.py. Offline: the `claude` CLI is a stub
script on PATH and no model is called."""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import uuid
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
EFF = ROOT / "evals/pilots/eff"
RUNNER = EFF / "run_round.py"
ROUNDS = EFF / "rounds.py"
RULES = EFF / "keep-rules.json"
FACTS = ROOT / "adapters/claude-code/pilot_facts.py"


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def runner(name="eff_s2_runner"):
    return load(RUNNER, name)


def rounds_mod():
    return load(ROUNDS, "eff_s2_rounds")


def _env():
    env = dict(os.environ)
    env.pop("ANTHROPIC_API_KEY", None)
    return env


def dry(tmp_path, *extra, arms="A"):
    out = tmp_path / "out"
    r = subprocess.run([sys.executable, str(RUNNER), "--arms", arms, "--fixtures", "f1", "--rounds", "1", "--out", str(out),
                        "--dry-run-setup", *extra], capture_output=True, text=True, env=_env())
    return r, (json.loads(r.stdout) if r.returncode == 0 else None)


# ------------------------------------------------------------------ label

def test_label_accepted_and_carried_by_the_round_ids(tmp_path):
    r, folders = dry(tmp_path, "--stage", "2", "--label", "base")
    assert r.returncode == 0, r.stderr
    assert list(folders) == ["base-A-f1-1"]
    assert (tmp_path / "out/work/base-A-f1-1/proj").is_dir()
    assert not (tmp_path / "out/work/A-f1-1").exists()


@pytest.mark.parametrize("label", ["Base", "x" * 25, "-a", "a b", "a_b"])
def test_label_refused(tmp_path, label):
    r, _ = dry(tmp_path, "--stage", "2", "--label", label)
    assert r.returncode == 2 and "--label" in r.stderr
    r, _ = dry(tmp_path, "--label", label)  # stage 1 checks the word too
    assert r.returncode == 2


def test_label_required_from_stage_2_and_free_at_stage_1(tmp_path):
    r, _ = dry(tmp_path, "--stage", "2")
    assert r.returncode == 2 and "--label is required" in r.stderr
    r, folders = dry(tmp_path)
    assert r.returncode == 0 and list(folders) == ["A-f1-1"]  # stage 1: the old round id
    assert load(RUNNER, "eff_s2_ids").rid_of("E", "f4", 2) == "E-f4-2"


def test_rid_of_with_a_label():
    mod = runner()
    mod.LABEL = "item2"
    assert mod.rid_of("E", "f4", 2) == "item2-E-f4-2"


# ------------------------------------------------------------------ plugin ref and build args

def make_repo(tmp_path, build_help="usage: build.py [--pack NAME]"):
    repo = tmp_path / "repo"
    (repo / "adapters/claude-code").mkdir(parents=True)
    (repo / "adapters/claude-code/build.py").write_text(
        "import os, sys\n"
        f"if '--help' in sys.argv:\n    print({build_help!r}); sys.exit(0)\n"
        "os.makedirs(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'build', 'default'), exist_ok=True)\n"
        "open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'argv.txt'), 'w').write(' '.join(sys.argv[1:]))\n")
    git = ["git", "-C", str(repo), "-c", "user.email=dev@example.invalid", "-c", "user.name=dev"]
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    (repo / "first.txt").write_text("1\n")
    subprocess.run(git + ["add", "-A"], check=True)
    subprocess.run(git + ["commit", "-qm", "first"], check=True)
    first = subprocess.run(git + ["rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    (repo / "second.txt").write_text("2\n")
    subprocess.run(git + ["add", "-A"], check=True)
    subprocess.run(git + ["commit", "-qm", "second"], check=True)
    second = subprocess.run(git + ["rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    return repo, first, second


def test_plugin_ref_builds_the_private_copy_from_that_ref(tmp_path):
    repo, first, second = make_repo(tmp_path)
    mod = runner()
    mod.REPO = str(repo)
    root, pack = mod.build_private_workbench(str(tmp_path / "o1"), first)
    assert (Path(root) / "first.txt").is_file() and not (Path(root) / "second.txt").exists() and Path(pack).is_dir()
    root, _ = mod.build_private_workbench(str(tmp_path / "o2"), second)
    assert (Path(root) / "second.txt").is_file()
    root, _ = mod.build_private_workbench(str(tmp_path / "o3"))  # the default is HEAD, the second commit
    assert (Path(root) / "second.txt").is_file()
    assert mod.resolve_ref(first) == first and mod.resolve_ref("HEAD") == second
    assert mod.resolve_ref("no-such-ref") is None


def test_unknown_plugin_ref_is_refused(tmp_path):
    r, _ = dry(tmp_path, "--plugin-ref", "no-such-ref-anywhere", arms="E")
    assert r.returncode == 2 and "--plugin-ref" in r.stderr
    r, _ = dry(tmp_path, "--stage", "2", "--label", "base", arms="E")  # E at stage 2 needs the ref
    assert r.returncode == 2 and "--plugin-ref is required" in r.stderr


def test_build_arg_words_reach_the_build_and_must_be_in_its_help(tmp_path):
    repo, _, _ = make_repo(tmp_path, build_help="usage: build.py [--pack NAME] [--listing short|full]")
    mod = runner()
    mod.REPO = str(repo)
    root, _ = mod.build_private_workbench(str(tmp_path / "o"), "HEAD", ["--listing", "short"])
    assert (Path(root) / "adapters/claude-code/argv.txt").read_text() == "--pack default --listing short"
    with pytest.raises(ValueError, match="--hooks"):
        mod.build_private_workbench(str(tmp_path / "o2"), "HEAD", ["--listing", "short", "--hooks", "minimal"])
    repo2, _, _ = make_repo(tmp_path / "other")  # a build.py whose help has no --listing
    mod.REPO = str(repo2)
    with pytest.raises(ValueError, match="--listing"):
        mod.build_private_workbench(str(tmp_path / "o3"), "HEAD", ["--listing=short"])


def test_build_arg_option_names_and_main_refusals(tmp_path):
    mod = runner()
    assert mod.option_names(["--listing", "short", "--hooks=minimal", "x"]) == ["--listing", "--hooks"]
    r, _ = dry(tmp_path, "--build-arg=--listing short")  # arm A only: nothing to build
    assert r.returncode == 2 and "--build-arg" in r.stderr
    r, _ = dry(tmp_path, "--build-arg=--x;rm", arms="E")
    assert r.returncode == 2 and "--build-arg" in r.stderr


# ------------------------------------------------------------------ fixed work

def test_fixed_work_refusals(tmp_path):
    mod = runner()
    no_temp = lambda: []
    mod.temp_roots = no_temp
    assert "absolute" in mod.check_fixed_work("relative/dir/here", 1)
    assert "3 path components" in mod.check_fixed_work(str(tmp_path / "x")[: str(tmp_path).index("/", 1) + 1] + "ab", 1)
    assert "--jobs 1" in mod.check_fixed_work(str(tmp_path / "w/a/b"), 2)
    inside = ROOT / "evals" / ".eff-fixed-work-test" / "a"
    assert "inside a git checkout" in mod.check_fixed_work(str(inside), 1)
    assert not inside.exists() and not inside.parent.exists()
    full = tmp_path / "full" / "a" / "b"
    full.mkdir(parents=True)
    (full / "stray.txt").write_text("x")
    assert "marker" in mod.check_fixed_work(str(full), 1)
    ok = tmp_path / "fresh" / "a" / "b"
    assert mod.check_fixed_work(str(ok), 1) is None and (ok / ".eff-fixed-work").is_file()
    assert mod.check_fixed_work(str(ok), 1) is None  # a folder with its marker is accepted again


def test_fixed_work_under_the_temporary_folder_is_refused_by_the_real_rule(tmp_path):
    r, _ = dry(tmp_path, "--jobs", "1", "--fixed-work", str(tmp_path / "w" / "a" / "b"))
    assert r.returncode == 2 and "temporary folder" in r.stderr
    r, _ = dry(tmp_path, "--fixed-work", "rel/ative/dir")
    assert r.returncode == 2 and "absolute" in r.stderr
    assert "/tmp" in {os.path.realpath(p) for p in runner().temp_roots()} or os.path.realpath(os.sep + "tmp") in runner().temp_roots()


STUB_CLAUDE = r'''#!/usr/bin/env python3
import json, os, sys
a = sys.argv[1:]
if a[:1] == ["--version"]:
    print("9.9.9 (Claude Code)"); sys.exit(0)
sid = a[a.index("--session-id") + 1] if "--session-id" in a else a[a.index("--resume") + 1]
d = os.path.join(os.environ["HOME"], ".claude", "projects", "-stub")
os.makedirs(os.path.join(d, sid, "subagents"), exist_ok=True)
def line(mid, inp, cr, out, **extra):
    return json.dumps({"type": "assistant", "timestamp": "2026-12-20T10:00:00Z", "requestId": "r" + mid,
                       "message": dict({"id": mid, "model": "claude-sonnet-5-5", "content": [{"type": "text", "text": "done"}],
                                        "usage": {"input_tokens": inp, "output_tokens": out, "cache_read_input_tokens": cr,
                                                  "cache_creation": {"ephemeral_5m_input_tokens": 7, "ephemeral_1h_input_tokens": 9}}}, **extra)})
open(os.path.join(d, sid + ".jsonl"), "a").write(line("m1", 3, 100, 1) + "\n" + line("m1", 3, 100, 40) + "\n" + line("m2", 1, 500, 20) + "\n")
open(os.path.join(d, sid, "subagents", "agent-1.jsonl"), "w").write(line("s1", 10, 20, 30) + "\n")
os.makedirs(os.path.join(os.getcwd(), ".workbench-local", "costs"), exist_ok=True)
json.dump({"total_usd": 0.5}, open(os.path.join(os.getcwd(), ".workbench-local", "costs", sid + ".json"), "w"))
print(json.dumps({"result": "done", "is_error": False, "permission_denials": []}))
'''


def run_main(mod, argv, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["run_round.py"] + argv)
    with pytest.raises(SystemExit) as e:
        mod.main()
    return e.value.code


@pytest.fixture
def stub_cli(tmp_path, monkeypatch):
    bindir = tmp_path / "bin"
    bindir.mkdir()
    (bindir / "claude").write_text(STUB_CLAUDE)
    (bindir / "claude").chmod(0o755)
    monkeypatch.setenv("PATH", f"{bindir}:{os.environ['PATH']}")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)


def test_a_stub_round_with_a_fixed_work_folder(tmp_path, monkeypatch, stub_cli):
    mod = runner()
    mod.temp_roots = lambda: []  # the test's folders are in the temporary area; the rule itself is tested above
    fixed, out = tmp_path / "fix" / "a" / "work", tmp_path / "out"
    code = run_main(mod, ["--stage", "2", "--label", "gate", "--arms", "A", "--fixtures", "f1", "--rounds", "1", "--jobs", "1",
                          "--fixed-work", str(fixed), "--model", "claude-sonnet-5-5", "--cap-usd", "6", "--out", str(out)],
                    monkeypatch)
    assert code == 0
    assert sorted(p.name for p in fixed.iterdir()) == [".eff-fixed-work"]
    work = out / "work" / "gate-A-f1-1"
    assert {"base", "home", "proj"} <= {p.name for p in work.iterdir()}
    assert (work / "proj").is_dir() and (work / "home/.claude/projects").is_dir()
    assert (out / "logs/gate-A-f1-1.jsonl").is_file()
    lines = [json.loads(l) for l in (out / "rounds.jsonl").read_text().splitlines()]
    assert len(lines) == 1
    line = lines[0]
    assert line["label"] == "gate" and line["fixed_work"] is True and line["build_args"] == [] and line["stage"] == 2
    assert (line["first_input"], line["first_cache_read"], line["first_cache_write_5m"], line["first_cache_write_1h"]) == (3, 100, 7, 9)
    assert line["first_prompt_tokens"] == 119
    assert line["subagent_tokens"] == 10 + 20 + 30 + 7 + 9 and line["orchestrator_load_chars"] == 0
    assert line["cost_file_usd"] == 0.5 and line["status"] == "ok"
    ok = subprocess.run([sys.executable, str(ROUNDS), "validate", "--file", str(out / "rounds.jsonl")], capture_output=True, text=True)
    assert ok.returncode == 0, ok.stderr
    # a second invocation of the same label runs only the cell that is not done; the folders are reset first
    mod2 = runner("eff_s2_runner_again")
    mod2.temp_roots = lambda: []
    assert run_main(mod2, ["--stage", "2", "--label", "gate", "--arms", "A", "--fixtures", "f1", "--rounds", "1,2", "--jobs", "1",
                          "--fixed-work", str(fixed), "--model", "claude-sonnet-5-5", "--cap-usd", "6", "--out", str(out)],
                    monkeypatch) == 0
    assert sorted(p.name for p in fixed.iterdir()) == [".eff-fixed-work"]
    assert (out / "work/gate-A-f1-2/proj").is_dir() and len((out / "rounds.jsonl").read_text().splitlines()) == 2


def test_fixed_work_dry_run_builds_the_folders_and_moves_them(tmp_path, monkeypatch):
    mod = runner()
    mod.temp_roots = lambda: []
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    fixed, out = tmp_path / "fix" / "a" / "work", tmp_path / "out"
    monkeypatch.setattr(sys, "argv", ["run_round.py", "--stage", "2", "--label", "base", "--arms", "A", "--fixtures", "f1",
                                      "--rounds", "1,2", "--jobs", "1", "--fixed-work", str(fixed), "--out", str(out), "--dry-run-setup"])
    mod.main()
    assert sorted(p.name for p in fixed.iterdir()) == [".eff-fixed-work"]
    for rid in ("base-A-f1-1", "base-A-f1-2"):
        assert (out / "work" / rid / "proj").is_dir() and (out / "work" / rid / "base").is_dir()


def test_fixed_work_permission_patterns_use_the_fixed_folder():
    mod = runner()
    mod.FIXED_WORK = "/srv/effwork"
    entries = mod.sl_allowed("/o")
    assert "Read(/srv/effwork/tmp/**)" in entries and "Edit(//srv/effwork/tmp/**)" in entries
    assert not any("/o/work/*/tmp" in e for e in entries)
    mod.FIXED_WORK = None
    assert "Read(/o/work/*/tmp/**)" in mod.sl_allowed("/o")


# ------------------------------------------------------------------ fixed dates and the order of cells

def test_the_same_content_gives_the_same_baseline_commit_id(tmp_path):
    mod = runner()
    mod.GIT_DATE = mod.STAGE_DATE
    ids = []
    for n in (1, 2):
        work, _, _ = mod.setup_round(str(tmp_path / f"r{n}"), "f1", "A")
        ids.append(subprocess.run(["git", "-C", work, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip())
    assert ids[0] == ids[1] and len(ids[0]) == 40
    date = subprocess.run(["git", "-C", work, "log", "-1", "--format=%at %ct"], capture_output=True, text=True).stdout.split()
    assert date == ["1767225600"] * 2  # 2026-01-01T00:00:00 UTC
    assert mod.git_env()["GIT_AUTHOR_DATE"] == mod.STAGE_DATE
    mod.GIT_DATE = None
    assert mod.git_env() is None


def test_grouped_order_is_arms_then_fixtures_then_rounds():
    mod = runner()
    got = mod.cells(["A", "E"], ["f1", "f4"], [2, 1], 20261204, set(), "grouped")
    assert got == [("A", "f1", 1), ("A", "f1", 2), ("A", "f4", 1), ("A", "f4", 2),
                   ("E", "f1", 1), ("E", "f1", 2), ("E", "f4", 1), ("E", "f4", 2)]
    assert mod.cells(["A", "E"], ["f1", "f4"], [1, 2], 20261204, {("A", "f1", 1)}, "grouped")[0] == ("A", "f1", 2)
    assert mod.cells(["A", "E"], ["f1", "f4"], [1, 2], 20261204, set()) != got  # the default stays the seed's shuffle


def test_done_cells_read_the_label_and_stage(tmp_path):
    mod = runner()
    rm = rounds_mod()
    f = tmp_path / "rounds.jsonl"
    f.write_text("\n".join(json.dumps(l) for l in (
        line2(label="base", arm="A", round=1), line2(label="item2", arm="A", round=1),
        line2(label="base", arm="A", round=2, status="error"))) + "\n")
    assert mod.done_cells(str(tmp_path), 2, "base") == {("A", "f1", 1)}
    assert mod.done_cells(str(tmp_path), 2, "item2") == {("A", "f1", 1)}
    assert mod.done_cells(str(tmp_path), 2, "other") == set()
    assert mod.done_cells(str(tmp_path), 1) == set()
    assert rm.read(str(f))[1] == []


# ------------------------------------------------------------------ the first call and the load of the orchestrator

def amsg(mid, ts, inp, cr, w5, w1, out, blocks=()):
    usage = {"input_tokens": inp, "output_tokens": out, "cache_read_input_tokens": cr,
             "cache_creation": {"ephemeral_5m_input_tokens": w5, "ephemeral_1h_input_tokens": w1}}
    return {"type": "assistant", "timestamp": ts, "requestId": "req_" + mid,
            "message": {"id": mid, "model": "claude-sonnet-5-5", "usage": usage, "content": list(blocks)}}


def result_line(tid, body):
    return {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": tid, "content": body}]}}


def run_facts(tmp_path, lines):
    path = tmp_path / "s.jsonl"
    path.write_text("\n".join(json.dumps(l) for l in lines) + "\n")
    p = subprocess.run([sys.executable, str(FACTS), "--session", str(path)], capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout)


def test_first_call_split_counts_one_message_once_with_the_largest_values(tmp_path):
    first_a = amsg("m1", "2026-12-20T10:00:01Z", 3, 100, 7, 9, 1, [{"type": "text", "text": "hi"}])
    first_b = amsg("m1", "2026-12-20T10:00:02Z", 3, 100, 7, 9, 40, [{"type": "tool_use", "id": "t1", "name": "Skill",
                                                                      "input": {"skill": "openhora:core-orchestrator"}}])
    second = amsg("m2", "2026-12-20T10:00:03Z", 1, 5000, 0, 0, 20)
    f = run_facts(tmp_path, [first_a, first_b, result_line("t1", "x" * 1234), second])
    assert (f["first_input"], f["first_cache_read"], f["first_cache_write_5m"], f["first_cache_write_1h"]) == (3, 100, 7, 9)
    assert f["first_prompt_tokens"] == 119 and f["main_messages"] == 2
    assert f["orchestrator_loaded"] is True and f["orchestrator_load_chars"] == 1234


def test_orchestrator_load_chars_for_a_read_and_for_no_load(tmp_path):
    read = amsg("m1", "2026-12-20T10:00:01Z", 1, 2, 3, 4, 5, [
        {"type": "tool_use", "id": "r1", "name": "Read", "input": {"file_path": "/x/skills/core-orchestrator/SKILL.md"}}])
    again = amsg("m2", "2026-12-20T10:00:02Z", 1, 2, 3, 4, 5, [
        {"type": "tool_use", "id": "t2", "name": "Skill", "input": {"skill": "core-orchestrator"}}])
    f = run_facts(tmp_path, [read, result_line("r1", [{"type": "text", "text": "a" * 40}, {"type": "text", "text": "b" * 10}]),
                             again, result_line("t2", "y" * 999)])
    assert f["orchestrator_load_chars"] == 51  # the first load only (two text parts joined by a newline)
    other = amsg("m1", "2026-12-20T10:00:01Z", 1, 2, 3, 4, 5, [
        {"type": "tool_use", "id": "r1", "name": "Read", "input": {"file_path": "/x/README.md"}}])
    f = run_facts(tmp_path, [other, result_line("r1", "z" * 70)])
    assert f["orchestrator_loaded"] is False and f["orchestrator_load_chars"] == 0
    f = run_facts(tmp_path, [{"type": "user", "message": {"role": "user", "content": "hello"}}])
    assert f["first_input"] == f["first_cache_read"] == f["first_cache_write_5m"] == f["first_cache_write_1h"] == 0


# ------------------------------------------------------------------ rounds.py: fields, validate, summary, compare

def line2(**over):
    base = {"pilot": 2, "stage": 2, "label": "base", "commit": "0123456789ab", "fixture": "f1", "arm": "E", "round": 1,
            "date": "2026-12-21", "adapter": "claude-code", "adapter_version": "9.9.9", "session_model": "claude-sonnet-5-5",
            "usage": {"claude-sonnet-5-5": {"input": 1, "output": 2, "cache_read": 3, "cache_write_5m": 4, "cache_write_1h": 5}},
            "cost_usd": 0.1, "cost_unknown": [], "prices_sha256": "a" * 64, "duration_s": 5.0, "hidden_passed": 3, "hidden_total": 3,
            "files_outside_scope": 0, "stopped": None, "interventions": 0, "subagents": 0, "main_messages": 4,
            "first_prompt_tokens": 20000, "deviation_lines": 0, "orchestrator_loaded": False, "orchestrator_first": False,
            "card_shown": False, "level_line": "small", "denials": 0, "status": "ok",
            "first_input": 3, "first_cache_read": 100, "first_cache_write_5m": 7, "first_cache_write_1h": 19890,
            "subagent_tokens": 0, "orchestrator_load_chars": 0, "cost_file_usd": None, "fixed_work": True, "build_args": [],
            "requested_model": "claude-sonnet-5-5", "turns": 1, "review_starts": 0}
    base.update(over)
    return base


def test_validate_accepts_a_stage_2_line_and_an_old_stage_1_line_without_a_label():
    rm = rounds_mod()
    assert rm.check(line2()) == []
    assert rm.check(line2(build_args=["--listing", "short"], cost_file_usd=0.5)) == []
    old = line2(stage=1)
    for k in ("label", "first_input", "first_cache_read", "first_cache_write_5m", "first_cache_write_1h", "subagent_tokens",
              "orchestrator_load_chars", "cost_file_usd", "fixed_work", "build_args"):
        del old[k]
    assert rm.check(old) == [] and rm.label_of(old) == "stage1"


def test_validate_refuses_bad_stage_2_lines():
    rm = rounds_mod()
    for k in ("label", "first_input", "first_cache_read", "first_cache_write_5m", "first_cache_write_1h"):
        bad = line2()
        del bad[k]
        assert any(f"missing field: {k}" in e for e in rm.check(bad)), k
    assert rm.check(line2(label="Base")) and rm.check(line2(label="a" * 25))
    assert rm.check(line2(first_input=-1)) and rm.check(line2(first_cache_read=True)) and rm.check(line2(subagent_tokens=1.5))
    assert rm.check(line2(cost_file_usd=-1)) and rm.check(line2(fixed_work="yes")) and rm.check(line2(build_args="--x"))
    assert rm.check(line2(build_args=["a b"])) and rm.check(line2(orchestrator_load_chars=None))
    assert rm.check(line2(cost_file_usd=None)) == []


def test_validate_refuses_two_counted_lines_for_one_cell_but_not_across_labels(tmp_path):
    f = tmp_path / "r.jsonl"
    f.write_text(json.dumps(line2()) + "\n" + json.dumps(line2(label="item2")) + "\n")
    ok = subprocess.run([sys.executable, str(ROUNDS), "validate", "--file", str(f)], capture_output=True, text=True)
    assert ok.returncode == 0, ok.stderr
    f.write_text(json.dumps(line2()) + "\n" + json.dumps(line2(status="over_budget")) + "\n")
    bad = subprocess.run([sys.executable, str(ROUNDS), "validate", "--file", str(f)], capture_output=True, text=True)
    assert bad.returncode == 2 and "second counted line" in bad.stderr and "label base" in bad.stderr
    f.write_text(json.dumps(line2()) + "\n" + json.dumps(line2(status="error")) + "\n")  # an error line is kept, not counted
    assert subprocess.run([sys.executable, str(ROUNDS), "validate", "--file", str(f)], capture_output=True, text=True).returncode == 0


def test_summary_groups_by_label_and_adds_the_means(tmp_path):
    f = tmp_path / "r.jsonl"
    f.write_text("\n".join(json.dumps(l) for l in (
        line2(round=1, first_cache_read=100, subagent_tokens=10, orchestrator_load_chars=1000, subagent_cost_usd=0.2),
        line2(round=2, first_cache_read=300, subagent_tokens=30, orchestrator_load_chars=3000, subagent_cost_usd=0.4),
        line2(label="item2", first_cache_read=50))) + "\n")
    p = subprocess.run([sys.executable, str(ROUNDS), "summary", "--file", str(f)], capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
    rows = {(r["label"], r["fixture"]): r for r in json.loads(p.stdout)}
    assert set(rows) == {("base", "f1"), ("base", "all"), ("item2", "f1"), ("item2", "all")}
    r = rows[("base", "f1")]
    assert r["rounds"] == 2 and r["first_cache_read_mean"] == 200 and r["subagent_tokens_mean"] == 20
    assert r["orchestrator_load_chars_mean"] == 2000 and r["subagent_cost_usd_mean"] == 0.3 and r["first_cache_write_1h_mean"] == 19890
    assert rows[("item2", "f1")]["subagent_cost_usd_mean"] is None


def test_compare_takes_labels(tmp_path):
    f = tmp_path / "r.jsonl"
    f.write_text("\n".join(json.dumps(l) for l in (
        line2(arm="A", label="base", cost_usd=0.1), line2(arm="E", label="base", cost_usd=0.2),
        line2(arm="E", label="item2", cost_usd=0.4))) + "\n")
    def cmp(*extra):
        p = subprocess.run([sys.executable, str(ROUNDS), "compare", "--file", str(f), "--stage-num", "2", *extra], capture_output=True, text=True)
        assert p.returncode == 0, p.stderr
        return json.loads(p.stdout)["rows"][-1]["cost_ratio"]
    assert cmp("--num-label", "base", "--den-label", "base") == 2.0
    assert cmp("--num-label", "item2", "--den-label", "base") == 4.0
    assert cmp() == pytest.approx(3.0)  # no filter: the stage 1 commands work unchanged (both E labels against A)


# ------------------------------------------------------------------ rounds.py keep

def keep_lines(item_label="item3", **item):
    """Base and item E lines of f1 (1 round) and f4 (3 rounds) in which every generic check and the item3 metric pass."""
    out = []
    for label in ("base", item_label):
        for fx, rds in (("f1", (1,)), ("f4", (1, 2, 3))):
            for n in rds:
                over = dict(fixture=fx, round=n, label=label, hidden_passed=3, hidden_total=3, denials=1, cost_usd=0.5,
                            level_line="standard", card_shown=(fx == "f4"), review_starts=1, subagent_tokens=9000,
                            subagent_cost_usd=1.0, first_prompt_tokens=30000, orchestrator_load_chars=5000, cost_file_usd=0.5,
                            stopped=None if fx == "f1" else False)
                if label == item_label:
                    over.update(subagent_tokens=5000, subagent_cost_usd=0.5, first_prompt_tokens=20000, orchestrator_load_chars=2000)
                    over.update(item)
                out.append(line2(**over))
    return out


def run_keep(tmp_path, lines, label="item3", base="base", rules=None):
    f = tmp_path / "k.jsonl"
    f.write_text("\n".join(json.dumps(l) for l in lines) + "\n")
    p = subprocess.run([sys.executable, str(ROUNDS), "keep", "--file", str(f), "--label", label, "--base", base,
                        "--rules", str(rules or RULES)], capture_output=True, text=True)
    return p


def test_keep_rules_file_has_the_acceptance_values():
    rules = json.loads(RULES.read_text())
    assert rules["generic"] == {"cost_margin_usd": 0.01, "level_line_misses_allowed": 1, "card_fixture": "f4",
                                "card_min_rounds": 2, "review_min_rounds": 2}
    assert rules["metrics"]["item2"] == {"field": "first_prompt_tokens", "rule": "mean_drop_at_least", "value": 5000}
    assert rules["metrics"]["item5"]["rule"] == "all_within_share_of_cost" and rules["metrics"]["item6"]["value"] == 0.10
    assert rules["review_labels"] == ["item3", "item6", "orch"]


def test_keep_true_when_every_check_passes(tmp_path):
    p = run_keep(tmp_path, keep_lines())
    assert p.returncode == 0, p.stderr
    r = json.loads(p.stdout)
    assert r["keep"] is True and r["label"] == "item3" and r["fixtures"] == ["f1", "f4"]
    assert set(r["checks"]) == {"hidden", "level_line", "card", "denials", "cost", "review"}
    assert all(c["pass"] for c in r["checks"].values()) and r["metric"]["pass"] is True
    assert r["checks"]["hidden"] == {"item": 12, "base": 12, "pass": True}
    assert r["metric"]["item"] == 5000 and r["metric"]["base"] == 9000


@pytest.mark.parametrize("name,change", [
    ("hidden", dict(hidden_passed=2)),
    ("level_line", dict(level_line=None)),
    ("denials", dict(denials=2)),
    ("cost", dict(cost_usd=0.52)),
    ("review", dict(review_starts=0)),
    ("card", dict(card_shown=False)),
])
def test_keep_false_for_each_failing_generic_check(tmp_path, name, change):
    r = json.loads(run_keep(tmp_path, keep_lines(**change)).stdout)
    assert r["checks"][name]["pass"] is False and r["keep"] is False
    assert [k for k, c in r["checks"].items() if not c["pass"]] == [name]


def test_keep_tolerances(tmp_path):
    lines = keep_lines()
    lines[len(lines) // 2 + 1]["level_line"] = None  # one round without a level line is allowed; so is a cost within the margin
    lines[-1]["cost_usd"] = 0.5099
    r = json.loads(run_keep(tmp_path, lines).stdout)
    assert r["checks"]["level_line"]["pass"] is True and r["checks"]["cost"]["pass"] is True
    # two of the three f4 rounds still show the card, and one review start of two of three
    lines = keep_lines()
    last_f4 = [l for l in lines if l["label"] == "item3" and l["fixture"] == "f4"]
    last_f4[0]["card_shown"] = False
    last_f4[1]["review_starts"] = 2
    r = json.loads(run_keep(tmp_path, lines).stdout)
    assert r["checks"]["card"]["pass"] is True and r["checks"]["review"]["pass"] is True


def test_keep_false_when_the_metric_fails(tmp_path):
    r = json.loads(run_keep(tmp_path, keep_lines(subagent_tokens=7000)).stdout)
    assert r["metric"]["pass"] is False and r["keep"] is False and all(c["pass"] for c in r["checks"].values())


def test_keep_item2_has_no_review_check_and_item5_and_item6_metrics(tmp_path):
    r = json.loads(run_keep(tmp_path, keep_lines("item2"), label="item2").stdout)
    assert "review" not in r["checks"] and r["metric"]["pass"] is True and r["keep"] is True  # 30000 -> 20000
    r = json.loads(run_keep(tmp_path, keep_lines("item2", first_prompt_tokens=26000), label="item2").stdout)
    assert r["metric"]["pass"] is False and r["keep"] is False
    r = json.loads(run_keep(tmp_path, keep_lines("item5", cost_file_usd=0.505), label="item5").stdout)
    assert r["metric"]["pass"] is True and r["keep"] is True and "review" not in r["checks"]
    r = json.loads(run_keep(tmp_path, keep_lines("item5", cost_file_usd=0.6), label="item5").stdout)
    assert r["metric"]["pass"] is False
    r = json.loads(run_keep(tmp_path, keep_lines("item5", cost_file_usd=None), label="item5").stdout)
    assert r["metric"]["pass"] is False  # the counter wrote nothing
    r = json.loads(run_keep(tmp_path, keep_lines("item6"), label="item6").stdout)
    assert r["metric"]["pass"] is True and "review" in r["checks"]  # 1.0 -> 0.5 is a drop of 50%
    r = json.loads(run_keep(tmp_path, keep_lines("item6", subagent_cost_usd=0.95), label="item6").stdout)
    assert r["metric"]["pass"] is False
    r = json.loads(run_keep(tmp_path, keep_lines("orch"), label="orch").stdout)
    assert r["metric"]["pass"] is True and r["keep"] is True  # 5000 -> 2000 characters


def test_keep_bad_input_exits_2(tmp_path):
    lines = keep_lines()
    assert run_keep(tmp_path, lines, label="nope").returncode == 2  # no metric for that label
    assert run_keep(tmp_path, lines, label="item2").returncode == 2  # no counted line with that label
    assert run_keep(tmp_path, [l for l in lines if not (l["label"] == "base" and l["round"] == 3)]).returncode == 2  # unequal rounds
    assert run_keep(tmp_path, lines, rules=tmp_path / "missing.json").returncode == 2
    only_a = [dict(l, arm="A") for l in lines]
    assert run_keep(tmp_path, only_a).returncode == 2
    p = run_keep(tmp_path, lines, base="other")
    assert p.returncode == 2 and "other" in p.stderr
