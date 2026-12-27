"""Tests of what the runtime records with the existing recorder (scripts/evidence.py): a use per run, and the
person's verdict on it; and of the key a run uses, for each model: the runtime's own when it is stored, which travels only
around a run on that model, else the lab's key for the model, else none (and `auto` leaves the model out). Offline: a stand-in recorder written by the test, the stand-in tree of runtime/tests/standin_tree.py, and
stand-in key values built at run time; no credential is read or printed.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_use_and_key.py
"""
from __future__ import annotations

import ast
import importlib.util
import json
import os
import re
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

import standin_tree as st

lab = st.load("lab")
ops = st.load("ops")
ops_core = st.load("ops_core")
cli = st.load("cli")
router = st.load("router")
REPO = Path(__file__).resolve().parents[2]
RECORDER = '''import sys
with open(sys.argv[0] + ".calls", "a") as f:
    f.write(" ".join(sys.argv[1:]) + "\\n")
if "--fail" in open(sys.argv[0] + ".mode").read():
    print("the recorder refused", file=sys.stderr)
    sys.exit(1)
print("0a1b2c3d")
'''


@pytest.fixture
def tree(tmp_path, monkeypatch):
    built = st.build(tmp_path, monkeypatch, lab)
    monkeypatch.setattr(ops_core, "ROOT", str(built["tree"]))
    recorder = tmp_path / "recorder.py"
    recorder.write_text(RECORDER, encoding="utf-8")
    (tmp_path / "recorder.py.mode").write_text("ok", encoding="utf-8")
    monkeypatch.setattr(ops_core, "EVIDENCE", str(recorder))
    monkeypatch.setattr(ops_core, "_own_key", lambda variable: (None, None))  # never the real secret store
    path = str(built["project"])
    ops.accept_config(path, ops.project_config.load(path)["sha256"])
    ops.request(path, "Tell me which market to go after first.", "demo")
    return {**built, "path": path, "recorder": recorder}


def recorded(tree) -> list:
    calls = Path(str(tree["recorder"]) + ".calls")
    return calls.read_text(encoding="utf-8").splitlines() if calls.exists() else []


def test_every_run_records_a_use_with_the_model_and_adapter_of_the_routing_before_it_starts(tree):
    out = ops.run_next(tree["path"])
    lines = recorded(tree)
    assert len(lines) == 1 and lines[0].startswith("record --start --skill-dir ")
    args = lines[0].split()
    assert args[args.index("--model") + 1] == out["routing"]["model"] == "m"
    assert args[args.index("--adapter") + 1] == out["routing"]["adapter"] == "h"
    assert args[args.index("--project") + 1] == tree["path"]
    assert len(st.calls(tree["adapter"])) == 1  # the adapter ran once, after the use was recorded
    assert out["use"] == "0a1b2c3d" and ops.pending(tree["path"], out["pending_id"])["payload"]["use"] == "0a1b2c3d"
    ctx = ops_core.context(tree["path"])
    assert ctx["store"].cursor_get(ctx["conn"], f"use:{out['run_id']}") == "0a1b2c3d"
    ops.answer(tree["path"], out["pending_id"], "Portugal.")
    ops.run_next(tree["path"])
    assert len(recorded(tree)) == 2  # one use per run, also for a run made after an answer


def language_set_of(line: str):
    """The value after --language-set in a recorded call, or None when the flag is not there."""
    args = line.split()
    return args[args.index("--language-set") + 1] if "--language-set" in args else None


def project_language(tree, value: str) -> None:
    """Write the project's `language` key and accept the changed configuration."""
    path = tree["project"] / "docs" / "workbench" / "runtime.json"
    path.write_text(json.dumps({**json.loads(path.read_text(encoding="utf-8")), "language": value}), encoding="utf-8")
    ops.accept_config(tree["path"], ops.project_config.load(tree["path"])["sha256"])


@pytest.mark.parametrize("requested, key, expected", [
    (None, None, "false"), ("pt-BR", None, "true"), ("en", None, "true"), (None, "pt-BR", "true"), (None, "en", "true"),
    ("pt-BR", "en", "true")])
def test_the_use_says_whether_a_language_was_chosen_and_never_which(tree, capsys, requested, key, expected):
    """A language chosen by the request or by the project's key is `true`, `en` included; only the default is `false`."""
    if key:
        project_language(tree, key)
    if requested:
        made = ops.request(tree["path"], "Tell me which market to go after.", "demo", language=requested)
        out = ops.run_task(tree["path"], made["tasks"][0]["id"])
    else:
        out = ops.run_next(tree["path"])
    assert out["status"] == "ok"
    [line] = recorded(tree)
    assert language_set_of(line) == expected
    assert not {"pt-BR", "en"} & set(line.split())
    assert "pt-BR" not in capsys.readouterr().err


@pytest.mark.parametrize("refusal", [lambda: ops_core.OpsError("the row cannot be read", 1), lambda: KeyError("task_id"),
                                     lambda: sqlite3.OperationalError("database is locked")])
def test_a_row_that_cannot_be_read_records_the_use_without_the_flag_and_the_run_goes_on(tree, monkeypatch, capsys, refusal):
    real = ops_core._stored

    def stored(ctx, function, *args, **kwargs):
        if sys._getframe(1).f_code.co_name == "_use_start" and function.__name__ == "task_run_get":
            raise refusal()
        return real(ctx, function, *args, **kwargs)

    monkeypatch.setattr(ops_core, "_stored", stored)
    write_instructions(tree, RULES)
    out = ops.run_next(tree["path"])
    assert (out["status"], out["use"]) == ("ok", "0a1b2c3d")
    [line] = recorded(tree)
    assert language_set_of(line) is None and instructions_of(line) == "true"  # the two flags do not depend on each other
    assert f"could not be read: {type(refusal()).__name__}" in capsys.readouterr().err


RULES = "Never name a competitor.\nSign as the studio.\n"
INSTRUCTIONS = ("docs", "workbench", "instructions.md")


def instructions_of(line: str):
    """The value after --instructions-present in a recorded call, or None when the flag is not there."""
    args = line.split()
    return args[args.index("--instructions-present") + 1] if "--instructions-present" in args else None


def write_instructions(tree, text):
    """The project's instructions file holding `text`; None leaves the project without one."""
    path = tree["project"].joinpath(*INSTRUCTIONS)
    if text is not None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return path


def prompts(monkeypatch) -> list:
    """The prompt of each run the lab got; the run itself is the stand-in's."""
    seen, real = [], lab.run_skill

    def run_skill(skill, prompt, *args, **kwargs):
        seen.append(prompt)
        return real(skill, prompt, *args, **kwargs)

    monkeypatch.setattr(lab, "run_skill", run_skill)
    return seen


def one_run(tree, kind: str):
    """A task run, or the router's run of a new request."""
    if kind == "task":
        return ops.run_next(tree["path"])
    st.skill(tree["tree"], router.ROUTER_SKILL, "docs/workbench/state.md", "")
    return ops.route(tree["path"], ops.request(tree["path"], "Which market first?")["request"])


@pytest.mark.parametrize("kind", ["task"])
@pytest.mark.parametrize("text, expected", [(None, "false"), ("  \n\n", "false"), (RULES, "true")])
def test_the_use_says_whether_the_instructions_were_in_the_prompt_and_nothing_of_them(tree, monkeypatch, kind, text, expected):
    """No file and a blank file are `false`: the run received nothing. The call holds no word, hash or path of the file."""
    write_instructions(tree, text)
    seen = prompts(monkeypatch)
    one_run(tree, kind)
    [line] = recorded(tree)
    assert instructions_of(line) == expected
    [prompt] = seen
    assert ("Never name a competitor." in prompt) == (expected == "true")
    assert not set(RULES.split()) & set(line.split())
    assert "instructions.md" not in line and not re.search(r"[0-9a-f]{16}", line.replace(str(tree["project"].parent), ""))


@pytest.mark.parametrize("kind", ["task"])
@pytest.mark.parametrize("before, after, expected", [(RULES, "", "true"), (RULES, None, "true"), (None, RULES, "false")])
def test_the_flag_says_what_the_run_got_when_the_file_changes_before_the_use_is_recorded(tree, monkeypatch, kind, before, after, expected):
    write_instructions(tree, before)
    ops_runs = st.load("ops_runs")
    real = ops_runs._use_start

    def changed_first(*args, **kwargs):
        if after is None:
            write_instructions(tree, None).unlink()
        else:
            write_instructions(tree, after)
        return real(*args, **kwargs)

    monkeypatch.setattr(ops_runs, "_use_start", changed_first)
    seen = prompts(monkeypatch)
    one_run(tree, kind)
    [line] = recorded(tree)
    assert instructions_of(line) == expected
    assert ("Never name a competitor." in seen[0]) == (expected == "true")


@pytest.mark.parametrize("kind", ["task"])
def test_a_run_reads_the_file_once_so_the_flag_and_the_prompt_cannot_differ(tree, monkeypatch, kind):
    standing, reads = st.load("instructions"), []
    real = standing.read
    monkeypatch.setattr(standing, "read", lambda project: reads.append(project) or real(project))
    write_instructions(tree, RULES)
    one_run(tree, kind)
    assert len(reads) == 1 and instructions_of(recorded(tree)[0]) == "true"


def test_each_run_of_a_task_says_what_its_own_prompt_held(tree, monkeypatch):
    """The first run, the one after an answer, a failed one and its retry: each reads the file as it is at its own start."""
    seen = prompts(monkeypatch)
    first = ops.run_next(tree["path"])
    write_instructions(tree, RULES)
    ops.answer(tree["path"], first["pending_id"], "Portugal.")
    st.fail(tree["adapter"], "adapter", 99)
    failed = ops.run_next(tree["path"])
    assert failed["status"] == "failed"
    st.fail(tree["adapter"], "adapter", 0)
    write_instructions(tree, None).unlink()
    ops.retry(tree["path"], failed["ran"])
    assert ops.run_next(tree["path"])["status"] == "ok"
    assert [instructions_of(line) for line in recorded(tree)] == ["false", "true", "false"]
    assert ["Never name a competitor." in prompt for prompt in seen] == [False, True, False]


@pytest.mark.parametrize("given, expected", [(True, "true"), (False, "false"), (None, None), (RULES, None), ("true", None), (1, None)])
def test_only_a_bool_reaches_the_recorder_so_a_text_never_does(tree, given, expected):
    st.load("ops_runs")._use_start(ops_core.context(tree["path"]), 99, "demo-asks", {"model": "m", "adapter": "h"}, instructions=given)
    [line] = recorded(tree)
    assert instructions_of(line) == expected and "competitor" not in line


@pytest.mark.parametrize("kind", ["task", "router"])
def test_a_file_that_fails_a_check_records_no_use(tree, kind):
    write_instructions(tree, "a" * 4001)
    if kind == "task":
        with pytest.raises(ops.OpsError, match="instructions are too long"):
            one_run(tree, kind)
    else:
        one_run(tree, kind)
    assert recorded(tree) == [] and st.calls(tree["adapter"]) == []


def test_a_use_that_cannot_be_recorded_does_not_stop_the_run(tree, capsys):
    Path(str(tree["recorder"]) + ".mode").write_text("--fail", encoding="utf-8")
    out = ops.run_next(tree["path"])
    assert (out["status"], out["ending"], out["use"]) == ("ok", "question", None)
    assert "could not be recorded" in capsys.readouterr().err


def test_a_recorder_that_breaks_is_said_without_its_message(tree, tmp_path, monkeypatch, capsys):
    """RUN-OUT-3: on the start of a run (the terminal, or the service's log) and on a verdict."""
    ops_runs = st.load("ops_runs")
    run = ops.run_next(tree["path"])["run_id"]
    broken = tmp_path / "broken_recorder.py"
    broken.write_text("def record():\n    raise KeyError('Zanzibar owes us' + ' Zanzibar' * 100)\nrecord()\n", encoding="utf-8")
    monkeypatch.setattr(ops_runs, "_recorder", lambda: str(broken))
    said = "unexpected error KeyError at broken_recorder.py:3 > broken_recorder.py:2"
    with pytest.raises(ops.OpsError) as refused:
        ops.verdict(tree["path"], run, "worked")
    assert str(refused.value) == said
    capsys.readouterr()
    ops_runs._use_start(ops_core.context(tree["path"]), run, "demo-asks", {"model": "m", "adapter": "h"})
    assert capsys.readouterr().err.strip() == f"the use of run {run} could not be recorded: {said}"


def test_the_persons_verdict_is_recorded_on_the_use_of_that_run_and_only_once(tree):
    out = ops.run_next(tree["path"])
    got = ops.verdict(tree["path"], out["run_id"], "corrected")
    assert got == {"run_id": out["run_id"], "use": "0a1b2c3d", "verdict": "corrected"}
    assert recorded(tree)[-1] == f"record --verdict corrected --use 0a1b2c3d --project {tree['path']}"
    with pytest.raises(ops.OpsError) as again:
        ops.verdict(tree["path"], out["run_id"], "worked")
    assert again.value.code == 1 and "already has the verdict corrected" in str(again.value)
    with pytest.raises(ops.OpsError) as none:
        ops.verdict(tree["path"], out["run_id"] + 1, "worked")
    assert none.value.code == 1 and "has no recorded use" in str(none.value)
    assert cli.main(["verdict", "--project", tree["path"], "--run", str(out["run_id"]), "--word", "failed"]) == 1


def verdict_holders(text, stem):
    """The functions of one module whose source holds the word `--verdict`, found with two cheap looks and then the exact one."""
    if "--verdict" not in text:      # a function whose text holds the word is in a file whose text holds it
        return []
    lines = re.split(r"\r\n|\r|\n", text)    # the line breaks ast counts; str.splitlines also splits on \f, \v and others, which would shift the lines
    found = []
    for node in ast.walk(ast.parse(text)):
        # the lines of the function hold all of its source segment, so the cheap look never drops a function the exact one would keep
        if isinstance(node, ast.FunctionDef) and "--verdict" in "\n".join(lines[node.lineno - 1:node.end_lineno]) \
                and "--verdict" in (ast.get_source_segment(text, node) or ""):
            found.append(f"{stem}.{node.name}")
    return found


def test_the_verdict_prefilter_keeps_a_function_after_a_line_break_ast_does_not_count():
    for odd in ("\f", "\v", "\x1c", "\x85", "\u2028"):
        text = f"# a note{odd}with a break the tokenizer ignores\n\ndef early():\n    return 1\n\n\ndef late():\n    return '--verdict'\n"
        assert verdict_holders(text, "m") == ["m.late"], repr(odd)
    assert verdict_holders("def a():\n    return 1\n", "m") == []


def test_a_verdict_is_one_of_three_words_and_no_code_path_gives_one(tree):
    with pytest.raises(ops.OpsError) as wrong:
        ops.verdict(tree["path"], 1, "great")
    assert wrong.value.code == 2
    holders = []
    for file in sorted((REPO / "runtime").glob("*.py")):
        holders += verdict_holders(file.read_text(encoding="utf-8"), file.stem)
    assert set(holders) <= {"ops.verdict", "cli.run"} and "ops.verdict" in holders


FLOOR_VAR = "STANDIN_FLOOR_PASS"


def cheaper_model_reliable(monkeypatch, missing=None):
    """The model "fm" passes one stand-in variable, the stand-in skill is reliable on it with a measured usage, and it is cheaper
    than "m" in the price table, so `auto` prefers it when its key is found. The lab's lookup of "fm"'s key answers `missing`
    (the names it did not find) without the real secret store."""
    st.set_models(monkeypatch, lab, passes={"fm": [FLOOR_VAR]})
    reliable = lab.standing("demo-asks")
    reliable["models"]["fm"] = {"band": "reliable", "cause": None, "score": 0.9, "mean": 0.95, "runs": 6, "web_measured": False,
                                "usage_mean": {"input": 1000.0, "output": 200.0, "cache_read": 0.0, "cache_write": 0.0}, "source": "lab"}
    monkeypatch.setattr(lab, "standing", lambda skill: reliable)
    prices = st.load("prices")
    table = prices.load()
    table["models"]["fm"] = dict(table["models"]["m"], input_usd_per_mtok=0.1, output_usd_per_mtok=0.5)
    monkeypatch.setattr(prices, "load", lambda path=None: table)
    monkeypatch.setattr(lab, "credential_missing",
                        lambda model=None: ([FLOOR_VAR] if missing is None else missing) if model == "fm" else [])


def watch_the_key(monkeypatch) -> list:
    """What the variable of "fm"'s key holds at the moment lab.run_skill is called, per call."""
    seen, real = [], lab.run_skill

    def run_skill(*args, **kwargs):
        seen.append((kwargs.get("model"), os.environ.get(FLOOR_VAR)))
        return real(*args, **kwargs)

    monkeypatch.setattr(lab, "run_skill", run_skill)
    return seen


def test_a_run_carries_the_runtimes_own_key_for_its_model_and_the_environment_is_restored(tree, monkeypatch):
    lab_value, own_value = "lab-" + "x" * 12, "own-" + "y" * 12
    cheaper_model_reliable(monkeypatch, missing=[])  # the lab's key is there too: the runtime's own wins
    monkeypatch.setattr(ops_core, "_own_key", lambda variable: (own_value, None) if variable == FLOOR_VAR else (None, None))
    seen = watch_the_key(monkeypatch)
    monkeypatch.setenv(FLOOR_VAR, lab_value)
    out = ops.run_next(tree["path"])
    assert out["routing"]["model"] == "fm" and out["routing"]["key"] == "runtime" and seen == [("fm", own_value)]
    assert os.environ.get(FLOOR_VAR) == lab_value
    assert own_value not in json.dumps(out) and own_value not in json.dumps(ops.pending(tree["path"], out["pending_id"]))
    ops.answer(tree["path"], out["pending_id"], "Portugal.")
    monkeypatch.delenv(FLOOR_VAR)
    ops.run_next(tree["path"])
    assert seen[-1] == ("fm", own_value) and FLOOR_VAR not in os.environ


def test_without_a_key_of_its_own_a_run_uses_the_labs_key_for_its_model_and_the_runtime_sets_nothing(tree, monkeypatch):
    lab_value = "lab-" + "x" * 12
    cheaper_model_reliable(monkeypatch, missing=[])
    seen = watch_the_key(monkeypatch)
    monkeypatch.setenv(FLOOR_VAR, lab_value)  # the lab's key, as the lab's lookup finds it
    out = ops.run_next(tree["path"])
    assert out["status"] == "ok" and out["routing"]["model"] == "fm" and out["routing"]["key"] == "lab"
    assert seen == [("fm", lab_value)]
    assert os.environ.get(FLOOR_VAR) == lab_value
    assert ops.pending(tree["path"], out["pending_id"])["payload"]["routing"]["key"] == "lab"
    shown = ops.proof(tree["path"], "demo-writes")["skills"]["demo-writes"]
    assert (shown["model"], shown["key"]) == ("fm", "lab")


def test_without_any_key_auto_leaves_the_model_out_and_says_why(tree, monkeypatch):
    cheaper_model_reliable(monkeypatch)  # the lab's lookup finds nothing for "fm" either
    seen = watch_the_key(monkeypatch)
    out = ops.run_next(tree["path"])
    assert out["routing"]["model"] == "m" and out["routing"]["bands"]["fm"] == "reliable"
    assert out["routing"]["key"] == "lab" and seen == [("m", None)]
    reasons = out["routing"]["reasons"]
    assert any(r.startswith("fm is reliable for this skill but no key was found for it") for r in reasons)
    why = [r for r in reasons if r.startswith("no key for fm: ")]
    assert len(why) == 1 and "WB_RUNTIME_KEY_STANDIN_FLOOR_PASS" in why[0] and "is not stored" in why[0]
    assert f"({FLOOR_VAR}) is neither set nor in the secret store" in why[0]
    monkeypatch.setattr(ops_core, "_own_key", lambda variable: (None, "the secret resolver could not be used: ImportError"))
    shown = ops.proof(tree["path"], "demo-writes")["skills"]["demo-writes"]
    assert shown["model"] == "m"
    assert any("the secret resolver could not be used: ImportError" in r for r in shown["reasons"])


def test_a_model_the_person_names_that_has_no_key_does_not_start(tree, monkeypatch):
    cheaper_model_reliable(monkeypatch)
    with pytest.raises(ops.OpsError) as raised:
        ops.run_next(tree["path"], model="fm")
    assert "no key was found for fm" in str(raised.value) and "STANDIN_FLOOR_PASS" in str(raised.value)


def test_the_lab_lookup_of_a_models_key_returns_names_and_puts_the_environment_back(monkeypatch):
    found = "found-" + "z" * 12

    class Lookup:
        def resolve_pass_env(self, names):  # the lab's lookup fills what it finds, as resolve_pass_env does
            os.environ["STANDIN_FOUND"] = found
            return ["STANDIN_FOUND (stand-in)"]

    monkeypatch.setattr(lab, "LAB", Lookup())
    monkeypatch.setattr(lab, "reference", lambda model=None: {"pass_env": ["STANDIN_FOUND", "STANDIN_ABSENT"]})
    monkeypatch.delenv("STANDIN_FOUND", raising=False)
    monkeypatch.delenv("STANDIN_ABSENT", raising=False)
    assert lab.credential_missing("fm") == ["STANDIN_ABSENT"]
    assert "STANDIN_FOUND" not in os.environ  # the value the lookup found is not kept
    monkeypatch.setenv("STANDIN_FOUND", "before")
    assert lab.credential_missing("fm") == ["STANDIN_ABSENT"] and os.environ["STANDIN_FOUND"] == "before"


def test_the_key_value_never_appears_in_what_the_operation_prints_or_logs(tree, monkeypatch, capsys):
    own_value = "own-" + "q" * 16
    cheaper_model_reliable(monkeypatch, missing=[])
    monkeypatch.setattr(ops_core, "_own_key", lambda variable: (own_value, None) if variable == FLOOR_VAR else (None, None))
    assert cli.main(["proof", "--project", tree["path"], "--skill", "demo-asks"]) == 0
    assert cli.main(["run-next", "--project", tree["path"]]) == 0
    assert cli.main(["status", "--project", tree["path"]]) == 0
    printed = capsys.readouterr()
    assert '"key": "runtime"' in printed.out
    assert own_value not in printed.out and own_value not in printed.err
    for folder in (tree["data"], tree["db"].parent, tree["project"]):
        for file in Path(folder).rglob("*"):
            if file.is_file():
                assert own_value.encode() not in file.read_bytes(), file


def test_the_runtimes_secret_is_registered_in_the_form_the_resolver_accepts():
    spec = importlib.util.spec_from_file_location("workbench_secret_resolver_key_test",
                                                  REPO / "providers" / "secrets" / "resolver.py")
    resolver = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = resolver  # its dataclasses look their module up by name
    try:
        spec.loader.exec_module(resolver)
    except Exception as e:  # the resolver's header asks for a newer interpreter than some test runs have
        pytest.skip(f"the resolver cannot be imported on this interpreter: {type(e).__name__}")
    registry = REPO / "runtime" / "secrets.json"
    assert resolver.register_file(registry) == ["WB_RUNTIME_KEY_OPENROUTER_API_KEY", "WB_RUNTIME_KEY_CLAUDE_CODE_OAUTH_TOKEN"]
    assert set(json.loads(registry.read_text(encoding="utf-8"))) == {"secrets"}
    # one secret for each variable a model's credential travels under: the name is the variable's, behind the prefix
    assert ops_core.own_key_name("OPENROUTER_API_KEY") == "WB_RUNTIME_KEY_OPENROUTER_API_KEY"
    assert resolver.REGISTRY["WB_RUNTIME_KEY_OPENROUTER_API_KEY"].store_username == "runtime-floor"  # a key stored before the rename keeps working


def test_the_recorder_still_has_the_interface_the_runtime_calls():
    text = (REPO / "scripts" / "evidence.py").read_text(encoding="utf-8")
    assert "record --start --skill-dir" in text and "--model" in text and "--adapter" in text
    found = re.search(r"record --verdict ([a-z|]+) --use", text)
    assert found and tuple(found.group(1).split("|")) == ops.VERDICTS


def test_the_real_recorder_writes_a_use_line_for_a_run_of_the_runtime(tmp_path):
    model = lab.reference()["model"]
    project = tmp_path / "project"
    project.mkdir()
    done = subprocess.run([sys.executable, str(REPO / "scripts" / "evidence.py"), "record", "--start", "--skill-dir",
                           str(REPO / "skills" / "biz-market-analysis"), "--project", str(project), "--model", model],
                          capture_output=True, text=True, check=False)
    use = done.stdout.strip()
    assert done.returncode == 0 and re.fullmatch(r"[0-9a-f]{8}", use), done.stderr
    lines = [json.loads(line) for line in
             (project / ".workbench-local" / "evidence" / "biz-market-analysis.jsonl").read_text(encoding="utf-8").splitlines()]
    assert lines[-1]["model"] == model
