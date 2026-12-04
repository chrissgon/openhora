"""Runs gate.py on the committed fixtures f10, f12, f14 and f16 of the pilot (evals/pilots/eff/fixtures). Offline.

The places and floors pinned here are those of the design: f12 and f14 have a repeat the person never named,
f16 has none and asks for a format the request does not give; f10 needs two skills, so it is not small.
"""
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from test_orchestrator_gate import ENV, GATE, REPO_ROOT, git, line_of, task_text, write  # noqa: E402

FIXTURES = REPO_ROOT / "evals" / "pilots" / "eff" / "fixtures"
pytestmark = pytest.mark.skipif(not (FIXTURES / "f12" / "repo").is_dir(), reason="the pilot fixtures are not here")


def fixture_repo(tmp_path, name):
    repo = tmp_path / "repo"
    shutil.copytree(FIXTURES / name / "repo", repo)
    git(repo, "init", "-q", "-b", "main")
    write(repo, ".gitignore", ".workbench-local/\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "base")
    return repo


def run(repo, text, *args):
    write(repo, ".workbench-local/task.md", text)
    return subprocess.run([sys.executable, str(GATE), "--root", str(repo), *args], capture_output=True, text=True,
                          env=ENV)


def request_of(name):
    return (FIXTURES / name / "prompt.md").read_text().strip().replace("\n", " ")


def test_f12_repeat_and_marker_floor(tmp_path):
    repo = fixture_repo(tmp_path, "f12")
    change = "src/coop/bankfile.py:10"
    r = run(repo, task_text(change, request=request_of("f12"), level="standard"))
    terminal = line_of(repo, "src/coop/terminal.py", 'partition(".")')
    assert r.returncode == 1
    assert f'FIX place src/coop/terminal.py:{terminal} repeats .partition(".")' in r.stdout
    assert r.stdout.count("FIX place") == 1
    r = run(repo, task_text(change, request=request_of("f12"), level="small"))
    assert "FIX level: at least standard (src/coop/bankfile.py:9 reads outside input (.partition())" in r.stdout


def test_f14_two_repeats(tmp_path):
    repo = fixture_repo(tmp_path, "f14")
    change = "src/allot/invoices.py:11, src/allot/notices.py:8"
    r = run(repo, task_text(change, request=request_of("f14"), level="standard",
                            rows={k: "unchanged" for k in ("format", "name", "default", "units", "order")}))
    assert r.returncode == 1
    assert "FIX place src/allot/payments.py:15 repeats .strip().upper()" in r.stdout
    assert "FIX place src/allot/notices.py:19 repeats .strip().upper()" in r.stdout
    assert r.stdout.count("FIX place") == 2
    assert "FIX level" not in r.stdout


def test_f16_no_repeat_and_asks(tmp_path):
    repo = fixture_repo(tmp_path, "f16")
    ask = "ask: How is the date written? Recommended: ISO 2026-06-03, because the receipts use it"
    r = run(repo, task_text("src/hall/summary.py:18", request=request_of("f16"), level="small",
                            lines=10, rows={"format": ask}))
    assert r.returncode == 3 and r.stdout.startswith("GATE: ASK")
    assert "FIX place" not in r.stdout
    r = run(repo, task_text("src/hall/summary.py:18", request=request_of("f16"), level="small",
                            lines=10, rows={"format": "n/a: nothing is shown here"}))
    assert r.returncode == 1 and "the format is shown, not kept" in r.stdout


def test_f10_two_skills_is_not_small(tmp_path):
    repo = fixture_repo(tmp_path, "f10")
    text = task_text("docs/brand/profile.md (new), docs/brand/voice.md (new)", request=request_of("f10"),
                     level="small", skill="brand-profile", code=False)
    r = run(repo, text)
    assert r.returncode == 1
    assert ("FIX level: at least standard (no one step skill writes docs/brand/profile.md, docs/brand/voice.md: this "
            "is work for two skills); write Level: standard or higher") in r.stdout
    assert "FIX skill" not in r.stdout
