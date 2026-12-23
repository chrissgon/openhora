#!/usr/bin/env python3
"""The driver of round 3 of the path B pilot (tasks/R3-B): arms made of shared parts, the scripted person, grading by code,
the account's limit, resume and the stub. Python 3.9, standard library only. parts.py holds the texts and the arms.

Usage:
  python3 evals/pilots/path-b/round-3/drive.py --out <new folder outside the checkout> --stage trial|1|2 --arms P+,B+
      --tasks S1,S2,S3 [--runs 1-2] [--jobs 6] [--resume] [--stub [--tasks-dir <folder>]]
  python3 evals/pilots/path-b/round-3/drive.py --one <TASK>:<RUN>:<ARM,ARM> --out <dir> --stage <s> [--stub]   (internal)

A job is one task, one repetition and one first part, with every arm that starts with it: one child process. A part's folder is
named by its whole chain (runs/<task>-r<run>/parts/work-h/check-s/); a finished part holds done.json and is never made again. A
part whose work ended holds worked.json before it is graded: a grading that fails never runs the model's work again.
--stub runs everything with no model call and refuses to start when a credential variable is set; the token is read only
through the lab's own pass-env path, and this file never reads, prints or stores it.

Exit codes: 0 done; 2 usage or a refused start; 4 a part failed on infrastructure after two retries; 5 a child crashed; 6 the
weekly limit of the account is at 95% (--resume goes on later); 130 interrupted (the children are ended).
"""
from __future__ import annotations

import argparse
import collections
import concurrent.futures
import contextlib
import datetime
import fcntl
import hashlib
import importlib.util
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PILOT = os.path.dirname(HERE)
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(PILOT)))


def _load(name: str, path: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


# Round 2's driver, a private copy of its module: the globals changed below are the copy's alone, and its functions read them at
# each call. parts is this round's own.
d = _load("pilot_b_r3_r2drive", os.path.join(PILOT, "drive.py"))
parts = _load("pilot_b_r3_parts", os.path.join(HERE, "parts.py"))
lab, ops, ops_core, costs, prices, flow_files, skill_meta = d.lab, d.ops, d.ops_core, d.costs, d.prices, d.flow_files, d.skill_meta

COMPILE_R3 = os.path.join(HERE, "compile.py")            # package R3-A; until it lands round 2's is loaded (a real run refuses)
if os.path.isfile(COMPILE_R3):
    d.C = _load("pilot_b_r3_compile_for_drive", COMPILE_R3)
C = d.C
arms = d.arms
CHEAP = parts.CHEAP

d.CAP_USD = parts.GROUP_USD[parts.WORK_GROUP]
d.OFFERS_ASK = False
d.TASKS = TASKS = os.path.join(HERE, "tasks")
d.ROUND = HERE

RULE_PATH = os.path.join(HERE, "RULE.md")
FROZEN = ("parts.py", "drive.py", "compile.py", "preset_fixes.json", "decide.py", "report.py", "price.py",
          "adjudicate.py")
# What B's git leaves out, in .git/info/exclude of its project and of its steps' copies: no file of the project says it, so no
# model sees or edits it. The runtime refuses a code step after a step that edited a tracked document.
GIT_EXCLUDE = "docs/*\n!docs/workbench/\ndocs/workbench/*\n!docs/workbench/flows/\n"
META = "drive.json"
GRADE_TIMEOUT_S = 3600
SLOW_MARK = "grade-timeout"                       # in the folder of a part whose grading reached the time twice
EXIT_INFRA, EXIT_CRASH, EXIT_QUOTA = 4, 5, 6
SKIP_DIRS = (".git", "__pycache__")


class Refusal(Exception):
    pass


def lab_infra(error):
    """The infrastructure failure of a lab error, with its reason said on stderr (the log of the child keeps it)."""
    print(f"Error: the lab failed: {error}", file=sys.stderr)
    return Infra("infra-lab-error")


class Infra(Exception):
    """A part failed by the machine or the account; .cause is the line's cause."""

    def __init__(self, cause: str):
        super().__init__(cause)
        self.cause = cause


# ---- small functions --------------------------------------------------------------------------------------------------

def read_json(path: str):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def write_json(path: str, data) -> None:
    """Atomic: a reader, and a child that dies, never sees half a file."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    handle, tmp = tempfile.mkstemp(prefix=".tmp-", dir=os.path.dirname(path))
    with os.fdopen(handle, "w", encoding="utf-8") as f:
        json.dump(data, f, sort_keys=True)
        f.write("\n")
    os.replace(tmp, path)


def pack_skills() -> list:
    """The default pack without the router: the skills every part but `process` is offered."""
    done = subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "select_skills.py"), "--pack", "default", "--lines"],
                          capture_output=True, text=True, check=True)
    return [x for x in done.stdout.split() if x != "core-orchestrator"]


def install_budget(executor) -> None:
    """Every contained run gets parts.TOKEN_BUDGET instead of the gate file's budget: the key proxy would cut the long turns of
    the free arms and hand B a false win (PILOT-R3-SPEC section 3)."""
    original = getattr(executor.hold, "unwrapped", executor.hold)

    def hold(*args, **kwargs):
        kwargs["budget"] = parts.TOKEN_BUDGET
        return original(*args, **kwargs)

    hold.unwrapped = original
    executor.hold = hold


class Tally(d.Tally):
    """Round 2's Tally at one model's price: for the spending limits only (the report prices each request by its own size)."""

    def __init__(self, model: str):
        super().__init__()
        self.model = model

    def price(self):
        price = prices.price_of(prices.load(), [f"anthropic/{self.model}", self.model])
        if price is None:
            raise RuntimeError(f"the price table has no entry for {self.model}")
        return price


# ---- what a stream says -----------------------------------------------------------------------------------------------

def _events(path: str):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                try:
                    item = json.loads(line)
                except ValueError:
                    continue
                if isinstance(item, dict):
                    yield item
    except OSError:
        return


def _count(value) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


def read_stream(run_dir: str) -> tuple:
    """(requests, windows) of <run_dir>/outputs/stream.jsonl. requests: one dict per model message, by message id, with the last
    counts seen, or None when the stream gives none. windows: {window: {"utilization", "resets_at"}} of the LAST rate_limit_event,
    or None when there is none."""
    seen, windows = {}, None
    for event in _events(os.path.join(run_dir, "outputs", "stream.jsonl")):
        if event.get("type") == "rate_limit_event":
            unified = (event.get("rate_limit_info") or {}).get("unifiedWindows")
            if isinstance(unified, dict):
                windows = {name: {"utilization": w.get("utilization"), "resets_at": w.get("resetsAt")}
                           for name, w in unified.items() if isinstance(w, dict)
                           and isinstance(w.get("utilization"), (int, float))}
        elif event.get("type") == "assistant":
            message = event.get("message") if isinstance(event.get("message"), dict) else {}
            usage = message.get("usage")
            if message.get("id") and isinstance(usage, dict):
                entry = {"input": _count(usage.get("input_tokens")), "output": _count(usage.get("output_tokens")),
                         "cache_read": _count(usage.get("cache_read_input_tokens")),
                         "cache_write": _count(usage.get("cache_creation_input_tokens"))}
                entry["prompt"] = entry["input"] + entry["cache_read"] + entry["cache_write"]
                seen[message["id"]] = entry
    return (list(seen.values()) or None), windows


def note_limits(run_dir: str, limits: str, windows: dict = None) -> None:
    """Appends the last rate-limit reading of a run to <out>/limits.jsonl, when it has one."""
    windows = windows or read_stream(run_dir)[1]
    if windows:
        with open(limits, "a", encoding="utf-8") as f:
            f.write(json.dumps({"at": time.time(), "windows": windows}) + "\n")


def keep_answer(folder: str, label: str, asked: list, answer) -> None:
    """<part folder>/answers.jsonl: every question and what the scripted person said (null: the work ended there), so that
    the trial can show a wrong match."""
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "answers.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps({"at": label, "asked": asked, "answer": answer}) + "\n")


def utilization_of(calls: list) -> dict:
    """One value per window from the calls in order, as a share from 0 to 1; None for a window with no event (never 0)."""
    out = {"seven_day": None, "five_hour": None}
    for call in calls:
        for name, w in (call.get("windows") or {}).items():
            out[name] = w["utilization"]
    return out


def call_record(call_id: str, part_name: str, model: str, run_dir: str, wrote: bool, reply: str, limit_usd: float,
                limits: str = None) -> dict:
    """The entry of `calls` for one contained call, and the reading of its stream (also appended to <out>/limits.jsonl)."""
    requests, windows = read_stream(run_dir)
    usage = costs.usage_of(run_dir)
    tokens = {k: 0 for k in d.TOKEN_KEYS}
    if usage is None:
        tokens["unknown_responses"] = 1
    else:
        tokens.update({k: int(usage.get(k) or 0) for k in d.TOKEN_KEYS})
    try:
        timing = read_json(os.path.join(run_dir, "outputs", "timing.json"))
    except (OSError, ValueError):
        timing = {}
    if limits:
        note_limits(run_dir, limits, windows)
    return {"id": call_id, "part": part_name, "model": model, "wrote": wrote, "limit_usd": round(limit_usd, 6),
            "tokens": tokens, "requests": requests,
            "reported_usd": (lab.reported_usage(run_dir) or {}).get("cost_usd"),
            "wall_ms": _count(timing.get("duration_ms")), "reply_words": len((reply or "").split()),
            "skills_loaded": sorted(x for x in timing.get("skills_loaded") or [] if isinstance(x, str)), "windows": windows}


# ---- the files --------------------------------------------------------------------------------------------------------

def hashes(folder: str, skip: tuple = ()) -> dict:
    """{relative path: sha256} of the files of a folder, outside the staged skills, tmp/ and a tool's settings."""
    out = {}
    for rel in d.files_of(folder):
        if rel.startswith("tmp/") or lab.carries_settings(rel) or any(rel == s or rel.startswith(s + "/") for s in skip):
            continue
        out[rel] = d.file_hash(os.path.join(folder, *rel.split("/")))
    return out


def changed_from(base: str, now: str) -> list:
    """The paths created or changed in `now` against `base`."""
    before = hashes(base)
    return sorted(rel for rel, digest in hashes(now).items() if before.get(rel) != digest)


def added_lines(base: str, now: str) -> list:
    """The lines of the files of `now` that the same file of `base` does not hold."""
    out = []
    for rel in changed_from(base, now):
        old = set()
        try:
            with open(os.path.join(base, *rel.split("/")), encoding="utf-8", errors="replace") as f:
                old = set(f.read().splitlines())
        except OSError:
            pass
        with open(os.path.join(now, *rel.split("/")), encoding="utf-8", errors="replace") as f:
            out += [line for line in f.read().splitlines() if line not in old]
    return out


def snapshot(source: str, dest: str, staged: list) -> None:
    """The files a part left, as the next part and the grading see them: no .git, no staged skill, no tmp/, no tool settings."""
    skip = [s.rstrip("/") for s in staged]

    def ignored(rel: str) -> bool:
        return (rel.split("/")[-1] in SKIP_DIRS or rel == "tmp" or lab.carries_settings(rel)
                or any(rel == s or rel.startswith(s + "/") for s in skip))

    d.copy_workspace(source, dest, ignored, dest + ".skipped.txt")


def load_task(task_id: str) -> dict:
    folder = os.path.join(TASKS, task_id)
    try:
        task = read_json(os.path.join(folder, "task.json"))
        key = read_json(os.path.join(folder, "key.json"))
        checks = key["checks"]
        ids = [c["id"] for c in checks]
        ok = (isinstance(task["request"], str) and os.path.isdir(os.path.join(folder, "fixture"))
              and os.path.isfile(os.path.join(folder, "hidden", "run.py")) and len(ids) == len(set(ids)) and ids)
    except (OSError, ValueError, KeyError, TypeError):
        ok = False
    if not ok:
        raise Refusal(f"{task_id} is not a task of round 3: task.json, key.json, fixture/ and hidden/run.py are needed in {folder}")
    return {"id": task_id, "dir": folder, "task": task, "key": key, "fixture": os.path.join(folder, "fixture")}


d.load_task = load_task          # ArmRun reads its task by this name


def make_base(task: dict, folder: str) -> str:
    """<folder>/base: the fixture. Made once, by a rename: jobs of one task run at once."""
    base = os.path.join(folder, "base")
    if not os.path.isdir(base):
        os.makedirs(folder, exist_ok=True)
        tmp = tempfile.mkdtemp(prefix=".base-", dir=folder)
        shutil.copytree(task["fixture"], tmp, dirs_exist_ok=True)
        try:
            os.rename(tmp, base)
        except OSError:
            shutil.rmtree(tmp, ignore_errors=True)
    return base


def exclude_docs(repository: str) -> None:
    """GIT_EXCLUDE as the repository's own exclude file, which no commit holds."""
    folder = os.path.join(repository, ".git", "info")
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "exclude"), "w", encoding="utf-8") as f:
        f.write(GIT_EXCLUDE)


@contextlib.contextmanager
def b_copies():
    """While B runs, and only then: a step's copy gets the same exclude file before its first commit, so that a new document of
    a step is not versioned there, and every step gets the project's AGENTS.md, as every other arm does. Both are put back."""
    workcopy = sys.modules["workcopy"]
    entering = workcopy.entering
    own = lab.LAB.__dict__.get("isolate_git")

    def isolate_git(cwd, env, box=None):
        if os.path.isdir(os.path.join(cwd, ".git")):
            return
        for args in (["init", "-q"], ["add", "-A"],
                     ["-c", "commit.gpgsign=false", "commit", "-q", "--allow-empty", "-m", "fixture"]):
            if args[0] == "add":
                exclude_docs(cwd)
            r = lab.LAB.run_group(["git", *args], lab.LAB.SETUP_TIMEOUT, cwd=cwd, env=env, box=box)
            if r.returncode != 0:
                raise subprocess.CalledProcessError(r.returncode, ["git", *args], r.stdout, r.stderr)

    def with_agents(project, meta, **kwargs):
        declared = meta["inputs"] + meta["outputs"] + meta["updates"]
        if "AGENTS.md" not in declared:
            meta = dict(meta, inputs=meta["inputs"] + ["AGENTS.md"])
        return entering(project, meta, **kwargs)

    lab.LAB.isolate_git, workcopy.entering = isolate_git, with_agents
    try:
        yield
    finally:
        workcopy.entering = entering
        if own is None:
            del lab.LAB.isolate_git
        else:
            lab.LAB.isolate_git = own


# ---- grading ----------------------------------------------------------------------------------------------------------

@contextlib.contextmanager
def grading_turn(locks: str, alone: bool):
    """One grading's place among the gradings of all jobs: any number run side by side, and one `alone` waits for them to end
    and lets none start until it has. `locks` is the out folder; None (a grading outside the driver) takes no lock. The gate
    keeps the gradings that keep coming from starving the one that waits."""
    if locks is None:
        yield
        return
    os.makedirs(locks, exist_ok=True)
    with open(os.path.join(locks, "grading.gate"), "a") as gate, open(os.path.join(locks, "grading.lock"), "a") as all_:
        fcntl.flock(gate, fcntl.LOCK_EX)
        fcntl.flock(all_, fcntl.LOCK_EX if alone else fcntl.LOCK_SH)
        if not alone:
            fcntl.flock(gate, fcntl.LOCK_UN)
        yield


def _graded_run(task: dict, files: str, dest: str) -> dict:
    """One run of the task's hidden checks on a fresh copy of `files`, in the container with no network."""
    cwd = os.path.join(dest, "cwd")
    if os.path.lexists(dest):
        shutil.rmtree(dest, ignore_errors=True)
    os.makedirs(dest)
    d.copy_workspace(files, cwd, lambda rel: rel.split("/")[-1] in SKIP_DIRS, os.path.join(dest, "skipped-files.txt"))
    target = os.path.join(cwd, "hidden")
    if os.path.isdir(target) and not os.path.islink(target):
        shutil.rmtree(target)
    elif os.path.lexists(target):
        os.remove(target)
    shutil.copytree(os.path.join(task["dir"], "hidden"), target)
    try:
        return lab.run_command(["python3", "hidden/run.py"], cwd, network="none", timeout=GRADE_TIMEOUT_S)
    except lab.LabError as error:
        raise lab_infra(error) from None


def grade(task: dict, files: str, dest: str, locks: str = None) -> dict:
    """{check id: True | False} of the task's hidden checks on a copy of `files`. A missing id, a value that is not true, a
    non-zero exit or unreadable output is a failed check. A grading that reaches GRADE_TIMEOUT_S is tried once more with no
    other grading beside it; when it reaches it again its checks fail and <dest>/../grade-timeout names it for the driver."""
    with grading_turn(locks, alone=False):
        done = _graded_run(task, files, dest)
    if done.get("timed_out"):
        with grading_turn(locks, alone=True):
            done = _graded_run(task, files, dest)
        if done.get("timed_out"):
            with open(os.path.join(os.path.dirname(dest), SLOW_MARK), "w", encoding="utf-8") as f:
                f.write("the grading reached its time twice\n")
    got = {}
    if done.get("returncode") == 0 and not done.get("timed_out"):
        try:
            got = json.loads(done["stdout"].strip().splitlines()[-1])["checks"]
        except (IndexError, ValueError, KeyError, TypeError):
            got = {}
    return {c["id"]: (isinstance(got, dict) and got.get(c["id"]) is True) for c in task["key"]["checks"]}


def grade_again(task: dict, files: str, dest: str, locks: str = None) -> dict:
    """grade, tried again alone after a failure of the machine, so that the paid work of the part is not repeated for it."""
    for _attempt in range(parts.INFRA_RETRIES):
        try:
            return grade(task, files, dest, locks)
        except Infra:
            continue
    return grade(task, files, dest, locks)


def slow_gradings(out: str) -> list:
    """One "<arm> <task> run <n>" for each arm with a line whose chain holds a part whose grading reached its time twice (arms
    share parts, so one slow grading can name several)."""
    root, named = os.path.join(out, "runs"), []
    for folder, _dirs, names in os.walk(root):
        if SLOW_MARK not in names:
            continue
        job, _parts, *chain = os.path.relpath(folder, root).split(os.sep)
        task_id, run = job.rsplit("-r", 1)
        named += [(task_id, int(run), arm) for arm, specs in parts.ARMS.items()
                  if [parts.folder_name(x) for x in specs[:len(chain)]] == chain
                  and os.path.isfile(line_path(out, arm, task_id, int(run)))]
    order = list(parts.ARMS)
    return [f"{arm} {task_id} run {run}" for task_id, run, arm in sorted(set(named), key=lambda x: (x[0], x[1], order.index(x[2])))]


GRADED = ("work", "pieces", "process", "repair")                          # the parts whose project the hidden checks judge
GRADING = "grading"                                                        # the cause of a line whose grading failed


# ---- one call, one part -----------------------------------------------------------------------------------------------

class Part:
    """One part of one chain, in its folder. Its record is <folder>/done.json: only what this part itself did."""

    def __init__(self, job, chain: list, state: dict):
        self.job, self.spec, self.state = job, chain[-1], state
        self.name, self.model = parts.part(self.spec)
        self.chain = "/".join(parts.folder_name(s) for s in chain)
        self.folder = os.path.join(job.folder, "parts", *self.chain.split("/"))
        self.group = parts.GROUP_OF[self.name]
        self.before = state["spent"].get(self.group, 0.0)        # what earlier parts of the chain spent of this group
        self.usd, self.calls, self.limit = 0.0, [], 0.0

    # -- money

    def left(self) -> float:
        """What this attempt may still spend. An attempt that did not finish (interrupted, crashed, failed by the machine)
        lowers nothing: its money stays in its own failed-<n>/spent.json, apart, for the report."""
        return parts.GROUP_USD[self.group] - self.before - self.usd

    def failed_folders(self) -> list:
        parent, name = os.path.split(self.folder)
        names = os.listdir(parent) if os.path.isdir(parent) else []
        return [os.path.join(parent, n) for n in sorted(names) if n.startswith(name + ".failed-")]

    def spend(self, amount: float, reserved: float = 0.0) -> None:
        """spent.json is written before a call (with what it may cost) and after it: a child that dies is never
        undercounted in the money kept apart."""
        self.usd += amount
        write_json(os.path.join(self.folder, "spent.json"), {"usd": round(self.usd + reserved, 6)})

    def cost_of(self, run_dir: str, ceiling) -> float:
        """What one call spent as the cap counts it; ceiling is charged when it left no count and no report."""
        if not os.path.isdir(run_dir):
            return 0.0
        tally = Tally(self.model)
        tally.add(run_dir, ceiling)
        return tally.guard_cost()

    # -- a call

    def call(self, label: str, prompt: str, files: str):
        """One contained call with the skills of the pack: (run_turn's result, the cause when it failed by its own work else None,
        the names staged). Raises Infra for a failure of the machine or the account; returns (None, "capped", []) with no money."""
        left = self.left()
        if left < parts.MIN_CALL_USD:
            return None, "capped", []
        dest = os.path.join(self.folder, label)
        os.makedirs(self.folder, exist_ok=True)
        hand = [(os.path.join(files, *rel.split("/")), rel) for rel in d.ArmRun.files_to_hand(None, files, [])]
        self.spend(0.0, reserved=left)
        self.limit = left
        try:
            with lab.session():
                r = arms.run_turn(self.job.skills, prompt, hand, dest, model=self.model, max_cost=left,
                                  timeout=parts.TIMEOUT_S[self.name], retries=0)
        except lab.LabError as error:
            self.spend(self.cost_of(dest, None))         # what is known was spent, for the report
            note_limits(dest, self.job.limits)
            raise lab_infra(error) from None
        cause = None
        if r["status"] == "failed":
            failure = r.get("failure") or {}
            if d.budget_stopped(dest, left):
                cause = "capped"
            else:
                outcome, cause = d.failure_outcome(failure.get("kind"), failure.get("reason"))
                if outcome == "infrastructure":
                    self.spend(self.cost_of(dest, None))
                    note_limits(r.get("run_dir") or dest, self.job.limits)       # this call is the one that shows a limit
                    raise Infra(cause)
        self.spend(self.cost_of(dest, left))
        return r, cause, list(r.get("staged") or [])

    def note(self, label: str, r: dict, wrote: bool) -> None:
        self.calls.append(call_record(f"{self.job.id}/{self.chain}/{label}", self.name, self.model, r["run_dir"], wrote,
                                      r.get("response"), self.limit, self.job.limits))

    # -- the parts

    def reply_only(self, label: str, prompt: str):
        """A list, a brief, a plan or a check: the working copy is thrown away. (reply or None, cause, wrote)."""
        r, cause, staged = self.call(label, prompt, self.state["dir"])
        if r is None:
            return None, cause, False
        wrote = False
        if os.path.isdir(r["cwd"]):
            before = hashes(self.state["dir"])
            after = hashes(r["cwd"], tuple(s.rstrip("/") for s in staged))
            wrote = after != before
        self.note(label, r, wrote)
        return (r["response"] if cause is None else None), cause, wrote

    def keep(self, r: dict, staged: list, label: str) -> str:
        """The files a call left, as a snapshot: the next call and the next part start from it."""
        if not os.path.isdir(r["cwd"]):
            return None
        dest = os.path.join(self.folder, label + "-files")
        if os.path.lexists(dest):
            shutil.rmtree(dest)
        snapshot(r["cwd"], dest, staged)
        return dest

    def turns(self, first: str, files: str, label: str) -> dict:
        """One work: up to MAX_TURNS turns, with the scripted person. {"dir", "ok", "ended", "cause", "questions"}. "ok": some
        turn ended successfully (what a work needs to be checked). "ended": it did, and the last turn did not fail (what makes
        a piece a successful one: "pieces ended successfully")."""
        prompt, history, answered, questions, current = first, [], 0, 0, files
        ok, ended, cause = False, False, None
        for turn in range(1, parts.MAX_TURNS + 1):
            name = f"{label}turn-{turn}"
            r, cause, staged = self.call(name, prompt, current)
            if r is None:
                ended = False
                break
            kept = self.keep(r, staged, name)
            self.note(name, r, bool(kept) and hashes(kept) != hashes(current))
            current = kept or current
            ended = cause is None
            ok = ok or ended
            if cause is not None:
                break
            last = answered >= parts.ANSWERS
            asked, answer = parts.person_answer(r["response"], d.asked_lines, last=last)
            if not asked:
                break
            keep_answer(self.folder, name, asked, None if answered > parts.ANSWERS else answer)
            if answered > parts.ANSWERS:
                cause = "question-loop"
                break
            answered += 1
            questions += 1
            history.append((asked, answer))
            prompt = parts.turn_prompt(first, history)
        return {"dir": current, "ok": ok, "ended": ok and ended, "cause": cause, "questions": questions}

    def run(self) -> dict:
        """Run the part and return its record."""
        request = self.job.task["task"]["request"]
        state = self.state
        record = {"spec": self.spec, "cause": None}
        if self.name in ("list", "brief"):
            reply, cause, _ = self.reply_only("call", (parts.LIST if self.name == "list" else parts.BRIEF).format(request=request))
            record.update(notes=reply, cause=cause)
        elif self.name == "plan":
            self.plan(record, request)
        elif self.name == "work":
            out = self.turns(parts.work_prompt(request, state["notes"]), state["dir"], "")
            record.update(dir=out["dir"], work_ok=out["ok"], cause=out["cause"], questions=out["questions"])
        elif self.name == "pieces":
            self.pieces(record, request)
        elif self.name == "process":
            Process(self).play(record)
        elif self.name == "check":
            self.check(record, request)
        else:
            out_dir, cause = state["dir"], None
            r, cause, staged = self.call("call", parts.repair_prompt(request, state["problems"]), state["dir"])
            if r is not None:
                kept = self.keep(r, staged, "call")
                self.note("call", r, bool(kept) and hashes(kept) != hashes(state["dir"]))
                out_dir = kept or out_dir
            record.update(dir=out_dir, cause=cause)
        if self.name in GRADED:
            record["dir"] = record.get("dir") or state["dir"]
        record.update(usd=round(self.usd, 6), group=self.group, calls=self.calls,
                      attempt=len(self.failed_folders()) + 1)
        return record

    def plan(self, record: dict, request: str) -> None:
        text = parts.PLAN.format(request=request)
        prompt, found, reply, cause = text, None, None, None
        for label in ("call", "again"):
            reply, cause, _ = self.reply_only(label, prompt)
            if reply is None:
                break
            found, why = parts.pieces_of(reply)
            if found:
                break
            prompt = parts.PLAN_AGAIN.format(plan_prompt=text, reply=reply, reason=why)
        record.update(notes=reply if found else None, pieces=found, cause=cause or (None if found else "plan-invalid"))

    def pieces(self, record: dict, request: str) -> None:
        found = self.state["pieces"]
        current, done, questions, cause = self.state["dir"], 0, 0, None
        for number, title in found or []:
            out = self.turns(parts.piece_prompt(request, self.state["notes"], number, title), current, f"piece-{number}-")
            current = out["dir"]
            done += 1 if out["ended"] else 0
            questions += out["questions"]
            cause = cause or out["cause"]
        total = len(found or [])
        record.update(dir=current, questions=questions, cause=cause, work_ok=bool(total) and 2 * done >= total,
                      steps={"done": done, "total": total})

    def check(self, record: dict, request: str) -> None:
        state = self.state
        changed = changed_from(state["base"], state["dir"])
        reply, cause, _ = self.reply_only("call", parts.check_prompt(request, changed, state["notes"]))
        if reply is None:
            record.update(result="failed", cause=cause)
        elif parts.is_empty_check(reply):
            record.update(result="empty")
        elif state["problems"] is not None and parts.same_list(reply, state["problems"]):
            record.update(result="same")
        else:
            record.update(result="problems", problems=reply)
        record["reply"] = reply


def no_steps(first: str) -> dict:
    """The steps of B (first part "process") or D ("plan") when nothing was compiled or planned: never null."""
    if first == "plan":
        return {"done": 0, "total": 0}
    return {"done": 0, "total": 0, "after_code_outside_code": [], "dependents": {"offered": [], "accepted": []}}


def accept_dependents(view: dict, picks: list, name: str, final: dict) -> tuple:
    """(the compile's result, {"offered", "accepted"}): every dependent offered is accepted, since it only brings an existing
    document in line with the change. When all of them do not compile together, they are added one by one in sorted order and
    each that still compiles is kept: a dependent never fails the run."""
    offered = sorted(final["report"]["dependents"])
    if not offered:
        return final, {"offered": [], "accepted": []}
    try:
        return C.compile(view, ROOT, picks, offered, name), {"offered": offered, "accepted": offered}
    except C.CompileError:
        accepted = []
        for skill in offered:
            try:
                final = C.compile(view, ROOT, picks, accepted + [skill], name)
            except C.CompileError:
                continue
            accepted.append(skill)
        return final, {"offered": offered, "accepted": accepted}


# ---- the process of arm B -----------------------------------------------------------------------------------------------

class Process(d.ArmRun):
    """Round 2's arm B with round 3's compile, the scripted person and its own loop: a step that fails by its own work does not
    end the run, and the result is graded whatever happened."""

    def __init__(self, part: Part):
        self.part = part
        job = part.job
        super().__init__("B", job.task["id"], job.run, len(part.failed_folders()) + 1, job.out, job.stub,
                         spent_before=part.before)
        self.base = os.path.join(part.folder, "b")
        self.project = os.path.join(self.base, "project")
        self.tally = d.Tally()
        self.questions_count, self.releases, self.calls_made = 0, 0, 0
        self.cause, self.report, self.flow, self.tasks_done = None, None, None, None
        self.dependents = {"offered": [], "accepted": []}

    def setup(self) -> None:
        os.makedirs(self.base, exist_ok=True)
        base = self.part.state["base"]
        shutil.copytree(base, self.project)
        d.git(self.project, "init", "-q")
        exclude_docs(self.project)
        d.init_repo(self.project)
        os.environ["WB_LOCAL_EVIDENCE_DIR"] = os.path.join(self.base, "evidence")
        for sub in ("data", "store", "sources", "evidence"):
            os.makedirs(os.path.join(self.base, sub), exist_ok=True)
        os.chmod(os.path.join(self.base, "sources"), 0o700)
        config = {"workbench": ROOT, "data_dir": os.path.join(self.base, "data"),
                  "store_db": os.path.join(self.base, "store", "tasks.sqlite"),
                  "sources_dir": os.path.join(self.base, "sources"), "default_model": CHEAP, "code": dict(d.CODE_BLOCK)}
        write_json(os.path.join(self.project, "docs", "workbench", "runtime.json"), config)
        ops.accept_config(self.project, ops.project_config.load(self.project)["sha256"])

    def step_call(self, run_dir: str, response: str, limit_usd: float) -> None:
        self.calls_made += 1
        call = call_record(f"{self.part.job.id}/{self.part.chain}/step-{self.calls_made}", "process", CHEAP, run_dir,
                           None, response, limit_usd, self.part.job.limits)     # wrote: not known for a step of the runtime
        self.part.calls.append(call)

    def count_spend(self, run_dir: str, ceiling: float) -> None:
        """Round 2's count: it raises Done at the cap. The part's spent.json is written first."""
        before = self.tally.guard_cost()
        try:
            self.count(run_dir, ceiling)
        finally:
            spent = self.tally.guard_cost() - before
            self.part.spend(spent, reserved=max(0.0, self.part.left() - spent))

    def choose(self) -> dict:
        """Round 2's pick and repair pick (no accuracy: R3 has no expected.json). Returns the compile's result."""
        request = self.t["task"]["request"]
        view = C.view_of(self.project)
        name = f"pb-{self.t['id'].lower()}-{self.run}"
        listing = C.targets(view, ROOT)
        documents = C.named_documents(request, self.project, view)

        def ask(prompt: str, label: str) -> str:
            with lab.session():
                got = arms.pick_call(prompt, os.path.join(self.base, label))
            self.step_call(got["run_dir"], got.get("response"), d.PICK_CAP_USD)
            self.count_spend(got["run_dir"], d.PICK_CAP_USD)
            if got["failure_kind"]:
                raise Infra("infra-adapter")
            return got["response"]

        def attempt(reply: str):
            try:
                picks = C.parse_pick(reply, listing, view)
            except C.PickError as e:
                return ("pick", e.code, e.args[0]), None
            try:
                final = C.compile(view, ROOT, picks, (), name)
                final, self.dependents = accept_dependents(view, picks, name, final)
                return None, final
            except C.CompileError as e:
                return ("compile", e.code, e.args[0]), None

        reply = ask(C.pick_prompt(request, listing, documents), "pick")
        refusal, final = attempt(reply)
        if refusal:
            reply = ask(C.repair_prompt(request, listing, reply, refusal[1], refusal[2], documents), "pick-2")
            refusal, final = attempt(reply)
            if refusal:
                raise d.Done("incomplete", "pick-invalid" if refusal[0] == "pick" else "compile-refused")
        if self.dependents["offered"]:
            self.releases += 1               # the person said yes to them: a release, no question
        return final

    def write_flow(self, final: dict) -> None:
        folder = os.path.join(self.project, *flow_files.PROJECT_DIR.split("/"))
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, final["flow"]["flow"] + ".json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(final["flow"], f, indent=1)
            f.write("\n")
        d.git(self.project, "add", os.path.relpath(path, self.project))
        d.git(self.project, "commit", "-q", "-m", "the compiled flow")

    def loop(self) -> None:
        """Go on while run_next finds something to run, or the scripted person can answer or release."""
        project = self.project
        answers, remembered, stuck = collections.Counter(), {}, set()
        for _round in range(20 * C.MAX_NODES):
            try:
                r = ops.run_next(project, model=CHEAP)
            except ops_core.OpsError as e:
                if "could not start" in str(e):
                    self.cause = self.cause or "node-failed"
                    return
                raise
            if r.get("ran") is not None:
                failure = r.get("failure") or {}
                made = r["status"] != "failed" or os.path.exists(r["run_dir"])
                if made:
                    text = arms.EV.read_text(os.path.join(r["run_dir"], "outputs", "response.md"), lab.RESPONSE_LIMIT)
                    self.step_call(r["run_dir"], text, d.NODE_CAP_USD)
                    self.count_spend(r["run_dir"], d.NODE_CAP_USD)
                if r["status"] == "failed":
                    if failure.get("kind") is None:
                        raise RuntimeError("a run failed with no failure kind")
                    if made and d.budget_stopped(r["run_dir"], d.NODE_CAP_USD):
                        self.cause = self.cause or "capped"
                        continue
                    outcome, cause = d.failure_outcome(failure["kind"], failure.get("reason"))
                    if outcome == "infrastructure":
                        raise Infra(cause)
                    self.cause = self.cause or cause
                    continue
                if r.get("pending_id") is not None:
                    remembered[r["pending_id"]] = r.get("ending")
                continue
            if not self.resolve(answers, remembered, stuck):
                return

    def resolve(self, answers, remembered, stuck) -> bool:
        """The scripted person on the pending decisions; True when something was resolved."""
        project, resolved = self.project, False
        for item in ops.pending(project)["pending"]:
            kind, pid, tid = item["kind"], item["id"], item["task_id"]
            if pid in stuck or kind in ("effect", "acceptance"):
                continue                      # effects and the backlog stay open
            if kind == "plan":
                raise RuntimeError("a second plan was opened: the pilot does not expect one")
            whole = ops.pending(project, pid)
            last = answers[tid] >= parts.ANSWERS
            asked, answer = parts.person_answer(whole.get("body"), d.asked_lines, last=last)
            if kind == "question":
                if answers[tid] > parts.ANSWERS:
                    keep_answer(self.part.folder, f"task-{tid}", asked, None)
                    stuck.add(pid)            # it asked again after the fourth answer: the step ends here
                    continue
                if answer is None:            # a question with no line that asks: the person still answers it
                    answer = f"1. {parts.DECIDE}"
                answers[tid] += 1
                self.questions_count += 1
                keep_answer(self.part.folder, f"task-{tid}", asked or [whole.get("body")], answer)
                ops.answer(project, pid, answer)
                resolved = True
            elif kind == "review":
                if answer and answers[tid] <= parts.ANSWERS and remembered.get(pid) in ("unclassified", "draft_with_questions"):
                    answers[tid] += 1
                    self.questions_count += 1
                    keep_answer(self.part.folder, f"task-{tid}", asked, answer)
                    ops.answer(project, pid, answer)
                    resolved = True
                    continue
                try:
                    ops.release(project, pid)
                except ops_core.OpsError as e:
                    if not d.BLOCKED_REVIEW.match(str(e)):
                        raise
                    stuck.add(pid)
                    self.cause = self.cause or "node-failed"
                    continue
                self.releases += 1
                resolved = True
            else:
                raise RuntimeError(f"a pending decision of kind {kind!r} is not one the pilot expects")
        return resolved

    def steps(self) -> dict:
        waiting = {p["task_id"] for p in ops.pending(self.project)["pending"] if p["kind"] == "effect"}
        done = sum(1 for t in self.child_tasks() if t["state"] == "done" or t["id"] in waiting)
        nodes = self.report["nodes"]
        parents = {t["key"]: t.get("depends_on", []) for t in self.flow["tasks"]}
        code = {n["key"] for n in nodes if n["area"] in C.CODE_AREAS}

        def ancestors(key):
            seen, todo = set(), list(parents[key])
            while todo:
                k = todo.pop()
                if k not in seen:
                    seen.add(k)
                    todo += parents[k]
            return seen

        return {"done": done, "total": len(self.flow["tasks"]), "dependents": self.dependents,
                "after_code_outside_code": [n["key"] for n in nodes if n["key"] not in code and ancestors(n["key"]) & code]}

    def graded(self) -> str:
        """The project with the change sets of the code steps applied, as round 2 grades it, with no flow file or runtime file."""
        try:
            self.grade_runtime(self.child_tasks())
            source = self.final_cwd
        except d.Done as done:
            self.cause = self.cause or done.cause
            source = self.project
        dest = os.path.join(self.part.folder, "files")
        if os.path.lexists(dest):
            shutil.rmtree(dest)
        flow_name = None if not self.flow else f"{flow_files.PROJECT_DIR}/{self.flow['flow']}.json"
        d.copy_workspace(source, dest, lambda rel: rel.split("/")[-1] in SKIP_DIRS or rel in (flow_name, "docs/workbench/runtime.json"),
                         dest + ".skipped.txt")
        return dest

    def play(self, record: dict) -> None:
        state = self.part.state
        steps, files = no_steps("process"), state["base"]
        self.part.spend(0.0, reserved=self.part.left())      # a child that dies is charged all that was left
        self.setup()
        try:
            with b_copies():
                self.rid = ops.request(self.project, self.t["task"]["request"], title=self.t["id"], model=CHEAP)["request"]
                final = self.choose()
                self.report, self.flow = final["report"], final["flow"]
                self.write_flow(final)
                ops.route(self.project, self.rid, flow=self.flow["flow"])
                self.approve_plan(self.rid)
                try:
                    self.loop()
                except d.Done as done:
                    self.cause = self.cause or done.cause
                steps = self.steps()
                files = self.graded()
        except d.Done as done:
            self.cause = done.cause          # no valid pick or a refused compile, or the cap at the pick: nothing was built
            if self.flow:
                steps = self.steps()
        except lab.LabError as error:
            self.part.spend(0.0)
            raise lab_infra(error) from None
        except Infra:
            self.part.spend(0.0)
            raise
        self.part.spend(0.0)
        record.update(dir=files, steps=steps, cause=self.cause, questions=self.questions_count, releases=self.releases,
                      work_ok=steps["total"] > 0 and 2 * steps["done"] >= steps["total"])


# ---- one job: the arms of one task, one repetition and one first part -----------------------------------------------------

def start_state(job) -> dict:
    base = make_base(job.task, job.folder)
    return {"base": base, "dir": base, "notes": None, "pieces": None, "problems": None, "work_ok": False, "strong": [],
            "spent": {}, "calls": [], "rounds": [], "loops": 0, "checks_seen": 0, "repairs": 0, "repair": None, "stop": False, "ended": None,
            "steps": None, "questions": 0, "releases": 0, "cause": None, "attempt": 1}


def apply(state: dict, record: dict) -> dict:
    """The state after a part: the next part starts here. Only a kept part changes the files."""
    name, model = parts.part(record["spec"])
    state = dict(state)
    state["spent"] = dict(state["spent"])
    state["spent"][record["group"]] = state["spent"].get(record["group"], 0.0) + record["usd"]
    state["calls"] = state["calls"] + record["calls"]
    state["attempt"] = max(state["attempt"], record["attempt"])
    state["questions"] += record.get("questions") or 0
    state["releases"] += record.get("releases") or 0
    state["cause"] = state["cause"] or record.get("cause")
    if name in ("list", "brief", "plan"):
        state["notes"] = record.get("notes")
        state["pieces"] = record.get("pieces")
        if model == parts.STRONG and record.get("notes"):
            state["strong"] = state["strong"] + [record["notes"]]
    if name in ("work", "pieces", "process", "repair"):
        state["dir"] = record["dir"]
        state["rounds"] = state["rounds"] + [record["checks"]]
    if name in ("work", "pieces", "process"):
        state["work_ok"] = record["work_ok"]
        state["steps"] = record.get("steps")
    if name == "check":
        state["loops"] += 1
        if model == parts.STRONG and record.get("reply"):
            state["strong"] = state["strong"] + [record["reply"]]
        if record["result"] == "problems":
            state["problems"] = record["problems"]
        else:
            state["stop"] = True
            state["ended"] = {"empty": "empty", "same": "same-list", "failed": "check-failed"}[record["result"]]
            if state["repair"] is None:
                state["repair"] = "check-failed" if record["result"] == "failed" else "empty"
    if name == "repair":
        state["repair"] = "ran"
    return state


class Job:
    def __init__(self, task_id: str, run: int, out: str, stage, stub: bool):
        self.task, self.run, self.out, self.stage, self.stub = load_task(task_id), run, out, stage, stub
        self.id = f"{task_id}-r{run}"
        self.folder = os.path.join(out, "runs", self.id)
        self.limits = os.path.join(out, "limits.jsonl")
        self.skills = pack_skills()
        self.given_up = {}

    def part(self, chain: list, state: dict) -> dict:
        """The record of the part `chain[-1]` after chain[:-1]: the finished one, or a new run of it, repeated at most twice after a
        failure of the machine or the account."""
        part = Part(self, chain, state)
        done = os.path.join(part.folder, "done.json")
        if os.path.isfile(done):
            return read_json(done)
        if part.chain in self.given_up:                   # another arm of this job already met the three failures
            raise Infra(self.given_up[part.chain])
        worked = os.path.join(part.folder, "worked.json")
        if os.path.isfile(worked):                        # the work ended in an earlier run: only the grading is left
            record = read_json(worked)
        else:
            record = self.work(chain, state)
        if parts.part(chain[-1])[0] in GRADED:
            try:
                record["checks"] = grade_again(self.task, record["dir"], os.path.join(part.folder, "grade"), self.out)
            except Infra:
                self.given_up[part.chain] = GRADING
                raise Infra(GRADING) from None
        write_json(done, record)
        return record

    def work(self, chain: list, state: dict) -> dict:
        """The model's work of a part, recorded as worked.json: a new attempt only after a failure of the machine or the account,
        at most two more."""
        for attempt in range(parts.INFRA_RETRIES + 1):
            part = Part(self, chain, state)
            if os.path.isdir(part.folder):                # an earlier attempt that did not finish
                os.rename(part.folder, f"{part.folder}.failed-{len(part.failed_folders()) + 1}")
            part = Part(self, chain, state)
            try:
                record = part.run()
            except Infra as e:
                if attempt == parts.INFRA_RETRIES:
                    self.given_up[part.chain] = e.cause
                    raise
                continue
            write_json(os.path.join(part.folder, "worked.json"), record)
            return record

    def arm(self, arm: str) -> dict:
        """Walk the arm's chain, and write and return its line."""
        state = start_state(self)
        chain = []
        try:
            for spec in parts.ARMS[arm]:
                name, _ = parts.part(spec)
                if name in ("check", "repair"):
                    if state["stop"]:
                        break
                    if not state["work_ok"]:
                        state["repair"] = "not-completed"
                        break
                    if Part(self, chain + [spec], state).left() < parts.MIN_CALL_USD:
                        state["ended"] = "cap"       # the 2 USD the rounds share are used up: nothing new starts
                        break
                chain.append(spec)
                state = apply(state, self.part(chain, state))
            else:
                if any(s.startswith("check:") for s in chain):
                    state["ended"] = "all-rounds"
            line = self.line(arm, state, None)
        except Infra as e:
            line = self.line(arm, state, e.cause)
        write_json(os.path.join(self.out, "lines", f"{arm}-{self.id}.json"), line)
        return line

    def line(self, arm: str, state: dict, infra) -> dict:
        ids = [c["id"] for c in self.task["key"]["checks"]]
        final = state["rounds"][-1] if state["rounds"] else {i: False for i in ids}
        critical = [c["id"] for c in self.task["key"]["checks"] if c.get("critical") is True]
        passed = sum(1 for i in critical if final.get(i))
        if infra:
            outcome, cause = "infrastructure", infra
        elif passed == len(critical):
            outcome, cause = "completed", "ok"
        else:
            outcome, cause = "incomplete", state["cause"] or "hidden-checks-failed"
        chain = parts.ARMS[arm]
        first, steps = parts.part(chain[0])[0], state["steps"]
        if steps is None and first in ("process", "plan"):
            steps = no_steps(first)
        has_check = any(s.startswith("check:") for s in chain)
        strong = chain[0] != "work:s" and any(parts.part(s)[1] == parts.STRONG and s.split(":")[0] in ("brief", "plan", "check")
                                             for s in chain)
        return {"stage": self.stage, "arm": arm, "task": self.task["id"], "run": self.run, "attempt": state["attempt"],
                "outcome": outcome, "cause": cause, "checks": final, "critical": {"passed": passed, "total": len(critical)},
                "steps": steps, "ended": state["ended"], "questions": state["questions"], "releases": state["releases"],
                "repair": state["repair"] if has_check else None, "loops": state["loops"],
                "graded_dir": state["dir"], "rounds": state["rounds"],
                "copied_share": parts.copied_share(added_lines(state["base"], state["dir"]), state["strong"]) if strong else None,
                "calls": [{k: v for k, v in c.items() if k != "windows"} for c in state["calls"]],
                "utilization": utilization_of(state["calls"]), "stub": self.stub, "commit": d.head_commit(),
                "date": datetime.date.today().isoformat()}


def run_job(task_id: str, run: int, arm_names: list, out: str, stage, stub: bool) -> list:
    job = Job(task_id, run, out, stage, stub)
    lines = []
    for arm in arm_names:
        line = job.arm(arm)
        lines.append(line)
    return lines


# ---- the stub: the model replaced, the rest real -------------------------------------------------------------------------

class Stub(d.Stub):
    """Stand-ins for lab.run_skill, arms.pick_call and arms.run_turn, and the runtime's lookup of a key. The grading is code
    and stays real. utilization is the value of each window of the fake rate-limit events."""

    def __init__(self, task: dict, run: int = 0):
        self.t, self.run_no = task, run
        self.utilization = {"seven_day": {"utilization": 0.01, "resetsAt": int(time.time()) + 3600}}
        self.checks_made = 0

    def install(self) -> None:
        lab.run_skill = self.run_skill
        lab.credential_missing = lambda model=None: []
        arms.pick_call = self.pick_call
        arms.run_turn = self.run_turn
        lab.LAB.resolve_pass_env = d.tripwire
        arms._ev().run_prompt = d.tripwire

    def write_outputs(self, out: str, text: str) -> None:
        d.Stub.write_outputs(out, text)
        events = [{"type": "assistant", "message": {"id": "msg_1", "usage": {"input_tokens": 1000, "output_tokens": 100}}},
                  {"type": "rate_limit_event", "rate_limit_info": {"status": "allowed", "unifiedWindows": self.utilization}}]
        with open(os.path.join(out, "stream.jsonl"), "w", encoding="utf-8") as f:
            f.writelines(json.dumps(e) + "\n" for e in events)
        write_json(os.path.join(out, "timing.json"), {"duration_ms": 5, "cost_usd": None, "skills_loaded": []})

    def pick_call(self, prompt: str, dest: str, model: str = CHEAP, max_cost=None) -> dict:
        out = os.path.join(dest, "outputs")
        os.makedirs(out, exist_ok=True)
        targets = self.t["key"].get("stub_targets")
        if not targets:                       # the first preset of the list the prompt offers, else its first target
            offered = [x[2:].split(" — ")[0] for x in prompt.split("The targets:\n", 1)[1].splitlines() if x.startswith("- ")]
            targets = ([x for x in offered if x.startswith("preset:")] or offered)[:1]
        text = "Targets:\n" + "".join(f"- {t}\n" for t in targets) + "Reason: stub"
        self.write_outputs(out, text)
        return {"ok": True, "response": text, "failure_kind": None, "run_dir": dest}

    def deliverables(self) -> list:
        return [x for x in self.t["task"].get("deliverables") or [] if isinstance(x, str)]

    def run_skill(self, skill, prompt, files, dest, **kw) -> dict:
        folder = os.path.join(ROOT, "skills", skill)
        declared = skill_meta.declared(folder)

        def act(cwd):
            paths = [p for p in declared["outputs"] if d.literal(p)]
            if declared.get("area") in C.CODE_AREAS:
                paths += self.deliverables()
            self.writes(cwd, list(dict.fromkeys(paths)), skill)
            return self.gate_reply(cwd, dest) if kw.get("tmp_in_run") else "Done."

        return self.make_run(skill, files, dest, kw.get("prepare"), act, tmp_in_run=bool(kw.get("tmp_in_run")))

    def run_turn(self, skills, prompt, files, dest, *, model=CHEAP, max_cost=1.0, timeout=60, retries=None) -> dict:
        def act(cwd):
            if prompt.startswith(parts.LIST[:40]):
                return "1. each thing asked — see the request"
            if prompt.startswith(parts.BRIEF[:60]):
                return "Deliver each thing the request names, and keep the project's rules."
            if prompt.startswith(parts.PLAN[:60]):
                return "".join(f"## Piece {n}: part {n}\nDo part {n}.\n" for n in range(1, 4))
            if prompt.startswith(parts.CHECK[:50]):
                self.checks_made += 1
                return f"1. a file: round {self.checks_made} found something"
            self.writes(cwd, self.deliverables(), "turn")
            return "Done."

        return self.make_run("turn", files, dest, None, act)


def credential_variables() -> list:
    names = []
    for model in (CHEAP, parts.STRONG):
        names += [n for n in lab.reference(model)["pass_env"] if n not in names]
    return names


# ---- refusals before a start ------------------------------------------------------------------------------------------

def frozen_files(tasks_dir: str = None) -> list:
    """The paths, relative to the checkout, that RULE.md pins before stage 2."""
    tasks_dir = tasks_dir or TASKS
    out = [os.path.relpath(os.path.join(HERE, n), ROOT).replace(os.sep, "/") for n in FROZEN]
    for folder, dirs, names in os.walk(tasks_dir):
        dirs[:] = sorted(x for x in dirs if x != "__pycache__")
        out += [os.path.relpath(os.path.join(folder, n), ROOT).replace(os.sep, "/") for n in sorted(names)]
    return out


def rule_check() -> None:
    """Stage 2 starts only when RULE.md holds, on a line of its own, each frozen file's path and its sha256."""
    try:
        with open(RULE_PATH, encoding="utf-8") as f:
            lines = f.read().splitlines()
    except OSError:
        raise Refusal("round-3/RULE.md is not there: stage 2 runs under a committed rule") from None
    for rel in frozen_files():
        digest = d.file_hash(os.path.join(ROOT, *rel.split("/")))
        if digest is None:
            raise Refusal(f"stage 2: {rel} does not exist")
        if not any(f"`{rel}`" in x and digest in x for x in lines):
            raise Refusal(f"stage 2: {rel} is not the file RULE.md holds")


def preflight(task_ids: list) -> None:
    """What a real run needs. No value of a credential is read, printed or stored."""
    if not os.path.isfile(COMPILE_R3):
        raise Refusal("round-3/compile.py is not there (package R3-A): a real run needs round 3's compile")
    missing = []
    for model in (CHEAP, parts.STRONG):
        missing += [n for n in lab.credential_missing(model) if n not in missing]
    if missing:
        raise Refusal(f"{', '.join(missing)} is not set and was not found in the secret store")
    if ops_core.Keys()[CHEAP]["source"] == "runtime":
        raise Refusal("the runtime's own key is stored; every arm must run on the lab's variable. Remove it for the pilot.")
    try:
        image = lab.image()
    except lab.LabError as e:
        raise Refusal(e.reason) from None
    if not image.get("digest"):
        raise Refusal(image.get("problem") or f"the eval image is not on this machine: run {image.get('setup')}")
    if d.git(ROOT, "status", "--porcelain").stdout.strip():
        raise Refusal("the checkout has uncommitted changes: run the pilot from a clean worktree")
    for task_id in task_ids:
        load_task(task_id)
    try:
        lab._container()                 # the executor's ensure(), before the first container
    except lab.LabError as e:
        raise Refusal(e.reason) from None


# ---- the parent: jobs, the account's limit, resume ------------------------------------------------------------------------

def line_path(out: str, arm: str, task_id: str, run: int) -> str:
    return os.path.join(out, "lines", f"{arm}-{task_id}-r{run}.json")


def finished(out: str, arm: str, task_id: str, run: int) -> bool:
    try:
        return read_json(line_path(out, arm, task_id, run))["outcome"] != "infrastructure"
    except (OSError, ValueError, KeyError):
        return False


def plan_jobs(out: str, stage, arm_names: list, task_ids: list, runs: tuple = None) -> list:
    """The jobs still to run, all of repetition 1 first, then 2, and so on: (task, run, [arms])."""
    groups = collections.OrderedDict()
    for arm in parts.ARMS:
        if arm in arm_names:
            groups.setdefault(parts.ARMS[arm][0], []).append(arm)
    wanted = {a: range(*runs) if runs else range(1, parts.runs_of(stage, a) + 1) for a in arm_names}
    jobs = []
    for run in sorted({r for a in arm_names for r in wanted[a]}):
        for task_id in task_ids:
            for members in groups.values():
                left = [a for a in members if run in wanted[a] and not finished(out, a, task_id, run)]
                if left:
                    jobs.append((task_id, run, left))
    return jobs


def readings(out: str, now: float) -> dict:
    """{window: the latest reading whose reset is still ahead (or unknown)} of <out>/limits.jsonl."""
    out_ = {}
    for event in _events(os.path.join(out, "limits.jsonl")):
        for name, w in (event.get("windows") or {}).items():
            out_[name] = w
    return {name: w for name, w in out_.items() if not w.get("resets_at") or w["resets_at"] > now}


def quota_of(out: str, now: float) -> tuple:
    """("weekly", None) when a weekly window is at QUOTA; ("wait", epoch) when a shorter one is; else (None, None)."""
    high = {n: w for n, w in readings(out, now).items() if w["utilization"] >= parts.QUOTA}
    if any(n.startswith("seven_day") for n in high):
        return "weekly", None
    resets = [w["resets_at"] for w in high.values() if w.get("resets_at")]
    return ("wait", max(resets)) if resets else (None, None)


def child_argv(job: tuple, args) -> list:
    task_id, run, members = job
    argv = [sys.executable, os.path.abspath(__file__), "--one", f"{task_id}:{run}:{','.join(members)}", "--out", args.out,
            "--stage", str(args.stage)]
    return argv + (["--stub"] if args.stub else []) + (["--tasks-dir", TASKS] if args.tasks_dir else [])


def run_child(job: tuple, args) -> dict:
    """One child process in a session of its own (d.stop_children ends them on a signal)."""
    proc = subprocess.Popen(child_argv(job, args), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8",
                            errors="replace", start_new_session=True)
    with d.CHILD_LOCK:
        d.CHILDREN.add(proc.pid)
    if d.INTERRUPTED.is_set():
        try:
            os.killpg(proc.pid, signal.SIGTERM)
        except OSError:
            pass
    try:
        stdout, stderr = proc.communicate()
    finally:
        with d.CHILD_LOCK:
            d.CHILDREN.discard(proc.pid)
    task_id, run, members = job
    os.makedirs(os.path.join(args.out, "logs"), exist_ok=True)
    with open(os.path.join(args.out, "logs", f"{task_id}-r{run}-{'_'.join(members)}.log"), "a", encoding="utf-8") as f:
        f.write(stdout + ("\n--- stderr ---\n" + stderr if stderr else ""))
    lines = []
    for arm in members:
        try:
            lines.append(read_json(line_path(args.out, arm, task_id, run)))
        except (OSError, ValueError):
            pass
    return {"job": job, "returncode": proc.returncode, "stderr": stderr, "lines": lines,
            "crash": proc.returncode != 0 or len(lines) != len(members)}


def collect(out: str) -> list:
    folder = os.path.join(out, "lines")
    lines = [read_json(os.path.join(folder, n)) for n in sorted(os.listdir(folder))
             if n.endswith(".json")] if os.path.isdir(folder) else []
    with open(os.path.join(out, "runs.jsonl"), "w", encoding="utf-8") as f:
        f.writelines(json.dumps(x, sort_keys=True) + "\n" for x in lines)
    return lines


def failed_money(out: str) -> tuple:
    """(USD, attempts) of the attempts that did not finish: every part folder with a spent.json and no worked.json. None of it
    is in the lines. For a child that was killed during a call it is the most that call could have spent."""
    usd, attempts = 0.0, 0
    for folder, _dirs, names in os.walk(os.path.join(out, "runs")):
        if "spent.json" in names and "worked.json" not in names and "done.json" not in names:
            try:
                spent = float(read_json(os.path.join(folder, "spent.json"))["usd"])
            except (OSError, ValueError, KeyError, TypeError):
                continue
            usd, attempts = usd + spent, attempts + 1
    return usd, attempts


def drive(args, jobs: list, sleep=time.sleep, now=time.time, child=run_child) -> int:
    todo, running = collections.deque(jobs), {}
    failure, quota, interrupted, ungraded = None, False, False, []
    d.INTERRUPTED.clear()
    previous = {}
    for name in ("SIGTERM", "SIGHUP"):
        try:
            previous[getattr(signal, name)] = signal.signal(getattr(signal, name), d._raise_interrupt)
        except (ValueError, AttributeError):
            pass
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
            try:
                while todo or running:
                    while todo and len(running) < args.jobs and not failure and not quota:
                        state, until = quota_of(args.out, now())
                        if state == "weekly":
                            quota = True
                        elif state == "wait":
                            if running:
                                break
                            print(f"a short window is at {parts.QUOTA:.0%}: waiting until it resets")
                            sleep(max(1.0, until - now()))
                        else:
                            job = todo.popleft()
                            running[pool.submit(child, job, args)] = job
                    if not running:
                        break
                    done, _ = concurrent.futures.wait(list(running), return_when=concurrent.futures.FIRST_COMPLETED)
                    for future in done:
                        running.pop(future)
                        got = future.result()
                        for line in got["lines"]:
                            word = "finished" if str(args.stage) == "2" else f"{line['outcome']}/{line['cause']}"
                            print(f"{line['arm']} {line['task']} run {line['run']}: {word}")
                            if line["cause"] == GRADING:
                                ungraded.append(f"{line['arm']} {line['task']} run {line['run']}")
                            if line["outcome"] == "infrastructure":
                                failure = failure or ("infra", f"Error: {line['arm']} {line['task']} run {line['run']} failed on "
                                                              f"infrastructure: {line['cause']}")
                        if got["crash"]:
                            failure = failure or ("crash", got)
            except KeyboardInterrupt:
                interrupted = True
                d.INTERRUPTED.set()
                d.stop_children()
    finally:
        for number, handler in previous.items():
            signal.signal(number, handler)
    collect(args.out)
    usd, attempts = failed_money(args.out)
    if attempts:
        print(f"Failed attempts, not in the lines: {usd:.2f} USD in {attempts} attempts")
    slow = slow_gradings(args.out)
    if slow:
        said = "" if str(args.stage) == "2" else ", its checks failed"            # between looks nobody reads a result
        print(f"The grading reached {GRADE_TIMEOUT_S} s twice{said}: {', '.join(slow)}")
    if ungraded:
        print(f"Error: the grading failed, look at it (--resume repeats only the grading): {', '.join(ungraded)}",
              file=sys.stderr)
    if interrupted:
        print("Error: interrupted; the children were ended", file=sys.stderr)
        return 130
    if failure and failure[0] == "crash":
        got = failure[1]
        print(f"Error: the child of {got['job']} ended with code {got['returncode']}:", file=sys.stderr)
        print("\n".join(got["stderr"].splitlines()[-40:]), file=sys.stderr)
        return EXIT_CRASH
    if failure:
        print(failure[1], file=sys.stderr)
        return EXIT_INFRA
    if quota and todo:
        print(f"the weekly limit is at {parts.QUOTA:.0%}: {len(todo)} job(s) not started; go on later with --resume",
              file=sys.stderr)
        return EXIT_QUOTA
    return 0


def parse_runs(text) -> tuple:
    """"3" -> (3, 4); "1-2" -> (1, 3); None -> None (the table RUNS says)."""
    if not text:
        return None
    first, _, last = text.partition("-")
    if not first.isdigit() or (last and not last.isdigit()):
        raise Refusal("--runs is a number or a range such as 1-2")
    first, last = int(first), int(last or first)
    if first < 1 or last < first:
        raise Refusal("--runs is a number from 1 or a range such as 1-2")
    return first, last + 1


def named_commits() -> set:
    """The commits that section 11 of RULE.md names in full, between backticks."""
    try:
        with open(RULE_PATH, encoding="utf-8") as f:
            text = f.read()
    except OSError:
        return set()
    section = text.partition("\n## 11.")[2].partition("\n## ")[0]
    return set(re.findall(r"`([0-9a-f]{40})`", section))


def started_from(out: str) -> dict:
    """{stage: the commits that stage has started or resumed from in this folder}, from drive.json."""
    path = os.path.join(out, META)
    if not os.path.isfile(path):
        return {}
    try:
        got = read_json(path).get("commits")
    except (OSError, ValueError, AttributeError):
        raise Refusal("the out folder's drive.json cannot be read") from None
    return got if isinstance(got, dict) else {}


def one_commit(out: str, stage) -> None:
    """All runs of a stage come from one commit (RULE.md, section 10), since the arms also use code outside the frozen files:
    a line of the stage, or an earlier start of it, from another commit stops the start and the resume, unless section 11
    names that commit. The starts count too: a part that ended before a stop has no line yet."""
    if str(stage) == parts.TRIAL:
        return
    folder, others = os.path.join(out, "lines"), set(started_from(out).get(str(stage), []))
    for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
        if name.endswith(".json"):
            line = read_json(os.path.join(folder, name))
            if str(line.get("stage")) == str(stage):
                others.add(str(line.get("commit")))
    others -= named_commits() | {d.head_commit()}
    if others:
        raise Refusal(f"stage {stage} has lines of another commit than the checkout: {', '.join(sorted(others))}. Run from that "
                      f"commit, or name it in section 11 of RULE.md")


def check_meta(out: str, args) -> None:
    """One out folder holds stages 1 and 2 (their tasks differ, so no line and no run folder collides, and stage 2 reads the
    lines of stage 1). The trial is kept apart, since it uses a task of stage 1; --stub never changes."""
    path = os.path.join(out, META)
    meta = {"stage": str(args.stage), "stub": bool(args.stub)}
    if args.resume:
        try:
            old = read_json(path)
        except (OSError, ValueError):
            raise Refusal("--resume: the out folder has no drive.json") from None
        same_kind = (old.get("stage") == parts.TRIAL) == (meta["stage"] == parts.TRIAL)
        if not same_kind or old.get("stub") != meta["stub"]:
            raise Refusal(f"--resume: the out folder was made with stage {old.get('stage')}, stub {old.get('stub')}")
    one_commit(out, args.stage)
    head, commits = d.head_commit(), started_from(out)
    commits[str(args.stage)] = sorted(set(commits.get(str(args.stage), [])) | {head})
    os.makedirs(out, exist_ok=True)
    if args.resume:
        write_json(path, {**old, "commits": commits})
    else:
        write_json(path, {**meta, "commit": head, "commits": commits})


def one(spec: str, args) -> int:
    """One child: one job. The budget wrapper and the executor's ensure() come before the first container."""
    task_id, run, members = spec.split(":")
    install_budget(lab.LAB.load_executor())
    if args.stub:
        Stub(load_task(task_id), int(run)).install()
    else:
        lab.run_skill = d.no_retries(lab.run_skill)
        lab._container()
    run_job(task_id, int(run), members.split(","), args.out, int(args.stage) if str(args.stage).isdigit() else args.stage,
            args.stub)
    return 0


def main(argv=None) -> int:
    global TASKS
    argv = sys.argv[1:] if argv is None else list(argv)
    if "--help" in argv or "-h" in argv:
        print(__doc__.strip())
        return 0
    os.umask(0o022)                      # what this run makes stays readable, whatever the shell's umask
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")     # a non-ASCII path never stops a print
    parser = d._Parser(add_help=False)
    parser.add_argument("--out")
    parser.add_argument("--stage")
    parser.add_argument("--arms", default=",".join(parts.ARMS))
    parser.add_argument("--tasks")
    parser.add_argument("--runs")
    parser.add_argument("--jobs", type=int, default=6)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--stub", action="store_true")
    parser.add_argument("--tasks-dir", dest="tasks_dir")
    parser.add_argument("--one")
    args = parser.parse_args(argv)
    try:
        if "CLAUDE_EVAL_ARGS" in os.environ:
            raise Refusal("unset CLAUDE_EVAL_ARGS: every model runs with its default effort")
        if args.stage not in (parts.TRIAL, "1", "2"):
            raise Refusal("--stage is trial, 1 or 2")
        if args.tasks_dir:
            if not args.stub:
                raise Refusal("--tasks-dir is for --stub runs only")
            TASKS = d.TASKS = os.path.abspath(args.tasks_dir)
        if args.stub:
            set_now = [n for n in credential_variables() if n in os.environ]
            if set_now:
                raise Refusal(f"--stub runs with no credential; unset {', '.join(set_now)} for the stub run.")
        d.check_out(args.out, must_be_new=not (args.resume or args.one))
        if args.one:
            return one(args.one, args)
        arm_names = [a for a in args.arms.split(",") if a]
        if not arm_names or any(a not in parts.ARMS for a in arm_names):
            raise Refusal(f"--arms is a list of {', '.join(parts.ARMS)}")
        if not args.tasks:
            raise Refusal("--tasks is required")
        task_ids = [t for t in args.tasks.split(",") if t]
        if args.jobs < 1:
            raise Refusal("--jobs is at least 1")
        runs = parse_runs(args.runs)
        stage = int(args.stage) if args.stage.isdigit() else args.stage
        if args.resume and not os.path.isdir(args.out):
            raise Refusal("--resume needs an existing out folder")
        if stage == 2:
            rule_check()
        if args.stub:
            for task_id in task_ids:
                load_task(task_id)
        else:
            preflight(task_ids)
        check_meta(args.out, args)
        return drive(args, plan_jobs(args.out, stage, arm_names, task_ids, runs))
    except (Refusal, d.Refusal) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
