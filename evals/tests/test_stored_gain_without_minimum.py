"""stored_gain (evals/eval_status.py): a stored gate that recorded its result gain is read with those figures only while the gate
file sets min_result_gain; without it, the stored verdict alone. No model is called.

Run: uv run --with pytest pytest evals/tests/test_stored_gain_without_minimum.py
"""
from __future__ import annotations

import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("bands_tests_for_stored_gain", Path(__file__).with_name("test_bands.py"))
b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)
es = b.es

RECORDED = {"passed": True, "with": 0.9, "baseline": 0.5, "result_gain": 0.2, "base_result": 0.6, "min_result_gain": 0.1,
            "gain_cases": 2}


def read(folder, cfg):
    return es.stored_gain(str(folder), {**cfg, "threshold": 0.8, "tolerance": 0.05}, [], ["1"], [{"case": "1", "results": [1]}],
                          dict(RECORDED), "2030-02-01", folder.name)


def test_without_the_minimum_gain_the_stored_verdict_alone(tmp_path):
    out = read(b.skill(tmp_path, name="eng-demo"), {})
    assert out["passed"] is True
    assert out["result_gain"] is None and out["gain_note"] is None and out["min_result_gain"] is None


def test_with_the_minimum_gain_the_recorded_figures_come_back(tmp_path):
    out = read(b.skill(tmp_path, name="eng-demo"), {"min_result_gain": 0.10})
    assert out["passed"] is True
    assert out["result_gain"] == 0.2 and out["base_result"] == 0.6 and out["gain_cases"] == 2
