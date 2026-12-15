"""A narrow golden test of the status bands on the committed evidence, with and without the gate file's `min_result_gain`: the one
pair the gain moves when the rule was introduced (eng-architecture on the Sonnet model: gain about +0.056 on a baseline of 0.833,
watch to needs a test) and the shape of every other gain (a moved pair is a `no result gain` cause). The whole table is never
compared, so most pull requests that add evidence do not break it. The eng-architecture inputs (SKILL.md, cases and evidence as
of commit 2b393ab) are frozen under evals/tests/fixtures/gate-gain, so a later change to that skill's cases or a new test of it
does not move these figures; the other skills are read live. No model is called.

Run: uv run --with pytest pytest evals/tests/test_gate_gain_golden.py
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
FROZEN = Path(__file__).resolve().parent / "fixtures" / "gate-gain"


def load(name):
    spec = importlib.util.spec_from_file_location(f"{name}_gate_gain_golden", REPO / "evals" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


es = load("eval_status")


def statuses():
    cfg = es.load_gate(str(REPO))
    assert cfg["min_result_gain"] == 0.1
    cfg = {k: v for k, v in cfg.items() if k != "min_platform_rules"}  # this test is of the gain; core skills' platform rule is test_core_gate.py's
    where = lambda n: str(FROZEN / n) if (FROZEN / n).is_dir() else str(REPO / "skills" / n)
    rows = lambda c: [es.skill_band(str(REPO), where(n), c) for n in es.skill_names(str(REPO))]
    return [{(row["skill"], model): figures for row in rows(c) for model, figures in row["models"].items()}
            for c in ({k: v for k, v in cfg.items() if k != "min_result_gain"}, cfg)]


def moved():
    plain, gain = statuses()
    return {key: (plain[key]["band"], gain[key]["band"], gain[key]["kind"], gain[key]["gate"]) for key in gain
            if gain[key]["band"] != plain[key]["band"]}


def test_the_gain_moves_eng_architecture_on_the_sonnet_model_and_every_moved_pair_is_a_gain_failure():
    found = moved()
    band = found[("eng-architecture", "claude-sonnet-5-5")]
    assert band[:3] == ("watch", "needs a test", "no result gain")
    assert abs(band[3]["result_gain"] - 0.056) < 0.005 and abs(band[3]["base_result"] - 0.833) < 0.005
    assert all(v[1] == "needs a test" and v[3]["passed"] is False for v in found.values())


def test_without_the_minimum_gain_no_gate_carries_a_gain_figure():
    plain, _ = statuses()
    assert all(f["gate"].get("result_gain") is None and f["gate"].get("gain_note") is None for f in plain.values())
