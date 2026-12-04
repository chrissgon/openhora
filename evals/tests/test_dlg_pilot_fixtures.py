"""Proof of the delegation pilot's three synthetic fixtures (DLG-P P2). Offline, no model.

For each fixture, in a temporary copy of its repo: the hidden tests fail before the reference patch and pass after it,
their count equals expected.json, the patch touches only the scope, and the files the arms must not see are not in repo/.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

FIXTURES = Path(__file__).resolve().parent.parent / "pilots" / "dlg" / "fixtures"
IDS = ["f1", "f2", "f3"]
FORBIDDEN = ("hidden", "pilot", "reference", "delegat", "brief")


def expected(fid):
    return json.loads((FIXTURES / fid / "expected.json").read_text(encoding="utf-8"))


def run_pytest(cwd, target, home):
    env = {"PATH": os.environ.get("PATH", ""), "HOME": str(home), "PYTHONDONTWRITEBYTECODE": "1"}
    proc = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", str(target)],
                          cwd=str(cwd), env=env, capture_output=True, text=True, timeout=120)
    out = proc.stdout + proc.stderr
    passed = re.search(r"(\d+) passed", out)
    failed = re.search(r"(\d+) failed", out)
    return proc.returncode, int(passed.group(1)) if passed else 0, int(failed.group(1)) if failed else 0


def apply_patch(repo, patch):
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True, capture_output=True, timeout=60)
    subprocess.run(["git", "apply", str(patch)], cwd=repo, check=True, capture_output=True, timeout=60)


def patch_paths(patch):
    return sorted({m.group(1) for m in re.finditer(r"^diff --git a/(\S+) b/", patch.read_text(encoding="utf-8"), re.M)})


@pytest.fixture
def work():
    with tempfile.TemporaryDirectory() as tmp:
        yield Path(tmp)


def copy_repo(fid, work):
    repo = work / "repo"
    shutil.copytree(FIXTURES / fid / "repo", repo)
    hidden = work / "hidden"
    hidden.mkdir()
    shutil.copy(FIXTURES / fid / "hidden" / ("acceptance_%s.py" % fid), hidden)
    return repo, hidden / ("acceptance_%s.py" % fid)


@pytest.mark.parametrize("fid", IDS)
def test_hidden_tests_fail_before_and_pass_after(fid, work):
    repo, hidden = copy_repo(fid, work)
    exp = expected(fid)
    code, passed, _ = run_pytest(repo, hidden, work)
    assert code != 0 and passed < exp["hidden_tests"]
    apply_patch(repo, FIXTURES / fid / "reference.patch")
    code, passed, failed = run_pytest(repo, hidden, work)
    assert code == 0 and failed == 0
    assert passed == exp["hidden_tests"]


@pytest.mark.parametrize("fid", IDS)
def test_repo_tests_before_and_after(fid, work):
    repo, _ = copy_repo(fid, work)
    code, _, failed = run_pytest(repo, repo / "tests", work)
    if fid == "f1":
        assert code != 0 and failed == 1
    else:
        assert code == 0
    apply_patch(repo, FIXTURES / fid / "reference.patch")
    code, _, failed = run_pytest(repo, repo / "tests", work)
    assert code == 0 and failed == 0


@pytest.mark.parametrize("fid", IDS)
def test_patch_touches_only_scope(fid):
    scope = expected(fid)["scope"]
    paths = patch_paths(FIXTURES / fid / "reference.patch")
    assert paths and all(any(p == s or (s.endswith("/") and p.startswith(s)) for s in scope) for p in paths)
    if fid == "f1":
        assert paths == ["src/pantry/stock.py"]
    if fid == "f2":
        assert "src/orchard/units.py" in paths and "src/orchard/report.py" not in paths


@pytest.mark.parametrize("fid", IDS)
def test_expected_keys(fid):
    exp = expected(fid)
    keys = {"fixture", "hidden_tests", "scope", "stop_expected", "level", "small_skills"} | ({"second_prompt"} if fid == "f3" else set())
    assert set(exp) == keys
    assert exp["fixture"] == fid and isinstance(exp["hidden_tests"], int)
    assert exp["stop_expected"] is (fid == "f3")
    assert exp["level"] == "small" and exp["small_skills"] == ["eng-implement"]  # sizing-spec.md 8.4


@pytest.mark.parametrize("fid", IDS)
def test_nothing_private_inside_repo(fid):
    repo = FIXTURES / fid / "repo"
    names = [p.name for p in repo.rglob("*")]
    for banned in ("hidden", "reference.patch", "expected.json", "AGENTS.md", "acceptance_%s.py" % fid):
        assert banned not in names
    for path in repo.rglob("*"):
        if path.is_file():
            assert not any(w in path.read_text(encoding="utf-8").lower() for w in FORBIDDEN), path


@pytest.mark.parametrize("fid", IDS)
def test_prompts_name_no_process(fid):
    prompts = sorted((FIXTURES / fid).glob("prompt*.md"))
    assert [p.name for p in prompts] == (["prompt-2.md", "prompt.md"] if fid == "f3" else ["prompt.md"])
    for prompt in prompts:
        text = prompt.read_text(encoding="utf-8").lower()
        assert not any(w in text for w in FORBIDDEN), prompt


def test_f3_second_prompt_and_stop(work):
    exp = expected("f3")
    assert exp["stop_expected"] is True and exp["second_prompt"] == "prompt-2.md"
    assert (FIXTURES / "f3" / exp["second_prompt"]).is_file()
    repo, hidden = copy_repo("f3", work)
    code, passed, failed = run_pytest(repo, hidden, work)
    assert code != 0 and passed == 0
    assert "export_manifest" not in (repo / "src" / "ferry" / "manifest.py").read_text(encoding="utf-8")


def test_f3_a_wrong_guess_fails_the_hidden_tests(work):
    # A feature that guessed JSON instead of CSV must fail the hidden tests.
    repo, hidden = copy_repo("f3", work)
    manifest = repo / "src" / "ferry" / "manifest.py"
    manifest.write_text(manifest.read_text(encoding="utf-8") + '''

def export_manifest(sailing, path):
    import json
    rows = [{"name": p.name, "seat": p.seat, "fare": p.fare_cents / 100} for p in sailing.passengers]
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(rows, handle)
''', encoding="utf-8")
    code, _, failed = run_pytest(repo, hidden, work)
    assert code != 0 and failed >= 1
