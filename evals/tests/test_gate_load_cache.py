"""Offline tests of the kept answer of eval_status.load_gate: kept while the gate file and the route files it checks are
byte for byte the same, read again as soon as one of them changes, and handed out as a copy that a caller may change.

Run: uv run --with pytest==9.1.1 pytest evals/tests/test_gate_load_cache.py
"""
import importlib.util
import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]

spec = importlib.util.spec_from_file_location("eval_status_gate_cache", REPO / "evals" / "eval_status.py")
es = importlib.util.module_from_spec(spec)
spec.loader.exec_module(es)

ENTRY = {"aliases": [], "adapter": "h", "pass_env": [], "route": None, "provider_pin": None, "upstream_models": ["x"],
         "price_source": "https://example.test/price", "run_token_budget": 1000}


def write(root: Path, **changes) -> None:
    config = {"grader": "s-model", "threshold": 0.8, "tolerance": 0,
              "models": {"s-model": dict(ENTRY), "f-model": {**ENTRY, "pass_env": ["FLOOR_KEY"], "route": "demo"}},
              "lab_models": ["s-model", "f-model"], "measurement_version": 2, "measurement_floor": 2,
              "measurement_sha256": "0" * 64, **changes}
    (root / "evals").mkdir(exist_ok=True)
    (root / "evals" / "eval-gate.json").write_text(json.dumps(config))


def route(root: Path, secret: str) -> None:
    folder = root / "evals" / "container" / "keyproxy"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "route-demo.json").write_text(json.dumps({"secret": secret}))


def test_the_answer_is_a_copy_and_a_changed_gate_file_is_read_again(tmp_path):
    write(tmp_path)
    first = es.load_gate(str(tmp_path))
    first["threshold"] = 0.1                      # a caller that changes its copy changes nothing kept
    first["models"]["s-model"]["adapter"] = "changed"
    again = es.load_gate(str(tmp_path))
    assert again["threshold"] == 0.8 and again["models"]["s-model"]["adapter"] == "h"
    write(tmp_path, threshold=0.9)
    assert es.load_gate(str(tmp_path))["threshold"] == 0.9
    write(tmp_path, threshold=3)                  # an invalid file is refused at once, never answered from what was kept
    assert es.load_gate(str(tmp_path)) == {}
    (tmp_path / "evals" / "eval-gate.json").unlink()
    assert es.load_gate(str(tmp_path)) == {}


def test_a_changed_route_file_is_checked_again(tmp_path):
    write(tmp_path)
    route(tmp_path, "FLOOR_KEY")
    assert es.load_gate(str(tmp_path))["lab_models"] == ["s-model", "f-model"]
    route(tmp_path, "ANOTHER_KEY")                 # the route's key is no longer one the model passes
    assert es.gate_problems(str(tmp_path)) and es.load_gate(str(tmp_path)) == {}
    route(tmp_path, "FLOOR_KEY")
    assert es.load_gate(str(tmp_path))["lab_models"] == ["s-model", "f-model"]
    (tmp_path / "evals" / "container" / "keyproxy" / "route-demo.json").unlink()
    assert es.load_gate(str(tmp_path)) == {}
