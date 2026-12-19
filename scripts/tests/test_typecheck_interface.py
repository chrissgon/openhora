"""Tests of scripts/typecheck_interface.py: the office's modules (JavaScript with JSDoc types) pass the pinned TypeScript compiler with --noEmit.

The check downloads the compiler at its pinned exact version into a temporary npm cache, so it is skipped where node or npx is missing, or where the npm
registry cannot be reached (the runner exits 2 then). It is not skipped for a type error: that is a failure.

Run: uv run --with pytest==9.1.1 pytest scripts/tests/test_typecheck_interface.py
"""
from __future__ import annotations

import importlib.util
import json
import os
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
    assert config["include"] == ["../../interface/js/office/**/*.js", "../../interface/js/blocks/**/*.js", "../../interface/js/screens/**/*.js", "../../interface/demo/screens.js",
                                 "../../interface/demo/screens-data.js", "../../interface/demo/screen-*.js",
                                 "../../interface/js/app/**/*.js"]  # the blocks (UB-00), the screens and the app's own modules are checked like the office modules
    assert not (REPO / "interface" / "package.json").exists() and not (REPO / "package.json").exists() and not (REPO / "node_modules").exists(), "no package, no lock file, no modules"
    for path in [*(REPO / "interface" / "js" / "office").rglob("*.js"), *(REPO / "interface" / "js" / "app").rglob("*.js")]:  # checkJs is off: a module without the pragma is not checked
        leading = []
        for line in path.read_text(encoding="utf-8").split("\n"):    # the compiler honours the pragma only among the leading comments
            if not (line.startswith("//") or not line.strip()):
                break
            leading.append(line)
        assert "// @ts-check" in leading, f"{path.relative_to(REPO)} opts in to the check in its leading comments"


@needs_node
def test_the_office_modules_pass_the_type_check():
    done = subprocess.run([sys.executable, str(SCRIPT)], capture_output=True, text=True, timeout=600)
    if done.returncode == 2 and not os.environ.get("CI"):
        pytest.skip(f"the compiler could not be fetched or run (no network to the npm registry?): {done.stderr.strip()[-200:]}")
    assert done.returncode == 0, f"type errors:\n{done.stdout}\n{done.stderr}"


def runner():
    spec = importlib.util.spec_from_file_location("typecheck_interface", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_classifier_fails_on_any_diagnostic_and_exits_2_only_when_none_was_printed():
    classify = runner().classify
    ts8010 = "interface/js/office/poses.js(3,24): error TS8010: Type annotations can only be used in TypeScript files.\n"
    ts5023 = "error TS5023: Unknown compiler option 'nope'.\n"
    assert classify(0, "", "") == 0
    assert classify(2, ts8010, "") == 1, "a JSDoc error in a .js file is a failure, not a skip"
    assert classify(2, ts5023, "") == 1, "a config error is a failure"
    assert classify(2, "", ts5023) == 1, "a diagnostic on stderr counts too"
    assert classify(1, "interface/js/office/walk.js(1,1): error TS2322: x\n", "") == 1
    assert classify(1, "", "npm error code E404\nnpm error 404 Not Found") == 2, "no diagnostic: the compiler could not be fetched"
    assert classify(127, "", "") == 2


def test_the_runner_stops_npm_install_scripts():
    assert 'npm_config_ignore_scripts="true"' in SCRIPT.read_text(encoding="utf-8")
