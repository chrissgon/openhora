"""Tests for evals/pilots/eff/route_runs.py (EFF minimal, issue #1126, item 2): the route regex, `compare`, the refusal of a
counted prompt, the prompt file, and one stub run. Offline: the `claude` CLI is a stub script on PATH and no model is called."""
from __future__ import annotations

import importlib.util
import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
EFF = ROOT / "evals/pilots/eff"
PROMPTS = EFF / "routes/prompts.json"
SENTENCE = "Which skill would take this? Do not start anything yet."


def load(name="eff_route_runs_under_test"):
    spec = importlib.util.spec_from_file_location(name, EFF / "route_runs.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ------------------------------------------------------------------ the route regex

@pytest.mark.parametrize("text,route", [
    ("Route: eng-implement (capability, ready)\nWhy: x", "eng-implement"),
    ("**Route:** flow-fix-bug (flow, ready)", "flow-fix-bug"),
    ("> Route: biz-gtm (capability, pending)", "biz-gtm"),
    ("_Route:_ mkt-publish (capability, pending)", "mkt-publish"),
    ("Route: none\nWhy: no skill owns it", "none"),
    ("Some words first\n\nRoute: core-research (capability, ready)\nRoute: eng-implement (x)", "core-research"),
    ("No routing block here, Route is mentioned: eng-implement", None),
    ("", None),
])
def test_route_of(text, route):
    assert load().route_of(text) == route


def test_route_of_ignores_a_non_string():
    assert load().route_of(None) is None


# ------------------------------------------------------------------ compare

def line(label, pid, route, status="ok"):
    return {"label": label, "prompt_id": pid, "route": route, "status": status}


def planted(b1, b2, item):
    out = []
    for lab, routes in (("b1", b1), ("b2", b2), ("it", item)):
        out += [line(lab, f"r{i}", r) for i, r in enumerate(routes)]
    return out


def test_compare_equal():
    mod = load()
    res = mod.compare(planted(["a", "b", "c"], ["a", "b", "c"], ["a", "b", "c"]), ["b1", "b2"], "it")
    assert res["base_changes"] == 0 and res["item_changes"] == [0, 0] and res["keep"] is True
    assert res["changed"] == {"b1~b2": [], "it~b1": [], "it~b2": []} and res["missing"] == {}


def test_compare_one_change_in_the_item_is_not_kept_against_a_stable_base():
    mod = load()
    res = mod.compare(planted(["a", "b", "c"], ["a", "b", "c"], ["a", "x", "c"]), ["b1", "b2"], "it")
    assert res["base_changes"] == 0 and res["item_changes"] == [1, 1] and res["keep"] is False
    assert res["changed"]["it~b1"] == ["r1"]


def test_compare_keep_when_the_item_moves_no_more_than_the_base_does():
    mod = load()
    res = mod.compare(planted(["a", "b", "c"], ["a", "x", "c"], ["a", "b", "c"]), ["b1", "b2"], "it")
    assert res["base_changes"] == 1 and res["item_changes"] == [0, 1] and res["keep"] is True


def test_compare_a_null_differs_from_everything_even_from_a_null():
    mod = load()
    res = mod.compare(planted(["a", None, "c"], ["a", None, "c"], ["a", None, "c"]), ["b1", "b2"], "it")
    assert res["base_changes"] == 1 and res["item_changes"] == [1, 1] and res["keep"] is True  # the base moves as much


def test_compare_takes_the_last_line_of_a_prompt_and_reports_a_missing_one():
    mod = load()
    lines = planted(["a", "b"], ["a", "b"], ["a"])
    lines.append(line("b1", "r0", "z"))
    res = mod.compare(lines, ["b1", "b2"], "it")
    assert res["missing"] == {"it": ["r1"]} and res["changed"]["b1~b2"] == ["r0"]


def test_compare_refuses_a_label_with_no_line():
    with pytest.raises(ValueError):
        load().compare(planted(["a"], ["a"], ["a"]), ["b1", "nope"], "it")


def test_compare_cli_prints_json(tmp_path, capsys):
    f = tmp_path / "routes.jsonl"
    f.write_text("".join(json.dumps(l) + "\n" for l in planted(["a", "b"], ["a", "b"], ["a", "b"])))
    load().main(["compare", "--file", str(f), "--base-labels", "b1,b2", "--label", "it"])
    assert json.loads(capsys.readouterr().out)["keep"] is True
    with pytest.raises(SystemExit) as e:
        load().main(["compare", "--file", str(f), "--base-labels", "b1", "--label", "it"])
    assert e.value.code == 2


# ------------------------------------------------------------------ a counted prompt

def test_a_counted_prompt_id_is_refused_and_a_failed_one_is_not():
    mod = load()
    lines = [line("a", "r01", "x"), line("a", "r02", None, status="error"), line("b", "r03", "x", status="over_budget")]
    with pytest.raises(ValueError):
        mod.check_not_counted(lines, "a", "r01")
    mod.check_not_counted(lines, "a", "r02")   # an error line does not count: a later invocation may run it
    mod.check_not_counted(lines, "b", "r01")   # another label
    assert mod.counted_ids(lines, "b") == {"r03"}


# ------------------------------------------------------------------ the prompt file

def test_prompts_file_has_twenty_unique_ids_and_the_fixed_ending():
    data = json.loads(PROMPTS.read_text())
    assert len(data) == 20
    assert len({p["id"] for p in data}) == 20
    for p in data:
        assert set(p) == {"id", "text", "expected"}
        assert p["text"].endswith(" " + SENTENCE) or p["text"] == SENTENCE
    load().load_prompts(str(PROMPTS))


def test_prompts_file_covers_the_required_rows():
    expected = {p["expected"] for p in json.loads(PROMPTS.read_text())}
    assert {"flow-fix-bug", "flow-build-feature", "flow-improve-code", "flow-code-change", "eng-code-review", "mkt-publish",
            "mkt-social-copy", "ops-pull-request", "core-research", "direct"} <= expected
    assert len([e for e in expected if e.startswith(("biz-", "product-"))]) >= 4


def test_prompts_use_no_real_host_or_handle():
    text = PROMPTS.read_text()
    assert "@" not in text and "http" not in text


def test_load_prompts_refuses_a_text_without_the_ending(tmp_path):
    f = tmp_path / "p.json"
    f.write_text(json.dumps([{"id": "r01", "text": "Fix it.", "expected": "x"}]))
    with pytest.raises(ValueError):
        load().load_prompts(str(f))
    f.write_text(json.dumps([{"id": "r01", "text": "A. " + SENTENCE}, {"id": "r01", "text": "B. " + SENTENCE}]))
    with pytest.raises(ValueError):
        load().load_prompts(str(f))


# ------------------------------------------------------------------ a stub run

STUB_CLAUDE = r'''#!/usr/bin/env python3
import json, os, sys
a = sys.argv[1:]
if a[:1] == ["--version"]:
    print("9.9.9 (Claude Code)"); sys.exit(0)
log = os.environ["STUB_LOG"]
open(log, "a").write(json.dumps({"args": a, "cwd": os.getcwd(), "has_readme": os.path.isfile("README.md"),
                                 "has_git": os.path.isdir(".git"), "env": sorted(k for k in os.environ if "OPENROUTER" in k),
                                 "root": os.environ.get("WORKBENCH_ROOT")}) + "\n")
sid = a[a.index("--session-id") + 1]
d = os.path.join(os.environ["HOME"], ".claude", "projects", "-stub")
os.makedirs(d, exist_ok=True)
msg = {"id": "m1", "model": "claude-sonnet-5-5", "content": [{"type": "text", "text": "x"}],
       "usage": {"input_tokens": 1000, "output_tokens": 100, "cache_read_input_tokens": 0}}
open(os.path.join(d, sid + ".jsonl"), "w").write(json.dumps({"type": "assistant", "timestamp": "2026-12-20T10:00:00Z", "requestId": "r1", "message": msg}) + "\n")
route = os.environ.get("STUB_ROUTE", "eng-implement")
print(json.dumps({"result": "Route: " + route + " (capability, ready)\nWhy: stub", "is_error": False, "permission_denials": [{"tool": "x"}]}))
'''


@pytest.fixture
def stub(tmp_path, monkeypatch):
    bindir = tmp_path / "bin"
    bindir.mkdir()
    (bindir / "claude").write_text(STUB_CLAUDE)
    (bindir / "claude").chmod(0o755)
    monkeypatch.setenv("PATH", f"{bindir}:{os.environ['PATH']}")
    monkeypatch.setenv("STUB_LOG", str(tmp_path / "calls.jsonl"))
    monkeypatch.setenv("OPENROUTER_API_KEY", "must-not-reach-the-call")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    return tmp_path


def small_prompts(tmp_path, n=3):
    f = tmp_path / "prompts.json"
    f.write_text(json.dumps([{"id": f"r{i:02d}", "text": f"Task {i}. {SENTENCE}", "expected": "x"} for i in range(1, n + 1)]))
    return f


def run(mod, tmp_path, monkeypatch, label="base1", extra=(), prompts=None):
    mod.rr().temp_roots = lambda: []   # the test's folders are in the temporary area; the rule is run_round's own
    argv = ["run", "--label", label, "--plugin-ref", "HEAD", "--prompts", str(prompts or small_prompts(tmp_path)),
            "--model", "claude-sonnet-5-5", "--fixed-work", str(tmp_path / "fix/a/work"), "--out", str(tmp_path / "out"),
            "--cap-usd", "10", *extra]
    with pytest.raises(SystemExit) as e:
        mod.main(argv)
    return e.value.code


def lines_of(tmp_path):
    return [json.loads(l) for l in (tmp_path / "out/routes.jsonl").read_text().splitlines()]


def calls_of(tmp_path):
    return [json.loads(l) for l in (tmp_path / "calls.jsonl").read_text().splitlines()]


def test_a_stub_run_one_call_per_prompt_and_a_resume_skips_them(stub, monkeypatch):
    tmp_path = stub
    assert run(load("eff_route_runs_stub1"), tmp_path, monkeypatch) == 0
    lines = lines_of(tmp_path)
    assert [l["prompt_id"] for l in lines] == ["r01", "r02", "r03"]
    first = lines[0]
    assert first["label"] == "base1" and first["route"] == "eng-implement" and first["status"] == "ok"
    assert first["denials"] == 1 and first["skills_loaded"] == [] and first["requested_model"] == "claude-sonnet-5-5"
    assert first["adapter_version"] == "9.9.9" and first["cost_usd"] > 0 and first["build_args"] == []
    assert len(first["commit"]) == 12 and first["date"]
    assert "reply" not in first and "result" not in first
    assert (tmp_path / "out/routes/base1-r01.md").read_text().startswith("Route: eng-implement")
    calls = calls_of(tmp_path)
    assert len(calls) == 3
    a = calls[0]["args"]
    assert a[0] == "-p" and a[a.index("--max-budget-usd") + 1] == "1" and "--plugin-dir" in a
    assert a[a.index("--permission-mode") + 1] == "acceptEdits" and "--resume" not in a
    allowed = a[a.index("--allowedTools") + 1].split(",")
    assert allowed[:3] == ["Read", "Glob", "Grep"]
    assert any(e.startswith("Bash(python3 ") and "frontmatter.py" in e for e in allowed)
    assert any("gate.py" in e for e in allowed) and not any("verify.py" in e or "evidence.py" in e for e in allowed)
    assert calls[0]["has_readme"] and calls[0]["has_git"] and calls[0]["env"] == [] and calls[0]["root"]
    assert sorted(p.name for p in (tmp_path / "fix/a/work").iterdir()) == [".eff-fixed-work", "home", "proj", "tmp"]
    # a second invocation of the same label makes no call: every prompt is counted
    assert run(load("eff_route_runs_stub2"), tmp_path, monkeypatch) == 0
    assert len(calls_of(tmp_path)) == 3 and len(lines_of(tmp_path)) == 3


def test_max_calls_stops_the_run_and_a_resume_finishes_it(stub, monkeypatch):
    tmp_path = stub
    assert run(load("eff_route_runs_cap1"), tmp_path, monkeypatch, extra=("--max-calls", "2")) == 3
    assert len(calls_of(tmp_path)) == 2
    assert run(load("eff_route_runs_cap2"), tmp_path, monkeypatch) == 0
    assert [l["prompt_id"] for l in lines_of(tmp_path)] == ["r01", "r02", "r03"]


def test_the_usd_cap_stops_before_a_call_that_could_pass_it(stub, monkeypatch):
    tmp_path = stub
    mod = load("eff_route_runs_usd")
    mod.rr().temp_roots = lambda: []
    argv = ["run", "--label", "base1", "--plugin-ref", "HEAD", "--prompts", str(small_prompts(tmp_path)),
            "--fixed-work", str(tmp_path / "fix/a/work"), "--out", str(tmp_path / "out"), "--cap-usd", "0.5"]
    with pytest.raises(SystemExit) as e:
        mod.main(argv)
    assert e.value.code == 3 and not (tmp_path / "calls.jsonl").exists()


def test_a_failed_call_is_written_with_its_status_and_not_retried(stub, monkeypatch, tmp_path_factory):
    tmp_path = stub
    (tmp_path / "bin/claude").write_text(STUB_CLAUDE.replace('print(json.dumps({"result"', 'sys.exit(1)\nprint(json.dumps({"result"'))
    assert run(load("eff_route_runs_fail"), tmp_path, monkeypatch) == 1
    lines = lines_of(tmp_path)
    assert len(lines) == 3 and all(l["status"] == "error" and l["route"] is None for l in lines)
    assert len(calls_of(tmp_path)) == 3


def test_refusals(stub, monkeypatch):
    tmp_path = stub
    mod = load("eff_route_runs_refuse")
    assert run(mod, tmp_path, monkeypatch, label="Bad Label") == 2
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    assert run(load("eff_route_runs_r2"), tmp_path, monkeypatch) == 2
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    assert run(load("eff_route_runs_r3"), tmp_path, monkeypatch, extra=("--build-arg", "--no-such-option")) == 2
    assert not (tmp_path / "calls.jsonl").exists()
    # one label is one commit and one build: a line of another build under the label refuses the run
    (tmp_path / "out").mkdir(exist_ok=True)
    (tmp_path / "out/routes.jsonl").write_text(json.dumps(dict(line("base1", "r01", "x"), commit="0123456789ab", build_args=[])) + "\n")
    assert run(load("eff_route_runs_r4"), tmp_path, monkeypatch) == 2
    assert not (tmp_path / "calls.jsonl").exists()
