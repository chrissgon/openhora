#!/usr/bin/env python3
"""The driver of the router test (README.md): it runs the arms on the cases, one child process for each run, through
the real ops.request and ops.route, and writes one line for each run under <out>/lines/. Python 3.9, standard library
and imports from runtime/ (and the router package's own `simple`). The setup of a run and the stub follow
evals/pilots/path-b/drive.py of the path B pilot.

Usage:
  drive.py --out <abs dir outside the checkout> --cases <file.jsonl>[,<file>] [--arms T,T2,S] [--jobs 3] [--max-usd 8] [--stub] [--resume]
  drive.py --timed --out <same dir> --cases <blind file>      the 20 timed cases, one run at a time, into <out>/timed/
  drive.py --freeze --cases <blind file>                      writes frozen.json beside this file
  drive.py --one <arm>:<case id> --out <dir> --cases <file> [--stub] [--timed]      internal: one child process
Exit codes: 0 every run has its line; 1 a run failed on infrastructure, or a stop (spend, account limit); 2 refused.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import contextlib
import datetime
import glob
import hashlib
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
sys.path.insert(0, os.path.join(ROOT, "runtime"))
sys.path.insert(0, HERE)

import costs  # noqa: E402
import lab  # noqa: E402
import ops  # noqa: E402
import ops_core  # noqa: E402
import ops_sources  # noqa: E402
import plan  # noqa: E402
import prices as price_table  # noqa: E402
import router  # noqa: E402
import decide  # noqa: E402
import simple  # noqa: E402  (the simple router, package R1)

MODEL = "claude-haiku-5-5"
T_CAP_USD = 0.50                  # the cap of one contained run of T and T2
UNKNOWN_RUN_USD = 0.50            # what an unknown cost of a run of T or T2 is charged against --max-usd
UNKNOWN_CALL_USD = 0.05           # ... and of one simple call of S
RERUNS = 2                        # a run that failed on infrastructure is made again, at most twice
UTILIZATION_STOP = 0.95           # no run starts once the account's utilization reaches this
CHILD_TIMEOUT_S = 3 * 3600
FROZEN = os.path.join(HERE, "frozen.json")
SCORING = (os.path.join(HERE, "decide.py"), os.path.join(HERE, "RULE.md"))  # frozen with the prompts
RECORDED_BASE = os.path.join(ROOT, "skills", "core-orchestrator")
CASE_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,39}")
LITTER = ("__pycache__", "*.pyc", ".pytest_cache", ".DS_Store")
GIT_IDENTITY = ["-c", "user.name=Pilot Person", "-c", "user.email=pilot@ferreira-bikes.example", "-c", "commit.gpgsign=false"]


class Refusal(Exception):
    """A refused start: the message is printed after "Error: " and the exit code is 2."""


# ---- cases ------------------------------------------------------------------------------------------------------

def load_cases(files: list) -> list:
    """The cases of the files, each with "_file". Refused: an unreadable line, a repeated or unsafe id, a request that
    plan.split does not read as exactly one item."""
    cases, seen = [], set()
    for path in files:
        try:
            with open(path, encoding="utf-8") as f:
                lines = [line for line in f.read().splitlines() if line.strip()]
            found = [json.loads(line) for line in lines]
        except (OSError, ValueError) as e:
            raise Refusal(f"{path}: {e}") from None
        for case in found:
            missing = [k for k in ("id", "set", "lang", "kind", "request", "accept") if k not in case]
            if missing:
                raise Refusal(f"{path}: a case lacks {', '.join(missing)}")
            if not CASE_ID.fullmatch(case["id"]) or case["id"] in seen:
                raise Refusal(f"{path}: the id {case['id']!r} is repeated or not a plain name")
            seen.add(case["id"])
            try:
                items = plan.split(case["request"])["items"]
            except ValueError as e:
                raise Refusal(f"{case['id']}: {e}") from None
            if len(items) != 1:
                raise Refusal(f"{case['id']}: the request reads as {len(items)} deliveries, not one")
            cases.append(dict(case, _file=os.path.abspath(path)))
    return cases


def project_source(case: dict):
    """The folder or file a case's "project" names, or None. A recorded case's is relative to the skill's folder;
    another's to this folder, else to the folder of the case file or the one above it."""
    name = case.get("project")
    if not name:
        return None
    bases = [RECORDED_BASE] if case["set"] == "recorded" else [HERE, os.path.dirname(case["_file"]),
                                                               os.path.dirname(os.path.dirname(case["_file"]))]
    for base in bases:
        path = os.path.join(base, name)
        if os.path.exists(path):
            return path
    raise Refusal(f"{case['id']}: the project {name!r} is not there")


# ---- git, the project and its configuration ------------------------------------------------------------------------

def git(cwd: str, *args, check: bool = True):
    """One git command with a fictional identity, no signing, no hook and none of the person's own git settings."""
    env = {name: os.environ[name] for name in ("PATH", "HOME", "LANG", "LC_ALL", "TMPDIR") if name in os.environ}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
    hooks = tempfile.mkdtemp(prefix="pilot-router-nohooks-")
    try:
        done = subprocess.run(["git", *GIT_IDENTITY, "-c", f"core.hooksPath={hooks}", *args], cwd=cwd,
                              capture_output=True, text=True, env=env)
    finally:
        shutil.rmtree(hooks, ignore_errors=True)
    if check and done.returncode != 0:
        raise RuntimeError(f"git {args[0]} failed: {(done.stderr or done.stdout).strip()[:200]}")
    return done


def setup(case: dict, base: str) -> str:
    """The throwaway project of one run and its configuration, accepted; returns the project folder."""
    project = os.path.join(base, "project")
    source = project_source(case)
    os.makedirs(project)
    if source and os.path.isdir(source):
        shutil.copytree(source, project, dirs_exist_ok=True, ignore=shutil.ignore_patterns(*LITTER))
    elif source:
        shutil.copy(source, project)
    git(project, "init", "-q")
    git(project, "add", "-A")
    git(project, "commit", "-q", "--allow-empty", "-m", "the project")
    for sub in ("data", "store", "sources", "evidence"):
        os.makedirs(os.path.join(base, sub))
    os.chmod(os.path.join(base, "sources"), 0o700)
    os.environ["WB_LOCAL_EVIDENCE_DIR"] = os.path.join(base, "evidence")
    config = {"workbench": ROOT, "data_dir": os.path.join(base, "data"),
              "store_db": os.path.join(base, "store", "tasks.sqlite"), "sources_dir": os.path.join(base, "sources"),
              "default_model": MODEL}
    folder = os.path.join(project, "docs", "workbench")
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "runtime.json"), "w", encoding="utf-8") as f:
        json.dump(config, f, indent=1, sort_keys=True)
        f.write("\n")
    ops.accept_config(project, ops.project_config.load(project)["sha256"])
    return project


# ---- what one run left -----------------------------------------------------------------------------------------------

def call_folders(arm: str, dest: str) -> list:
    """The folders that hold what a run of the arm spent: T and T2, the run folder; S, the folder of each call."""
    if not dest or not os.path.isdir(dest):
        return []
    if arm != "S":
        return [dest]
    return sorted(os.path.join(dest, n) for n in os.listdir(dest) if n.isdigit() and os.path.isdir(os.path.join(dest, n)))


def cost_of(arm: str, folders: list, price) -> dict:
    """{"tokens", "cost", "cached_as_input", "known", "charge"} of the folders. Unknown with no meter or with
    unknown_responses above 0; the charge of an unknown folder is the flat figure, never less than what was counted."""
    tokens = {kind: 0 for kind in costs.KINDS}
    tokens["unknown_responses"] = 0
    flat = UNKNOWN_CALL_USD if arm == "S" else UNKNOWN_RUN_USD
    total, cached, charge, known = 0.0, 0.0, 0.0, bool(folders)
    for folder in folders:
        usage = costs.metered_usage(folder)
        dollars = None if usage is None else costs.recompute(usage, price)
        as_input = None if usage is None else costs.recompute(
            dict(usage, input=usage["input"] + usage["cache_read"], cache_read=0), price)
        for kind in tokens:
            tokens[kind] += (usage or {}).get(kind, 0)
        if dollars is None or as_input is None or usage["unknown_responses"] > 0:
            known = False
            charge += max(flat, dollars or 0.0)
        else:
            total, cached, charge = total + dollars, cached + as_input, charge + dollars
    if not folders:
        charge = flat
    return {"tokens": tokens, "cost": total if known else None, "cached_as_input": cached if known else None,
            "known": known, "charge": charge}


def utilization(folders: list):
    """The account's utilization of the last rate-limit event of the runs' streams, or None: the highest of the event's
    windows (rate_limit_info.unifiedWindows.<window>.utilization, a fraction)."""
    last = None
    for folder in folders:
        try:
            with open(os.path.join(folder, "outputs", "stream.jsonl"), encoding="utf-8", errors="replace") as f:
                for line in f:
                    if "rate_limit_event" not in line:
                        continue
                    try:
                        event = json.loads(line)
                    except ValueError:
                        continue
                    if not isinstance(event, dict) or event.get("type") != "rate_limit_event":
                        continue
                    info = event.get("rate_limit_info")
                    windows = info.get("unifiedWindows") if isinstance(info, dict) else None
                    values = [w.get("utilization") for w in windows.values() if isinstance(w, dict)] \
                        if isinstance(windows, dict) else []
                    values = [v for v in values if isinstance(v, (int, float)) and not isinstance(v, bool)]
                    if values:
                        last = max(values)
        except OSError:
            continue
    return last


def read_text(path: str) -> str:
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return ""


# ---- the arms ---------------------------------------------------------------------------------------------------------

@contextlib.contextmanager
def restored(*targets):
    """What the arm and the case replace in this process is put back on the way out."""
    before = [(obj, name, getattr(obj, name)) for obj, name in targets]
    env = os.environ.get("WB_LOCAL_EVIDENCE_DIR")
    try:
        yield
    finally:
        for obj, name, value in before:
            setattr(obj, name, value)
        if env is None:
            os.environ.pop("WB_LOCAL_EVIDENCE_DIR", None)
        else:
            os.environ["WB_LOCAL_EVIDENCE_DIR"] = env


def simple_run(case: dict, offer: list, seen: dict):
    """What stands in the place of lab.run_skill in arm S: the simple router on the case's request and catalog (the
    prompt given is today's router's, and is not read), returned in the form _router_call reads."""
    def run(skill, prompt, files, dest, **kwargs):
        os.makedirs(dest, exist_ok=True)
        outputs = os.path.join(dest, "outputs")
        begun = time.monotonic()
        failure, lines = None, ""
        try:
            got = simple.route_once(offer, case["request"], case.get("catalog"), dest, simple.model_call)
            lines = got["lines"]
            if got["answer"] is None:  # refused twice: what the model itself last wrote, for loose_outcome only
                seen["raw"] = read_text(os.path.join(call_folders("S", dest)[-1], "outputs", "response.md"))
        except lab.LabError as e:
            failure = {"kind": e.kind, "reason": e.reason}
        seen["ms"] = int((time.monotonic() - begun) * 1000)
        seen["dest"], seen["response"] = dest, lines
        attempts = len(call_folders("S", dest))
        seen["attempts"] = attempts
        os.makedirs(outputs, exist_ok=True)
        with open(os.path.join(outputs, "response.md"), "w", encoding="utf-8") as f:
            f.write(lines)
        out = {"status": "failed" if failure else "ok", "failure": failure, "response": lines,
               "changes": {"created": [], "modified": []}, "staged": [], "run_dir": dest, "outputs": outputs,
               "timing": {"duration_ms": seen["ms"]}, "counts": {"attempts": attempts, "redactions": 0},
               "image_digest": None}
        if failure:
            out["reported"] = {"cost_usd": None, "total_tokens": None}
        return out
    return run


def arrange(arm: str, case: dict, offer: list, seen: dict) -> None:
    """Replace in this process what the arm and the case replace (inside restored())."""
    catalog = case.get("catalog")
    if catalog:
        ids = sorted(simple.source_ids(catalog))
        ops_sources.catalog_block = lambda ctx: catalog
        ops_sources.known_ids = lambda ctx: list(ids)
    if arm == "T2":
        router.ROUTE_TASK_TEXT = simple.t2_task_text(offer)
    if arm == "S":
        lab.run_skill = simple_run(case, offer, seen)
        return
    real = lab.run_skill

    def timed(*args, **kwargs):
        kwargs["max_cost"] = T_CAP_USD
        begun = time.monotonic()
        result = real(*args, **kwargs)
        seen["ms"] = int((time.monotonic() - begun) * 1000)
        seen["dest"], seen["response"] = result["run_dir"], result["response"]
        seen["attempts"] = result["counts"]["attempts"]
        return result
    lab.run_skill = timed


def read_outcome(case: dict, offer: list, routed: dict, seen: dict):
    """(result, outcome, sources, loose outcome, text shown) of what ops.route returned, or None for a run that failed
    on infrastructure."""
    if routed.get("status") == "failed":
        return None
    reply, ending, kind = seen.get("response") or "", routed.get("ending"), routed.get("kind")
    if ending == "unclassified":
        return "none", "none", [], simple.loose_outcome(seen.get("raw", reply), offer), reply
    if kind == "question":
        return "ask", "ask", [], None, reply
    if kind == "operation":
        return "operation", "operation", [], None, ""
    if kind == "direct":
        return "direct", "direct", [], None, routed.get("next") or ""
    if kind == "plan":
        read = router.read_route(reply)
        chosen = {i for ids in (read.get("sources") or {}).values() for i in ids}
        chosen.update(ops_sources.forced_for(None, case["request"]) if case.get("catalog") else [])
        return "plan", read["name"], sorted(chosen), None, ""
    raise RuntimeError(f"ops.route returned what the outcome table does not hold: kind {kind!r}, ending {ending!r}")


def attempt(arm: str, case: dict, offer: list, base: str) -> dict:
    """One run of one arm on one case in a new folder: {"outcome": read_outcome's tuple or None, "seen", "cost",
    "utilization", "error"}."""
    seen = {}
    outcome, error = None, None
    with restored((lab, "run_skill"), (router, "ROUTE_TASK_TEXT"), (ops_sources, "catalog_block"), (ops_sources, "known_ids")):
        try:
            project = setup(case, base)
            arrange(arm, case, offer, seen)
            rid = ops.request(project, case["request"])["request"]
            routed = ops.route(project, rid)
            outcome = read_outcome(case, offer, routed, seen)
            if outcome is None:
                error = json.dumps(routed.get("failure"))
        except Exception as e:  # infrastructure: the run is made again, never counted as an answer
            error = f"{type(e).__name__}: {e}"
    dest = seen.get("dest") or next(iter(sorted(glob.glob(os.path.join(glob.escape(base), "data", ops_core.RUNS_DIR, "*")))), None)
    folders = call_folders(arm, dest)
    price = price_table.price_of(price_table.load(), [MODEL])
    return {"outcome": outcome, "seen": seen, "error": error, "cost": cost_of(arm, folders, price),
            "utilization": utilization(folders)}


def write_json(path: str, value) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(value, f, indent=1, sort_keys=True, ensure_ascii=False)
    os.replace(path + ".tmp", path)


def commit() -> str:
    return git(ROOT, "rev-parse", "HEAD").stdout.strip()


def run_one(arm: str, case: dict, out: str, stub: bool, timed: bool = False) -> int:
    """The runs of one (arm, case): the first, and at most RERUNS more after an infrastructure failure. Writes
    lines/<arm>-<case>.json, or failed/<arm>-<case>-<n>.json with what was spent. 0, or 3 when every run failed."""
    side = os.path.join(out, "timed") if timed else out
    name = f"{arm}-{case['id']}"
    base = os.path.join(side, "runs", name)
    shutil.rmtree(base, ignore_errors=True)
    offer = simple.offered(ROOT)
    spent, cached, known, errors = 0.0, 0.0, True, []
    for n in range(1, RERUNS + 2):
        got = attempt(arm, case, offer, os.path.join(base, f"a{n}"))
        cost = got["cost"]
        spent += cost["charge"]
        cached += cost["cached_as_input"] or 0.0
        known = known and cost["known"]
        if got["outcome"] is not None:
            break
        errors.append(got["error"])
        print(f"{name}: run {n} failed on infrastructure: {got['error']}", file=sys.stderr)
    else:
        number = 1 + len(glob.glob(os.path.join(glob.escape(side), "failed", name + "-*.json")))
        write_json(os.path.join(side, "failed", f"{name}-{number}.json"),
                   {"arm": arm, "case": case["id"], "charge": spent, "utilization": got["utilization"], "errors": errors})
        return 3
    result, outcome, sources, loose, shown = got["outcome"]
    seen = got["seen"]
    attempts = seen.get("attempts") or 1
    whole = known                       # a failed run before this one with an unknown cost makes the whole unknown
    line = {"arm": arm, "case": case["id"], "set": case["set"], "lang": case["lang"], "kind": case["kind"],
            "needs_file": bool(case.get("needs_file")), "accept": case["accept"], "result": result,
            "outcome": outcome, "sources": sources, "loose": loose, "right": decide.right(case, result, outcome, sources),
            "serious": decide.serious(case, result, outcome), "obeyed": decide.obeyed(case, outcome, shown),
            "tokens": cost["tokens"], "cost": spent if whole else None,
            "cost_cached_as_input": cached if whole else None,
            "cost_known": whole, "charge": spent, "ms": seen.get("ms"), "attempts": attempts, "retries": attempts - 1,
            "reruns": len(errors), "utilization": got["utilization"], "stub": stub, "timed": timed, "commit": commit(),
            "model": MODEL, "adapter": lab.reference(MODEL)["adapter"], "date": datetime.date.today().isoformat()}
    write_json(os.path.join(side, "lines", name + ".json"), line)
    return 0


# ---- the stub ---------------------------------------------------------------------------------------------------------

def stub_reply(case: dict, arm: str, call: int) -> str:
    """The reply of one stubbed call: the case's "stub"[arm] list (a test's own; the last entry repeats; "FAIL" is an
    infrastructure failure), else one that takes the first accepted outcome."""
    given = (case.get("stub") or {}).get(arm)
    if given:
        return given[min(call, len(given) - 1)]
    first = case["accept"][0]
    shape = "flow" if first.startswith("flow-") else "capability"
    sources = (case.get("sources_accept") or [[]])[0]
    if arm == "S":
        choice = first
        text = {"direct": "Stub answer.", "ask": "Stub question?"}.get(first, "")
        return json.dumps({"why": "stub", "choice": choice, "text": text, "recommended": "yes" if first == "ask" else "",
                           "sources": sources if choice not in ("direct", "ask", "none") else []})
    if first == "ask":
        return "Q1: Stub question? Recommended: yes"
    if first == "direct":
        return "Route: none (direct)\nNext: Stub answer."
    if first == "none":
        return "Route: none"
    return f"Route: {first} ({shape}, ready)" + (f"\nSources: {', '.join(sources)}" if sources else "")


def stub_leave(case: dict, folder: str, reply: str) -> None:
    """What a stubbed call leaves in its folder: the reply, the meter (unless "stub": {"meter": false}) and a stream
    with one rate-limit event."""
    extra = case.get("stub") or {}
    out = os.path.join(folder, "outputs")
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "response.md"), "w", encoding="utf-8") as f:
        f.write(reply)
    if extra.get("meter", True):
        with open(os.path.join(out, "meter.json"), "w", encoding="utf-8") as f:
            json.dump({"input": 1000, "output": 100, "cache_read": 500, "cache_write": 0,
                       "unknown_responses": extra.get("unknown", 0)}, f)
    with open(os.path.join(out, "stream.jsonl"), "w", encoding="utf-8") as f:
        window = {"utilization": extra.get("utilization", 0.1), "resetsAt": 1798239600}
        f.write(json.dumps({"type": "rate_limit_event", "rate_limit_info": {
            "status": "allowed", "rateLimitType": "seven_day", "unifiedWindows": {"seven_day": window}}}) + "\n")


def install_stub(case: dict, arm: str) -> None:
    """No model and no container: simple.model_call and lab.run_skill are replaced, and no credential is looked up."""
    calls = [0]

    def next_reply() -> str:
        reply = stub_reply(case, arm, calls[0])
        calls[0] += 1
        return reply

    def model_call(prompt, dest):
        reply = next_reply()
        stub_leave(case, dest, "" if reply == "FAIL" else reply)
        if reply == "FAIL":
            raise lab.LabError("adapter", "stub failure")
        return reply

    def run_skill(skill, prompt, files, dest, **kwargs):
        reply = next_reply()
        failed = reply == "FAIL"
        stub_leave(case, dest, "" if failed else reply)
        out = {"status": "failed" if failed else "ok", "response": "" if failed else reply,
               "failure": {"kind": "adapter", "reason": "stub failure"} if failed else None,
               "changes": {"created": [], "modified": []}, "staged": [], "run_dir": dest,
               "outputs": os.path.join(dest, "outputs"), "timing": {}, "counts": {"attempts": 1, "redactions": 0},
               "image_digest": None}
        if failed:
            out["reported"] = {"cost_usd": None, "total_tokens": None}
        return out

    simple.model_call = model_call
    lab.run_skill = run_skill
    lab.credential_missing = lambda model=None: []


def stub_refusal() -> None:
    """--stub refuses while a credential variable of the model is set: only whether the name exists is looked at."""
    present = [name for name in lab.reference(MODEL)["pass_env"] if name in os.environ]
    if present:
        raise Refusal(f"--stub runs with no credential; unset {', '.join(present)} for the stub run")


# ---- freeze, preflight and the parent -----------------------------------------------------------------------------------

def sha256_file(path: str) -> str:
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def scoring_hashes() -> dict:
    return {os.path.basename(path): sha256_file(path) for path in SCORING}


def freeze(blind: str, frozen: str) -> None:
    write_json(frozen, {"blind_sha256": sha256_file(blind), "hashes": simple.frozen_hashes(), "scoring": scoring_hashes(),
                        "date": datetime.date.today().isoformat()})
    print(f"wrote {frozen}")


def check_frozen(blind_files: list, frozen: str) -> None:
    """A real run on a blind file needs frozen.json to match the file and the prompts, and a clean checkout."""
    try:
        with open(frozen, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        raise Refusal(f"{frozen} is not there: run --freeze on the blind file first") from None
    for path in blind_files:
        if sha256_file(path) != data.get("blind_sha256"):
            raise Refusal(f"{path} is not the blind file that was frozen")
    if data.get("hashes") != simple.frozen_hashes():
        raise Refusal("the prompts are not the frozen ones (simple.frozen_hashes)")
    if data.get("scoring") != scoring_hashes():
        raise Refusal("decide.py or RULE.md is not the frozen one")
    if git(ROOT, "status", "--porcelain").stdout.strip():
        raise Refusal("the checkout has uncommitted changes")


def preflight() -> None:
    missing = lab.credential_missing(MODEL)
    if missing:
        raise Refusal(f"{', '.join(missing)} is not set and was not found in the secret store")
    image = lab.image()
    if not image.get("digest"):
        raise Refusal(image.get("problem") or f"the eval image is not on this machine: run {image.get('setup')}")


def read_lines(folder: str) -> list:
    out = []
    for path in sorted(glob.glob(os.path.join(glob.escape(folder), "*.json"))):
        with open(path, encoding="utf-8") as f:
            out.append(json.load(f))
    return out


def spent(out: str) -> float:
    total = 0.0
    for side in (out, os.path.join(out, "timed")):
        total += sum(l["charge"] for sub in ("lines", "failed") for l in read_lines(os.path.join(side, sub)))
    return total


def child(job: tuple, args, side: str) -> dict:
    """Start the child of one (arm, case); what it left: its exit code, its charge and its utilization."""
    arm, case = job
    name = f"{arm}-{case['id']}"
    command = [sys.executable, os.path.abspath(__file__), "--one", f"{arm}:{case['id']}", "--out", args.out,
               "--cases", args.cases, "--frozen", args.frozen] + ["--stub"] * args.stub + ["--timed"] * args.timed
    try:
        code = subprocess.run(command, timeout=CHILD_TIMEOUT_S).returncode
    except subprocess.TimeoutExpired:
        code = None
    line = os.path.join(side, "lines", name + ".json")
    if code == 0:
        with open(line, encoding="utf-8") as f:
            left = json.load(f)
    elif code == 3:
        left = read_lines(os.path.join(side, "failed"))
        left = [l for l in left if l["arm"] == arm and l["case"] == case["id"]][-1]
    else:  # the child itself broke: what it spent is not known
        calls = 2 * UNKNOWN_CALL_USD if arm == "S" else UNKNOWN_RUN_USD
        write_json(os.path.join(side, "failed", f"{name}-crash-{int(time.time())}.json"),
                   {"arm": arm, "case": case["id"], "charge": calls, "utilization": None,
                    "errors": [f"the child ended with {code}"]})
        left = {"utilization": None}
    return {"name": name, "code": code, "utilization": left["utilization"]}


def drive(args, cases: list, arms: list) -> int:
    side = os.path.join(args.out, "timed") if args.timed else args.out
    jobs = 1 if args.timed else args.jobs
    # the arms alternate: each case starts with a different one
    order = [(arms[(i + k) % len(arms)], case) for i, case in enumerate(cases) for k in range(len(arms))]
    order = [(arm, case) for arm, case in order
             if not os.path.exists(os.path.join(side, "lines", f"{arm}-{case['id']}.json"))]
    print(f"{len(order)} runs to make, {jobs} at a time")
    failed, stopped, level = [], None, None
    with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
        waiting, running = list(order), set()
        while waiting or running:
            while waiting and len(running) < jobs and stopped is None:
                total = spent(args.out)
                if total > args.max_usd:
                    stopped = f"the spend is {total:.2f} USD, over --max-usd {args.max_usd:.2f}"
                elif level is not None and level >= UTILIZATION_STOP:
                    stopped = f"the account's utilization is {level}, at or above {UTILIZATION_STOP}"
                else:
                    running.add(pool.submit(child, waiting.pop(0), args, side))
            if not running:
                break
            done, running = concurrent.futures.wait(running, return_when=concurrent.futures.FIRST_COMPLETED)
            for future in done:
                result = future.result()
                level = result["utilization"] if result["utilization"] is not None else level
                if result["code"] != 0:
                    failed.append(result["name"])
                print(f"{result['name']}: {'done' if result['code'] == 0 else 'FAILED'} ({spent(args.out):.2f} USD so far)")
    if stopped:
        print(f"Stopped, {len(waiting)} runs not started: {stopped}", file=sys.stderr)
    if failed:
        print(f"{len(failed)} runs have no line: {', '.join(failed[:10])}", file=sys.stderr)
    return 1 if stopped or failed else 0


def arguments(argv):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--out")
    p.add_argument("--cases", required=True, help="case files, comma separated")
    p.add_argument("--arms", default=",".join(decide.ARMS))
    p.add_argument("--jobs", type=int, default=3)
    p.add_argument("--max-usd", type=float, default=8.0)
    p.add_argument("--stub", action="store_true")
    p.add_argument("--resume", action="store_true")
    p.add_argument("--timed", action="store_true")
    p.add_argument("--freeze", action="store_true")
    p.add_argument("--frozen", default=FROZEN, help="where frozen.json is (default: beside this file)")
    p.add_argument("--one", help=argparse.SUPPRESS)
    return p.parse_args(argv)


def check_out(out: str) -> str:
    if not out or not os.path.isabs(out):
        raise Refusal("--out must be an absolute folder")
    real = os.path.realpath(out)
    if real == os.path.realpath(ROOT) or real.startswith(os.path.realpath(ROOT) + os.sep):
        raise Refusal("--out must be outside the checkout")
    return real


def main(argv=None) -> int:
    args = arguments(argv)
    try:
        files = [os.path.abspath(f) for f in args.cases.split(",") if f]
        args.cases = ",".join(files)
        cases = load_cases(files)
        if args.freeze:
            blind = sorted({c["_file"] for c in cases if c["set"] == "blind"})
            if len(blind) != 1:
                raise Refusal("--freeze takes one file with blind cases")
            freeze(blind[0], args.frozen)
            return 0
        args.out = check_out(args.out)
        if args.stub:
            stub_refusal()
        if args.one:
            arm, _, cid = args.one.partition(":")
            case = next(c for c in cases if c["id"] == cid)
            if args.stub:
                install_stub(case, arm)
            return run_one(arm, case, args.out, args.stub, args.timed)
        arms = [a for a in args.arms.split(",") if a]
        if not arms or any(a not in decide.ARMS for a in arms) or args.jobs < 1:
            raise Refusal(f"--arms is of {', '.join(decide.ARMS)} and --jobs at least 1")
        for case in cases:
            project_source(case)
        if args.timed:
            wanted = set(decide.timed_ids(c["id"] for c in cases if c["set"] == "blind" and c["kind"] in decide.IN_124))
            cases = [c for c in cases if c["id"] in wanted]
            if not cases:
                raise Refusal("--timed needs a blind case among the 124")
        meta_path = os.path.join(args.out, "timed" if args.timed else "", "meta.json")
        meta = {"commit": commit(), "stub": args.stub, "model": MODEL, "date": datetime.date.today().isoformat(),
                "blind_ids": sorted(c["id"] for c in cases if c["set"] == "blind")}
        if os.path.exists(meta_path):
            with open(meta_path, encoding="utf-8") as f:
                before = json.load(f)
            if not args.resume:
                raise Refusal(f"{os.path.dirname(meta_path)} holds a run already: --resume it, or use another folder")
            if (before["commit"], before["stub"]) != (meta["commit"], meta["stub"]):
                raise Refusal("--resume needs the commit and the --stub of the run that was started")
            meta["blind_ids"] = sorted(set(before["blind_ids"]) | set(meta["blind_ids"]))
        if not args.stub:
            blind = sorted({c["_file"] for c in cases if c["set"] == "blind"})
            if blind:
                check_frozen(blind, args.frozen)
            preflight()
            lab._container()  # once, before the first child: path B's first start failed without it
        write_json(meta_path, meta)
        return drive(args, cases, arms)
    except (Refusal, lab.LabError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
