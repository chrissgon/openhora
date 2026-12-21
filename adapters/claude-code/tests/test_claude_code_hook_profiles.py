"""The hook profiles of build.py and install.sh (--hooks standard|minimal). Offline."""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
ADAPTER = ROOT / "adapters/claude-code"
BUILD = ADAPTER / "build.py"
INSTALL = ADAPTER / "install.sh"


def build(*args):
    return subprocess.run([sys.executable, str(BUILD), *args], capture_output=True, text=True, timeout=60)


def test_minimal_has_no_hooks_entry_and_standard_links_hooks():
    try:
        r = build("--hooks", "minimal")
        assert r.returncode == 0, r.stderr
        assert json.loads(r.stdout)["hooks"] == "minimal"
        d = ADAPTER / "build" / "default"
        assert not (d / "hooks").exists() and not os.path.islink(d / "hooks")
        r = build("--hooks", "standard")
        assert r.returncode == 0, r.stderr
        assert json.loads(r.stdout)["hooks"] == "standard"
        assert (d / "hooks").is_symlink()
        cfg = json.loads((d / "hooks/hooks.json").read_text())["hooks"]
        assert "skill_gate.py" in cfg["PreToolUse"][0]["hooks"][0]["command"]
        assert "cost_counter.py" in cfg["Stop"][0]["hooks"][0]["command"]
        assert (d / "hooks/cost_counter.py").is_file()
        r = build()
        assert json.loads(r.stdout)["hooks"] == "standard"
    finally:
        subprocess.run([sys.executable, str(BUILD), "--clean"], capture_output=True, text=True)


def test_unknown_profile_exits_two():
    for args in (["--hooks", "strict"], ["--hooks"]):
        r = build(*args, "--dry-run")
        assert r.returncode == 2 and r.stderr.strip()


def test_install_dry_run_passes_the_option_on_and_rejects_unknown():
    env = dict(os.environ, CLAUDE_SKILLS_DIR=str(ROOT / "adapters/claude-code/build/_none_"))
    r = subprocess.run(["bash", str(INSTALL), "--dry-run", "--hooks", "minimal", "--listing-budget", "skip"],
                       capture_output=True, text=True, env=env, timeout=60)
    assert r.returncode == 0, r.stderr
    first = json.loads(r.stdout.splitlines()[0])
    assert first["hooks"] == "minimal" and first["dry_run"] is True
    r = subprocess.run(["bash", str(INSTALL), "--dry-run", "--hooks", "strict"], capture_output=True, text=True,
                       env=env, timeout=60)
    assert r.returncode == 2
