"""A golden test of the status bands on the committed evidence, with and without the gate file's `min_result_gain`: without it the
bands are those of the rule of two conditions, and with it the only pairs that move or carry the note "cases do not discriminate" are
the ones the golden lists. A new full test or a changed case moves them: regenerate the golden with
`python3 evals/tests/test_gate_gain_golden.py > evals/tests/goldens/gate_gain_band_diff.json` and read the diff. No model is called.

Run: uv run --with pytest pytest evals/tests/test_gate_gain_golden.py
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
GOLDEN = Path(__file__).with_name("goldens") / "gate_gain_band_diff.json"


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
    rows = lambda c: [es.skill_band(str(REPO), str(REPO / "skills" / n), c) for n in es.skill_names(str(REPO))]
    return [{(row["skill"], model): figures for row in rows(c) for model, figures in row["models"].items()}
            for c in ({k: v for k, v in cfg.items() if k != "min_result_gain"}, cfg)]


def compute():
    plain, gain = statuses()
    moved = sorted([skill, model, plain[(skill, model)]["band"], gain[(skill, model)]["band"], gain[(skill, model)]["kind"]]
                   for (skill, model) in gain if gain[(skill, model)]["band"] != plain[(skill, model)]["band"])
    noted = sorted([skill, model] for (skill, model), f in gain.items() if f["gate"].get("gain_note") == es.GAIN_NOTE)
    return {"moved": moved, "ceiling_note": noted}


def test_the_bands_with_the_minimum_gain_differ_from_the_rule_of_two_only_where_the_golden_says():
    assert compute() == json.loads(GOLDEN.read_text())


def test_without_the_minimum_gain_no_gate_carries_a_gain_figure():
    plain, _ = statuses()
    assert all(f["gate"].get("result_gain") is None and f["gate"].get("gain_note") is None for f in plain.values())


if __name__ == "__main__":
    print(json.dumps(compute(), indent=1))
