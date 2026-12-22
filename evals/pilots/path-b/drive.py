#!/usr/bin/env python3
"""The driver of the path B pilot: the scripted person and the three arms (PILOT-SPEC sections 6, 9 and 10).
Python 3.9, standard library only. It drives the runtime's operations in its own process and calls no model of its own.

Usage:
  python3 evals/pilots/path-b/drive.py --out <abs dir> [--arms B,P] [--tasks T1,T2,T3,T4,T5] [--runs 3] [--jobs 3]
                                       [--max-infra 2] [--stub]
  python3 evals/pilots/path-b/drive.py --preflight
  python3 evals/pilots/path-b/drive.py --one <ARM>:<TASK>:<RUN>:<ATTEMPT> --out <abs dir> [--stub]   (internal: one child)

  B   the compiled process: Haiku picks targets from a closed list, the frozen compile writes a project flow file, the
      runtime's named-flow path runs it
  P   the same skills staged together, the model choosing what to do over at most 8 turns
  R   (optional) today's runtime: the router picks the route; reported outside the rule

--out must be absolute, outside the checkout, and empty or absent. Each arm run is a child process; a child writes one result
line (<out>/lines/) and its questions (<out>/questions/); the parent writes runs.jsonl and questions.jsonl and prints the report.
--stub runs the whole pipeline with no model call (the pick, the skill runs, the P turns and the grading are replaced by
stand-ins) and refuses to start when a credential variable is set. The token is read only through the lab's own pass-env path:
this file never reads, prints or stores it.

Exit codes: 0 done; 2 usage or a refused preflight; 4 an arm run failed on infrastructure more than --max-infra times; 5 a child
crashed (an arm run that wrote no result line).
"""
from __future__ import annotations

import argparse
import collections
import concurrent.futures
import datetime
import fnmatch
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
TASKS = os.path.join(HERE, "tasks")
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "runtime"))
import changeset  # noqa: E402
import costs  # noqa: E402
import endings  # noqa: E402
import flow_files  # noqa: E402
import lab  # noqa: E402
import ops  # noqa: E402
import ops_core  # noqa: E402
import prices  # noqa: E402


def _load(name: str, filename: str):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, filename))
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


# The pilot's own files are loaded by path under names of their own: a module called "report" or "arms" must never be
# another test's. C is the frozen compile, which is never changed here.
C = _load("pilot_b_compile", "compile.py")
arms = _load("pilot_b_arms", "arms.py")
report = _load("pilot_b_report", "report.py")

MODEL = arms.MODEL
ALL_TASKS = ("T1", "T2", "T3", "T4", "T5")
ALL_ARMS = ("B", "P", "R")
CAP_USD = 4.00                  # per arm run, recomputed from tokens
TURN_CAP = 8
ANSWER_CAP = 3
GRADE_TRIES = 3                 # one grading and at most two more when it is refused
THRESHOLD = 0.8
INFRA_KINDS = ("adapter", "early_end", "refused", "auth", "stopped", "paused")
CAUSES = ("ok", "unanswered-question", "pick-invalid", "compile-refused", "node-failed", "node-blocked", "node-cancelled",
          "node-other", "capped", "turn-cap", "question-loop", "settings-written", "deliverable-missing",
          "hidden-checks-failed", "below-threshold", "timeout", "infra-adapter", "infra-early-end", "infra-refused",
          "infra-auth", "infra-stopped", "infra-lab-error", "infra-grade-refused")
LINE_KEYS = ("arm", "task", "run", "attempt", "counted", "outcome", "cause", "ended", "deliverables_present", "hidden_checks",
             "grade_mean", "assertions", "tokens", "cost_usd", "contained_runs", "wall_ms", "interruptions",
             "predicted_interruptions", "nodes", "pick", "turns", "changeset_blocked", "release_started", "stub", "commit",
             "model", "adapter", "grader", "measurement_version", "date")
INTERRUPTION_KINDS = ("plan", "dependents", "question", "draft", "review_milestone", "review_other", "effect")
TOKEN_KEYS = ("input", "output", "cache_read", "cache_write", "unknown_responses")
GIT_IDENTITY = ["-c", "user.name=Pilot Person", "-c", "user.email=pilot@crumbandco.example", "-c", "commit.gpgsign=false"]
CODE_BLOCK = {"provider": "github", "repo": "crumbandco/site", "base": "main", "branch_prefix": "wb/"}
KEYRING_HINT = "uv run --with keyring==25.7.0 python3 evals/pilots/path-b/drive.py ..."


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
    return env


def git(cwd: str, *args, check: bool = True):
    done = subprocess.run(["git", *GIT_IDENTITY, *args], cwd=cwd, capture_output=True, text=True, env=safe_env())
    if check and done.returncode != 0:
        raise RuntimeError(f"git {args[0]} failed in {os.path.basename(cwd)}: {(done.stderr or done.stdout).strip()[:200]}")
    return done


def init_repo(folder: str, message: str = "fixture") -> None:
    git(folder, "init", "-q")
    git(folder, "add", "-A")
    git(folder, "commit", "-q", "--allow-empty", "-m", message)


def asked_lines(text: str) -> list:
    """The lines of a reply that hold a question mark, stripped (PILOT-SPEC 6.3)."""
    return [line.strip() for line in (text or "").splitlines() if "?" in line]


def answer_for(key: dict, asked: list) -> tuple:
    """The scripted person's answer to the asked lines of one reply: (the answer or None, the record of the question).
    For each asked line the first entry of key["questions"] whose "match" fits it (re.search) answers it; the answers of
    the matched entries, unique, in key order, are joined by a newline. None when no line has a match. Nothing else is
    read: a "Recommended:" line has no weight."""
    entries = key.get("questions") or []
    matched, unmatched = set(), []
    for line in asked:
        for index, entry in enumerate(entries):
            if re.search(entry["match"], line):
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


def deliverable_counts(deliverables: list, files: list) -> list:
    """[(deliverable, number of files that match its glob)]."""
    return [(d, sum(1 for rel in files if glob_matches(d["glob"], rel))) for d in deliverables]


def failure_outcome(kind) -> tuple:
    """(outcome, cause) of a run that failed with this kind (PILOT-SPEC 6.6, step 9). ValueError for any other kind."""
    if kind in INFRA_KINDS:
        return "infrastructure", "infra-" + ("adapter" if kind == "paused" else kind.replace("_", "-"))
    if kind == "timeout":
        return "incomplete", "timeout"
    if kind == "settings":
        return "incomplete", "settings-written"
    raise ValueError(f"a failure of kind {kind!r} is not one the pilot knows")


def raise_for_failure(kind) -> None:
    outcome, cause = failure_outcome(kind)
    raise Done(outcome, cause)


def normal_target(target: str) -> str:
    """A pick without the slug of a new: target, which the key compares by its template."""
    return target.split("=", 1)[0] if target.startswith("new:") and "=" in target else target


def pick_accurate(picks: list, expected: list) -> bool:
    return sorted(normal_target(p) for p in picks) == sorted(normal_target(e) for e in expected)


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
    """The tokens and the cost of the contained runs of one arm run (PILOT-SPEC step 8). Grading is never added."""

    def __init__(self):
        self.tokens = {k: 0 for k in TOKEN_KEYS}
        self.runs = 0

    def add(self, run_dir: str) -> None:
        self.runs += 1
        usage = costs.usage_of(run_dir)
        if usage is None:
            self.tokens["unknown_responses"] += 1
            return
        for kind in costs.KINDS:
            self.tokens[kind] += usage[kind]
        self.tokens["unknown_responses"] += int(usage.get("unknown_responses") or 0)

    def cost(self) -> float:
        price = prices.price_of(prices.load(), [f"anthropic/{MODEL}", MODEL])
        if price is None:
            raise RuntimeError(f"the price table has no entry for {MODEL}: the rule's costs cannot be recomputed")
        cost = costs.recompute({kind: self.tokens[kind] for kind in costs.KINDS}, price)
        if cost is None:
            raise RuntimeError("the price table has no price for a kind of token this run used")
        return round(cost, 4)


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
    return ev.grade(runner, grader, grade_dir, case, response, delta, inputs=inputs, pass_env=pass_env, account=account,
                    redact=redact)


def run_hidden(cwd: str) -> bool:
    """The task's hidden checks, in the container with no network and no credential: True when they pass."""
    done = lab.run_command(["python3", "-m", "unittest", "discover", "-s", "hidden", "-t", "."], cwd, network="none",
                           timeout=600)
    return done.get("returncode") == 0 and not done.get("timed_out")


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
    short = [d for d, n in deliverable_counts(deliverables, files) if n < d.get("min_count", 1)]
    out["deliverables_present"] = not short
    if short:
        out.update(outcome="incomplete", cause="deliverable-missing")
        return out
    if task_def.get("hidden"):
        source = os.path.join(task_dir, task_def["hidden"])
        shutil.copytree(source, os.path.join(cwd, "hidden"))
        passed = hidden(cwd)
        out["hidden_checks"] = "passed" if passed else "failed"
        if not passed:
            out.update(outcome="incomplete", cause="hidden-checks-failed")
            return out
    else:
        out["hidden_checks"] = "none"
    ev = arms.EV
    raw = ev.changes(cwd, fixture_index)
    wanted = lambda rel: any(glob_matches(d["glob"], rel) for d in deliverables)  # noqa: E731
    delta = {"created": [p for p in raw["created"] if wanted(p)], "modified": [p for p in raw["modified"] if wanted(p)],
             "deleted": [], "unchanged": []}
    inputs = {p: ev.shown_in(fixture_dir, p) for p in task_def.get("grader_files") or []}
    for rel in raw["unchanged"]:
        if wanted(rel):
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
    return {"id": task_id, "dir": folder, "task": read_json(os.path.join(folder, "task.json")),
            "key": read_json(os.path.join(folder, "key.json")),
            "assertions": read_json(os.path.join(folder, "assertions.json"))["assertions"],
            "expected": read_json(os.path.join(folder, "expected.json")), "fixture": os.path.join(folder, "fixture")}


class ArmRun:
    """One arm run: B, P or R on one task, run number and attempt, in a folder of its own under <out>/runs/."""

    def __init__(self, arm: str, task_id: str, run: int, attempt: int, out: str, stub: bool = False):
        self.arm, self.run, self.attempt, self.out, self.stub = arm, run, attempt, out, stub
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

    def count(self, run_dir: str) -> None:
        self.tally.add(run_dir)
        if self.tally.cost() > CAP_USD:
            raise Done("incomplete", "capped")

    def record(self, record: dict) -> None:
        self.questions.append({"arm": self.arm, "task": self.t["id"], "run": self.run, "attempt": self.attempt, **record})

    def ask_key(self, asked: list):
        answer, record = answer_for(self.t["key"], asked)
        self.record(record)
        return answer

    # -- B and R (PILOT-SPEC 6.2, 6.4)

    def play_runtime(self) -> None:
        task = self.t["task"]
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
        listing = C.targets(view, ROOT)
        got = arms.pick_call(C.pick_prompt(self.t["task"]["request"], listing), os.path.join(self.base, "pick"))
        self.count(got["run_dir"])
        if got["failure_kind"]:
            raise Done("infrastructure", "infra-adapter")
        try:
            picks = C.parse_pick(got["response"], listing, view)
        except C.PickError:
            raise Done("incomplete", "pick-invalid")
        self.pick = {"ids": picks, "accurate": pick_accurate(picks, self.t["key"]["expected_targets"])}
        name = f"pb-{self.t['id'].lower()}-{self.run}"
        try:
            first = C.compile(view, ROOT, picks, (), name)
            accept = sorted(set(first["report"]["dependents"]) & set(self.t["key"]["dependents_accepted"]))
            final = C.compile(view, ROOT, picks, accept, name)
        except C.CompileError:
            raise Done("incomplete", "compile-refused")
        self.predicted = final["report"]["predicted_interruptions"]
        self.interruptions["dependents"] = 1 if first["report"]["dependents"] else 0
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
            r = ops.run_next(project, model=MODEL)
            if r.get("ran") is not None:
                self.count(r["run_dir"])
                self.last_response = arms.EV.read_text(os.path.join(r["run_dir"], "outputs", "response.md"), lab.RESPONSE_LIMIT)
                if r["status"] == "failed":
                    failure = r.get("failure") or {}
                    if failure.get("kind") is None:
                        raise RuntimeError("a run failed with no failure kind (it was cancelled?)")
                    raise_for_failure(failure["kind"])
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
                    self.interruptions["review_milestone" if milestones.get(key_of.get(tid)) else "review_other"] += 1
                    if remembered.get(item["id"]) == "draft_with_questions":
                        answer = self.ask_key(asked_lines(whole.get("body")))
                        if answer is not None and answers[tid] < ANSWER_CAP:
                            self.interruptions["draft"] += 1
                            answers[tid] += 1
                            ops.answer(project, item["id"], answer)
                            resolved += 1
                            continue
                    out = ops.release(project, item["id"])
                    self.release_started = self.release_started or bool(out.get("after"))
                    resolved += 1
                elif kind == "effect":
                    self.interruptions["effect"] = 1          # counted once; an effect is never approved or rejected here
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
        shutil.copytree(self.project, cwd, ignore=lambda folder, names: [
            n for n in names if n == ".git" or (os.path.basename(folder) == "workbench" and n == "runtime.json")])
        runs = []
        for t in tasks:
            runs += [r for r in ops.task(self.project, t["id"])["runs"] if r.get("status") == "ok" and r.get("run_dir")]
        run_dirs = [r["run_dir"] for r in sorted(runs, key=lambda r: r["id"], reverse=True)]
        self.changeset_blocked = any((changeset.load(d) or {}).get("blocked") for d in run_dirs)
        current = changeset.current(run_dirs)
        if current is not None:
            changeset.apply(current, cwd)
        self.final_cwd = cwd

    # -- P (PILOT-SPEC 6.3)

    def play_p(self) -> None:
        key, task = self.t["key"], self.t["task"]
        report_ = self.t["expected"]["report"]
        skills, n = report_["skills"], len(report_["nodes"])
        copy = os.path.join(self.base, "turn-0", "cwd")
        shutil.copytree(self.project, copy)
        request, prompt, history, spent = task["request"], task["request"], [], 0.0
        staged_before = []
        self.turns = 0
        for turn in range(1, TURN_CAP + 1):
            files = [(os.path.join(copy, *rel.split("/")), rel) for rel in self.files_to_hand(copy, staged_before)]
            left = CAP_USD - spent
            if left < 0.01:
                raise Done("incomplete", "capped")
            dest = os.path.join(self.base, f"turn-{turn}")
            with lab.session():
                r = arms.run_turn(skills, prompt, files, dest, model=MODEL, max_cost=min(1.00 * n, left),
                                  timeout=min(1800 * n, 14400))
            self.turns = turn
            self.tally.add(dest)
            spent = self.tally.cost()
            if r["status"] == "failed":
                raise_for_failure((r.get("failure") or {}).get("kind"))
            if spent > CAP_USD:
                raise Done("incomplete", "capped")
            changed = r["changes"]
            if any(lab.carries_settings(p) for p in changed["created"] + changed["modified"]):
                raise Done("incomplete", "settings-written")
            self.last_response, self.final_cwd, self.staged = r["response"], r["cwd"], list(r.get("staged") or [])
            staged_before = self.staged
            ending = self.classify_turn(r)
            asked = asked_lines(r["response"])
            if key.get("end_question") and any(re.search(key["end_question"], line) for line in asked):
                self.ended = "end-question"
                return self.finish_p()
            if ending in ("question", "draft_with_questions"):
                answer = self.ask_key(asked)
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
        missing = [d["glob"] for d, count in deliverable_counts(deliverables, everything) if count < d.get("min_count", 1)]
        texts = [arms.EV.read_text(os.path.join(r["cwd"], *p.split("/")), 200000) for p in written]
        return endings.classify(r["response"], changed, written, missing, texts)[0]

    def finish_p(self) -> None:
        cwd = os.path.join(self.base, "grade", "cwd")
        skip = [s.rstrip("/") for s in self.staged]
        source = self.final_cwd

        def ignore(folder, names):
            rel = os.path.relpath(folder, source).replace(os.sep, "/")
            rel = "" if rel == "." else rel + "/"
            return [n for n in names if n == ".git" or (rel + n) in skip]

        shutil.copytree(source, cwd, ignore=ignore)

    # -- the end of an arm run (PILOT-SPEC 6.5), the line (5.5)

    def execute(self, facts: dict) -> dict:
        result = {"outcome": None, "cause": None, "deliverables_present": None, "hidden_checks": "none", "assertions": [],
                  "grade_mean": None}
        try:
            try:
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
        return self.line(result, facts)

    def final_cwd_graded(self) -> str:
        return os.path.join(self.base, "grade", "cwd")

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
                "changeset_blocked": self.changeset_blocked, "release_started": self.release_started, "stub": self.stub,
                "commit": facts["commit"], "model": MODEL, "adapter": facts["adapter"], "grader": facts["grader"],
                "measurement_version": facts["measurement_version"], "date": facts["date"]}
        return {k: line[k] for k in LINE_KEYS}


def run_one(arm: str, task_id: str, run: int, attempt: int, out: str, stub: bool = False) -> dict:
    """One arm run: its result line, also written to <out>/lines/. A crash writes <base>/error.txt and is raised."""
    arm_run = ArmRun(arm, task_id, run, attempt, out, stub)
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


class Stub:
    """Stand-ins for the model: lab.run_skill, arms.pick_call, arms.run_turn and grade_call, and the runtime's lookup of a key
    (lab.credential_missing: with no token the runtime would refuse every run for want of one). Each is used for one arm run."""

    def __init__(self, t: dict):
        self.t = t
        self.key, self.expected = t["key"], t["expected"]
        self.calls = 0
        self.turn_no = 0
        nodes = self.expected["report"]["nodes"]
        self.by_key = {n["key"]: n for n in nodes}
        self.flow_tasks = {x["key"]: x for x in self.expected["flow"]["tasks"]}
        self.queues = {}
        for n in nodes:
            self.queues.setdefault(n["skill"], []).append(n)

    def install(self) -> None:
        lab.run_skill = self.run_skill
        lab.credential_missing = lambda model=None: []
        arms.pick_call = self.pick_call
        arms.run_turn = self.run_turn
        globals()["grade_call"] = self.grade_call

    # -- the pick

    def pick_call(self, prompt: str, dest: str, model: str = MODEL) -> dict:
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

    def make_run(self, label: str, files: list, dest: str, prepare, act) -> dict:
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
                "base_commit": base_commit, "tmp": None, "reported": {"cost_usd": None, "total_tokens": None}}

    def writes(self, cwd: str, paths: list, label: str) -> None:
        for rel in paths:
            full = os.path.join(cwd, *rel.split("/"))
            os.makedirs(os.path.dirname(full), exist_ok=True)
            with open(full, "w", encoding="utf-8") as f:
                f.write(f"# {rel}\n\nStub content for task {self.t['id']} ({label}).\n")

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
                for dep in self.flow_tasks.get(node["key"], {}).get("depends_on", []):
                    for w in (self.by_key.get(dep) or {}).get("writes", []):
                        if literal(w) and not w.startswith("docs/workbench/") and not os.path.exists(os.path.join(cwd, *w.split("/"))):
                            record["missing_required"].append(w)
                paths = [w for w in node["writes"] if literal(w)]
                if node.get("area") in C.CODE_AREAS:
                    paths += [p for d in self.t["task"]["deliverables"] for p in d.get("examples", [])
                              if not os.path.exists(os.path.join(cwd, *p.split("/")))]
                self.writes(cwd, list(dict.fromkeys(paths)), skill)
            os.makedirs(dest, exist_ok=True)
            with open(os.path.join(dest, "stub.json"), "w", encoding="utf-8") as f:
                json.dump(record, f)
            if record["missing_required"]:
                print(f"missing_required {skill}: {record['missing_required']}")
            return "Done."

        return self.make_run(skill, files, dest, kw.get("prepare"), act)

    def choose(self, skill: str, prompt: str):
        """The node this call runs: of the skill's nodes not run yet, the one whose text the prompt holds, else the first."""
        queue = self.queues.get(skill) or []
        pick = next((n for n in queue if (self.flow_tasks.get(n["key"]) or {}).get("text") and self.flow_tasks[n["key"]]["text"] in prompt),
                    queue[0] if queue else None)
        if pick is not None:
            queue.remove(pick)
        return pick

    def run_turn(self, skills, prompt, files, dest, *, model=MODEL, max_cost=1.0, timeout=60) -> dict:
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


def preflight(tasks: list = None) -> str:
    """The four checks of PILOT-SPEC section 9 and the recompile of each task's expected picks. Returns the commit; raises
    Refusal with the message of the check that failed. No value of a credential is read, printed or stored."""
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


def child(job: tuple, out: str, stub: bool) -> list:
    argv = [sys.executable, os.path.abspath(__file__), "--one", "%s:%s:%d:%d" % job, "--out", out]
    return argv + (["--stub"] if stub else [])


def line_path(out: str, job: tuple) -> str:
    return os.path.join(out, "lines", "%s-%s-r%d-a%d.json" % job)


def run_child(job: tuple, out: str, stub: bool) -> dict:
    done = subprocess.run(child(job, out, stub), capture_output=True, text=True)
    name = "%s-%s-r%d-a%d" % job
    os.makedirs(os.path.join(out, "logs"), exist_ok=True)
    with open(os.path.join(out, "logs", name + ".log"), "w", encoding="utf-8") as f:
        f.write(done.stdout + ("\n--- stderr ---\n" + done.stderr if done.stderr else ""))
    path = line_path(out, job)
    if done.returncode != 0 or not os.path.isfile(path):
        return {"job": job, "crash": True, "stderr": done.stderr, "returncode": done.returncode}
    return {"job": job, "line": read_json(path), "stdout": done.stdout}


def drive(args, stub: bool) -> int:
    jobs = [(arm, task, run, 1) for run in range(1, args.runs + 1) for task in args.tasks for arm in args.arms]
    todo, running, stopping = collections.deque(jobs), {}, False
    failure = None
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
        while todo or running:
            while todo and len(running) < args.jobs and not stopping:
                job = todo.popleft()
                running[pool.submit(run_child, job, args.out, stub)] = job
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
    collect(args.out)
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
    parser.add_argument("--one")
    args = parser.parse_args(argv)
    try:
        args.arms = [a for a in args.arms.split(",") if a]
        args.tasks = [t for t in args.tasks.split(",") if t]
        if not args.arms or any(a not in ALL_ARMS for a in args.arms):
            raise Refusal("--arms is a list of B, P and R")
        if args.runs < 1 or args.jobs < 1 or args.max_infra < 0:
            raise Refusal("--runs and --jobs are at least 1 and --max-infra at least 0")
        if args.preflight:
            commit = preflight()
            print(f"preflight passed on {commit}")
            return 0
        if args.stub:
            stub_refusal()
            if "R" in args.arms:
                raise Refusal("--stub covers arms B and P only: R has no stand-in for the router")
        if args.one:
            job = one_job(args.one)
            check_out(args.out, must_be_new=False)
            if args.stub:
                Stub(load_task(job[1])).install()
            run_one(*job, args.out, stub=args.stub)
            return 0
        if not args.out:
            raise Refusal("--out is required")
        check_out(args.out, must_be_new=True)
        if args.stub:
            for task in args.tasks:
                load_task(task)
        else:
            preflight(args.tasks)       # its recompile reads every task
        os.makedirs(args.out, exist_ok=True)
        return drive(args, args.stub)
    except Refusal as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
