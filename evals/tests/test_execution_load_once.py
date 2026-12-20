"""Offline tests of what evals/execution.py keeps per process: evals/eval_status.py is loaded once (the local service
reads it about a hundred times in one read of the page), nothing it computes is kept (a new evidence file is seen at the
next call), and the secret resolver resolve_pass_env runs is a new module on every call, its compiled code kept only while
the file's bytes are the same.

Run: uv run --with pytest==9.1.1 pytest evals/tests/test_execution_load_once.py
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

EVALS = Path(__file__).resolve().parents[1]


def load_kit():
    spec = importlib.util.spec_from_file_location("workbench_eval_execution_load_once", EVALS / "execution.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


kit = load_kit()


def test_status_is_loaded_once_per_process(monkeypatch):
    monkeypatch.delitem(sys.modules, "workbench_eval_status", raising=False)
    made = []
    real = kit.importlib.util.spec_from_file_location

    def counting(name, *args, **kwargs):
        made.append(name)
        return real(name, *args, **kwargs)

    monkeypatch.setattr(kit.importlib.util, "spec_from_file_location", counting)
    first = kit.load_status()
    assert [kit.load_status() for _ in range(5)] == [first] * 5
    assert made.count("workbench_eval_status") == 1
    assert sys.modules["workbench_eval_status"] is first


def write_event(folder: Path, test_id: str) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"lab-{test_id}.jsonl").write_text(json.dumps({"event": test_id}) + "\n", encoding="utf-8")


def test_a_new_evidence_file_is_seen_at_the_next_read(tmp_path):
    status = kit.load_status()
    skill = tmp_path / "skills" / "demo"
    evidence = skill / "evals" / "evidence"
    write_event(evidence, "20261219-000001")
    before = status.evidence_files(str(skill))
    assert kit.load_status() is status   # the same module object ...
    write_event(evidence, "20261219-000002")
    after = status.evidence_files(str(skill))
    assert len(after) == len(before) + 1  # ... reads the folder again: nothing it found before is kept
    assert any("20261219-000002" in str(p) for p in after)


STUB = """
import os
REGISTRY = {}
os.environ["STUB_RESOLVER_BODIES"] = str(int(os.environ.get("STUB_RESOLVER_BODIES", "0")) + 1)
os.environ["STUB_RESOLVER_SEEN"] = os.environ.get("STUB_RESOLVER_SEEN", "") + str(len(REGISTRY))


class Secret:
    def __init__(self, readers):
        self.readers = readers


def register_file(path):
    REGISTRY["DEMO_KEY"] = Secret(("evals/eval_run.py",))


def resolve(name):
    return ("%(value)s", "stub")
"""


def write_stub(root: Path, value: str) -> None:
    folder = root / "providers" / "secrets"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "resolver.py").write_text(STUB % {"value": value}, encoding="utf-8")
    (root / "adapters" / "demo").mkdir(parents=True, exist_ok=True)
    (root / "adapters" / "demo" / "adapter.json").write_text("{}", encoding="utf-8")


def test_the_resolver_is_a_new_module_each_call_and_a_changed_file_is_read_again(tmp_path, monkeypatch):
    write_stub(tmp_path, "one")
    monkeypatch.setattr(kit, "ROOT", str(tmp_path))
    monkeypatch.delenv("STUB_RESOLVER_BODIES", raising=False)
    monkeypatch.delenv("STUB_RESOLVER_SEEN", raising=False)
    monkeypatch.delitem(sys.modules, "workbench_secret_resolver", raising=False)
    for _ in range(2):
        monkeypatch.delenv("DEMO_KEY", raising=False)
        kit.resolve_pass_env(["DEMO_KEY"])
        assert kit.os.environ["DEMO_KEY"] == "one"
    # the module's body ran on each call, and each time its registry started empty
    assert kit.os.environ["STUB_RESOLVER_BODIES"] == "2"
    assert kit.os.environ["STUB_RESOLVER_SEEN"] == "00"
    path = str(tmp_path / "providers" / "secrets" / "resolver.py")
    assert kit._resolver_code(path) is kit._resolver_code(path)  # the same bytes: compiled once
    write_stub(tmp_path, "two")
    monkeypatch.delenv("DEMO_KEY", raising=False)
    kit.resolve_pass_env(["DEMO_KEY"])
    assert kit.os.environ["DEMO_KEY"] == "two"  # changed bytes: compiled again
    monkeypatch.delenv("DEMO_KEY", raising=False)
