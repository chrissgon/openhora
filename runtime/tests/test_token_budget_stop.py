"""Tests of a run its key proxy stopped at its token budget (issue 1572): it ends with one start and no pause of the account, on every
adapter, while an account that is really exhausted still pauses. The run is the lab's own (evals/run_attempts.py) with a stand-in
adapter; the count is the one the real key proxy class writes. Offline (no model, no container). Invented names only.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_token_budget_stop.py
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

import standin_tree as st
from test_flow_task_limits import approved_task, with_limit
from test_ops_flows import world  # noqa: F401  (the fixture of the flows' tests)

lab = st.load("lab")
ops = st.load("ops")
phrases = st.load("phrases")

BUDGET = 5000000
SUFFIX = " (the key proxy stopped the run at its token budget)"
# The reply and the result of the reference tool when a call is answered with a 429, as its adapter writes raw.json.
RAW = {"type": "result", "subtype": "success", "is_error": True, "api_error_status": 429, "result": "API Error: Request rejected (429)"}

# One word of plan.txt for each start: what the adapter does. "none" leaves no raw.json, as the other adapter, which writes none.
ADAPTER = r'''
here="$(dirname "$0")"; prompt="$2"; out="$8"
if grep -q "Reply with the single word: ok" "$prompt"; then echo probe >> "$here/probes.txt"; echo ok > "$out/response.md"; exit 0; fi
echo start >> "$here/starts.txt"
word=$(sed -n "$(wc -l < "$here/starts.txt")p" "$here/plan.txt")
echo '{"total_tokens": 100, "duration_ms": 5, "cost_usd": 0.01}' > "$out/timing.json"
case "$word" in
  429) cp "$here/raw.json" "$out/raw.json"; exit 1 ;;
  none) echo "the call was refused" >&2; exit 1 ;;
  timeout) sleep 30 ;;
  *) echo "Done." > "$out/response.md" ;;
esac
'''


def key_proxy():
    spec = importlib.util.spec_from_file_location("keyproxy_of_1572", st.REPO / "evals" / "container" / "keyproxy" / "keyproxy.py")
    module = importlib.util.module_from_spec(spec)
    writes = sys.dont_write_bytecode
    sys.dont_write_bytecode = True  # a cache folder in evals/container/ would change the definition's hash
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = writes
    return module


def count(tokens: int, refused: int = 0, reserved: int = 0) -> dict:
    """What the key proxy's own Meter writes after `tokens` tokens and `refused` requests it turned away at the budget."""
    meter = key_proxy().Meter(run="r", model="m", budget=BUDGET)
    meter.counts["cache_read"], meter.reserved = tokens, reserved
    assert [meter.admit(1) for _ in range(refused)] == [0] * refused
    return meter.snapshot()


REACHED, BELOW = count(BUDGET, refused=11), count(1000)


def meters(monkeypatch, *found) -> None:
    """The count each start of the model leaves, in order, then none; None is a start with no meter.json."""
    kit, left = lab.load(), list(found)

    def write(out_dir, box):
        if "Reply with the single word: ok" not in Path(out_dir).parent.joinpath("prompt.md").read_text(encoding="utf-8"):
            box["meter"] = left.pop(0) if left else None      # what the executor hands back, then the file
            kit.place_meter(out_dir, box["meter"])
    monkeypatch.setattr(kit, "write_meter", write)      # no key proxy on this machine


def plan_starts(world, *words, markers=("\"api_error_status\": 429",)) -> None:
    adapter = world["adapter"]
    (adapter / "run-prompt.sh").write_text(ADAPTER, encoding="utf-8")
    (adapter / "raw.json").write_text(json.dumps(RAW), encoding="utf-8")
    (adapter / "plan.txt").write_text("".join(f"{w}\n" for w in words), encoding="utf-8")
    (adapter / "eval.json").write_text(json.dumps({**st.EVAL_JSON, "account_limit": list(markers)}), encoding="utf-8")


def starts(world) -> int:
    return len((world["adapter"] / "starts.txt").read_text(encoding="utf-8").split())


def paused(world, tmp_path) -> bool:
    return (world["adapter"] / "probes.txt").exists() or bool(list((tmp_path / "locks").glob("pause-*.json")))


def run_task(world, **limits):
    approved_task(world, with_limit(**(limits or {"timeout_seconds": 60})))
    return ops.run_next(world["path"])


@pytest.mark.parametrize("adapter, word", [("claude-code", "429"), ("agents-dir", "none")])
def test_a_task_stopped_at_the_token_budget_ends_with_one_start_and_no_pause(world, tmp_path, monkeypatch, adapter, word):
    markers = json.loads((st.REPO / "adapters" / adapter / "eval.json").read_text(encoding="utf-8"))["account_limit"]
    plan_starts(world, word, word, word, word, "ok", markers=markers)
    meters(monkeypatch, *[REACHED] * 4)
    out = run_task(world)
    assert starts(world) == 1 and not paused(world, tmp_path)
    assert out["status"] == "failed" and out["failure"]["kind"] == "adapter" and out["failure"]["reason"].endswith(SUFFIX)


def test_a_request_turned_away_for_the_reserved_tokens_is_the_budget_too(world, tmp_path, monkeypatch):
    found = count(BUDGET - 1000, refused=1, reserved=32000)
    assert found["budget_reached"] is False and found["refused"]["budget"] == 1
    plan_starts(world, "429", "ok")
    meters(monkeypatch, found)
    out = run_task(world)
    assert starts(world) == 1 and not paused(world, tmp_path) and out["failure"]["reason"].endswith(SUFFIX)


def test_a_timeout_at_the_token_budget_is_not_tried_again(world, tmp_path, monkeypatch):
    plan_starts(world, "timeout", "ok")
    meters(monkeypatch, REACHED)
    out = run_task(world, timeout_seconds=1)
    assert starts(world) == 1 and not paused(world, tmp_path) and out["failure"]["kind"] == "timeout"


@pytest.mark.parametrize("found", [BELOW, None, {"lost": True}, {"budget_reached": True}, {**BELOW, "refused": {"budget": True}}],
                         ids=["below", "missing", "lost", "not a count", "damaged"])
def test_a_429_that_is_not_the_budget_still_pauses_the_account(world, tmp_path, monkeypatch, found):
    plan_starts(world, "429", "ok")
    meters(monkeypatch, found)
    out = run_task(world)
    assert starts(world) == 2 and paused(world, tmp_path) and out["status"] == "ok"


def test_the_count_of_an_earlier_start_does_not_end_a_later_one(world, tmp_path, monkeypatch):
    plan_starts(world, "none", "ok")
    meters(monkeypatch, BELOW, REACHED)      # the second start answers although its count is at the budget: it is the result
    assert run_task(world)["status"] == "ok" and starts(world) == 2
    dest = tmp_path / "data" / "again"
    (dest / "outputs").mkdir(parents=True)
    (dest / "outputs" / "meter.json").write_text(json.dumps(REACHED), encoding="utf-8")
    (world["adapter"] / "starts.txt").unlink()
    plan_starts(world, "429", "ok")
    meters(monkeypatch, None)      # this start leaves no count: the file of the earlier call is not read for it
    with lab.session():
        out = lab.run_skill("demo-asks", "please\n", [], str(dest))
    assert out["status"] == "ok" and out["counts"]["pauses"] == 1 and starts(world) == 2


def test_a_call_with_no_tools_ends_the_same_way(world, tmp_path, monkeypatch):
    plan_starts(world, "429", "ok")
    meters(monkeypatch, REACHED)
    with lab.session():
        out = lab.run_skill(None, "please\n", [], str(tmp_path / "data" / "call"), no_tools=True)
    assert (out["status"], out["failure"]["kind"], out["counts"]["attempts"], out["counts"]["adapter_failures"]) == ("failed", "adapter", 1, 1)
    assert starts(world) == 1 and not paused(world, tmp_path) and out["reported"]["total_tokens"] == BUDGET


def test_one_start_says_the_run_failed_and_not_that_the_account_is_exhausted(world, tmp_path, monkeypatch):
    plan_starts(world, "429", "ok")
    meters(monkeypatch, REACHED)
    with lab.session():
        out = lab.run_skill("demo-asks", "please\n", [], str(tmp_path / "data" / "paid"), one_start=True, retries=0)
    assert out["failure"]["kind"] == "adapter" and starts(world) == 1 and not paused(world, tmp_path)


def test_the_tasks_own_cost_limit_keeps_its_sentence(world, monkeypatch):
    plan_starts(world, "429", "ok")
    meters(monkeypatch, REACHED)
    out = run_task(world, max_cost_usd=0.01)
    assert starts(world) == 1 and out["failure"]["reason"] == phrases.en("TASK_COST_STOPPED").format(spent="0.01", limit="0.01")


def test_a_stop_asked_by_a_person_is_still_a_stop(world, tmp_path, monkeypatch):
    plan_starts(world, "429", "ok")
    meters(monkeypatch, REACHED)
    kit = lab.load()
    write = kit.write_meter
    monkeypatch.setattr(kit, "write_meter", lambda out_dir, box: (write(out_dir, box), kit.STOPPING.set()))
    try:
        with lab.session():
            out = lab.run_skill("demo-asks", "please\n", [], str(tmp_path / "data" / "stopped"))
    finally:
        kit.STOPPING.clear()
    assert out["failure"]["kind"] == "stopped" and starts(world) == 1


def test_a_stop_that_arrives_while_the_folders_return_is_still_a_stop(world, tmp_path, monkeypatch):
    plan_starts(world, "429", "ok")
    meters(monkeypatch, REACHED)
    kit = lab.load()
    give_back = kit.return_run
    monkeypatch.setattr(kit, "return_run", lambda root: (give_back(root), kit.STOPPING.set()))
    try:
        with lab.session():
            out = lab.run_skill("demo-asks", "please\n", [], str(tmp_path / "data" / "stopped"))
    finally:
        kit.STOPPING.clear()
    assert out["failure"]["kind"] == "stopped" and starts(world) == 1


@pytest.mark.parametrize("adapter, word", [("claude-code", "429"), ("agents-dir", "none")])
def test_the_labs_own_test_of_a_skill_tries_again_as_often_on_every_adapter_and_pauses_nothing(tmp_path, monkeypatch, capsys,
                                                                                             adapter, word):
    """The lab's own test keeps its retries (its grade of such a run is issue 1109); it pauses no account (issue 1572, part B)."""
    tree = st.build(tmp_path, monkeypatch, lab)
    (tree["tree"] / "skills" / "demo-asks" / "evals" / "evals.json").write_text(
        json.dumps({"evals": [{"id": 1, "prompt": "please\n", "assertions": ["a"]}]}), encoding="utf-8")
    markers = json.loads((st.REPO / "adapters" / adapter / "eval.json").read_text(encoding="utf-8"))["account_limit"]
    plan_starts(tree, word, word, word, word, "ok", markers=markers)
    meters(monkeypatch, *[REACHED] * 4)
    st.load_runner().main(["--skill", "demo-asks", "--harness", "h", "--model", "m", "--runs", "1", "--only", "with", "--no-grade",
                           "--retries", "2"])
    capsys.readouterr()
    bench = json.loads((tree["tree"] / "evals-workspace" / "demo-asks" / "iteration-1" / "benchmark.json").read_text(encoding="utf-8"))
    counts = bench["counts"]["m"]["with_skill"]
    assert bench["infra_failures"] and starts(tree) == 3 and not paused(tree, tmp_path)
    assert (counts["pauses"], counts["adapter_failures"]) == (0, 3)
