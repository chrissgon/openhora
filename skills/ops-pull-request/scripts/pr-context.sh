#!/usr/bin/env bash
# Collect what a pull request needs to be written, as JSON on stdout.
#
# Usage: bash pr-context.sh [--base <branch>] [--help]
#
# Prints: repository root, current branch, base branch (the remote's default, else main or
# master) and the ref compared with (origin/<base> after a fetch, so a stale local base cannot
# list the base's own commits as the branch's), the commits the branch adds (hash, subject and body; a body is cut at 2,000
# characters and only the 30 newest commits carry one; a mark says either), the files it
# changes, whether it is pushed, the address of the origin remote (null when there is none), the pull request template (path and content, first found in the
# usual places), the last base commits (to read the commit convention), the lines of AGENTS.md or
# CONTRIBUTING.md about merging, the lines of AGENTS.md, CONTRIBUTING.md and docs/workbench/state.md
# that record whether docs/ is versioned ("Documents in git:" or "Docs in git:" with all, code or none, or a line naming docs/
# with versioned, local or ignored: docs_decision, empty when none), whether one of those lines says undecided (docs_undecided),
# what git does with docs/ (docs_git: the tracked files under it, and the state file tracked, ignored or neither), and an open
# pull request for the branch when the code host's command-line tool, when present, can tell.
#
# A --base that is not a valid branch name (git check-ref-format --branch), or that starts with
# "-", is refused with exit 2 before any git call uses it, so it cannot be read as an option.
set -euo pipefail
BASE=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --base) [[ $# -ge 2 ]] || { echo "Error: --base needs a value. See --help." >&2; exit 2; }; BASE="$2"; shift 2 ;;
    --help|-h) sed -n '2,19p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "Error: unknown option '$1'. See --help." >&2; exit 2 ;;
  esac
done
valid_branch() { [[ -n "$1" && "$1" != -* ]] && git check-ref-format --branch "$1" >/dev/null 2>&1; }
if [[ -n "$BASE" ]] && ! valid_branch "$BASE"; then
  echo "Error: --base '$BASE' is not a branch name. See --help." >&2
  exit 2
fi
ROOT=$(git rev-parse --show-toplevel)
cd "$ROOT"
BRANCH=$(git branch --show-current)
if [[ -z "$BASE" ]]; then
  BASE=$(git symbolic-ref --quiet --short refs/remotes/origin/HEAD 2>/dev/null | sed 's#^origin/##' || true)
  [[ -z "$BASE" ]] && for b in main master; do git show-ref --verify --quiet "refs/heads/$b" && { BASE=$b; break; }; done
  [[ -n "$BASE" ]] && ! valid_branch "$BASE" && BASE=""
fi
CMP="$BASE"
if [[ -n "$BASE" ]] && git remote get-url origin >/dev/null 2>&1; then
  git fetch --quiet --end-of-options origin "$BASE" 2>/dev/null || true
  git show-ref --verify --quiet "refs/remotes/origin/$BASE" && CMP="origin/$BASE"
fi
TEMPLATE=""
for f in .github/pull_request_template.md .github/PULL_REQUEST_TEMPLATE.md PULL_REQUEST_TEMPLATE.md docs/pull_request_template.md; do
  [[ -f "$f" ]] && { TEMPLATE=$f; break; }
done
PUSHED=false
[[ -n "$BRANCH" ]] && git ls-remote --exit-code --heads --end-of-options origin "refs/heads/$BRANCH" >/dev/null 2>&1 && PUSHED=true
REMOTE=$(git remote get-url origin 2>/dev/null || true)
OPEN_PR=""
command -v gh >/dev/null && OPEN_PR=$(gh pr list --head "$BRANCH" --json url --jq '.[0].url' 2>/dev/null || true)
python3 - "$ROOT" "$BRANCH" "$BASE" "$CMP" "$TEMPLATE" "$PUSHED" "$OPEN_PR" "$REMOTE" <<'PY'
import json, os, re, subprocess, sys
root, branch, base, cmp, template, pushed, open_pr, remote = sys.argv[1:]
run = lambda *a: subprocess.run(["git", *a], capture_output=True, text=True, errors="replace").stdout
git = lambda *a: run(*a).strip()
def commits():
    parts = run("log", "-z", "--format=%h%x00%s%x00%b", "--end-of-options", f"{cmp}..HEAD", "--").split("\0")
    out = []
    for i in range(0, len(parts) - 2, 3):
        body = parts[i + 2].strip()
        if len(out) >= 30:
            body = "[body not printed: only the 30 newest commits carry one]"
        elif len(body) > 2000:
            body = body[:2000] + " [cut at 2,000 characters]"
        out.append({"hash": parts[i], "subject": parts[i + 1], "body": body})
    return out
rules = []
for doc in ("AGENTS.md", "CONTRIBUTING.md"):
    if os.path.isfile(doc):
        rules += [f"{doc}: {l.strip()}" for l in open(doc, encoding="utf-8") if any(w in l.lower() for w in ("merge", "squash", "rebase", "commit"))]
decision, undecided = [], False
for doc in ("AGENTS.md", "CONTRIBUTING.md", "docs/workbench/state.md"):
    if os.path.isfile(doc):
        for l in open(doc, encoding="utf-8"):
            said = re.search(r"\b(?:documents|docs) in git:\s*`?(all|code|none|undecided)\b", l, re.I)
            if said and said.group(1).lower() == "undecided":
                undecided = True
            elif said or ("docs/" in l and any(w in l.lower() for w in ("versioned", "local", "ignored"))):
                decision.append(f"{doc}: {l.strip()}")
STATE = "docs/workbench/state.md"
tracked = [p for p in git("ls-files", "-z", "--", "docs").split("\0") if p]
ignored = subprocess.run(["git", "check-ignore", "-q", "--", STATE], capture_output=True).returncode == 0
print(json.dumps({
    "root": root,
    "branch": branch,
    "base": base,
    "compared_with": cmp,
    "commits": commits() if base else [],
    "files": git("diff", "--name-status", "--end-of-options", f"{cmp}...HEAD", "--").splitlines() if base else [],
    "pushed": pushed == "true",
    "remote": remote or None,
    "open_pull_request": open_pr or None,
    "template": {"path": template, "content": open(template, encoding="utf-8").read()} if template else None,
    "base_history": git("log", "--format=%s", "-8", "--end-of-options", cmp, "--").splitlines() if base else [],
    "merge_rules": rules,
    "docs_decision": decision,
    "docs_undecided": undecided,
    "docs_git": {"tracked": tracked, "state_file": "tracked" if STATE in tracked else "ignored" if ignored else "neither"},
}, indent=2))
PY
