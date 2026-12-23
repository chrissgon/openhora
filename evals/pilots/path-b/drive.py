#!/usr/bin/env python3
"""The driver of the path B pilot: the scripted person and the three arms (PILOT-SPEC sections 6, 9 and 10).
Python 3.9, standard library only. It drives the runtime's operations in its own process and calls no model of its own.

This driver runs round 2: it reads round-2/compile.py, round-2/tasks/ and round-2/RULE.md (PILOT-R2-SPEC). Round 1 is reproduced
from its published results commit 357b218e, never by an option; 3ad0848f was only round 1's compile freeze.

Usage:
  python3 evals/pilots/path-b/drive.py --out <abs dir> [--arms B,P] [--tasks T1,T2,T3,T4,T5] [--runs 3] [--jobs 3]
                                       [--max-infra 2] [--stub] [--resume]
  python3 evals/pilots/path-b/drive.py --pick-only --out <abs dir> [--tasks ...] [--runs 3] [--jobs 3] [--max-usd 1.00] [--spent-before 0] [--stub]
  python3 evals/pilots/path-b/drive.py --preflight
  python3 evals/pilots/path-b/drive.py --one <ARM>:<TASK>:<RUN>:<ATTEMPT> --out <abs dir> [--stub]   (internal: one child)

  B   the compiled process: Haiku picks targets from a closed list, the frozen compile writes a project flow file, the
      runtime's named-flow path runs it
  P   the same skills staged together, the model choosing what to do over at most 8 turns
  R   (optional) today's runtime: the router picks the route; reported outside the rule

--out must be absolute, outside the checkout, and empty or absent; with --resume it is the existing folder of an earlier run of the
same commit, model and arms: the arm runs that have a counted, incomplete or completed line are skipped, one that failed on
infrastructure continues at its next attempt, and one that crashed (a folder and no line) is started again as its next attempt,
each carrying what the earlier attempts spent (a crash with no spent.json is charged the whole cap). Each arm run is a child process; a child writes one result
line (<out>/lines/) and its questions (<out>/questions/); the parent writes runs.jsonl and questions.jsonl and prints the report.
--stub runs the whole pipeline with no model call (the pick, the skill runs, the P turns and the grading are replaced by
stand-ins) and refuses to start when a credential variable is set. The token is read only through the lab's own pass-env path:
this file never reads, prints or stores it.

--pick-only (the maintainer alone) runs the pick and its repair pick per task and run, in a copy of the fixture with no runtime
project, and writes <out>/picks.jsonl. --max-usd (default 1.00) bounds what its pick calls may spend in all, with one limit that
code cannot remove: the per-call cap of 0.05 USD is checked by the model's tool after a turn, so a call can cost more than it
reserved. Once a call has done so no further call starts, and the total can pass --max-usd by at most the overrun of the calls
already in flight, which is bounded by --jobs times what a call can cost past its cap.

Exit codes: 0 done; 130 interrupted (SIGINT, SIGTERM or SIGHUP: the children are ended); 2 usage or a refused preflight; 4 an arm run failed on infrastructure more than --max-infra times, or the --pick-only spend cap was reached; 5 a child
crashed (an arm run that wrote no result line).
"""
from __future__ import annotations

import argparse
import collections
import concurrent.futures
import datetime
import contextlib
import fcntl
import fnmatch
import glob
import hashlib
import importlib.util
import json
import math
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
ROUND = os.path.join(HERE, "round-2")         # round 2's compile, its fixes, its rule and its tasks (PILOT-R2-SPEC D1)
TASKS = os.path.join(ROUND, "tasks")
RULE_PATH = os.path.join(ROUND, "RULE.md")
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "runtime"))
import changeset  # noqa: E402
import costs  # noqa: E402
import effect_pull_request  # noqa: E402
import endings  # noqa: E402
import flow_files  # noqa: E402
import lab  # noqa: E402
import ops  # noqa: E402
import ops_core  # noqa: E402
import plan  # noqa: E402
import prices  # noqa: E402
import skill_meta  # noqa: E402


def _load(name: str, path: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


# The pilot's own files are loaded by path under names of their own: a module called "report" or "arms" must never be
# another test's. C is round 2's frozen compile, which is never changed here.
C = _load("pilot_b_r2_compile", os.path.join(ROUND, "compile.py"))
arms = _load("pilot_b_arms", os.path.join(HERE, "arms.py"))
report = _load("pilot_b_report", os.path.join(HERE, "report.py"))

MODEL = arms.MODEL
ALL_TASKS = tuple(sorted(n for n in os.listdir(TASKS) if os.path.isdir(os.path.join(TASKS, n)))) if os.path.isdir(TASKS) else ()
ALL_ARMS = ("B", "P", "R")
CAP_USD = 4.00                  # per arm run, recomputed from tokens
TURN_CAP = 8
ANSWER_CAP = 3
GRADE_TRIES = 2                 # one grading and at most one more when it is refused (on top of the grader's own retries)
THRESHOLD = 0.8
NODE_CAP_USD = C.TASK_COST_USD  # the cap of one contained run of B (the compile writes it into every node)
PICK_CAP_USD = 1.00             # the pick call's cap (PILOT-SPEC 9 lists it under the 1.00 USD per contained run)
PICK_ONLY_CALL_USD = 0.05       # --pick-only: the cap of one pick call, and what a call reserves of --max-usd (round 1's picks cost under 0.01)
DEFAULT_MAX_USD = 1.00          # --pick-only: the default of --max-usd
EXIT_CAP = 4
CHILD_TIMEOUT_S = 8 * 14400     # one arm run: eight P turns at their longest; the parent ends a child that runs longer
BUDGET_REASON = "the task's cost limit was reached"
LAB_ERROR_PREFIXES = ("config:", "container:", "copy:", "docker:")   # how the runtime words a LabError that came back as kind "internal"
# the runtime's own words for the failures of a node that count against the arm (RULE.md section 7); the tests fail if the runtime's words change
NO_CHANGE_REASON = effect_pull_request.refusal({"code": True}, None)      # asked of the runtime, never copied
OWN_WORK_PREFIXES = ("dependencies: ", "the copy could not be built: ")   # runtime/ops_task_run.py; the machine could also be the cause
UNCOMMITTED_REASON = "commit or stash the changes to tracked files first: a change set is made against a commit"
NOT_APPLICABLE_SUFFIX = " is a link or a folder in the copy"            # runtime/changeset.py, apply
BLOCKED_REVIEW = re.compile(r"pending decision \d+: its change set is blocked \(")   # runtime/ops_round.py, at a release
PROCESS_PREFIXES = ("docs/workbench/", "hidden/")            # the runtime's own files and the hidden checks: never a deliverable
INFRA_KINDS = ("adapter", "early_end", "refused", "auth", "stopped", "paused")
CAUSES = ("ok", "unanswered-question", "pick-invalid", "compile-refused", "node-failed", "node-blocked", "node-cancelled",
          "node-other", "capped", "turn-cap", "question-loop", "settings-written", "deliverable-missing",
          "hidden-checks-failed", "below-threshold", "timeout", "infra-adapter", "infra-early-end", "infra-refused",
          "infra-auth", "infra-stopped", "infra-lab-error", "infra-grade-refused")
LINE_KEYS = ("arm", "task", "run", "attempt", "counted", "outcome", "cause", "ended", "deliverables_present", "hidden_checks",
             "grade_mean", "assertions", "tokens", "cost_usd", "contained_runs", "wall_ms", "interruptions",
             "predicted_interruptions", "nodes", "pick", "turns", "skills_loaded", "changeset_blocked", "release_started", "stub",
             "commit", "model", "adapter", "grader", "measurement_version", "date")
INTERRUPTION_KINDS = ("plan", "dependents", "question", "draft", "review_milestone", "review_other", "effect", "acceptance")
TOKEN_KEYS = ("input", "output", "cache_read", "cache_write", "unknown_responses")
GIT_IDENTITY = ["-c", "user.name=Pilot Person", "-c", "user.email=pilot@crumbandco.example", "-c", "commit.gpgsign=false"]
CODE_BLOCK = {"provider": "github", "repo": "crumbandco/site", "base": "main", "branch_prefix": "wb/"}
KEYRING_HINT = "uv run --with keyring==25.7.0 python3 evals/pilots/path-b/drive.py ..."


R_REFUSAL = ("arm R is refused on a real run: it has no per-node spend cap (today's flows carry no max_cost_usd, and on the subscription "
             "the runtime sets none) and no path for a question the router asks. It needs its own caps and its own question path first.")


class Refusal(Exception):
    """A refused start: the message is printed after "Error: " and the exit code is 2."""


class Done(Exception):
    """An arm run that ends before grading, with its outcome and cause."""

    def __init__(self, outcome: str, cause: str, ended: str = "none"):
        super().__init__(f"{outcome}/{cause}")
        self.outcome, self.cause, self.ended = outcome, cause, ended


# ---- small pure functions ---------------------------------------------------------------------------------------

def read_json(path: str):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def safe_env() -> dict:
    """The environment of a git command: a few names that git needs, never a credential, and no GIT_* variable."""
    env = {name: os.environ[name] for name in ("PATH", "HOME", "LANG", "LC_ALL", "TMPDIR") if name in os.environ}
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_CONFIG_GLOBAL"] = os.devnull      # the person's own ~/.gitconfig (its hooks, its signing) is never read
    return env


_HOOKS = []


def git_options() -> list:
    """The options of every git command here: the identity, no signing, and core.hooksPath on an empty folder (no hook runs)."""
    if not _HOOKS:
        _HOOKS.append(tempfile.mkdtemp(prefix="pilot-b-nohooks-"))
    return [*GIT_IDENTITY, "-c", f"core.hooksPath={_HOOKS[0]}"]


def git(cwd: str, *args, check: bool = True):
    done = subprocess.run(["git", *git_options(), *args], cwd=cwd, capture_output=True, text=True, env=safe_env())
    if check and done.returncode != 0:
        raise RuntimeError(f"git {args[0]} failed in {os.path.basename(cwd)}: {(done.stderr or done.stdout).strip()[:200]}")
    return done


def init_repo(folder: str, message: str = "fixture") -> None:
    git(folder, "init", "-q")
    git(folder, "add", "-A")
    git(folder, "commit", "-q", "--allow-empty", "-m", message)


# PILOT-R2-SPEC G5, accepted by the maintainer: a closing offer is an asked line in both arms (False turns it off)
OFFERS_ASK = True
OFFER = re.compile(r"(?i)\b(I can (do|update|change|make|write|fix|add) (that|this|them|it|those)\b|(tell|let) me know if you want\b"
                   r"|(tell me|say) if you want\b|do you want me to\b|shall I\b|want me to\b|if you (want|like), I can\b)")


def asked_lines(text: str) -> list:
    """The lines of a reply that ask (PILOT-SPEC 6.3), stripped: a line that holds a question mark, except one whose every "?" belongs
    to a "??" token (a line of `git status`, PILOT-R2-SPEC D3); and, while OFFERS_ASK holds, a line with no "?" that holds a closing
    offer such as "Tell me if you want me to do that" (D10). Order is kept. Known limit: a real question written with a doubled mark
    ("Is this right??") has no other "?" and is dropped, as the rule defines."""
    out = []
    for line in (text or "").splitlines():
        if "?" in line.replace("??", ""):
            out.append(line.strip())
        elif OFFERS_ASK and "?" not in line and OFFER.search(line):
            out.append(line.strip())
    return out


GIT_STATUS_TOKEN = re.compile(r"\?\?\s+\S+")


def matched_text(line: str) -> str:
    """The part of an asked line that the key's patterns are matched against: the text before its first "?", and nothing from a
    "Recommended:" on. The recommendation a skill puts after its question never takes part in the match. The "??" git-status tokens
    of the line ("?? path") are removed first, so that a real question after one is matched on its own text."""
    return GIT_STATUS_TOKEN.sub("", line).split("?", 1)[0].split("Recommended:", 1)[0]


def answer_for(key: dict, asked: list) -> tuple:
    """The scripted person's answer to the asked lines of one reply: (the answer or None, the record of the question).
    For each asked line the first entry of key["questions"] whose "match" fits matched_text(line) (re.search) answers it; the answers of
    the matched entries, unique, in key order, are joined by a newline. None when no line has a match. Nothing else is
    read: a "Recommended:" line has no weight."""
    entries = key.get("questions") or []
    matched, unmatched = set(), []
    for line in asked:
        text = matched_text(line)
        for index, entry in enumerate(entries):
            if re.search(entry["match"], text):
                matched.add(index)
                break
        else:
            unmatched.append(line)
    answer = "\n".join(dict.fromkeys(entries[i]["answer"] for i in sorted(matched))) if matched else None
    return answer, {"asked": list(asked), "matched": sorted(matched), "answered": answer is not None,
                    "unmatched_lines": unmatched}


def turn_prompt(request: str, history: list) -> str:
    """The prompt of a P turn after the first: the request, then each earlier question and the answer (PILOT-SPEC 6.3)."""
    out = [request, "", "Earlier in this work you asked, and the person answered:"]
    for asked, answer in history:
        out += [f"Q: {line}" for line in asked]
        out.append(f"A: {answer}")
    out.append("Continue the work.")
    return "\n".join(out)


def glob_matches(glob: str, rel: str) -> bool:
    """fnmatch, with ** as any number of folders (none included)."""
    return fnmatch.fnmatchcase(rel, glob) or fnmatch.fnmatchcase(rel, glob.replace("**/", ""))


def files_of(folder: str) -> list:
    """The regular files of a folder as relative paths with forward slashes, outside .git and __pycache__."""
    out = []
    for current, dirs, names in os.walk(folder, followlinks=False):
        dirs[:] = sorted(d for d in dirs if d not in (".git", "__pycache__") and not os.path.islink(os.path.join(current, d)))
        for name in sorted(names):
            full = os.path.join(current, name)
            if os.path.isfile(full) and not os.path.islink(full):
                out.append(os.path.relpath(full, folder).replace(os.sep, "/"))
    return out


def is_process(rel: str) -> bool:
    """A file that is never a deliverable: the runtime's own files of arm B (docs/workbench/) and the hidden checks."""
    return rel.startswith(PROCESS_PREFIXES)


def wanted(deliverables: list, rel: str) -> bool:
    """True when the file matches a deliverable glob and is not a process file."""
    return not is_process(rel) and any(glob_matches(d["glob"], rel) for d in deliverables)


def file_hash(path: str):
    try:
        with open(path, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except OSError:
        return None


def unchanged_from(rel: str, cwd: str, fixture: str) -> bool:
    """True when the file of the folder has the same content hash as the fixture's file of the same path."""
    mine = file_hash(os.path.join(cwd, *rel.split("/")))
    return mine is not None and mine == file_hash(os.path.join(fixture, *rel.split("/")))


def deliverable_counts(deliverables: list, files: list, cwd: str = None, fixture: str = None) -> list:
    """[(deliverable, number of files that match its glob)], with no process file counted (ruling 5). A deliverable marked
    "must_change": true counts only the files whose hash differs from the fixture's, when cwd and fixture are given."""
    out = []
    for d in deliverables:
        hits = [rel for rel in files if not is_process(rel) and glob_matches(d["glob"], rel)]
        if d.get("must_change") and cwd and fixture:
            hits = [rel for rel in hits if not unchanged_from(rel, cwd, fixture)]
        out.append((d, len(hits)))
    return out


def failure_outcome(kind, reason=None) -> tuple:
    """(outcome, cause) of a run that failed with this kind and reason (PILOT-SPEC 6.6, step 9). A stop at the run's own spend limit is
    incomplete/capped whatever the kind says, in both arms (ruling 1); a LabError that came back from the runtime as kind "internal" is
    infrastructure, as in P (ruling 2). A node's own failure (no change for the pull request, or own_work_failure) is
    incomplete/node-failed. ValueError for any other kind, and for any other "internal" failure: that is a bug."""
    if isinstance(reason, str) and reason.startswith(BUDGET_REASON):
        return "incomplete", "capped"
    if kind == "internal" and isinstance(reason, str) and reason.startswith(LAB_ERROR_PREFIXES):
        return "infrastructure", "infra-lab-error"
    if kind == "internal" and (reason == NO_CHANGE_REASON or own_work_failure(kind, reason)):
        return "incomplete", "node-failed"
    if kind in INFRA_KINDS:
        return "infrastructure", "infra-" + ("adapter" if kind == "paused" else kind.replace("_", "-"))
    if kind == "timeout":
        return "incomplete", "timeout"
    if kind == "settings":
        return "incomplete", "settings-written"
    raise ValueError(f"a failure of kind {kind!r} is not one the pilot knows")


def own_work_failure(kind, reason) -> bool:
    """True for an "internal" failure that the run's own work can cause, and the machine too: the driver writes its reason down."""
    return (kind == "internal" and isinstance(reason, str)
            and (reason == UNCOMMITTED_REASON or reason.startswith(OWN_WORK_PREFIXES)))


def raise_for_failure(kind, reason=None) -> None:
    outcome, cause = failure_outcome(kind, reason)
    raise Done(outcome, cause)


def budget_stopped(dest: str, max_cost: float) -> bool:
    """True when a failed contained run stopped at its own spend limit: what its attempts reported (lab.reported_usage, every attempt
    the lab set aside included) is at the limit, or an attempt's raw.json names the CLI's budget stop (subtype error_max_budget_usd)."""
    reported = (lab.reported_usage(dest) or {}).get("cost_usd")
    if isinstance(reported, (int, float)) and not isinstance(reported, bool) and reported >= max_cost:
        return True
    folders = [os.path.join(dest, "outputs")] + sorted(glob.glob(os.path.join(glob.escape(dest), "*", "outputs")))
    for folder in folders:
        try:
            with open(os.path.join(folder, "raw.json"), encoding="utf-8") as f:
                text = f.read()
        except OSError:
            continue
        if "error_max_budget_usd" in text:
            return True
    return False


def normal_target(target: str) -> str:
    """A pick without the slug of a new: target, which the key compares by its template."""
    return target.split("=", 1)[0] if target.startswith("new:") and "=" in target else target


def pick_accurate(picks: list, expected: list, bound_new_got=(), bound_new_expected=()) -> bool:
    """The picks equal the expected targets by their templates, once each side has dropped the new: targets the compile bound to a
    slug of its own (report.bound_new): a slug is the pick's to choose (PILOT-R2-SPEC D2)."""
    got = [p for p in picks if p not in set(bound_new_got)]
    want = [e for e in expected if e not in set(bound_new_expected)]
    return sorted(normal_target(p) for p in got) == sorted(normal_target(e) for e in want)


def count_nodes(states: list) -> dict:
    return {"planned": len(states), "done": sum(1 for s in states if s == "done"),
            "failed": sum(1 for s in states if s == "failed"), "blocked": sum(1 for s in states if s == "blocked"),
            "other": sum(1 for s in states if s not in ("done", "failed", "blocked"))}


def end_of_runtime_arm(tasks: list, effect_task_ids: set) -> tuple:
    """(ended, cause) from the child tasks of the request as ops.status lists them ({"id", "state"}) and the ids of the tasks that
    wait on an open effect (PILOT-SPEC 6.2 step 7). ended is "end" or "effect" with cause None, or None with the cause."""
    if tasks and all(t["state"] == "done" for t in tasks):
        return "end", None
    rest = [t for t in tasks if t["state"] != "done"]
    if tasks and all(t["id"] in effect_task_ids for t in rest):
        return "effect", None
    for t in rest:
        if t["state"] in ("failed", "blocked", "cancelled"):
            return None, "node-" + t["state"]
    return None, "node-other"


def grader_of_gate() -> tuple:
    """(the grader's id, the measurement version) of the gate file of the checkout."""
    gate = read_json(os.path.join(ROOT, "evals", "eval-gate.json"))
    return gate["grader"], gate["measurement_version"]


def head_commit() -> str:
    return git(ROOT, "rev-parse", "HEAD").stdout.strip()


def run_facts() -> dict:
    grader, version = grader_of_gate()
    return {"commit": head_commit(), "measurement_version": version, "grader": grader,
            "adapter": lab.reference(MODEL)["adapter"], "date": datetime.date.today().isoformat()}


# ---- tokens and cost --------------------------------------------------------------------------------------------

class Tally:
    """The tokens and the cost of the contained runs of one arm run (PILOT-SPEC step 8). Grading is never added.

    cost() is the rule's figure: recomputed from the tokens. guard_cost() is what the spend cap reads: cost() plus what the attempts
    reported beyond the tokens of the last one (the lab sets aside the attempts it made again, and the token count reads only the last
    unless a meter counted them all), and the run's own cap for a run that has no count and no report at all (ruling 1)."""

    def __init__(self):
        self.tokens = {k: 0 for k in TOKEN_KEYS}
        self.runs = 0
        self.extra = 0.0

    @staticmethod
    def price():
        price = prices.price_of(prices.load(), [f"anthropic/{MODEL}", MODEL])
        if price is None:
            raise RuntimeError(f"the price table has no entry for {MODEL}: the rule's costs cannot be recomputed")
        return price

    def add(self, run_dir: str, ceiling: float = None) -> None:
        self.runs += 1
        usage = costs.usage_of(run_dir)
        own = 0.0
        if usage is None:
            self.tokens["unknown_responses"] += 1
        else:
            for kind in costs.KINDS:
                self.tokens[kind] += usage[kind]
            self.tokens["unknown_responses"] += int(usage.get("unknown_responses") or 0)
            own = costs.recompute({kind: usage[kind] for kind in costs.KINDS}, self.price()) or 0.0
        reported = (lab.reported_usage(run_dir) or {}).get("cost_usd")
        reported = reported if isinstance(reported, (int, float)) and not isinstance(reported, bool) else None
        if reported is not None and reported > own:
            self.extra += reported - own
        elif reported is None and usage is None and ceiling:
            self.extra += ceiling

    def cost(self) -> float:
        cost = costs.recompute({kind: self.tokens[kind] for kind in costs.KINDS}, self.price())
        if cost is None:
            raise RuntimeError("the price table has no price for a kind of token this run used")
        return round(cost, 4)

    def guard_cost(self) -> float:
        return round(self.cost() + self.extra, 4)


# ---- the grading of one arm run ---------------------------------------------------------------------------------

def grade_call(grade_dir: str, case: dict, response: str, delta: dict, inputs: dict) -> dict:
    """One grading by the gate file's grader (evals/eval_run.py grade): {"assertion_results", ...} or {"refused", "reason"}."""
    ev = arms.EV
    grader, _ = grader_of_gate()
    ref, haiku = lab.reference(grader), lab.reference(MODEL)
    runner = os.path.join(ROOT, "adapters", ref["adapter"], "run-prompt.sh")
    pass_env = list(ref["pass_env"])
    lab._lab_call(lab.LAB.resolve_pass_env, pass_env + list(haiku["pass_env"]))
    account = {"key": ref["adapter"], "markers": ev.adapter_eval(ref["adapter"])["account_limit"],
               "probe": lambda: ev.probe_call(runner, grader, pass_env), "control": ref["control"], "model": grader}
    redact = ev.redaction_values(pass_env + list(haiku["pass_env"]))
    with lab.session():
        return ev.grade(runner, grader, grade_dir, case, response, delta, inputs=inputs, pass_env=pass_env, account=account,
                        redact=redact)


def run_hidden(cwd: str) -> bool:
    """The task's hidden checks, in the container with no network and no credential: True when they pass."""
    done = lab.run_command(["python3", "-m", "unittest", "discover", "-s", "hidden", "-t", "."], cwd, network="none",
                           timeout=600)
    return done.get("returncode") == 0 and not done.get("timed_out")


def copyable(root: str, chain: set, path: str) -> bool:
    """Whether a name of a finished workspace can be copied to be graded: a readable file or folder, or a link to one whose target
    is inside the workspace (root, a real path) and, for a folder, is not one the copy is already in (chain: a loop)."""
    link, folder = os.path.islink(path), os.path.isdir(path)
    if not (folder or os.path.isfile(path)) or not os.access(path, os.R_OK | (os.X_OK if folder else 0)):
        return False
    if not link:
        return True
    target = os.path.realpath(path)
    if folder:
        return target not in chain and target.startswith(os.path.join(root, ""))     # the root is always in the chain
    return target.startswith(os.path.join(root, ""))


def copy_workspace(source: str, dest: str, ignored, listing: str) -> None:
    """The one copy of a finished workspace to be graded, both arms. ignored(relative path) names what never belongs to the copy.
    What cannot be copied (copyable) is left out and its path written to the file `listing`; every other name is copied as
    shutil.copytree copies it, links followed."""
    root, left_out = os.path.realpath(source), []

    def ignore(folder, names):
        rel = os.path.relpath(folder, source)
        parts = [] if rel == "." else rel.split(os.sep)
        chain = {os.path.realpath(os.path.join(source, *parts[:i])) for i in range(len(parts) + 1)}
        out = []
        for name in names:
            relative = "/".join(parts + [name])
            if ignored(relative):
                out.append(name)
            elif not copyable(root, chain, os.path.join(folder, name)):
                out.append(name)
                left_out.append(relative)
        return out

    shutil.copytree(source, dest, ignore=ignore)
    if left_out:
        with open(listing, "w", encoding="utf-8") as f:
            f.writelines(name.replace("\n", " ") + "\n" for name in sorted(left_out))


def assess(task_def: dict, request: str, assertions: list, cwd: str, fixture_dir: str, fixture_index: dict, response: str,
           task_dir: str = None, hidden=None, grade=None) -> dict:
    """What a finished arm run is worth, in the order of PILOT-SPEC 6.5: the deliverables, then the hidden checks, then the
    grader. Returns {"outcome", "cause", "deliverables_present", "hidden_checks", "assertions", "grade_mean"}; a stage that is
    not reached leaves its field None ("not-run" for the hidden checks).

    task_def is the task.json; cwd is <graded>/cwd (the grader reads the folder above it); fixture_dir is the pristine fixture
    the grader's context files are shown from; hidden and grade replace run_hidden and grade_call (a test's)."""
    hidden = hidden or run_hidden
    grade = grade or grade_call
    out = {"outcome": None, "cause": None, "deliverables_present": None, "hidden_checks": "none", "assertions": [],
           "grade_mean": None}
    deliverables = task_def["deliverables"]
    files = files_of(cwd)
    short = [d for d, n in deliverable_counts(deliverables, files, cwd, fixture_dir) if n < d.get("min_count", 1)]
    out["deliverables_present"] = not short
    if short:
        out.update(outcome="incomplete", cause="deliverable-missing")
        return out
    if task_def.get("hidden"):
        source = os.path.join(task_dir, task_def["hidden"])
        target = os.path.join(cwd, "hidden")
        if os.path.isdir(target) and not os.path.islink(target):       # what the run wrote there never runs as a check
            shutil.rmtree(target)
        elif os.path.lexists(target):
            os.remove(target)
        shutil.copytree(source, target)
        passed = hidden(cwd)
        out["hidden_checks"] = "passed" if passed else "failed"
        if not passed:
            out.update(outcome="incomplete", cause="hidden-checks-failed")
            return out
    else:
        out["hidden_checks"] = "none"
    ev = arms.EV
    raw = ev.changes(cwd, fixture_index)
    delta = {"created": [p for p in raw["created"] if wanted(deliverables, p)],
             "modified": [p for p in raw["modified"] if wanted(deliverables, p)],
             "deleted": [], "unchanged": []}
    inputs = {p: ev.shown_in(fixture_dir, p) for p in task_def.get("grader_files") or []}
    for rel in raw["unchanged"]:
        if wanted(deliverables, rel):
            inputs[rel] = ev.shown_in(cwd, rel)
    case = {"prompt": request, "assertions": list(assertions)}
    res = None
    for _ in range(GRADE_TRIES):
        res = grade(os.path.dirname(cwd), case, response, delta, inputs)
        if res.get("assertion_results"):
            break
    else:
        out.update(outcome="infrastructure", cause="infra-grade-refused")
        return out
    out["assertions"] = [bool(x["passed"]) for x in res["assertion_results"]]
    out["grade_mean"] = round(sum(out["assertions"]) / len(out["assertions"]), 4) if out["assertions"] else 0.0
    if out["grade_mean"] < THRESHOLD:
        out.update(outcome="incomplete", cause="below-threshold")
    else:
        out.update(outcome="completed", cause="ok")
    return out


# ---- one task of the pilot ----------------------------------------------------------------------------------------

def load_task(task_id: str) -> dict:
    folder = os.path.join(TASKS, task_id)
    if not os.path.isdir(folder):
        raise Refusal(f"{task_id} is not a task of the pilot: {folder} does not exist")
    key = read_json(os.path.join(folder, "key.json"))
    if "must_change" in json.dumps(key):
        raise Refusal(f"{task_id}: key.json holds must_change, which the driver would ignore; the flag belongs on a deliverable of task.json")
    expected = read_json(os.path.join(folder, "expected.json"))
    check_p_skills(task_id, key, expected)
    return {"id": task_id, "dir": folder, "task": read_json(os.path.join(folder, "task.json")),
            "key": key,
            "assertions": read_json(os.path.join(folder, "assertions.json"))["assertions"],
            "expected": expected, "fixture": os.path.join(folder, "fixture")}


def check_p_skills(task_id: str, key: dict, expected: dict) -> None:
    """PILOT-R2-SPEC D6: a task whose expected compile is refused names, in key.json "p_skills", the skills P gets; a task whose
    expected compile is not refused names none (P gets the skills of the compile's report)."""
    if "refused" in expected:
        skills = key.get("p_skills")
        if (not isinstance(skills, list) or not skills
                or not all(isinstance(x, str) and re.fullmatch(r"[a-z0-9][a-z0-9-]*", x) and os.path.isdir(os.path.join(ROOT, "skills", x))
                           for x in skills)):
            raise Refusal(f"{task_id}: expected.json is a refusal, so key.json needs p_skills, a non-empty list of plain names of folders of skills/")
    elif "p_skills" in key:
        raise Refusal(f"{task_id}: key.json holds p_skills, which belongs only to a task whose expected compile is refused")


def model_pick_call(prompt: str, dest: str) -> dict:
    """The pick call of arm B: inside the lab's session, with the pick's default cap."""
    with lab.session():
        return arms.pick_call(prompt, dest)


def pick_with_repair(request: str, view: dict, project: str, dest_base: str, count, t: dict, name: str, call=None) -> tuple:
    """The pick, and one repair pick after a refusal, with the compile of its answer (PILOT-R2-SPEC D2). Returns (the final compile, the
    pick record) or raises Done, with the record in its .pick. count(run_dir, ceiling) counts a finished call's cost and may raise Done;
    call(prompt, dest) makes one pick call (default: model_pick_call). t is the loaded task (its key and expected.json), name the
    flow's name.

    The record is {"ids", "first_ids", "first_refusal", "repaired", "accurate", "skills_match", "hidden", "documents"}. A pick that
    fails on infrastructure, or is refused twice, ends the run: incomplete/pick-invalid after a PickError, incomplete/compile-refused
    after a CompileError."""
    call = call or model_pick_call
    key, expected = t["key"], t["expected"]
    listing = C.targets(view, ROOT)
    hidden = C.hidden_presets(view, ROOT)
    documents = C.named_documents(request, project, view)
    record = {"ids": None, "first_ids": None, "first_refusal": None, "repaired": False, "accurate": None, "skills_match": None,
              "hidden": hidden, "documents": [path for path, _text in documents]}

    def end(outcome: str, cause: str):
        d = Done(outcome, cause)
        d.pick = dict(record)
        return d

    def ask(prompt: str, dest: str) -> str:
        try:
            got = call(prompt, dest)
            count(got["run_dir"], PICK_CAP_USD)
        except Done as d:
            d.pick = dict(record)
            raise
        if got["failure_kind"]:
            raise end("infrastructure", "infra-adapter")
        return got["response"]

    def attempt(reply: str):
        """(None, ids, final) when the reply compiles, else (the refusal as ("pick" | "compile", code, message), ids or None, None)."""
        try:
            picks = C.parse_pick(reply, listing, view)
        except C.PickError as e:
            return ("pick", e.code, e.args[0]), None, None
        try:
            first = C.compile(view, ROOT, picks, (), name)
            accept = sorted(set(first["report"]["dependents"]) & set(key.get("dependents_accepted") or []))
            final = C.compile(view, ROOT, picks, accept, name)
        except C.CompileError as e:
            return ("compile", e.code, e.args[0]), picks, None
        return None, picks, final

    reply = ask(C.pick_prompt(request, listing, documents), os.path.join(dest_base, "pick"))
    refusal, ids, final = attempt(reply)
    record["first_ids"] = ids
    if refusal:
        record["first_refusal"] = refusal[1]
        record["repaired"] = True
        reply = ask(C.repair_prompt(request, listing, reply, refusal[1], refusal[2], documents), os.path.join(dest_base, "pick-2"))
        refusal, ids, final = attempt(reply)
        if refusal:
            raise end("incomplete", "pick-invalid" if refusal[0] == "pick" else "compile-refused")
    record["ids"] = ids
    if "refused" not in expected:           # a refused expected compile has no targets or nodes to compare with
        record["accurate"] = pick_accurate(ids, key["expected_targets"], final["report"].get("bound_new") or [],
                                           expected["report"].get("bound_new") or [])
        record["skills_match"] = (sorted(n["skill"] for n in final["report"]["nodes"])
                                  == sorted(n["skill"] for n in expected["report"]["nodes"]))
    return final, record


class ArmRun:
    """One arm run: B, P or R on one task, run number and attempt, in a folder of its own under <out>/runs/."""

    def __init__(self, arm: str, task_id: str, run: int, attempt: int, out: str, stub: bool = False, spent_before: float = 0.0):
        self.arm, self.run, self.attempt, self.out, self.stub = arm, run, attempt, out, stub
        self.spent_before = spent_before        # what the earlier attempts of this (arm, task, run) spent: the cap counts it too
        self.t = load_task(task_id)
        self.name = f"{arm}-{task_id}-r{run}-a{attempt}"
        self.base = os.path.join(out, "runs", self.name)
        self.project = os.path.join(self.base, "project")
        self.tally = Tally()
        self.interruptions = {k: 0 for k in INTERRUPTION_KINDS}
        self.nodes = None
        self.pick = {"ids": [], "accurate": None}
        self.predicted = None
        self.turns = None
        self.changeset_blocked = False
        self.release_started = False
        self.questions = []
        self.last_response = ""
        self.final_cwd = None
        self.staged = []
        self.ended = "none"
        self.started = time.monotonic()

    # -- setup (PILOT-SPEC 6.1)

    def setup(self) -> None:
        os.makedirs(self.base, exist_ok=True)
        shutil.copytree(self.t["fixture"], self.project)
        init_repo(self.project)
        with open(os.path.join(self.base, "fixture-index.json"), "w", encoding="utf-8") as f:
            json.dump(arms.EV.file_index(self.project), f, sort_keys=True)
        if self.arm in ("B", "R"):
            os.environ["WB_LOCAL_EVIDENCE_DIR"] = os.path.join(self.base, "evidence")   # the runtime's own record stays in the run
            for sub in ("data", "store", "sources", "evidence"):
                os.makedirs(os.path.join(self.base, sub), exist_ok=True)
            os.chmod(os.path.join(self.base, "sources"), 0o700)         # the sources folder must be private (runtime/sources.py)
            config = {"workbench": ROOT, "data_dir": os.path.join(self.base, "data"),
                      "store_db": os.path.join(self.base, "store", "tasks.sqlite"),
                      "sources_dir": os.path.join(self.base, "sources"), "default_model": MODEL, "code": dict(CODE_BLOCK)}
            folder = os.path.join(self.project, "docs", "workbench")
            os.makedirs(folder, exist_ok=True)
            with open(os.path.join(folder, "runtime.json"), "w", encoding="utf-8") as f:
                json.dump(config, f, indent=1, sort_keys=True)
                f.write("\n")
            ops.accept_config(self.project, ops.project_config.load(self.project)["sha256"])

    # -- the cost, after every contained run

    def total(self) -> float:
        """What this arm run has spent, retries included: the earlier attempts', then this one's, as the cap counts it."""
        return self.spent_before + self.tally.guard_cost()

    def count(self, run_dir: str, ceiling: float = NODE_CAP_USD) -> None:
        self.tally.add(run_dir, ceiling)
        if self.total() > CAP_USD:
            raise Done("incomplete", "capped")

    def write_node_failure(self, reason: str) -> None:
        """<run folder>/node-failure.txt: the failures of this run that the machine could also have caused, for the rule's second statement."""
        os.makedirs(self.base, exist_ok=True)
        with open(os.path.join(self.base, "node-failure.txt"), "a", encoding="utf-8") as f:
            f.write(reason + "\n")

    def record(self, record: dict) -> None:
        self.questions.append({"arm": self.arm, "task": self.t["id"], "run": self.run, "attempt": self.attempt, **record})

    def ask_key(self, asked: list):
        answer, record = answer_for(self.t["key"], asked)
        self.record(record)
        return answer

    # -- B and R (PILOT-SPEC 6.2, 6.4)

    def play_runtime(self) -> None:
        task = self.t["task"]
        if self.arm == "R" and "refused" in self.t["expected"]:
            raise Refusal(f"{self.t['id']}: the expected compile is refused, so arm R has no plan to compare")
        rid = ops.request(self.project, task["request"], title=self.t["id"], model=MODEL)["request"]
        self.rid = rid
        if self.arm == "B":
            flow = self.pick_and_compile()
            ops.route(self.project, rid, flow=flow["flow"])
        else:
            self.predicted = self.t["expected"]["report"]["predicted_interruptions"]
            routed = ops.route(self.project, rid)
            if routed.get("run_dir"):
                self.count(routed["run_dir"])
        self.approve_plan(rid)
        self.loop()

    def pick_and_compile(self) -> dict:
        view = C.view_of(self.project)
        name = f"pb-{self.t['id'].lower()}-{self.run}"
        try:
            final, self.pick = pick_with_repair(self.t["task"]["request"], view, self.project, self.base, self.count, self.t, name)
        except Done as d:
            self.pick = getattr(d, "pick", None) or self.pick           # the record of a pick that ended the run is kept
            raise
        self.predicted = final["report"]["predicted_interruptions"]
        offered = C.compile(view, ROOT, self.pick["ids"], (), name)["report"]["dependents"]      # what the first compile offered
        self.interruptions["dependents"] = 1 if offered else 0
        folder = os.path.join(self.project, *flow_files.PROJECT_DIR.split("/"))
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, name + ".json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(final["flow"], f, indent=1)
            f.write("\n")
        rel = os.path.relpath(path, self.project)
        git(self.project, "add", rel)
        git(self.project, "commit", "-q", "-m", "the compiled flow")
        return final["flow"]

    def approve_plan(self, rid: int) -> None:
        self.interruptions["plan"] = 1
        plans = [p for p in ops.pending(self.project)["pending"] if p["kind"] == "plan"]
        if len(plans) != 1:
            raise RuntimeError(f"expected one open plan decision after the route, found {len(plans)}")
        pid = plans[0]["id"]
        body = ops.pending(self.project, pid)
        self.plan_keys = {t["key"]: bool(t.get("milestone")) for t in body["payload"].get("tasks") or [] if "key" in t}
        ops.approve(self.project, pid, body["payload"]["plan_sha256"])

    def loop(self) -> None:
        project = self.project
        milestones = self.plan_keys
        answers = collections.Counter()
        remembered = {}
        key_of = {}
        while True:
            try:
                r = ops.run_next(project, model=MODEL)
            except ops_core.OpsError as e:
                if "could not start" in str(e):         # the compile gave a plan the runtime cannot run: a counted failure of B
                    raise Done("incomplete", "node-failed")
                raise
            if r.get("ran") is not None:
                failure = r.get("failure") or {}
                if own_work_failure(failure.get("kind"), failure.get("reason")):
                    self.write_node_failure(failure["reason"])        # before the count, which can end the run
                # a refused or failed node with no run folder made no contained run: there is nothing to count
                if r["status"] != "failed" or os.path.exists(r["run_dir"]):
                    self.count(r["run_dir"])
                self.last_response = arms.EV.read_text(os.path.join(r["run_dir"], "outputs", "response.md"), lab.RESPONSE_LIMIT)
                if r["status"] == "failed":
                    if failure.get("kind") is None:
                        raise RuntimeError("a run failed with no failure kind (it was cancelled?)")
                    if budget_stopped(r["run_dir"], NODE_CAP_USD):      # as in P: the reported cost or the CLI's subtype alone
                        raise Done("incomplete", "capped")
                    raise_for_failure(failure["kind"], failure.get("reason"))
                if r.get("pending_id") is not None:
                    remembered[r["pending_id"]] = r.get("ending")
                continue
            resolved = 0
            tasks_now = self.child_tasks()
            key_of = {t["id"]: t["key"] for t in tasks_now}
            for item in ops.pending(project)["pending"]:
                kind = item["kind"]
                if kind == "plan":
                    raise RuntimeError("a second plan was opened: the pilot does not expect one")
                whole = ops.pending(project, item["id"])
                tid = item["task_id"]
                if kind == "question":
                    self.interruptions["question"] += 1
                    answer = self.ask_key(asked_lines(whole.get("body")))
                    if answer is None:
                        raise Done("unanswered", "unanswered-question")
                    answers[tid] += 1
                    if answers[tid] > ANSWER_CAP:
                        raise Done("incomplete", "question-loop")
                    ops.answer(project, item["id"], answer)
                    resolved += 1
                elif kind == "review":
                    lost = ((whole.get("payload") or {}).get("changeset") or {}).get("error")
                    if lost:                  # the node's change set was not computed, which can leave the pull request with no change
                        self.write_node_failure(str(lost))
                    self.interruptions["review_milestone" if milestones.get(key_of.get(tid)) else "review_other"] += 1
                    ending = remembered.get(item["id"])
                    # PILOT-R2-SPEC 2.4: a person answers a reply that asks, whatever the classifier called it
                    asked = asked_lines(whole.get("body")) if ending == "unclassified" else None
                    if ending == "draft_with_questions" or asked:
                        answer = self.ask_key(asked if asked else asked_lines(whole.get("body")))
                        if answer is not None and answers[tid] < ANSWER_CAP:
                            self.interruptions["question" if ending == "unclassified" else "draft"] += 1
                            answers[tid] += 1
                            ops.answer(project, item["id"], answer)
                            resolved += 1
                            continue
                    try:
                        out = ops.release(project, item["id"])
                    except ops_core.OpsError as e:
                        if not BLOCKED_REVIEW.match(str(e)):
                            raise
                        self.changeset_blocked = True             # a file the node wrote may not be committed: a counted failure of B
                        raise Done("incomplete", "node-failed")
                    self.release_started = self.release_started or bool(out.get("after"))
                    resolved += 1
                elif kind == "effect":
                    self.interruptions["effect"] = 1          # counted once; an effect is never approved or rejected here
                elif kind == "acceptance":
                    # the backlog's tasks, proposed on the release of its review: the request asked for the backlog, not for its
                    # tasks to be built, and arm P gets no such offer. Left open: it resolves nothing, so the loop can end
                    self.interruptions["acceptance"] = 1      # counted once
                else:
                    raise RuntimeError(f"a pending decision of kind {kind!r} is not one the pilot expects")
            if resolved == 0:
                break
        self.finish_runtime()

    def child_tasks(self) -> list:
        for request in ops.status(self.project)["requests"]:
            if request["id"] == self.rid:
                return list(request["tasks"])
        return []

    def finish_runtime(self) -> None:
        tasks = self.child_tasks()
        self.nodes = count_nodes([t["state"] for t in tasks])
        effects = {p["task_id"] for p in ops.pending(self.project)["pending"] if p["kind"] == "effect"}
        ended, cause = end_of_runtime_arm(tasks, effects)
        if ended is None:
            raise Done("incomplete", cause)
        self.ended = ended
        self.grade_runtime(tasks)

    def grade_runtime(self, tasks: list) -> None:
        cwd = os.path.join(self.base, "grade", "cwd")
        copy_workspace(self.project, cwd, lambda rel: rel.split("/")[-1] == ".git" or rel.split("/")[-2:] == ["workbench", "runtime.json"],
                       os.path.join(self.base, "skipped-files.txt"))
        runs = []
        for t in tasks:
            runs += [r for r in ops.task(self.project, t["id"])["runs"] if r.get("status") == "ok" and r.get("run_dir")]
        run_dirs = [r["run_dir"] for r in sorted(runs, key=lambda r: r["id"], reverse=True)]
        self.changeset_blocked = any((changeset.load(d) or {}).get("blocked") for d in run_dirs)
        current = changeset.current(run_dirs)
        if current is not None:
            try:
                changeset.apply(current, cwd)
            except changeset.ChangesetError as e:
                if not e.reason.endswith(NOT_APPLICABLE_SUFFIX):
                    raise
                raise Done("incomplete", "node-failed")       # the run put a file where it left a folder: its own work
        self.final_cwd = cwd

    # -- P (PILOT-SPEC 6.3)

    def play_p(self) -> None:
        key, task = self.t["key"], self.t["task"]
        if "refused" in self.t["expected"]:           # PILOT-R2-SPEC D6: the author's own choice of skills, from key.json
            skills = key["p_skills"]
            n = len(skills)
        else:
            report_ = self.t["expected"]["report"]
            skills, n = report_["skills"], len(report_["nodes"])
        copy = os.path.join(self.base, "turn-0", "cwd")
        shutil.copytree(self.project, copy)
        request, prompt, history = task["request"], task["request"], []
        staged_before = []
        self.turns = 0
        for turn in range(1, TURN_CAP + 1):
            files = [(os.path.join(copy, *rel.split("/")), rel) for rel in self.files_to_hand(copy, staged_before)]
            left = CAP_USD - self.total()
            if left < 0.01:
                raise Done("incomplete", "capped")
            dest = os.path.join(self.base, f"turn-{turn}")
            max_cost = min(1.00 * n, left)
            with lab.session():
                r = arms.run_turn(skills, prompt, files, dest, model=MODEL, max_cost=max_cost, timeout=min(1800 * n, 14400),
                                  retries=0)
            self.turns = turn
            self.tally.add(dest, max_cost)
            if r["status"] == "failed":
                failure = r.get("failure") or {}
                if budget_stopped(dest, max_cost):
                    raise Done("incomplete", "capped")
                raise_for_failure(failure.get("kind"), failure.get("reason"))
            if self.total() > CAP_USD:
                raise Done("incomplete", "capped")
            changed = r["changes"]
            if any(lab.carries_settings(p) for p in changed["created"] + changed["modified"]):
                raise Done("incomplete", "settings-written")
            self.last_response, self.final_cwd, self.staged = r["response"], r["cwd"], list(r.get("staged") or [])
            staged_before = self.staged
            ending = self.classify_turn(r)
            asked = asked_lines(r["response"])
            answer, record = answer_for(key, asked)
            # the end_question (the pull request's gate line) is read only when no key entry answers the turn's lines
            if answer is None and key.get("end_question") and any(re.search(key["end_question"], line) for line in asked):
                self.ended = "end-question"
                return self.finish_p()
            # PILOT-R2-SPEC 2.4: a person answers a reply that asks, whatever the classifier called it; an unclassified turn
            # that the key cannot answer ends the run, as before
            if ending == "unclassified":
                if answer is not None:
                    ending = "question"
                elif asked:
                    self.record(record)             # the asks nobody answered are recorded, as B records them
            # P has no "blocked" ending: its endings come from the first classifier (no facts), so a turn that names a missing
            # input is a question when it asks, and is answered when the key fits (PILOT-SPEC 6.3)
            if ending in ("question", "draft_with_questions"):
                self.record(record)
                if answer is None and ending == "question":
                    raise Done("unanswered", "unanswered-question")
                if answer is None:
                    self.ended = "end"
                    return self.finish_p()
                self.interruptions["question" if ending == "question" else "draft"] += 1
                history.append((asked, answer))
                prompt = turn_prompt(request, history)
                copy = r["cwd"]
                continue
            self.ended = "end"
            return self.finish_p()
        raise Done("incomplete", "turn-cap")

    def skills_loaded(self):
        """P: the sorted union of skills_loaded in the timing.json of each turn (a missing file or key counts as none); B: None."""
        if self.arm != "P":
            return None
        found = set()
        for turn in range(1, (self.turns or 0) + 1):
            try:
                names = read_json(os.path.join(self.base, f"turn-{turn}", "outputs", "timing.json")).get("skills_loaded")
            except (OSError, ValueError, AttributeError):
                continue
            if isinstance(names, list):
                found.update(x for x in names if isinstance(x, str))
        return sorted(found)

    def files_to_hand(self, copy: str, staged: list) -> list:
        out = []
        for rel in files_of(copy):
            if rel.startswith("tmp/") or lab.carries_settings(rel):
                continue
            if any(rel == s or rel.startswith(s.rstrip("/") + "/") for s in staged):
                continue
            out.append(rel)
        return out

    def classify_turn(self, r: dict) -> str:
        deliverables = self.t["task"]["deliverables"]
        changed = r["changes"]
        touched = changed["created"] + changed["modified"]
        written = [p for p in touched if any(glob_matches(d["glob"], p) for d in deliverables)]
        everything = files_of(r["cwd"])
        missing = [d["glob"] for d, count in deliverable_counts(deliverables, everything, r["cwd"], self.t["fixture"]) if count < d.get("min_count", 1)]
        texts = [arms.EV.read_text(os.path.join(r["cwd"], *p.split("/")), 200000) for p in written]
        return endings.classify(r["response"], changed, written, missing, texts)[0]

    def finish_p(self) -> None:
        cwd = os.path.join(self.base, "grade", "cwd")
        skip = [s.rstrip("/") for s in self.staged]
        source = self.final_cwd

        copy_workspace(source, cwd, lambda rel: rel.split("/")[-1] == ".git" or rel in skip, os.path.join(self.base, "skipped-files.txt"))

    # -- the end of an arm run (PILOT-SPEC 6.5), the line (5.5)

    def execute(self, facts: dict) -> dict:
        result = {"outcome": None, "cause": None, "deliverables_present": None, "hidden_checks": "none", "assertions": [],
                  "grade_mean": None}
        try:
            try:
                if self.spent_before >= CAP_USD:
                    raise Done("incomplete", "capped")      # the earlier attempts spent the cap: no more is spent on this arm run
                self.setup()
                if self.arm == "P":
                    self.play_p()
                else:
                    self.play_runtime()
                result = assess(self.t["task"], self.t["task"]["request"], self.t["assertions"], self.final_cwd_graded(),
                                self.t["fixture"], read_json(os.path.join(self.base, "fixture-index.json")),
                                self.last_response, task_dir=self.t["dir"])
            except Done as d:
                result.update(outcome=d.outcome, cause=d.cause)
                if d.ended != "none":
                    self.ended = d.ended
            except lab.LabError:
                result.update(outcome="infrastructure", cause="infra-lab-error")
        finally:
            self.write_questions()
            self.write_spent()
        return self.line(result, facts)

    def final_cwd_graded(self) -> str:
        return os.path.join(self.base, "grade", "cwd")

    def write_spent(self) -> None:
        """What this arm run has spent in all, as the cap counts it (guard_cost, the earlier attempts' included): the parent carries
        this figure to a re-run, never only the token cost the line states."""
        os.makedirs(self.base, exist_ok=True)
        with open(os.path.join(self.base, "spent.json"), "w", encoding="utf-8") as f:
            json.dump({"guard_usd": round(self.total(), 4)}, f)

    def write_questions(self) -> None:
        folder = os.path.join(self.out, "questions")
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, self.name + ".jsonl"), "w", encoding="utf-8") as f:
            for q in self.questions:
                f.write(json.dumps(q) + "\n")

    def line(self, result: dict, facts: dict) -> dict:
        outcome, cause = result["outcome"], result["cause"]
        interruptions = dict(self.interruptions)
        line = {"arm": self.arm, "task": self.t["id"], "run": self.run, "attempt": self.attempt,
                "counted": outcome != "infrastructure", "outcome": outcome, "cause": cause,
                "ended": self.ended,
                "deliverables_present": result["deliverables_present"], "hidden_checks": result["hidden_checks"],
                "grade_mean": result["grade_mean"], "assertions": result["assertions"],
                "tokens": dict(self.tally.tokens), "cost_usd": self.tally.cost(), "contained_runs": self.tally.runs,
                "wall_ms": int((time.monotonic() - self.started) * 1000), "interruptions": interruptions,
                "predicted_interruptions": self.predicted if self.arm != "P" else None,
                "nodes": self.nodes if self.arm != "P" else None, "pick": self.pick, "turns": self.turns,
                "skills_loaded": self.skills_loaded(),
                "changeset_blocked": self.changeset_blocked, "release_started": self.release_started, "stub": self.stub,
                "commit": facts["commit"], "model": MODEL, "adapter": facts["adapter"], "grader": facts["grader"],
                "measurement_version": facts["measurement_version"], "date": facts["date"]}
        return {k: line[k] for k in LINE_KEYS}


def run_one(arm: str, task_id: str, run: int, attempt: int, out: str, stub: bool = False, spent_before: float = 0.0) -> dict:
    """One arm run: its result line, also written to <out>/lines/. A crash writes <base>/error.txt and is raised."""
    arm_run = ArmRun(arm, task_id, run, attempt, out, stub, spent_before)
    facts = run_facts()
    try:
        line = arm_run.execute(facts)
    except Exception as e:
        os.makedirs(arm_run.base, exist_ok=True)
        with open(os.path.join(arm_run.base, "error.txt"), "w", encoding="utf-8") as f:
            f.write(f"{type(e).__name__}: {e}\n")
        raise
    os.makedirs(os.path.join(out, "lines"), exist_ok=True)
    with open(os.path.join(out, "lines", arm_run.name + ".json"), "w", encoding="utf-8") as f:
        json.dump(line, f)
        f.write("\n")
    return line


# ---- the stub (PILOT-SPEC risk K10): the model, the pick and the grading replaced, the rest real ---------------------------

LITERAL_SKIP = ("docs/workbench/state.md", "docs/workbench/runtime.json")


def literal(path: str) -> bool:
    return not (any(c in path for c in "<>*") or path.endswith("/") or path in LITERAL_SKIP)


def tripwire(*args, **kwargs):
    raise RuntimeError("stub: a model path was reached that the stub does not replace")


class Stub:
    """Stand-ins for the model: lab.run_skill, arms.pick_call, arms.run_turn and grade_call, and the runtime's lookup of a key
    (lab.credential_missing: with no token the runtime would refuse every run for want of one). Each is used for one arm run."""

    def __init__(self, t: dict, run: int = 0):
        self.t = t
        self.key, self.expected = t["key"], t["expected"]
        refused = "refused" in self.expected            # PILOT-R2-SPEC D6: no flow and no nodes; only the pick and P's turns are stubbed
        # The expected texts name the process by the flow they were compiled under (pb-<t>-0); a run compiles under pb-<t>-<run>.
        self.slug_expected = None if refused else self.expected["flow"]["flow"]
        self.slug_run = f"pb-{t['id'].lower()}-{run}"
        self.calls = 0
        self.turn_no = 0
        nodes = [] if refused else self.expected["report"]["nodes"]
        self.by_key = {n["key"]: n for n in nodes}
        self.flow_tasks = {} if refused else {x["key"]: x for x in self.expected["flow"]["tasks"]}
        self.queues = {}
        for n in nodes:
            self.queues.setdefault(n["skill"], []).append(n)

    def install(self) -> None:
        lab.run_skill = self.run_skill
        lab.credential_missing = lambda model=None: []
        arms.pick_call = self.pick_call
        arms.run_turn = self.run_turn
        globals()["grade_call"] = self.grade_call
        # tripwires: a model path the stand-ins above do not cover fails loudly instead of resolving a key from the secret store
        lab.LAB.resolve_pass_env = tripwire
        arms._ev().run_prompt = tripwire

    # -- the pick

    def pick_call(self, prompt: str, dest: str, model: str = MODEL, max_cost=None) -> dict:
        out = os.path.join(dest, "outputs")
        os.makedirs(out, exist_ok=True)
        text = "Targets:\n" + "".join(f"- {t}\n" for t in self.key["expected_targets"]) + "Reason: stub"
        self.write_outputs(out, text)
        return {"ok": True, "response": text, "failure_kind": None, "run_dir": dest}

    @staticmethod
    def write_outputs(out: str, text: str) -> None:
        with open(os.path.join(out, "response.md"), "w", encoding="utf-8") as f:
            f.write(text)
        with open(os.path.join(out, "raw.json"), "w", encoding="utf-8") as f:
            json.dump({"type": "result", "usage": {"input_tokens": 1000, "output_tokens": 100}}, f)

    # -- a skill run and a turn

    def make_run(self, label: str, files: list, dest: str, prepare, act, tmp_in_run: bool = False) -> dict:
        cwd, out = os.path.join(dest, "cwd"), os.path.join(dest, "outputs")
        os.makedirs(cwd)
        os.makedirs(out)
        lab._copy_in(files, cwd)
        init_repo(cwd)
        base_commit = git(cwd, "rev-parse", "HEAD").stdout.strip()
        if prepare is not None:
            prepare(cwd, dest)
        before = arms.EV.file_index(cwd)
        reply = act(cwd)
        self.write_outputs(out, reply)
        return {"status": "ok", "failure": None, "response": reply, "changes": arms.EV.changes(cwd, before), "staged": [],
                "run_dir": dest, "cwd": cwd, "outputs": out, "timing": {},
                "counts": {"attempts": 1, "timeouts": 0, "refusals": 0, "adapter_failures": 0, "early_ends": 0, "pauses": 0,
                           "redactions": 0},
                "model": MODEL, "adapter": "stub", "web": False, "image_digest": None, "image_platform": None,
                "base_commit": base_commit, "tmp": os.path.join(out, "tmp") if tmp_in_run else None, "reported": {"cost_usd": None, "total_tokens": None}}

    def writes(self, cwd: str, paths: list, label: str) -> None:
        for rel in paths:
            full = os.path.join(cwd, *rel.split("/"))
            os.makedirs(os.path.dirname(full), exist_ok=True)
            with open(full, "w", encoding="utf-8") as f:
                if label == "product-backlog" and rel == plan.BACKLOG:
                    # two tasks the runtime can read (plan.backlog_tasks), so that the release of this review proposes them
                    f.write(f"# Backlog: stub\n\n## Tasks\n\n- T-stub-1: Stub task for {self.t['id']}\n  Depends on: none\n"
                            "- T-stub-2: Second stub task\n  Depends on: T-stub-1\n")
                    continue
                f.write(f"# {rel}\n\nStub content for task {self.t['id']} ({label}).\n")

    def gate_reply(self, cwd: str, dest: str) -> str:
        """What a skill with a confirmation gate leaves when it runs up to its gate (limit L16): the payload it would show, in a folder
        under the run's temporary folder, and the reply that names it by path and hash and ends with the question. Base and head are
        the configuration's and the branch the runtime put the work copy on (the stub never invents a head)."""
        tmp = os.path.join(dest, "outputs", "tmp")
        os.makedirs(tmp, exist_ok=True)
        folder = tempfile.mkdtemp(prefix="tmp.", dir=tmp)
        head = git(cwd, "branch", "--show-current").stdout.strip()
        text = (f"Repository: {CODE_BLOCK['repo']}\nBase \u2190 head: {CODE_BLOCK['base']} \u2190 {head}\n"
                f"Title: Stub pull request for task {self.t['id']}\nBody:\nStub body.\n")
        path = os.path.join(folder, "payload.md")
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        sha = hashlib.sha256(text.encode("utf-8")).hexdigest()
        return f"Nothing was pushed or created yet. This is what will be sent:\n\n{text}\nPayload file: `{path}`, sha256 `{sha}`\n\nProceed? (yes/no)\n"

    def first_question(self):
        return (self.key.get("questions") or [{}])[0].get("example")

    def run_skill(self, skill, prompt, files, dest, **kw) -> dict:
        self.calls += 1
        first = self.calls == 1 and self.first_question()

        def act(cwd):
            if first:
                return first
            node = self.choose(skill, prompt)
            record = {"skill": skill, "node": node and node["key"], "missing_required": []}
            if node is not None:
                # K2: what the skill declares as its inputs and an earlier node wrote must be in its copy. The earlier node's other
                # outputs (a lint report, a check report) are no input of this one and are not looked for.
                inputs = skill_meta.declared(os.path.join(ROOT, "skills", skill))["inputs"]
                for dep in self.flow_tasks.get(node["key"], {}).get("depends_on", []):
                    for w in (self.by_key.get(dep) or {}).get("writes", []):
                        if (literal(w) and not w.startswith("docs/workbench/") and skill_meta.matches(inputs, w)
                                and not os.path.exists(os.path.join(cwd, *w.split("/")))):
                            record["missing_required"].append(w)
                paths = [w for w in node["writes"] if literal(w)]
                if node.get("area") in C.CODE_AREAS:
                    # a deliverable that must change is rewritten even where the fixture has the file, so that it counts as changed
                    paths += [p for d in self.t["task"]["deliverables"] for p in d.get("examples", [])
                              if d.get("must_change") or not os.path.exists(os.path.join(cwd, *p.split("/")))]
                self.writes(cwd, list(dict.fromkeys(paths)), skill)
            os.makedirs(dest, exist_ok=True)
            with open(os.path.join(dest, "stub.json"), "w", encoding="utf-8") as f:
                json.dump(record, f)
            if record["missing_required"]:
                print(f"missing_required {skill}: {record['missing_required']}")
            return self.gate_reply(cwd, dest) if kw.get("tmp_in_run") else "Done."

        return self.make_run(skill, files, dest, kw.get("prepare"), act, tmp_in_run=bool(kw.get("tmp_in_run")))

    def choose(self, skill: str, prompt: str):
        """The node this call runs: of the skill's nodes not run yet, the one whose text the prompt holds. Never the next one in line:
        with no match it fails loudly, so that a stub run cannot pass or fail for the wrong node. None for a skill with no node."""
        queue = self.queues.get(skill) or []
        if not queue:
            return None
        def text_of(n):
            return ((self.flow_tasks.get(n["key"]) or {}).get("text") or "").replace(self.slug_expected, self.slug_run)

        pick = next((n for n in queue if text_of(n) and text_of(n) in prompt), None)
        if pick is None:
            raise RuntimeError(f"stub: no node of {skill} matches the prompt of this call (by its text); {len(queue)} node(s) not run yet")
        queue.remove(pick)
        return pick

    def run_turn(self, skills, prompt, files, dest, *, model=MODEL, max_cost=1.0, timeout=60, retries=None) -> dict:
        self.turn_no += 1
        turn, first = self.turn_no, self.first_question()

        def act(cwd):
            if turn == 1 and first:
                return first
            self.writes(cwd, [p for d in self.t["task"]["deliverables"] for p in d.get("examples", [])], "turn")
            return "Done."

        return self.make_run("turn", files, dest, None, act)

    def grade_call(self, grade_dir, case, response, delta, inputs) -> dict:
        return {"assertion_results": [{"passed": True, "assertion": a} for a in case["assertions"]], "refused": 0}


# ---- the preflight (PILOT-SPEC 9) ---------------------------------------------------------------------------------

def credential_variables() -> list:
    names = []
    for model in (MODEL, grader_of_gate()[0]):
        names += [n for n in lab.reference(model)["pass_env"] if n not in names]
    return names


def stub_refusal() -> None:
    """--stub proves that it makes no model call by refusing to start while a credential variable is set. Only whether the
    name is present in the environment is looked at; the value is never read."""
    set_now = [name for name in credential_variables() if name in os.environ]
    if set_now:
        raise Refusal(f"--stub runs with no credential; unset {', '.join(set_now)} for the stub run.")


def no_retries(run_skill):
    """run_skill with retries=0: the lab never makes a contained run again by itself. A run that fails on infrastructure is run again
    by the driver as a whole, with what it spent counted against the cap, and a stop at the spend limit is never run again (ruling 1)."""
    def wrapped(*args, **kwargs):
        kwargs["retries"] = 0
        return run_skill(*args, **kwargs)
    return wrapped


def recompile_problems(tasks: list) -> list:
    """The tasks whose expected compile is not what the frozen compile gives now, against this checkout (the skills and flows it
    reads are not frozen): the plan hash and the node list are compared with expected.json."""
    problems = []
    for task_id in tasks:
        t = load_task(task_id)
        scratch = tempfile.mkdtemp(prefix="pilot-b-recompile-")
        try:
            project = os.path.join(scratch, "project")
            shutil.copytree(t["fixture"], project)
            init_repo(project)
            expected = t["expected"]
            view = C.view_of(project)
            if "refused" in expected:               # PILOT-R2-SPEC D6: the compile must still refuse, with the same code
                try:
                    C.compile(view, ROOT, t["key"]["expected_targets"], t["key"].get("dependents_accepted") or [], f"pb-{task_id.lower()}-0")
                except C.CompileError as e:
                    if e.code != expected["refused"].get("code"):
                        problems.append(f"{task_id}: the compile now refuses the expected picks with {e.code}, not {expected['refused'].get('code')}")
                else:
                    problems.append(f"{task_id}: the compile now accepts the expected picks, which expected.json records as refused")
                continue
            try:
                got = C.compile(view, ROOT, t["key"]["expected_targets"], expected["report"]["accepted"], f"pb-{task_id.lower()}-0")
            except C.CompileError as e:
                problems.append(f"{task_id}: the compile now refuses the expected picks ({e.code}: {e.args[0]})")
                continue
            if got["report"]["closure_sha256"] != expected["report"]["closure_sha256"] or got["report"]["nodes"] != expected["report"]["nodes"]:
                problems.append(f"{task_id}: the compile of the expected picks differs from expected.json (the plan hash or the nodes)")
        finally:
            shutil.rmtree(scratch, ignore_errors=True)
    return problems


def preflight(tasks: list = None, need_rule: bool = True) -> str:
    """The four checks of PILOT-SPEC section 9 and the recompile of each task's expected picks. Returns the commit; raises
    Refusal with the message of the check that failed. No value of a credential is read, printed or stored. A real run needs the
    committed rule first (PILOT-R2-SPEC D1); --pick-only passes need_rule False."""
    if need_rule and not os.path.isfile(RULE_PATH):
        raise Refusal("round-2/RULE.md is not committed: the rule is fixed before a real run (tasks/R2-R.md)")
    missing = []
    for model in (MODEL, grader_of_gate()[0]):
        missing += [n for n in lab.credential_missing(model) if n not in missing]
    if missing:
        raise Refusal(f"{', '.join(missing)} is not set and was not found in the secret store. Export it, or start with: {KEYRING_HINT}")
    if ops_core.Keys()[MODEL]["source"] == "runtime":
        variable = (lab.reference(MODEL)["pass_env"] or ["CLAUDE_CODE_OAUTH_TOKEN"])[0]
        raise Refusal(f"the runtime's own key {ops_core.own_key_name(variable)} is stored; both arms must run on {variable}, the lab's "
                      "variable. Remove that key from the secret store for the pilot, or run on a machine without it.")
    try:
        image = lab.image()
    except lab.LabError as e:
        raise Refusal(e.reason)
    if not image.get("digest"):
        raise Refusal(image.get("problem") or f"the eval image is not on this machine: run {image.get('setup')}")
    if git(ROOT, "status", "--porcelain").stdout.strip():
        raise Refusal("the checkout has uncommitted changes: run the pilot from a clean worktree, so that its commit names what ran")
    problems = recompile_problems(list(tasks or ALL_TASKS))
    if problems:
        raise Refusal("the expected compiles are out of date against this checkout:\n  " + "\n  ".join(problems))
    return head_commit()


# ---- --pick-only: the maintainer's capped rehearsal of the pick (PILOT-R2-SPEC D8) --------------------------------------------

class CapReached(Exception):
    """The total spend cap of --pick-only does not allow another call."""


class SpendLedger:
    """What --pick-only's calls have spent and reserved, in <folder>/spent.json, read and written under an exclusive file lock so
    that every job (a thread here, a process as well) sees the same figures. A call reserves PICK_ONLY_CALL_USD before it starts;
    when it ends, the reservation is released and what the call actually cost is added to spent. A call that cost more than its
    reservation marks an overrun in the file, and from then on every reservation is refused: no new call starts, so the total can
    pass the cap only by the overrun of the calls already in flight."""

    def __init__(self, folder: str, max_usd: float, spent_before: float = 0.0):
        os.makedirs(folder, exist_ok=True)
        self.path = os.path.join(folder, "spent.json")
        self.lock = os.path.join(folder, "spent.lock")
        self.max_usd = max_usd
        if spent_before > 0:                        # what an earlier, interrupted rehearsal spent: the bound counts it too
            with self.locked():
                if not os.path.exists(self.path):
                    self._write({"spent": spent_before, "reserved": 0.0})

    @contextlib.contextmanager
    def locked(self):
        with open(self.lock, "a") as handle:
            fcntl.flock(handle, fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(handle, fcntl.LOCK_UN)

    def _read(self) -> dict:
        try:
            data = read_json(self.path)
            out = {"spent": float(data["spent"]), "reserved": float(data["reserved"])}
            if data.get("overrun") is True:
                out["overrun"] = True
            return out
        except (OSError, ValueError, KeyError, TypeError):
            return {"spent": 0.0, "reserved": 0.0}

    def _write(self, data: dict) -> None:
        tmp = f"{self.path}.{os.getpid()}.{threading.get_ident()}.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            out = {"spent": round(data["spent"], 4), "reserved": round(data["reserved"], 4)}
            if data.get("overrun"):
                out["overrun"] = True
            json.dump(out, f)
        os.replace(tmp, self.path)

    def reserve(self, amount: float) -> bool:
        """True and the amount reserved when spent + reserved + amount stays within the cap; else False and nothing changes."""
        with self.locked():
            data = self._read()
            if data.get("overrun") or data["spent"] + data["reserved"] + amount > self.max_usd + 1e-9:
                return False
            data["reserved"] += amount
            self._write(data)
            return True

    def settle(self, reserved: float, actual: float) -> None:
        with self.locked():
            data = self._read()
            data["reserved"] = max(0.0, data["reserved"] - reserved)
            data["spent"] += actual
            if actual > reserved + 1e-9:
                data["overrun"] = True
            self._write(data)

    def snapshot(self) -> dict:
        with self.locked():
            return self._read()


REAL_PICK_CALL = arms.pick_call


def stub_pick_dispatch(prompt: str, dest: str, model: str = MODEL, max_cost=None) -> dict:
    """In --pick-only --stub, one stub per (task, run), chosen from the folder the call writes to (<picks>/<task>-r<run>/pick[-2])."""
    found = re.fullmatch(r"(.+)-r(\d+)", os.path.basename(os.path.dirname(dest)))
    return Stub(load_task(found.group(1)), run=int(found.group(2))).pick_call(prompt, dest, model, max_cost)


def pick_only(task_id: str, run: int, out: str, stub: bool, ledger: SpendLedger):
    """One pick of --pick-only: a fresh copy of the task's fixture (committed), the pick and its repair pick, the final flow written to
    <out>/picks/<task>-r<run>/flow.json. No runtime project, no setup, no grading. Returns the line {"task", "run", "outcome", "pick",
    "cost_usd"}, or None when the total cap stopped it before its first call. Raises CapReached when the cap stops a later call."""
    t = load_task(task_id)
    base = os.path.join(out, "picks", f"{task_id}-r{run}")
    project = os.path.join(base, "project")
    shutil.copytree(t["fixture"], project)
    init_repo(project)
    tally, spent = Tally(), [0.0]

    def guarded(prompt: str, dest: str) -> dict:
        if not ledger.reserve(PICK_ONLY_CALL_USD):
            raise CapReached()
        reserved = PICK_ONLY_CALL_USD
        actual = reserved                           # a call that raised is charged what it reserved
        try:
            got = arms.pick_call(prompt, dest, max_cost="%.2f" % PICK_ONLY_CALL_USD)
            one = Tally()
            one.add(got["run_dir"], PICK_ONLY_CALL_USD)       # with no meter at all this adds the call's cap
            actual = one.guard_cost()
        finally:
            ledger.settle(reserved, actual)
            spent[0] += actual
        if got["failure_kind"] and budget_stopped(got["run_dir"], PICK_ONLY_CALL_USD):
            raise Done("incomplete", "capped")      # a pick stopped by its own cap is never retried
        return got

    name = f"pb-{task_id.lower()}-{run}"
    outcome, record = "ok", None
    try:
        final, record = pick_with_repair(t["task"]["request"], C.view_of(project), project, base, tally.add, t, name, call=guarded)
        with open(os.path.join(base, "flow.json"), "w", encoding="utf-8") as f:
            json.dump(final["flow"], f, indent=1)
            f.write("\n")
    except Done as d:
        record = getattr(d, "pick", None)
        outcome = "capped" if d.cause == "capped" else ("infrastructure" if d.outcome == "infrastructure" else d.cause)
    return {"task": task_id, "run": run, "outcome": outcome, "pick": record, "cost_usd": round(spent[0], 4)}


def pick_only_summary(lines: list) -> list:
    out = []
    for task in sorted({x["task"] for x in lines}):
        mine = [x for x in lines if x["task"] == task]
        pick = [x["pick"] or {} for x in mine]
        out.append("%s: accurate %d/%d, skills_match %d/%d, repaired %d/%d" % (
            task, sum(1 for p in pick if p.get("accurate")), len(mine), sum(1 for p in pick if p.get("skills_match")), len(mine),
            sum(1 for p in pick if p.get("repaired")), len(mine)))
    return out


def pick_only_command(args, stub: bool) -> int:
    """--pick-only: the pick and its repair pick for each task and run, spending at most --max-usd in all (exit 4 when the cap stops
    a call, or a pick fails on infrastructure; 0 otherwise, a refused pick included)."""
    if args.resume or args.one:
        raise Refusal("--pick-only does not go with --resume or --one")
    if not args.out:
        raise Refusal("--out is required")
    check_out(args.out, must_be_new=True)
    if stub:
        for task in args.tasks:
            load_task(task)
    else:
        preflight(args.tasks, need_rule=False)
    folder = os.path.join(args.out, "picks")
    os.makedirs(folder, exist_ok=True)
    ledger = SpendLedger(folder, args.max_usd, args.spent_before)
    saved = arms.pick_call
    if stub and saved is REAL_PICK_CALL:
        arms.pick_call = stub_pick_dispatch         # restored below: this process may go on to run other things (the tests do)
    stop, write_lock, lines, errors = threading.Event(), threading.Lock(), [], []

    def work(task: str, run: int):
        if stop.is_set():
            return
        try:
            line = pick_only(task, run, args.out, stub, ledger)
        except CapReached:
            stop.set()
            return
        except Exception as e:                      # an unexpected error ends the rehearsal: the queued picks do not start
            stop.set()
            errors.append(f"{task} run {run}: {type(e).__name__}: {e}")
            return
        with write_lock:
            lines.append(line)
            with open(os.path.join(args.out, "picks.jsonl"), "a", encoding="utf-8") as f:
                f.write(json.dumps(line) + "\n")
            print(json.dumps(line))

    jobs = [(task, run) for run in range(1, args.runs + 1) for task in args.tasks]
    try:
        with lab.session():
            with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
                for future in [pool.submit(work, task, run) for task, run in jobs]:
                    future.result()
    finally:
        arms.pick_call = saved
    for text in pick_only_summary(lines):
        print(text)
    if errors:
        print("Error: a pick-only job failed and the queued picks were not run: " + errors[0], file=sys.stderr)
        return EXIT_CAP
    snapshot = ledger.snapshot()
    if snapshot.get("overrun"):
        print("Error: a pick call cost more than its %.2f USD cap; no further call was started (%.2f USD spent)"
              % (PICK_ONLY_CALL_USD, snapshot["spent"]), file=sys.stderr)
        return EXIT_CAP
    if stop.is_set() or snapshot["spent"] > args.max_usd + 1e-9:
        print("Error: the pick-only spend cap of %.2f USD is reached (%.2f USD spent)" % (args.max_usd, snapshot["spent"]),
              file=sys.stderr)
        return EXIT_CAP
    if any(x["outcome"] == "infrastructure" for x in lines):
        print("Error: a pick failed on infrastructure", file=sys.stderr)
        return EXIT_CAP
    return 0


# ---- the command ---------------------------------------------------------------------------------------------------

class _Parser(argparse.ArgumentParser):
    def error(self, message):
        print(f"Error: usage: {message}", file=sys.stderr)
        raise SystemExit(2)


def inside(path: str, folder: str) -> bool:
    path, folder = os.path.realpath(path), os.path.realpath(folder)
    return path == folder or path.startswith(folder + os.sep)


def check_out(out: str, must_be_new: bool) -> None:
    if not out or not os.path.isabs(out):
        raise Refusal("--out must be an absolute folder")
    if inside(out, ROOT):
        raise Refusal("--out must be outside the checkout")
    if must_be_new and os.path.isdir(out) and os.listdir(out):
        raise Refusal("--out must be empty or absent")


def one_job(spec: str) -> tuple:
    parts = spec.split(":")
    if len(parts) != 4 or parts[0] not in ALL_ARMS or not parts[2].isdigit() or not parts[3].isdigit():
        raise Refusal("--one takes <ARM>:<TASK>:<RUN>:<ATTEMPT>, for example B:T1:1:1")
    return parts[0], parts[1], int(parts[2]), int(parts[3])


def child(job: tuple, out: str, stub: bool, spent: float = 0.0) -> list:
    argv = [sys.executable, os.path.abspath(__file__), "--one", "%s:%s:%d:%d" % job, "--out", out]
    if spent > 0:
        argv += ["--spent-before", repr(round(spent, 4))]
    return argv + (["--stub"] if stub else [])


def line_path(out: str, job: tuple) -> str:
    return os.path.join(out, "lines", "%s-%s-r%d-a%d.json" % job)


CHILDREN = set()                # the process ids of the running children (each is the leader of a group of its own)
CHILD_LOCK = threading.Lock()
KILL_GRACE_S = 30               # between the TERM to the children's groups and the KILL of those still running
INTERRUPTED = threading.Event()


def spent_path(out: str, job: tuple) -> str:
    return os.path.join(out, "runs", "%s-%s-r%d-a%d" % job, "spent.json")


def spent_of(out: str, job: tuple, line: dict) -> float:
    """What an attempt's arm run had spent in all (its spent.json), or, with no such file, the cost its line states."""
    try:
        return float(read_json(spent_path(out, job))["guard_usd"])
    except (OSError, ValueError, KeyError, TypeError):
        return float(line.get("cost_usd") or 0.0)


def alive(pid: int) -> bool:
    try:
        os.killpg(pid, 0)
        return True
    except OSError:
        return False


def stop_children() -> None:
    """TERM to each child's process group (its own lab.session() stops its containers), a grace period, then KILL to what is left."""
    with CHILD_LOCK:
        pids = list(CHILDREN)
    for pid in pids:
        try:
            os.killpg(pid, signal.SIGTERM)
        except OSError:
            pass
    deadline = time.monotonic() + KILL_GRACE_S
    while time.monotonic() < deadline and any(alive(pid) for pid in pids):
        time.sleep(0.2)
    for pid in pids:
        if alive(pid):
            try:
                os.killpg(pid, signal.SIGKILL)
            except OSError:
                pass


def run_child(job: tuple, out: str, stub: bool, spent: float = 0.0) -> dict:
    """One child process, in a process group of its own; the parent ends the group when the child runs past CHILD_TIMEOUT_S, and on a
    signal (stop_children)."""
    proc = subprocess.Popen(child(job, out, stub, spent), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                            start_new_session=True)
    with CHILD_LOCK:
        CHILDREN.add(proc.pid)
    if INTERRUPTED.is_set():                  # a signal came between the decision to start it and its start
        try:
            os.killpg(proc.pid, signal.SIGTERM)
        except OSError:
            pass
    try:
        stdout, stderr = proc.communicate(timeout=CHILD_TIMEOUT_S)
        returncode = proc.returncode
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, signal.SIGTERM)
        except OSError:
            pass
        try:
            stdout, stderr = proc.communicate(timeout=30)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except OSError:
                pass
            stdout, stderr = proc.communicate()
        stderr = f"the child timed out after {CHILD_TIMEOUT_S} s and was ended\n" + (stderr or "")
        returncode = "timeout"
    finally:
        with CHILD_LOCK:
            CHILDREN.discard(proc.pid)
    name = "%s-%s-r%d-a%d" % job
    os.makedirs(os.path.join(out, "logs"), exist_ok=True)
    with open(os.path.join(out, "logs", name + ".log"), "w", encoding="utf-8") as f:
        f.write(stdout + ("\n--- stderr ---\n" + stderr if stderr else ""))
    path = line_path(out, job)
    if returncode != 0 or not os.path.isfile(path):
        return {"job": job, "crash": True, "stderr": stderr, "returncode": returncode}
    return {"job": job, "line": read_json(path), "stdout": stdout}


def _raise_interrupt(signum, frame):
    raise KeyboardInterrupt


SKIP_OUTCOMES = ("incomplete", "completed")
META = "drive.json"             # what a fresh run records of itself, for --resume to check


def write_meta(out: str, args, stub: bool) -> None:
    with open(os.path.join(out, META), "w", encoding="utf-8") as f:
        json.dump({"commit": run_facts()["commit"], "model": MODEL, "arms": sorted(args.arms), "stub": bool(stub)}, f)
        f.write("\n")


def attempts_of(out: str, job3: tuple) -> tuple:
    """The attempt numbers that have a line, and those that have a run folder, for one (arm, task, run)."""
    pattern = re.compile(r"%s-%s-r%d-a(\d+)(\.json)?$" % job3)
    found = []
    for sub in ("lines", "runs"):
        folder = os.path.join(out, sub)
        names = os.listdir(folder) if os.path.isdir(folder) else []
        found.append({int(m.group(1)) for m in (pattern.match(n) for n in names) if m})
    return found[0], found[1]


def resume_plan(out: str, arms_: list, tasks: list, runs: int, max_infra: int) -> tuple:
    """What --resume schedules: (jobs, spent, exhausted). A run (arm, task, run) with a counted, incomplete or completed line is
    skipped. Any other continues at the attempt after its highest one (a line, or a folder a crashed child left), carrying
    its spend: the folder's spent.json, the line's cost when the file is missing, and the whole cap for a crash that left no
    spent.json. exhausted holds the runs that would pass the attempt limit of --max-infra."""
    jobs, spent, exhausted = [], collections.defaultdict(float), []
    for run in range(1, runs + 1):
        for task in tasks:
            for arm in arms_:
                job3 = (arm, task, run)
                with_line, with_folder = attempts_of(out, job3)
                lines = [read_json(line_path(out, job3 + (a,))) for a in sorted(with_line)]
                if any(x.get("counted") or x.get("outcome") in SKIP_OUTCOMES for x in lines):
                    continue
                last = max(with_line | with_folder, default=0)
                if last:
                    job = job3 + (last,)
                    if os.path.isfile(spent_path(out, job)):
                        spent[job3] = spent_of(out, job, {})
                    elif last in with_line:
                        spent[job3] = spent_of(out, job, lines[-1])
                    else:
                        spent[job3] = CAP_USD
                if last + 1 > max_infra + 1:
                    exhausted.append(job3 + (last,))
                    continue
                jobs.append(job3 + (last + 1,))
    return jobs, spent, exhausted


FROZEN_ROUND = ("compile.py", "preset_fixes.json", "RULE.md")     # read relative to ROUND, beside the files under round-2/tasks/
FROZEN_DRIVER = ("drive.py", "arms.py", "decide.py", "report.py")  # read relative to HERE (PILOT-R2-SPEC M6): a driver change voids a resume


def _git_bytes(*args) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", ROOT, *args], capture_output=True, env=safe_env())


def first_difference(old: str):
    """None when the old commit exists in this clone and every file of both frozen sets and every file under round-2/tasks/ is
    byte-identical between it and the working tree (the same set of task files, too); else the first file that differs (or "<commit>"
    when the commit is not in this clone), as a path relative to the checkout."""
    if not re.fullmatch(r"[0-9a-f]{7,64}", str(old)) or _git_bytes("cat-file", "-e", old + "^{commit}").returncode != 0:
        return "<commit>"
    here = os.path.relpath(HERE, ROOT).replace(os.sep, "/")
    round_ = os.path.relpath(ROUND, ROOT).replace(os.sep, "/")
    now = {f"{round_}/{n}": os.path.join(ROUND, n) for n in FROZEN_ROUND}
    now.update({f"{here}/{n}": os.path.join(HERE, n) for n in FROZEN_DRIVER})
    for dirpath, _, names in os.walk(os.path.join(ROUND, "tasks")):
        for n in names:
            full = os.path.join(dirpath, n)
            now[os.path.relpath(full, ROOT).replace(os.sep, "/")] = full
    listed = _git_bytes("ls-tree", "-r", "--name-only", old, "--", round_ + "/tasks")
    if listed.returncode != 0:
        return round_ + "/tasks"
    old_tasks = {x for x in listed.stdout.decode().split("\n") if x}
    for name in sorted(old_tasks ^ {k for k in now if "/tasks/" in k}):         # a task file added or removed
        return name
    for name in sorted(now):
        shown = _git_bytes("show", f"{old}:{name}")
        if shown.returncode != 0 or not os.path.isfile(now[name]):
            return name
        with open(now[name], "rb") as f:
            if f.read() != shown.stdout:
                return name
    return None


def frozen_files_match(old: str) -> bool:
    """True when first_difference finds none."""
    return first_difference(old) is None


def resume_check(out: str, args, stub: bool) -> None:
    """Refuse (Refusal) unless the out folder was made by this model, these arms and this stub mode, on this commit or on another
    one whose frozen files and task files are byte-identical to this checkout's."""
    facts = run_facts()
    path = os.path.join(out, META)
    commits, models, stubs, arms_found = set(), set(), set(), set()
    exact_arms = None
    if os.path.isfile(path):
        meta = read_json(path)
        commits.add(meta.get("commit")), models.add(meta.get("model")), stubs.add(bool(meta.get("stub")))
        exact_arms = set(meta.get("arms") or [])
    folder = os.path.join(out, "lines")
    for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:      # a line carries its own commit
        x = read_json(os.path.join(folder, name))
        commits.add(x["commit"]), models.add(x["model"]), stubs.add(bool(x["stub"])), arms_found.add(x["arm"])
    if not commits:
        raise Refusal("--resume: the out folder has no drive.json and no result line, so nothing says what made it")
    arms_ok = exact_arms == set(args.arms) if exact_arms is not None else arms_found <= set(args.arms)
    if models != {MODEL} or stubs != {bool(stub)} or not arms_ok:
        raise Refusal("--resume: the out folder was made on model %s, arms %s, stub %s; this run is model %s, arms %s, stub %s" % (
            ",".join(sorted(map(str, models))), ",".join(sorted(exact_arms if exact_arms is not None else arms_found)),
            ",".join(sorted(map(str, stubs))), MODEL, ",".join(sorted(args.arms)), bool(stub)))
    for old in sorted(c for c in commits if c != facts["commit"]):
        differs = first_difference(old)
        if differs is not None:
            raise Refusal("--resume: the out folder holds commit %s, which differs from this checkout's %s and is either not in this "
                          "clone or has other frozen or task files (the first that differs: %s; the frozen files are round-2/compile.py, "
                          "preset_fixes.json, RULE.md, round-2/tasks/ and drive.py, arms.py, decide.py, report.py)"
                          % (old, facts["commit"], differs))
        print("resume: the out folder holds commit %s and this checkout is %s: the frozen files and the task files match"
              % (old, facts["commit"]))


def drive(args, stub: bool) -> int:
    jobs = [(arm, task, run, 1) for run in range(1, args.runs + 1) for task in args.tasks for arm in args.arms]
    todo, running, stopping = collections.deque(jobs), {}, False
    failure = None
    interrupted = False
    spent = collections.defaultdict(float)          # what the attempts of one (arm, task, run) have spent: the next one's cap counts it
    if getattr(args, "resume", False):
        planned, carried, exhausted = resume_plan(args.out, args.arms, args.tasks, args.runs, args.max_infra)
        todo = collections.deque(planned)
        spent.update(carried)
        for arm, task, run, attempt in exhausted:
            stopping = True
            failure = failure or ("infra", f"Error: {arm} {task} run {run} failed on infrastructure {attempt} times; "
                                           f"raise --max-infra to run it again")
        print(f"resume: {len(planned)} arm run(s) to run, {args.runs * len(args.tasks) * len(args.arms) - len(planned) - len(exhausted)} "
              f"already counted, {len(exhausted)} past --max-infra")
    INTERRUPTED.clear()
    previous = {}
    if threading.current_thread() is threading.main_thread():
        for name in ("SIGTERM", "SIGHUP"):          # Ctrl-C is a KeyboardInterrupt already; the children are in sessions of their own
            if hasattr(signal, name):
                previous[getattr(signal, name)] = signal.signal(getattr(signal, name), _raise_interrupt)
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
            try:
                while todo or running:
                    while todo and len(running) < args.jobs and not stopping:
                        job = todo.popleft()
                        running[pool.submit(run_child, job, args.out, stub, spent[job[:3]])] = job
                    if not running:
                        break
                    finished, _ = concurrent.futures.wait(list(running), return_when=concurrent.futures.FIRST_COMPLETED)
                    for future in finished:
                        running.pop(future)
                        got = future.result()
                        arm, task, run, attempt = got["job"]
                        if got.get("crash"):
                            stopping = True
                            failure = failure or ("crash", got)
                            continue
                        line = got["line"]
                        if os.path.isfile(spent_path(args.out, got["job"])):
                            spent[(arm, task, run)] = spent_of(args.out, got["job"], line)      # already the sum of every attempt
                        else:
                            spent[(arm, task, run)] += line.get("cost_usd") or 0.0
                        for text in got["stdout"].splitlines():
                            if text.startswith("missing_required"):
                                print(f"{arm} {task} run {run}: {text}")
                        print(f"{arm} {task} run {run} attempt {attempt}: {line['outcome']}/{line['cause']}")
                        if line["outcome"] == "infrastructure":
                            if attempt <= args.max_infra:
                                todo.appendleft((arm, task, run, attempt + 1))
                            else:
                                stopping = True
                                failure = failure or ("infra", f"Error: {arm} {task} run {run} failed on infrastructure "
                                                               f"{args.max_infra + 1} times: {line['cause']}")
            except KeyboardInterrupt:
                interrupted = True
                INTERRUPTED.set()
                stop_children()         # the workers' waits end when their children do, and the pool's exit then returns
    finally:
        for number, handler in previous.items():
            signal.signal(number, handler)
    collect(args.out)
    if interrupted:
        print("Error: interrupted; the children were ended and what they had written is collected", file=sys.stderr)
        return 130
    if failure is None:
        return 0
    if failure[0] == "infra":
        print(failure[1], file=sys.stderr)
        return 4
    got = failure[1]
    print(f"Error: the child of {got['job']} ended with code {got['returncode']} and wrote no result line:", file=sys.stderr)
    print("\n".join(got["stderr"].splitlines()[-40:]), file=sys.stderr)
    return 5


def collect(out: str) -> list:
    """Write runs.jsonl and questions.jsonl from the children's files, and print the report."""
    lines = []
    folder = os.path.join(out, "lines")
    for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
        lines.append(read_json(os.path.join(folder, name)))
    lines.sort(key=lambda x: (x["arm"], x["task"], x["run"], x["attempt"]))
    with open(os.path.join(out, "runs.jsonl"), "w", encoding="utf-8") as f:
        f.writelines(json.dumps(x) + "\n" for x in lines)
    questions = []
    qfolder = os.path.join(out, "questions")
    for name in sorted(os.listdir(qfolder)) if os.path.isdir(qfolder) else []:
        questions += report.read_jsonl(os.path.join(qfolder, name))
    with open(os.path.join(out, "questions.jsonl"), "w", encoding="utf-8") as f:
        f.writelines(json.dumps(x) + "\n" for x in questions)
    sys.stdout.write(report.render(lines, questions, stub=any(x.get("stub") for x in lines)))
    return lines


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    if "--help" in argv or "-h" in argv:
        print(__doc__.strip())
        return 0
    parser = _Parser(add_help=False)
    parser.add_argument("--out")
    parser.add_argument("--arms", default="B,P")
    parser.add_argument("--tasks", default=",".join(ALL_TASKS))
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--jobs", type=int, default=3)
    parser.add_argument("--max-infra", type=int, default=2, dest="max_infra")
    parser.add_argument("--stub", action="store_true")
    parser.add_argument("--preflight", action="store_true")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--pick-only", action="store_true", dest="pick_only")
    parser.add_argument("--max-usd", type=float, default=DEFAULT_MAX_USD, dest="max_usd")
    parser.add_argument("--one")
    parser.add_argument("--spent-before", type=float, default=0.0, dest="spent_before")
    args = parser.parse_args(argv)
    try:
        args.arms = [a for a in args.arms.split(",") if a]
        args.tasks = [t for t in args.tasks.split(",") if t]
        if not args.arms or any(a not in ALL_ARMS for a in args.arms):
            raise Refusal("--arms is a list of B, P and R")
        if "R" in args.arms:
            raise Refusal(R_REFUSAL)
        if not math.isfinite(args.spent_before):
            raise Refusal("--spent-before must be a finite number of dollars")
        if args.runs < 1 or args.jobs < 1 or args.max_infra < 0:
            raise Refusal("--runs and --jobs are at least 1 and --max-infra at least 0")
        if not math.isfinite(args.max_usd) or args.max_usd <= 0:
            raise Refusal("--max-usd is a positive, finite number of dollars")
        if args.pick_only and not 0 <= args.spent_before <= args.max_usd:
            raise Refusal("--spent-before is at least 0 and at most --max-usd")
        if args.preflight:
            commit = preflight()
            print(f"preflight passed on {commit}")
            return 0
        if args.stub:
            stub_refusal()
        if args.pick_only:
            return pick_only_command(args, args.stub)
        if args.resume and args.one:
            raise Refusal("--resume does not go with --one")
        if args.one:
            job = one_job(args.one)
            if job[0] == "R":
                raise Refusal(R_REFUSAL)
            check_out(args.out, must_be_new=False)
            if args.stub:
                Stub(load_task(job[1]), run=job[2]).install()
            else:
                lab.run_skill = no_retries(lab.run_skill)
            run_one(*job, args.out, stub=args.stub, spent_before=max(args.spent_before, 0.0))
            return 0
        if not args.out:
            raise Refusal("--out is required")
        check_out(args.out, must_be_new=not args.resume)
        if args.resume and not os.path.isdir(args.out):
            raise Refusal("--resume needs an existing out folder")
        if args.stub:
            for task in args.tasks:
                load_task(task)
        else:
            preflight(args.tasks)       # its recompile reads every task
        if args.resume:
            resume_check(args.out, args, args.stub)
        else:
            os.makedirs(args.out, exist_ok=True)
            write_meta(args.out, args, args.stub)
        return drive(args, args.stub)
    except Refusal as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
