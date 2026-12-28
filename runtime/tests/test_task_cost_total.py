"""Tests of a task's cost limit over every start of its run (issue 1458): after a pause of the account or a retry, the new start gets only what
is left of the limit, and no start is made when what is left is too little or the spend is not known. The run is the lab's own
(evals/run_attempts.py) with a stand-in adapter that records the amount each start was given and spends what a plan file says. Offline (no
model, no container). Invented names only.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_task_cost_total.py
"""
from __future__ import annotations

import pytest

import standin_tree as st
from test_flow_task_limits import approved_task, with_limit
from test_ops_flows import world  # noqa: F401  (the fixture of the flows' tests)

lab = st.load("lab")
ops = st.load("ops")
ops_core = st.load("ops_core")
ops_models = st.load("ops_models")
ops_runs = st.load("ops_runs")
phrases = st.load("phrases")
refusal_note = st.load("refusal_note")

# One line of plan.txt for each start, "<kind> <cost>": the cost the adapter reports, "-" for a start that leaves no timing.json.
ADAPTER = r'''
here="$(dirname "$0")"; prompt="$2"; out="$8"
if grep -q "Reply with the single word: ok" "$prompt"; then echo probe >> "$here/probes.txt"; echo ok > "$out/response.md"; exit 0; fi
max=none
while [ $# -gt 0 ]; do [ "$1" = "--max-cost-usd" ] && max="$2"; shift; done
echo "$max" >> "$here/limits.txt"
set -- $(sed -n "$(($(wc -l < "$here/limits.txt")))p" "$here/plan.txt")
[ "$2" = "-" ] || echo "{\"total_tokens\": 100, \"duration_ms\": 5, \"cost_usd\": $2}" > "$out/timing.json"
case "$1" in
  limit) echo "usage limit reached" >&2; exit 1 ;;
  adapter) echo "the provider is down" >&2; exit 1 ;;
  early) echo "Let me just read the template first." > "$out/response.md"; exit 0 ;;
  timeout) sleep 30 ;;
  *) echo "Done." > "$out/response.md" ;;
esac
'''


FAILS_AS = {"limit": "adapter", "adapter": "adapter", "early": "early_end"}     # the failure kind of the last start


def plan_starts(world, *starts) -> None:
    (world["adapter"] / "run-prompt.sh").write_text(ADAPTER, encoding="utf-8")
    (world["adapter"] / "plan.txt").write_text("".join(f"{s}\n" for s in starts), encoding="utf-8")


def given(world) -> list:
    """The --max-cost-usd each start received, in order."""
    return (world["adapter"] / "limits.txt").read_text().split()


def run(world, *starts, **limits):
    approved_task(world, with_limit(**(limits or {"max_cost_usd": 0.5})))
    plan_starts(world, *starts)
    return ops.run_next(world["path"])


def said(key, **fields) -> str:
    return phrases.en(key).format(**fields)


def test_after_a_pause_the_new_start_gets_what_is_left(world):
    out = run(world, "limit 0.20", "ok 0.01")
    assert given(world) == ["0.50", "0.30"] and out["status"] == "ok"


@pytest.mark.parametrize("kind", ["early", "adapter"])
def test_a_retry_gets_what_is_left(world, kind):
    out = run(world, f"{kind} 0.20", f"{kind} 0.20", "ok 0.01")
    assert given(world) == ["0.50", "0.30"]  # 0.10 is left, less than one start has spent: no third start
    assert out["failure"] == {"kind": FAILS_AS[kind], "reason": said("TASK_COST_STOPPED", spent="0.40", limit="0.50")}


def test_a_retry_after_a_timeout_reads_the_key_proxys_meter(world, monkeypatch):
    kit = lab.load()
    meter = {"input": 100000, "output": 0, "cache_read": 0, "cache_write": 0, "unknown_responses": 0}
    monkeypatch.setattr(kit, "write_meter", lambda out_dir, box: kit.place_meter(out_dir, meter))  # no key proxy on this machine
    price = {"input_usd_per_mtok": 2.0, "output_usd_per_mtok": 2.0, "cache_read_usd_per_mtok": 2.0, "cache_write_usd_per_mtok": 2.0}
    monkeypatch.setattr(ops_models, "price_table", lambda ctx: ({"models": {"m": price}}, 90))
    out = run(world, "timeout -", "ok 0.01", max_cost_usd=0.5, timeout_seconds=1)
    assert given(world) == ["0.50", "0.30"] and out["status"] == "ok"


def test_a_pause_with_too_little_left_ends_at_once_and_says_what_was_spent(world):
    out = run(world, "limit 0.49", "ok 0.01")
    assert given(world) == ["0.50"] and not (world["adapter"] / "probes.txt").exists()  # it did not wait for the account
    assert out["failure"] == {"kind": "adapter", "reason": said("TASK_COST_PAUSED", spent="0.49", limit="0.50")}


def test_a_pause_before_anything_was_spent_waits_and_starts_with_the_whole_limit(world):
    out = run(world, "limit 0", "ok 0.01")
    assert given(world) == ["0.50", "0.50"] and (world["adapter"] / "probes.txt").exists() and out["status"] == "ok"


@pytest.mark.parametrize("kind", ["limit", "adapter", "early"])
def test_an_unknown_spend_starts_nothing(world, kind):
    out = run(world, f"{kind} -", "ok 0.01")
    assert given(world) == ["0.50"] and out["failure"] == {"kind": FAILS_AS[kind], "reason": said("TASK_COST_UNKNOWN", limit="0.50")}


def test_the_pause_still_holds_every_other_run(world, tmp_path):
    run(world, "limit 0.49", "ok 0.01")
    assert list((tmp_path / "locks").glob("pause-*.json"))
    with lab.session():
        other = lab.run_skill("demo-asks", "please\n", [], str(tmp_path / "data" / "other"))
    assert other["status"] == "ok" and (world["adapter"] / "probes.txt").exists()  # it waited until the account answered


def test_the_limit_of_a_paid_key_is_shared_by_the_starts_of_a_task_that_names_none(world, monkeypatch):
    monkeypatch.setattr(ops_runs, "_budget", lambda *a, **k: 0.5)      # before #1590 each start was given the whole 0.50
    out = run(world, "limit 0.20", "adapter 0.20", "ok 0.01", timeout_seconds=60)
    assert given(world) == ["0.50", "0.30"] and out["status"] == "failed" and out["failure"]["reason"].endswith(lab.NOT_ALLOWED)


def test_the_days_smaller_budget_is_the_limit_the_starts_share(world, monkeypatch):
    monkeypatch.setattr(ops_runs, "_budget", lambda *a, **k: 0.3)
    run(world, "adapter 0.10", "adapter 0.10", "ok 0.01")
    assert given(world) == ["0.30", "0.20", "0.10"]


@pytest.mark.parametrize("key, fields", [("TASK_COST_STOPPED", {"spent": "0.40", "limit": "0.50"}),
                                         ("TASK_COST_PAUSED", {"spent": "0.49", "limit": "0.50"}),
                                         ("TASK_COST_UNKNOWN", {"limit": "0.50"})])
def test_the_note_is_said_in_the_persons_language(key, fields):
    stored = said(key, **fields)
    row = {"id": 1, "state": "failed", "note": stored}
    with phrases.scope("pt-BR"):
        portuguese = phrases.text(key, **fields)
    assert portuguese != stored and refusal_note.note(row, tag="pt-BR") == portuguese
    with phrases.scope("pt-BR"):
        assert refusal_note.whole([{**row, "note": portuguese}]) == {1: portuguese.rstrip(".")}
    for other in (stored.replace("0.50", "much"), stored + " And more."):  # not exactly the sentence: shown as it is
        assert refusal_note.note({**row, "note": other}, tag="pt-BR") == other


def test_the_plan_says_new_tries_included(world):
    item, _row = approved_task(world)
    assert "Limits of a task: Scan: at most $0.5 a run, new tries included, at most 600 s a run." in item["body"]


# --- the review's cases ----------------------------------------------------------------------------------------------------------------


def test_a_start_that_fails_before_the_model_is_reached_counts_as_nothing_and_is_tried_again(world, monkeypatch):
    kit = lab.load()
    real, calls = kit.run_group, []

    def run_group(cmd, *args, **kwargs):     # the key proxy cannot start: what run_group returns then, read by the real run_failure
        if cmd[0] == "bash":
            calls.append(cmd)
        if cmd[0] == "bash" and len(calls) == 1:
            return kit.subprocess.CompletedProcess(cmd, 1, "", "Error: cannot create the run's network: all predefined address pools have been fully subnetted\n")
        return real(cmd, *args, **kwargs)

    monkeypatch.setattr(kit, "run_group", run_group)
    out = run(world, "ok 0.01")
    assert len(calls) == 2 and given(world) == ["0.50"] and out["status"] == "ok"


NOT_ALLOWED = "the run stopped: what is left of its spending limit does not allow another start"
NOT_KNOWN = "the run stopped: what it spent is not known, so it was not started again"


@pytest.mark.parametrize("start, note", [("adapter 0.20", f"adapter exit 1: the provider is down; {NOT_ALLOWED}"),
                                         ("limit 0.29", f"adapter exit 1: usage limit reached; {NOT_ALLOWED}"),
                                         ("adapter -", f"adapter exit 1: the provider is down; {NOT_KNOWN}")],
                         ids=["stopped", "paused", "unknown"])
def test_when_the_limit_is_not_the_tasks_own_the_note_says_the_last_reason_and_that_a_limit_stopped_the_run(world, monkeypatch, start, note):
    monkeypatch.setattr(ops_runs, "_budget", lambda *a, **k: 0.3)
    _item, row = approved_task(world, with_limit(max_cost_usd=0.5))
    plan_starts(world, start, "ok 0.01")
    out = ops.run_next(world["path"])
    assert given(world) == ["0.30"] and out["failure"] == {"kind": "adapter", "reason": note}
    stored = ops.task(world["path"], row["id"])["task"]["note"]
    assert stored == note and "task's cost limit" not in stored and refusal_note._cost_said(stored) is None


def test_when_the_limit_is_not_the_tasks_own_an_early_end_keeps_its_kind(world, monkeypatch):
    monkeypatch.setattr(ops_runs, "_budget", lambda *a, **k: 0.3)
    out = run(world, "early 0.20", "ok 0.01")
    assert out["failure"]["kind"] == "early_end" and out["failure"]["reason"].startswith("the model ended its turn early on all 1 attempt(s): ")
    assert out["failure"]["reason"].endswith(f"; {NOT_ALLOWED}")


def test_what_is_left_is_rounded_down_to_the_cent(world):
    run(world, "adapter 0.105", "ok 0.01")
    assert given(world) == ["0.50", "0.39"]


def test_a_small_limit_keeps_its_retry(world):
    run(world, "adapter 0.02", "ok 0.01", max_cost_usd=0.06)
    assert given(world) == ["0.06", "0.04"]


def test_a_failure_after_a_pause_is_not_blamed_on_the_account(world):
    out = run(world, "limit 0.10", "adapter 0.25", "ok 0.01")
    assert given(world) == ["0.50", "0.40"] and out["failure"]["reason"] == said("TASK_COST_STOPPED", spent="0.35", limit="0.50")


def left_after(tmp_path, limit, *spent):
    """The amount the facade's hook gives the next start after attempts that spent `spent`; raises its stop."""
    for n, _ in enumerate(spent, 1):
        (tmp_path / f"failed-{n}").mkdir()
    spec = {"max_cost": limit}
    amounts = iter(spent)
    lab._cost_left(str(tmp_path), spec, {"attempts": len(spent), "pauses": 0}, lambda folder: next(amounts))()
    return spec["max_cost"]


@pytest.mark.parametrize("spent", [(0.01,) * 47, (1e308, 1e308), (0.6,)], ids=["under the floor", "past what a number holds", "over the limit"])
def test_no_start_under_the_floor_or_past_the_limit(tmp_path, spent):     # 47 times 0.01 leaves 0.03: more than one start spent, less than the floor
    with pytest.raises(lab._CostStop):
        left_after(tmp_path, "0.50", *spent)


def test_the_note_of_a_task_that_did_not_fail_is_not_translated():
    stored = said("TASK_COST_UNKNOWN", limit="0.50")
    assert refusal_note.note({"id": 1, "state": "ready", "note": stored}, tag="pt-BR") == stored


def test_an_amount_in_other_digits_is_not_the_note():
    stored = said("TASK_COST_UNKNOWN", limit="\u0660.\u0665\u0660")
    assert refusal_note.note({"id": 1, "state": "failed", "note": stored}, tag="pt-BR") == stored


def test_an_amount_past_what_a_number_holds_is_said_as_unknown():
    assert refusal_note.cost_stopped("TASK_COST_STOPPED", 0.5, 10 ** 400) == said("TASK_COST_UNKNOWN", limit="0.50")


def test_a_timeout_is_priced_at_the_highest_tier_the_table_knows(world, monkeypatch):
    kit = lab.load()
    meter = {"input": 100000, "output": 0, "cache_read": 0, "cache_write": 0, "unknown_responses": 0}
    monkeypatch.setattr(kit, "write_meter", lambda out_dir, box: kit.place_meter(out_dir, meter))
    price = {f"{k}_usd_per_mtok": 1.0 for k in ("input", "output", "cache_read", "cache_write")}
    price["long_input_usd_per_mtok"] = 2.0
    monkeypatch.setattr(ops_models, "price_table", lambda ctx: ({"models": {"m": price}}, 90))
    run(world, "timeout -", "ok 0.01", max_cost_usd=0.5, timeout_seconds=1)
    assert given(world) == ["0.50", "0.30"]


@pytest.mark.parametrize("limit, spent", [("0.01", (0.001,)), ("0.01", (0.0005,) * 19), ("0.05", (0.0046,) * 10)])
def test_less_than_a_cent_left_starts_nothing(tmp_path, limit, spent):
    with pytest.raises(lab._CostStop):
        left_after(tmp_path, limit, *spent)


@pytest.mark.parametrize("limit, spent, left", [("0.05", 0.01, "0.04"), ("0.05", 0.012, "0.03")])
def test_the_smallest_limits_still_start_again(tmp_path, limit, spent, left):
    assert left_after(tmp_path, limit, spent) == left


@pytest.mark.parametrize("spent", [10001.0, 1e308])
def test_an_absurd_amount_is_said_as_unknown(spent):
    assert refusal_note.cost_stopped("TASK_COST_STOPPED", 0.5, spent) == said("TASK_COST_UNKNOWN", limit="0.50")
