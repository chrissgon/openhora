"""Tests of scripts/typecheck_interface.py: the office's modules (JavaScript with JSDoc types) pass the pinned TypeScript compiler with --noEmit.

The check downloads the compiler at its pinned exact version into a temporary npm cache, so it is skipped where node or npx is missing, or where the npm
registry cannot be reached (the runner exits 2 then). It is not skipped for a type error: that is a failure.

Run: uv run --with pytest==9.1.1 pytest scripts/tests/test_typecheck_interface.py
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "scripts" / "typecheck_interface.py"
CONFIG = REPO / "scripts" / "typecheck" / "tsconfig.json"
needs_node = pytest.mark.skipif(shutil.which("node") is None or shutil.which("npx") is None, reason="node or npx is not installed: the type check needs them")


def test_the_runner_says_what_it_does_and_pins_one_exact_compiler_version():
    done = subprocess.run([sys.executable, str(SCRIPT), "--help"], capture_output=True, text=True, timeout=60)
    assert done.returncode == 0 and "--typescript-version" in done.stdout
    text = SCRIPT.read_text(encoding="utf-8")
    pinned = re.search(r'^TYPESCRIPT_VERSION = "(\d+\.\d+\.\d+)"$', text, re.M)
    assert pinned, "one exact version, never a range or a tag"
    assert re.search(r"2026-\d\d-\d\d", text.split("TYPESCRIPT_VERSION")[0].splitlines()[-1]), "the day the version was read is written beside it"
    assert "npm_config_cache" in text, "the compiler goes into a temporary cache, never into the repository"


def test_the_config_checks_only_the_office_with_strict_types_and_emits_nothing():
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    options = config["compilerOptions"]
    assert options["allowJs"] is True and options["noEmit"] is True and options["strict"] is True and options["module"] == "es2022"
    assert config["include"] == ["../../interface/js/office/**/*.js"]
    assert not (REPO / "interface" / "package.json").exists() and not (REPO / "package.json").exists() and not (REPO / "node_modules").exists(), "no package, no lock file, no modules"
    for path in (REPO / "interface" / "js" / "office").rglob("*.js"):
        assert path.read_text(encoding="utf-8").split("\n", 40)[:40].count("// @ts-check") == 1, f"{path.relative_to(REPO)} opts in to the check"


@needs_node
def test_the_office_modules_pass_the_type_check():
    done = subprocess.run([sys.executable, str(SCRIPT)], capture_output=True, text=True, timeout=600)
    if done.returncode == 2:
        pytest.skip(f"the compiler could not be fetched or run (no network to the npm registry?): {done.stderr.strip()[-200:]}")
    assert done.returncode == 0, f"type errors:\n{done.stdout}\n{done.stderr}"
