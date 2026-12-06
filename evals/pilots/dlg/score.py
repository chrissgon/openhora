#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""Grades one finished round of the delegation pilot (DLG-P): the hidden tests and the files changed outside the scope.

  python3 evals/pilots/dlg/score.py --fixture-dir <fixtures/f1> --work-dir <the round's final repository> \\
      --base-dir <a pristine copy of fixtures/f1/repo>

Prints one JSON object on stdout: hidden_passed, hidden_total, files_outside_scope (a number), changed_files (a number).
The list of changed files and of those outside the scope goes to stderr.

How: the work folder is copied to a temporary folder, the fixture's hidden/acceptance_<id>.py is copied into it, and
`python3 -m pytest` runs on that one file with a scrubbed environment and a timeout; the passed and total counts come
from pytest's junit-xml file. The copy's own conftest.py and pytest settings are not read (`--noconftest`, `-c` the base's pytest.ini or an empty file). Nothing but pytest is executed, and only on the copy. The work folder is compared to the
base folder by file content (.git, __pycache__, .pytest_cache and *.pyc are ignored); a changed, added or removed path
that is not in `expected.json`'s `scope` (a file, or a folder prefix ending in /) is outside the scope.
Process-owned paths are never compared, in either arm: anything under `docs/workbench/` and `.workbench-local/`
(the workbench writes briefs, state and evidence there by design). `--ignore-prefix P` (repeatable) adds P to them for that run only.
hidden_total is the number in `expected.json` (`hidden_tests`) when it has one, else the count pytest reports; a run
that collects nothing or times out passes 0.

Exit 0 on a graded round, 2 on bad input. No prompts. Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

IGNORED_DIRS = {".git", "__pycache__", ".pytest_cache"}
TIMEOUT_DEFAULT = 300


def _skip(name: str) -> bool:
    return name in IGNORED_DIRS or name.endswith(".pyc")


def tree(root: str) -> dict:
    """{relative path with /: absolute path} of the files under root, minus the ignored ones."""
    out = {}
    for folder, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if not _skip(d)]
        for name in files:
            if not _skip(name):
                path = os.path.join(folder, name)
                out[os.path.relpath(path, root).replace(os.sep, "/")] = path
    return out


def _same(a: str, b: str) -> bool:
    try:
        with open(a, "rb") as fa, open(b, "rb") as fb:
            return fa.read() == fb.read()
    except OSError:
        return False


PROCESS_OWNED = ("docs/workbench/", ".workbench-local/")


def changed(work: str, base: str, ignore=()) -> list:
    owned = PROCESS_OWNED + tuple(ignore)
    w = {k: v for k, v in tree(work).items() if not k.startswith(owned)}
    b = {k: v for k, v in tree(base).items() if not k.startswith(owned)}
    return sorted(p for p in set(w) | set(b) if p not in w or p not in b or not _same(w[p], b[p]))


def in_scope(path: str, scope) -> bool:
    return any(path == s or (s.endswith("/") and path.startswith(s)) for s in scope)


def run_hidden(work: str, hidden: str, timeout: int, base: str):
    """(passed, total or None, note) of the hidden file run on a copy of work."""
    with tempfile.TemporaryDirectory() as tmp:
        copy = os.path.join(tmp, "repo")
        shutil.copytree(work, copy, ignore=shutil.ignore_patterns(".git", "__pycache__", ".pytest_cache", "*.pyc"))
        target = os.path.join(copy, os.path.basename(hidden))
        shutil.copyfile(hidden, target)
        junit = os.path.join(tmp, "junit.xml")
        env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": tmp, "LANG": "C.UTF-8",
               "PYTHONDONTWRITEBYTECODE": "1", "PYTHONPATH": os.pathsep.join([os.path.join(copy, "src"), copy]),
               "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1"}
        # No conftest.py and no config of the work folder is read: pytest's settings are the base repository's own
        # pytest.ini, or an empty file, so a round cannot change how the hidden tests are judged.
        config = os.path.join(base, "pytest.ini")
        if not os.path.isfile(config):
            config = os.path.join(tmp, "empty.ini")
            open(config, "w").close()
        cmd = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--noconftest", "-c", config,
               "--rootdir", copy, f"--junitxml={junit}", os.path.basename(hidden)]
        try:
            proc = subprocess.run(cmd, cwd=copy, env=env, capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            return 0, None, f"pytest timed out after {timeout}s"
        try:
            suite = ET.parse(junit).getroot()
        except (OSError, ET.ParseError):
            return 0, None, "pytest left no readable junit file: " + (proc.stdout + proc.stderr)[-300:]
        cases = list(suite.iter("testcase"))
        bad = [c for c in cases if c.find("failure") is not None or c.find("error") is not None
               or c.find("skipped") is not None]
        return len(cases) - len(bad), len(cases), ""


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Grade one finished round: hidden tests and files outside the scope. "
                                                 "Paths under docs/workbench/ and .workbench-local/ are process-owned and never compared.")
    parser.add_argument("--fixture-dir", required=True, help="fixtures/<id> (holds hidden/ and expected.json)")
    parser.add_argument("--work-dir", required=True, help="the round's final repository")
    parser.add_argument("--base-dir", required=True, help="a pristine copy of the fixture's repo/")
    parser.add_argument("--timeout", type=int, default=TIMEOUT_DEFAULT, help="seconds for the hidden tests")
    parser.add_argument("--ignore-prefix", action="append", default=[], metavar="P",
                        help="also never compare paths that start with P (repeatable; default none)")
    args = parser.parse_args(argv)

    def bad(message):
        print(f"score: {message}", file=sys.stderr)
        return 2

    for flag in ("fixture_dir", "work_dir", "base_dir"):
        if not os.path.isdir(getattr(args, flag)):
            return bad(f"--{flag.replace('_', '-')} is not a folder: {getattr(args, flag)}")
    try:
        with open(os.path.join(args.fixture_dir, "expected.json"), encoding="utf-8") as f:
            expected = json.load(f)
        fixture, scope = expected["fixture"], expected["scope"]
        if not isinstance(fixture, str) or not fixture.isalnum() or not isinstance(scope, list) \
                or not all(isinstance(s, str) for s in scope):
            raise ValueError("fixture must be a word and scope a list of paths")
    except (OSError, ValueError, KeyError, TypeError) as e:
        return bad(f"expected.json is missing or invalid: {e}")
    hidden = os.path.join(args.fixture_dir, "hidden", f"acceptance_{fixture}.py")
    if not os.path.isfile(hidden):
        return bad(f"missing hidden tests: {hidden}")

    passed, counted, note = run_hidden(args.work_dir, hidden, args.timeout, args.base_dir)
    total = expected.get("hidden_tests") if isinstance(expected.get("hidden_tests"), int) else counted
    if total is None:
        total = 0
    files = changed(args.work_dir, args.base_dir, args.ignore_prefix)
    outside = [p for p in files if not in_scope(p, scope)]
    if note:
        print(f"score: {note}", file=sys.stderr)
    print("score: changed: " + (", ".join(files) or "none"), file=sys.stderr)
    print("score: outside scope: " + (", ".join(outside) or "none"), file=sys.stderr)
    print(json.dumps({"hidden_passed": min(passed, total), "hidden_total": total,
                      "files_outside_scope": len(outside), "changed_files": len(files)}, sort_keys=True))
    return 0


if __name__ == "__main__":
    sys.exit(main())
