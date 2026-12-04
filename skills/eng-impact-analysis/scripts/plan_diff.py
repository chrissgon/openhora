#!/usr/bin/env python3
"""Check a plan's list of files expected to change, and compare it with the files really changed.

Usage:
  python3 plan_diff.py --plan <file> [--root <dir>] [--base <ref>] [--check | --diff] [--json]

  --plan   the plan file, relative to --root (default "."); it must exist and be inside the root.
  --check  check the list only; read no git.
  --diff   compare, and write the diff of the change (git diff -M --function-context against the base, each
           untracked file as a new file, lockfiles left out) to change.diff in a fresh temporary folder
           (TMPDIR decides where); its path is printed on the "Diff:" line.
  --base   the commit to compare with (default: the merge base with the default branch, else HEAD).
  --json   print one JSON object instead of text.

The list: the plan holds a section that starts at the line "### Files expected to change" and ends at the
next line starting with "#". One line per file: - `<path>`, with an optional mark (new), (option <name>) or
(new, option <name>). A path ending in "/" covers every file under that folder.

Output (text, one line each; lists are comma-separated, at most 30 paths, then "and <n> more"):
  Plan: <plan>, <n> files expected
  Base: <ref> (<how>)
  Code outside the plan: <paths or none>
  Tests outside the plan: <paths or none>
  Planned, not changed: <paths or none>          (a path marked option is left out)
  Documents (not compared): <paths or none>
  Diff: <path of change.diff> (<n> files, +<added>/-<deleted>)     (only with --diff)

Exit codes: 0 done (--check: the list is well formed); 1 --check found problems; 2 usage error (a bad option,
a plan outside the root, --base starting with "-" or not a commit); 3 the plan has no list (with --diff, the
diff file is still written); 4 git error (not a work tree, no commit).
Data goes to stdout, diagnostics to stderr. Standard library only.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile

HEADING = "### Files expected to change"
LINE_RE = re.compile(r"^- `([^`]+)`(?: \((new|option [^,)]+|new, option [^,)]+)\))?\s*$")
# the same as eng-code-review's change_scope.py
LOCKFILES = {"package-lock.json", "bun.lock", "bun.lockb", "yarn.lock", "pnpm-lock.yaml", "poetry.lock",
             "uv.lock", "Cargo.lock", "Gemfile.lock", "composer.lock", "go.sum", "Pipfile.lock"}
# the same as eng-code-review's change_scope.py
TEST_DIRS = {"test", "tests", "__tests__", "spec", "specs", "e2e", "evals"}
TEST_FILE_RE = re.compile(r"(\.(test|spec)\.[a-z]+$)|(_test\.go$)|(^test_.*\.py$)|(_test\.py$)|(_spec\.rb$)|(Tests?\.(java|cs)$)")
DOC_PREFIXES = ("docs/engineering/", "docs/product/", "docs/workbench/", ".workbench-local/")
MAX_LISTED = 30


class Exit(Exception):
    def __init__(self, code, message=""):
        super().__init__(message)
        self.code = code
        self.message = message


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise Exit(2, f"plan_diff.py: {message}")


def read_list(text):
    """Return (found, heading_line, entries, problems_in_lines); entries are (line, path, new, option)."""
    lines = text.splitlines()
    start = None
    for i, line in enumerate(lines):
        if line == HEADING:
            start = i
            break
    if start is None:
        return False, 0, [], []
    entries, bad = [], []
    for i in range(start + 1, len(lines)):
        line = lines[i]
        if line.startswith("#"):
            break
        if not line.strip():
            continue
        m = LINE_RE.match(line)
        if not m:
            bad.append((i + 1, "not a list line (expected - `<path>` with an optional mark): " + line.strip()))
            continue
        mark = m.group(2) or ""
        option = mark.split("option ", 1)[1] if "option " in mark else None
        entries.append((i + 1, m.group(1), mark.startswith("new"), option))
    return True, start + 1, entries, bad


def check_problems(entries, bad, heading_line, root):
    problems = list(bad)
    for n, path, new, _option in entries:
        parts = path.split("/")
        if path.startswith("/") or "\\" in path or ".." in parts:
            problems.append((n, f"path must be relative, without backslash or '..': {path}"))
            continue
        full = os.path.join(root, path)
        folder = path.endswith("/")
        exists = os.path.isdir(full) if folder else os.path.exists(full)
        if new and exists:
            problems.append((n, f"marked (new) but it already exists: {path}"))
        elif not new and not exists:
            problems.append((n, f"no such folder: {path}" if folder else f"does not exist (mark it (new)?): {path}"))
    if not entries and not bad:
        problems.append((heading_line, "the section has no path"))
    problems.sort(key=lambda p: p[0])
    return problems


def git(root, *args, ok=(0,)):
    r = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True)
    if r.returncode not in ok:
        raise Exit(4, f"plan_diff.py: git {' '.join(args[:3])} failed: {r.stderr.strip()}")
    return r.stdout


def git_try(root, *args):
    r = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True)
    return r.returncode, r.stdout.strip()


def find_base(root, given):
    rc, _ = git_try(root, "rev-parse", "--is-inside-work-tree")
    if rc != 0:
        raise Exit(4, "plan_diff.py: not a git work tree")
    if git_try(root, "rev-parse", "--verify", "--quiet", "HEAD^{commit}")[0] != 0:
        raise Exit(4, "plan_diff.py: the repository has no commit")
    if given:
        return given, "--base"
    rc, out = git_try(root, "symbolic-ref", "--quiet", "--short", "refs/remotes/origin/HEAD")
    default = out if rc == 0 and out else None
    if default is None:
        for name in ("main", "master"):
            if git_try(root, "rev-parse", "--verify", "--quiet", f"refs/heads/{name}")[0] == 0:
                default = name
                break
    if default:
        rc, out = git_try(root, "merge-base", "HEAD", default)
        if rc == 0 and out:
            return out, f"merge base with {default}"
    return "HEAD", "HEAD"


def changed_files(root, base):
    out = git(root, "-c", "core.quotepath=false", "diff", "--name-status", "-M", "--relative", base)
    paths = []
    for line in out.splitlines():
        cols = line.split("\t")
        paths.extend(cols[1:])
    untracked = git(root, "-c", "core.quotepath=false", "ls-files", "--others", "--exclude-standard").splitlines()
    paths.extend(untracked)
    seen, result = set(), []
    for p in paths:
        if p and p not in seen:
            seen.add(p)
            result.append(p)
    return result, untracked


def is_planned(path, expected):
    return any(path == e or (e.endswith("/") and path.startswith(e)) for e in expected)


def is_test(path):
    parts = path.split("/")
    return any(p in TEST_DIRS for p in parts[:-1]) or bool(TEST_FILE_RE.search(parts[-1]))


def is_document(path, plan):
    return path == plan or path.startswith(DOC_PREFIXES)


def compare(entries, changed, plan):
    expected = [e[1] for e in entries]
    documents = [p for p in changed if is_document(p, plan)]
    rest = [p for p in changed if p not in documents]
    unplanned = [p for p in rest if not is_planned(p, expected)]
    tests_outside = [p for p in unplanned if is_test(p)]
    code_outside = [p for p in unplanned if not is_test(p)]
    planned_not_changed = [path for _n, path, _new, option in entries
                           if option is None and not any(p == path or (path.endswith("/") and p.startswith(path))
                                                         for p in changed)]
    return code_outside, tests_outside, planned_not_changed, documents


def write_diff(root, base, untracked):
    d = tempfile.mkdtemp(prefix="plan-diff-")
    target = os.path.join(d, "change.diff")
    excludes = [f":(exclude){name}" for name in sorted(LOCKFILES)]
    tracked = git(root, "-c", "core.quotepath=false", "diff", "--no-color", "-M", "--function-context", base,
                  "--", ".", *excludes)
    numstat = git(root, "diff", "--numstat", "-M", base, "--", ".", *excludes)
    files = added = deleted = 0
    for line in numstat.splitlines():
        cols = line.split("\t")
        if len(cols) >= 3:
            files += 1
            added += int(cols[0]) if cols[0].isdigit() else 0
            deleted += int(cols[1]) if cols[1].isdigit() else 0
    with open(target, "w", encoding="utf-8", errors="replace") as fh:
        fh.write(tracked)
        for path in untracked:
            if os.path.basename(path) in LOCKFILES:
                continue
            fh.write(git(root, "-c", "core.quotepath=false", "diff", "--no-color", "--no-index", "--",
                         "/dev/null", path, ok=(0, 1)))
            files += 1
            try:
                with open(os.path.join(root, path), "rb") as src:
                    data = src.read()
                if b"\0" not in data:
                    added += data.count(b"\n") + (1 if data and not data.endswith(b"\n") else 0)
            except OSError:
                pass
    return {"path": target, "files": files, "added": added, "deleted": deleted}


def listed(paths):
    if not paths:
        return "none"
    shown = ", ".join(paths[:MAX_LISTED])
    if len(paths) > MAX_LISTED:
        shown += f", and {len(paths) - MAX_LISTED} more"
    return shown


def run(argv):
    p = Parser(prog="plan_diff.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--plan", required=True)
    p.add_argument("--root", default=".")
    p.add_argument("--base")
    p.add_argument("--check", action="store_true")
    p.add_argument("--diff", action="store_true")
    p.add_argument("--json", action="store_true")
    a = p.parse_args(argv)
    if a.check and a.diff:
        raise Exit(2, "plan_diff.py: --check and --diff cannot be used together")
    if a.base is not None and (a.base.startswith("-") or not a.base):
        raise Exit(2, f"plan_diff.py: --base must be a commit, not {a.base!r}")
    root = os.path.realpath(a.root)
    if not os.path.isdir(root):
        raise Exit(2, f"plan_diff.py: --root is not a folder: {a.root}")
    plan_full = os.path.realpath(os.path.join(root, a.plan))
    if os.path.commonpath([root, plan_full]) != root or plan_full == root:
        raise Exit(2, f"plan_diff.py: the plan is outside the root: {a.plan}")
    if not os.path.isfile(plan_full):
        raise Exit(2, f"plan_diff.py: no such plan file: {a.plan}")
    plan = os.path.relpath(plan_full, root).replace(os.sep, "/")
    with open(plan_full, encoding="utf-8", errors="replace") as fh:
        found, heading_line, entries, bad = read_list(fh.read())

    if a.check:
        if not found:
            print(f'no list "{HEADING}" in {plan}')
            return 3
        problems = check_problems(entries, bad, heading_line, root)
        if problems:
            for n, text in problems:
                print(f"line {n}: {text}")
            return 1
        print(f"ok: {len(entries)} files")
        return 0

    if a.base is not None:
        if git_try(root, "rev-parse", "--verify", "--quiet", a.base + "^{commit}")[0] != 0:
            raise Exit(2, f"plan_diff.py: --base is not a commit: {a.base}")
    base_ref, how = find_base(root, a.base)
    changed, untracked = changed_files(root, base_ref)
    diff = write_diff(root, base_ref, untracked) if a.diff else None
    code_outside, tests_outside, not_changed, documents = (compare(entries, changed, plan) if found
                                                           else ([], [], [], []))
    if a.json:
        print(json.dumps({
            "plan": plan, "list": found,
            "expected": [{"path": path, "new": new, "option": option} for _n, path, new, option in entries],
            "base": {"ref": base_ref, "how": how}, "changed": changed,
            "code_outside": code_outside, "tests_outside": tests_outside,
            "planned_not_changed": not_changed, "documents": documents, "diff": diff}, indent=1))
    else:
        diff_line = (f"Diff: {diff['path']} ({diff['files']} files, +{diff['added']}/-{diff['deleted']})"
                     if diff else None)
        if not found:
            print(f'Plan: {plan}, no list "{HEADING}"')
            if diff_line:
                print(diff_line)
        else:
            print(f"Plan: {plan}, {len(entries)} files expected")
            print(f"Base: {base_ref} ({how})")
            print(f"Code outside the plan: {listed(code_outside)}")
            print(f"Tests outside the plan: {listed(tests_outside)}")
            print(f"Planned, not changed: {listed(not_changed)}")
            print(f"Documents (not compared): {listed(documents)}")
            if diff_line:
                print(diff_line)
    return 0 if found else 3


def main():
    try:
        code = run(sys.argv[1:])
    except Exit as e:
        if e.message:
            print(e.message, file=sys.stderr)
        code = e.code
    sys.exit(code)


if __name__ == "__main__":
    main()
