#!/usr/bin/env python3
"""Type-check the office modules of the local interface (JavaScript with JSDoc types), with no build step.

Usage: python3 scripts/typecheck_interface.py [--typescript-version X.Y.Z] [--keep-cache]

The files under interface/js/office/ carry `// @ts-check` and JSDoc types; this runs the TypeScript compiler over them with
`--noEmit` (scripts/typecheck/tsconfig.json) and writes nothing. The page itself is still served as the files are: nothing
here is built, bundled or loaded by the page.

Why a download is acceptable: the compiler is fetched at ONE exact version pinned below (a first-party tool of the language the
interface is written in), is run only as a check in a temporary npm cache outside the repository, and its output is never
served, installed or imported. Nothing lands in the repository (no package.json, no lock file, no node_modules).

Output: the compiler's diagnostics on stdout; progress and errors on stderr.
Exit code: 0 clean, 1 type errors, 2 cannot run (no node/npx, or the compiler could not be fetched).
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

# Pinned exact version: 7.0.2, the `latest` dist-tag of the npm registry on 2026-11-28, published 2026-07-08 (over two weeks old).
TYPESCRIPT_VERSION = "7.0.2"
ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "scripts" / "typecheck" / "tsconfig.json"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Type-check the office modules (JSDoc types) with the pinned TypeScript compiler.")
    parser.add_argument("--typescript-version", default=TYPESCRIPT_VERSION, help=f"exact compiler version to fetch (default {TYPESCRIPT_VERSION}, the pinned one)")
    args = parser.parse_args(argv)
    npx = shutil.which("npx")
    if shutil.which("node") is None or npx is None:
        print("node and npx are needed to run the type check; neither was found on the PATH", file=sys.stderr)
        return 2
    with tempfile.TemporaryDirectory(prefix="wb-typecheck-") as cache:
        env = dict(os.environ, npm_config_cache=cache, npm_config_update_notifier="false", npm_config_fund="false", npm_config_audit="false")
        command = [npx, "--yes", "-p", f"typescript@{args.typescript_version}", "tsc", "-p", str(CONFIG)]
        print("running: " + " ".join(command[1:]), file=sys.stderr)
        try:
            done = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True, timeout=600)
        except (OSError, subprocess.TimeoutExpired) as exc:
            print(f"the compiler could not be run: {exc}", file=sys.stderr)
            return 2
    if done.stdout:
        sys.stdout.write(done.stdout)
    if done.returncode == 0:
        print("type check clean", file=sys.stderr)
        return 0
    if re.search(r"error TS[1-47]\d{3}", done.stdout):    # TS5xxx and TS6xxx are option and config errors, not type errors
        print("type errors found", file=sys.stderr)
        return 1
    sys.stderr.write(done.stderr)
    print("the compiler could not be fetched or run", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
