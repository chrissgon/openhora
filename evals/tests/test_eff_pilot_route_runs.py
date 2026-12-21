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
    ("Route: openhora:eng-code-review (capability, ready)", "eng-code-review"),
    ("Route: `eng-code-review` (capability, ready)", "eng-code-review"),
    ("**Route:** `flow-fix-bug` (flow, ready)", "flow-fix-bug"),
    ("**Route**: biz-gtm (capability, ready)", "biz-gtm"),
    ("## Route: biz-gtm (capability, ready)", "biz-gtm"),
    ("- Route: biz-gtm (capability, ready)", "biz-gtm"),
    ("No routing block here, Route is mentioned: eng-implement", None),
    ("", None),
])
def test_route_of(text, route):
    assert load().route_of(text) == route


@pytest.mark.parametrize("text,parsed", [
    ("Route: eng-implement (capability, ready)", ("eng-implement", "ready")),
    ("**Route:** `biz-gtm` (capability, pending)", ("biz-gtm", "pending")),
    ("Route: openhora:ops-release (capability, pending)", ("ops-release", "pending")),
    ("Route: none", ("none", None)),
    ("nothing", (None, None)),
])
def test_parse_route_reads_the_status(text, parsed):
    assert load().parse_route(text) == parsed


def test_route_of_ignores_a_non_string():
    assert load().route_of(None) is None


# ------------------------------------------------------------------ compare

def line(label, pid, route, status="ok", route_status="ready", listed=None, **kw):
    if listed is None:
        listed = 1 if label == "it" else 40
    return dict({"label": label, "prompt_id": pid, "route": route, "route_status": route_status, "status": status,
                 "listed": listed, "adapter_version": "9.9.9", "commit": "c" * 12, "build_args": []}, **kw)


def planted(b1, b2, item):
    out = []
    for lab, routes in (("b1", b1), ("b2", b2), ("it", item)):
        out += [line(lab, f"r{i}", r) for i, r in enumerate(routes)]
    return out


def test_compare_equal():
    res = load().compare(planted(["a", "b", "c"], ["a", "b", "c"], ["a", "b", "c"]), ["b1", "b2"], "it")
    assert res["base_changes"] == 0 and res["item_changes"] == [0, 0] and res["keep"] is True
    assert res["changed"] == {"b1~b2": [], "it~b1": [], "it~b2": []}
    assert res["statuses"]["r0"]["it"] == {"route": "a", "route_status": "ready", "status": "ok"}


def test_compare_one_change_in_the_item_is_not_kept_against_a_stable_base():
    res = load().compare(planted(["a", "b", "c"], ["a", "b", "c"], ["a", "x", "c"]), ["b1", "b2"], "it")
    assert res["base_changes"] == 0 and res["item_changes"] == [1, 1] and res["keep"] is False
    assert res["changed"]["it~b1"] == ["r1"]


def test_compare_keep_when_the_item_moves_no_more_than_the_base_does():
    res = load().compare(planted(["a", "b", "c"], ["a", "x", "c"], ["a", "b", "c"]), ["b1", "b2"], "it")
    assert res["base_changes"] == 1 and res["item_changes"] == [0, 1] and res["keep"] is True


def test_compare_a_null_route_equals_a_null_route_and_differs_from_a_name():
    res = load().compare(planted(["a", None, "c"], ["a", None, "c"], ["a", None, "c"]), ["b1", "b2"], "it")
    assert res["base_changes"] == 0 and res["item_changes"] == [0, 0]
    res = load().compare(planted(["a", None, "c"], ["a", None, "c"], ["a", "b", "c"]), ["b1", "b2"], "it")
    assert res["item_changes"] == [1, 1] and res["keep"] is False


def test_compare_counts_a_change_of_the_route_status():
    lines = planted(["a", "b"], ["a", "b"], ["a", "b"])
    for l in lines:
        if l["label"] == "it" and l["prompt_id"] == "r1":
            l["route_status"] = "pending"   # a built route turned pending: the installed check broke
    res = load().compare(lines, ["b1", "b2"], "it")
    assert res["item_changes"] == [1, 1] and res["keep"] is False and res["changed"]["it~b1"] == ["r1"]


def test_compare_reads_counted_lines_only_and_the_last_one_wins():
    lines = planted(["a", "b"], ["a", "b"], ["a", "b"])
    lines.append(line("b1", "r0", "z", status="error"))        # not counted
    lines.append(line("it", "r1", "q", status="over_budget"))  # counted, later
    res = load().compare(lines, ["b1", "b2"], "it")
    assert res["changed"]["b1~b2"] == [] and res["changed"]["it~b1"] == ["r1"]


@pytest.mark.parametrize("mutate", [
    lambda ls: ls.pop(),                                                           # a prompt is lacking in a label
    lambda ls: [l.update(status="error") for l in ls if l["label"] == "b2"],       # no counted line at all
    lambda ls: [l.update(listed=1) for l in ls if l["label"] == "b1"],            # base listed one skill
    lambda ls: [l.update(listed=None) for l in ls if l["label"] == "b1"],
    lambda ls: [l.update(listed=40) for l in ls if l["label"] == "it"],           # item did not shorten
    lambda ls: [l.update(adapter_version="9.9.8") for l in ls if l["label"] == "it"],
    lambda ls: [l.update(commit="d" * 12) for l in ls if l["label"] == "b2"],
    lambda ls: [l.update(build_args=["--x"]) for l in ls if l["label"] == "b2"],
])
def test_compare_refuses(mutate):
    lines = planted(["a", "b"], ["a", "b"], ["a", "b"])
    mutate(lines)
    with pytest.raises(ValueError):
        load().compare(lines, ["b1", "b2"], "it")


def test_compare_cli_prints_json(tmp_path, capsys):
    f = tmp_path / "routes.jsonl"
    f.write_text("".join(json.dumps(l) + "\n" for l in planted(["a", "b"], ["a", "b"], ["a", "b"])))
    load().main(["compare", "--file", str(f), "--base-labels", "b1,b2", "--label", "it"])
    assert json.loads(capsys.readouterr().out)["keep"] is True
    for argv in (["--base-labels", "b1", "--label", "it"], ["--base-labels", "b1,nope", "--label", "it"]):
        with pytest.raises(SystemExit) as e:
            load().main(["compare", "--file", str(f), *argv])
        assert e.value.code == 2


def test_spent_usd_counts_a_line_with_no_cost_as_the_per_call_limit():
    mod = load()
    assert mod.spent_usd([{"cost_usd": 0.25}, {"cost_usd": None}, {}]) == 0.25 + 2 * mod.PER_CALL_USD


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
    expected = [p["expected"] for p in json.loads(PROMPTS.read_text())]
    assert {"flow-fix-bug", "flow-build-feature", "flow-improve-code", "flow-code-change", "eng-code-review", "mkt-publish",
            "mkt-social-copy", "ops-pull-request", "core-research", "direct", "flow-social-post", "asst-answer", "ai-evals",
            "ops-release", "brand-name", "design-handoff"} <= set(expected)
    assert len([e for e in expected if e.startswith("biz-")]) >= 2 and len([e for e in expected if e.startswith("product-")]) >= 2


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
cfg = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "stub.json")))  # the call inherits no test variable
log = cfg["log"]
open(log, "a").write(json.dumps({"args": a, "cwd": os.getcwd(), "has_readme": os.path.isfile("README.md"),
                                 "has_git": os.path.isdir(".git"), "env": sorted(os.environ),
                                 "root": os.environ.get("WORKBENCH_ROOT")}) + "\n")
sid = a[a.index("--session-id") + 1]
d = os.path.join(os.environ["HOME"], ".claude", "projects", "-stub")
os.makedirs(d, exist_ok=True)
msg = {"id": "m1", "model": "claude-sonnet-5-5", "content": [{"type": "text", "text": "x"}],
       "usage": {"input_tokens": 1000, "output_tokens": 100, "cache_read_input_tokens": 0}}
listing = "\n".join(["- openhora:core-orchestrator: x"] * int(cfg.get("listed", 1)))
att = {"type": "attachment", "attachment": {"type": "skill_listing", "isInitial": True, "content": listing}}
read = {"type": "assistant", "timestamp": "2026-12-20T10:00:00Z", "requestId": "r0", "message": {"id": "m0", "model": "claude-sonnet-5-5",
        "content": [{"type": "tool_use", "name": "Read", "input": {"file_path": "/x/skills/eng-implement/SKILL.md"}},
                    {"type": "tool_use", "name": "Read", "input": {"file_path": "/acct/skills/private-account-skill/SKILL.md"}}],
        "usage": {"input_tokens": 1, "output_tokens": 1}}}
open(os.path.join(d, sid + ".jsonl"), "w").write("\n".join(json.dumps(x) for x in (att, read, {"type": "assistant", "timestamp": "2026-12-20T10:00:00Z", "requestId": "r1", "message": msg})) + "\n")
route = cfg.get("route", "eng-implement")
print(json.dumps({"result": "Route: " + route + " (capability, ready)\nWhy: stub", "is_error": False, "permission_denials": [{"tool": "x"}], "total_cost_usd": 0.01}))
'''


@pytest.fixture
def stub(tmp_path, monkeypatch):
    bindir = tmp_path / "bin"
    bindir.mkdir()
    (bindir / "claude").write_text(STUB_CLAUDE)
    (bindir / "claude").chmod(0o755)
    monkeypatch.setenv("PATH", f"{bindir}:{os.environ['PATH']}")
    (bindir / "stub.json").write_text(json.dumps({"log": str(tmp_path / "calls.jsonl")}))
    monkeypatch.setenv("OPENROUTER_API_KEY", "must-not-reach-the-call")
    monkeypatch.setenv("CLAUDE_CODE_SOMETHING", "must-not-reach-the-call")
    monkeypatch.setenv("LC_ALL", "C")
    monkeypatch.setenv("GITHUB_TOKEN", "must-not-reach-the-call")
    for k in ("CLAUDE_CONFIG_DIR", "ANTHROPIC_BASE_URL", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_API_KEY",
              "CLAUDE_CODE_USE_BEDROCK", "CLAUDE_CODE_USE_VERTEX"):
        monkeypatch.delenv(k, raising=False)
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
    assert first["route_status"] == "ready" and first["listed"] == 1 and first["skills_loaded"] == ["eng-implement"]
    assert len(first["synced_skills_sha256"]) == 64 and "private-account-skill" not in json.dumps(lines)
    assert first["denials"] == 1 and first["requested_model"] == "claude-sonnet-5-5"
    assert first["adapter_version"] == "9.9.9" and first["cost_usd"] > 0 and first["build_args"] == []
    assert len(first["commit"]) == 12 and first["date"]
    assert "reply" not in first and "result" not in first
    assert (tmp_path / "out/routes/base1-r01.md").read_text().startswith("Route: eng-implement")
    calls = calls_of(tmp_path)
    assert len(calls) == 3
    a = calls[0]["args"]
    assert "--strict-mcp-config" in a
    assert a[0] == "-p" and a[a.index("--max-budget-usd") + 1] == "1" and "--plugin-dir" in a
    assert a[a.index("--permission-mode") + 1] == "acceptEdits" and "--resume" not in a
    allowed = a[a.index("--allowedTools") + 1].split(",")
    assert not {"Read", "Glob", "Grep"} & set(allowed)   # no bare tool: each is scoped to the copied workbench
    assert all(any(e.startswith(f"{t}(") and e.endswith("/workbench/**)") for e in allowed) for t in ("Read", "Glob", "Grep"))
    assert any(e.startswith("Bash(python3 ") and "frontmatter.py" in e for e in allowed)
    assert not any("gate.py" in e or "verify.py" in e or "evidence.py" in e for e in allowed)
    assert calls[0]["has_readme"] and calls[0]["has_git"] and calls[0]["root"]
    # the child inherits no CLAUDE_*, ANTHROPIC_* or OPENROUTER_* variable: only the allow-list and what the runner sets
    env = set(calls[0]["env"])
    assert not [k for k in env if k.startswith(("CLAUDE", "ANTHROPIC", "OPENROUTER"))]
    assert {"HOME", "TMPDIR", "WORKBENCH_ROOT", "DISABLE_AUTOUPDATER", "PATH", "LC_ALL", "SLASH_COMMAND_TOOL_CHAR_BUDGET"} <= env
    assert "GITHUB_TOKEN" not in env
    # the account folder is gone after the run, and each call's transcript is kept outside the fixed folder
    assert sorted(p.name for p in (tmp_path / "fix/a/work").iterdir()) == [".eff-fixed-work", "proj", "tmp"]
    assert sorted(p.name for p in (tmp_path / "out/transcripts").iterdir())[0] == "base1-r01-0.jsonl"
    assert len(list((tmp_path / "out/transcripts").iterdir())) == 3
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
            "--model", "claude-sonnet-5-5", "--fixed-work", str(tmp_path / "fix/a/work"), "--out", str(tmp_path / "out"),
            "--cap-usd", "0.5"]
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


@pytest.mark.parametrize("name", ["CLAUDE_CONFIG_DIR", "ANTHROPIC_BASE_URL", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_API_KEY",
                                  "CLAUDE_CODE_USE_BEDROCK", "CLAUDE_CODE_USE_VERTEX"])
def test_a_set_variable_of_another_route_refuses_the_run(stub, monkeypatch, name):
    monkeypatch.setenv(name, "x")
    assert run(load("eff_route_runs_env"), stub, monkeypatch) == 2
    assert not (stub / "calls.jsonl").exists()


def test_refusals(stub, monkeypatch):
    tmp_path = stub
    assert run(load("eff_route_runs_refuse"), tmp_path, monkeypatch, label="Bad Label") == 2
    assert run(load("eff_route_runs_r3"), tmp_path, monkeypatch, extra=("--build-arg", "--no-such-option")) == 2
    assert not (tmp_path / "calls.jsonl").exists()
    # one label is one commit and one build: a line of another build under the label refuses the run
    (tmp_path / "out").mkdir(exist_ok=True)
    (tmp_path / "out/routes.jsonl").write_text(json.dumps(dict(line("base1", "r01", "x"), commit="0123456789ab", build_args=[])) + "\n")
    assert run(load("eff_route_runs_r4"), tmp_path, monkeypatch) == 2
    assert not (tmp_path / "calls.jsonl").exists()


def test_the_model_is_required(stub, monkeypatch):
    mod = load("eff_route_runs_nomodel")
    with pytest.raises(SystemExit) as e:
        mod.main(["run", "--label", "a", "--plugin-ref", "HEAD", "--prompts", "p", "--fixed-work", "f", "--out", "o", "--cap-usd", "1"])
    assert e.value.code == 2


def test_out_must_be_new_empty_or_a_folder_of_the_tool_and_outside_a_checkout(stub, monkeypatch):
    tmp_path = stub
    (tmp_path / "out").mkdir()
    (tmp_path / "out/stranger.txt").write_text("x")
    assert run(load("eff_route_runs_o1"), tmp_path, monkeypatch) == 2          # not empty, no marker
    (tmp_path / "out/stranger.txt").unlink()
    assert run(load("eff_route_runs_o2"), tmp_path, monkeypatch, extra=("--max-calls", "1")) == 3   # empty: accepted
    assert (tmp_path / "out/.eff-routes-out").is_file()
    assert run(load("eff_route_runs_o3"), tmp_path, monkeypatch, extra=("--max-calls", "1")) == 3   # its marker: accepted
    inside = ROOT / "evals" / ".eff-routes-out-test"
    mod = load("eff_route_runs_o4")
    mod.rr().temp_roots = lambda: []
    with pytest.raises(SystemExit) as e:
        mod.main(["run", "--label", "base1", "--plugin-ref", "HEAD", "--prompts", str(small_prompts(tmp_path)), "--model",
                  "claude-sonnet-5-5", "--fixed-work", str(tmp_path / "fix2/a/work"), "--out", str(ROOT), "--cap-usd", "5"])
    assert e.value.code == 2 and not inside.exists()


def test_a_second_run_on_the_same_fixed_work_is_refused_while_the_lock_is_held(stub, monkeypatch):
    import fcntl
    tmp_path = stub
    work = tmp_path / "fix/a/work"
    work.mkdir(parents=True)
    held = open(work / ".eff-fixed-work", "a")
    fcntl.flock(held, fcntl.LOCK_EX)
    try:
        assert run(load("eff_route_runs_lock"), tmp_path, monkeypatch) == 2
    finally:
        held.close()
    assert not (tmp_path / "calls.jsonl").exists()


def test_the_cli_total_cost_is_the_fallback_when_the_transcript_gives_none(stub, monkeypatch):
    tmp_path = stub
    # a transcript with no usage line: the cost comes from the CLI's own total_cost_usd
    script = STUB_CLAUDE.replace('"usage": {"input_tokens": 1000, "output_tokens": 100, "cache_read_input_tokens": 0}', '"usage": {}').replace('"usage": {"input_tokens": 1, "output_tokens": 1}', '"usage": {}')
    (tmp_path / "bin/claude").write_text(script)
    assert run(load("eff_route_runs_cost"), tmp_path, monkeypatch) == 0
    assert [l["cost_usd"] for l in lines_of(tmp_path)] == [0.01, 0.01, 0.01]
    assert all(l["listed"] == 1 for l in lines_of(tmp_path))


# ------------------------------------------------------------------ --pass-env

def run_pass(tmp_path, monkeypatch, names, label="base1"):
    extra = []
    for n in names:
        extra += ["--pass-env", n]
    return run(load("eff_route_runs_pass_" + "_".join(names).lower()), tmp_path, monkeypatch, label=label, extra=extra)


def test_a_passed_allowed_name_reaches_the_child_and_only_its_name_is_recorded(stub, monkeypatch):
    tmp_path = stub
    monkeypatch.setenv("CLAUDE_CODE_OAUTH_TOKEN", "secret-token-value")
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "https://gateway.example")
    assert run_pass(tmp_path, monkeypatch, ["CLAUDE_CODE_OAUTH_TOKEN", "ANTHROPIC_BASE_URL"]) == 0
    env = set(calls_of(tmp_path)[0]["env"])
    assert {"CLAUDE_CODE_OAUTH_TOKEN", "ANTHROPIC_BASE_URL"} <= env and "CLAUDE_CODE_SOMETHING" not in env
    lines = lines_of(tmp_path)
    assert all(l["passed_env"] == ["ANTHROPIC_BASE_URL", "CLAUDE_CODE_OAUTH_TOKEN"] for l in lines)
    assert "secret-token-value" not in (tmp_path / "out/routes.jsonl").read_text()
    assert "gateway.example" not in (tmp_path / "out/routes.jsonl").read_text()
    # the same label refuses to resume with other names
    assert run_pass(tmp_path, monkeypatch, ["CLAUDE_CODE_OAUTH_TOKEN"]) == 2


def test_a_custom_token_name_is_allowed(stub, monkeypatch):
    monkeypatch.setenv("CLAUDE_CODE_SESSION_TOKEN", "x")
    assert run_pass(stub, monkeypatch, ["CLAUDE_CODE_SESSION_TOKEN"]) == 0


@pytest.mark.parametrize("name", ["PATH", "GITHUB_TOKEN", "CLAUDE_CONFIG_DIR", "CLAUDE_CODE_USE_BEDROCK", "OPENROUTER_API_KEY"])
def test_a_passed_name_outside_the_list_is_refused(stub, monkeypatch, name):
    monkeypatch.setenv(name, "x")
    assert run_pass(stub, monkeypatch, [name]) == 2
    assert not (stub / "calls.jsonl").exists()


@pytest.mark.parametrize("name", ["ANTHROPIC_BASE_URL", "ANTHROPIC_AUTH_TOKEN"])
def test_an_openrouter_value_is_refused_in_any_case(stub, monkeypatch, name):
    monkeypatch.setenv(name, "https://OpenRouter.ai/api")
    assert run_pass(stub, monkeypatch, [name]) == 2
    assert not (stub / "calls.jsonl").exists()


def test_the_api_key_is_refused_even_when_passed(stub, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-x")
    assert run_pass(stub, monkeypatch, ["ANTHROPIC_API_KEY"]) == 2
    assert run_pass(stub, monkeypatch, []) == 2
    assert not (stub / "calls.jsonl").exists()


def test_a_set_but_unpassed_variable_is_still_refused_and_a_passed_one_is_exempt(stub, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "https://gateway.example")
    assert run_pass(stub, monkeypatch, []) == 2
    assert run_pass(stub, monkeypatch, ["ANTHROPIC_BASE_URL"]) == 0


def test_a_passed_name_that_is_not_set_is_refused(stub, monkeypatch):
    monkeypatch.delenv("CLAUDE_CODE_OAUTH_TOKEN", raising=False)
    assert run_pass(stub, monkeypatch, ["CLAUDE_CODE_OAUTH_TOKEN"]) == 2


def test_compare_refuses_labels_that_differ_in_passed_env():
    lines = planted(["a", "b"], ["a", "b"], ["a", "b"])
    for l in lines:
        if l["label"] == "it":
            l["passed_env"] = ["ANTHROPIC_BASE_URL"]
    with pytest.raises(ValueError):
        load().compare(lines, ["b1", "b2"], "it")
