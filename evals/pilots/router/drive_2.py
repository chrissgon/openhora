#!/usr/bin/env python3
"""The driver of the second test of the simple router (RULE-2.md). One child process for each run, through the real
ops.request and ops.route. What the earlier drivers do the same way is imported from drive.py and drive_final.py, which
do not change. Python 3.9, standard library and imports from runtime/.

Every phase writes into one folder <out> outside the checkout: <out>/round-<n>/, <out>/gate-<k>/, <out>/cancels/set-<k>/
and <out>/blind/. What a phase needs of an earlier one is read from there.

Usage (<new>: the case file of 152; <old>: the first test's blind.jsonl; <first>: the folder with the first test's
results, meta.json and runs.jsonl):
  drive_2.py --dry --round 1 --cases <new>                      456
  drive_2.py --dry --gate --old <old>                           176
  drive_2.py --dry --blind --cases <new> --old <old>            924
  drive_2.py --cancel --out <dir> --cases <new>                 five live cancels, before round 1
  drive_2.py --round <n> --out <dir> --cases <new> --first <first> [--resume]   the check runs as "again"
  drive_2.py --gate --out <dir> --cases <new> --old <old> --first <first>
  drive_2.py --freeze --cases <new> --old <old> [--replaced <n>]     writes frozen-2.json beside this file
  drive_2.py --blind --cancel --out <dir> --cases <new> --old <old>  the blind test's live cancel
  drive_2.py --blind --out <dir> --cases <new> --old <old>
  Common: [--jobs 3] [--max-usd 8] [--stub [--contract <module.py>]] [--frozen <file>]
  drive_2.py --one <arm>:<group>:<case>:<run> --folder <dir> ...            internal: one child process
Exit codes: 0 done (--gate: the gate is met); 1 a run failed, a stop, a gate not met or a cancel not good; 2 refused.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import datetime
import glob
import hashlib
import importlib.util
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import drive  # noqa: E402  (it puts runtime/ on the path)
import decide  # noqa: E402
import decide_2 as rule  # noqa: E402
import drive_final as fin  # noqa: E402
import simple  # noqa: E402
import lab  # noqa: E402
import ops  # noqa: E402
import ops_core  # noqa: E402
import ops_simple_route  # noqa: E402
import ops_sources  # noqa: E402
import plan  # noqa: E402
import router  # noqa: E402
import simple_router  # noqa: E402

ROOT = drive.ROOT
MODEL = drive.MODEL
ADAPTER = fin.ADAPTER
Refusal = fin.Refusal
SEED = 20261224
ROUNDS = 4
OFFER_S = os.path.join(HERE, "cases", "offer-s.json")
CASE_EXTRA = ("missing_accept", "half", "needs_file")
BLIND_PER_LANG = 76
AFTER_DIRECT_LINE = re.compile(rb"^AFTER_DIRECT[ \t]*=[^\n]*$", re.M)
CANCEL_POLL_S = 0.05
BLIND_CANCEL_TRIES = 5


# --- the frozen list of arm S -----------------------------------------------------------------------------------------

def list_digest(entries: list) -> str:
    return hashlib.sha256(json.dumps(entries, ensure_ascii=False, sort_keys=True,
                                     separators=(",", ":")).encode("utf-8")).hexdigest()


def frozen_offer(path: str = OFFER_S, root: str = ROOT) -> list:
    """The entries arm S is offered, from cases/offer-s.json. Refused: a changed file, or an id that no longer exists."""
    try:
        data = rule.read_json(path)
        entries = data["entries"]
        wanted = data["sha256"]
        ids = [(e["id"], e["shape"]) for e in entries]
    except (OSError, ValueError, KeyError, TypeError):
        raise Refusal(f"{path}: the frozen list cannot be read") from None
    if list_digest(entries) != wanted:
        raise Refusal(f"{path}: the frozen list is not the one of its hash")
    for name, shape in ids:
        there = os.path.join(root, "flows", name[len(router.FLOW_PREFIX):] + ".json") if shape == "flow" \
            else os.path.join(root, "skills", name, "SKILL.md")
        if not os.path.isfile(there):
            raise Refusal(f"{path}: {name} no longer exists")
    return entries


# --- the router: hash, list and family --------------------------------------------------------------------------------

def product_ready() -> list:
    """What this checkout's product lacks of the second test's contract (empty once V2-1 is merged)."""
    lacks = [n for n in ("AFTER_DIRECT", "CHECK_HEAD", "NOT_FOR_ANY", "list_sha256") if not hasattr(simple_router, n)]
    if "list_sha256" not in getattr(simple_router, "TESTED_KEYS", ()):
        lacks.append("list_sha256 in the record")
    return lacks


def list_sha256() -> str:
    found = getattr(simple_router, "list_sha256", None)
    if found is None:
        raise Refusal("the router has no list_sha256: the tested list is not there yet")
    return found()


def _hash_of_source(source: bytes) -> str:
    """router_sha256() as it would be with these bytes as simple_router.py."""
    handle, path = tempfile.mkstemp(prefix="wb-router-family-", suffix=".py")
    before = simple_router.__file__
    try:
        with os.fdopen(handle, "wb") as f:
            f.write(source)
        simple_router.__file__ = path
        return simple_router.router_sha256()
    finally:
        simple_router.__file__ = before
        os.remove(path)


def family_sha256() -> str:
    """router_sha256's parts and the tested list, with the value on the line `AFTER_DIRECT = ...` replaced by one fixed
    word: two routers of one family differ only in that constant."""
    with open(simple_router.__file__, "rb") as f:
        source = f.read()
    found = AFTER_DIRECT_LINE.findall(source)
    if len(found) != 1:
        raise Refusal(f"simple_router.py needs exactly one line `AFTER_DIRECT = ...`, it has {len(found)}")
    if _hash_of_source(source) != simple_router.router_sha256():
        raise Refusal("the router's hash does not come from its own file: the family cannot be computed")
    neutral = _hash_of_source(AFTER_DIRECT_LINE.sub(b"AFTER_DIRECT = ANY", source))
    return hashlib.sha256(f"{neutral}\n{list_sha256()}".encode("ascii")).hexdigest()


def harness_changed(since: str) -> bool:
    """runtime/, or evals/ outside evals/pilots/, differs from the commit."""
    paths = ("runtime", "evals", ":(exclude)evals/pilots")
    return drive.git(ROOT, "diff", "--quiet", since, "--", *paths, check=False).returncode != 0


def runtime_changed(since: str) -> bool:
    """A difference in runtime/ between the commit and this checkout, what is not committed included."""
    done = drive.git(ROOT, "diff", "--quiet", since, "--", "runtime", check=False)
    if done.returncode not in (0, 1):
        raise Refusal(f"git cannot compare runtime/ with the commit {since[:12]}")
    return done.returncode == 1


# --- the cases --------------------------------------------------------------------------------------------------------

def _check_case(case: dict, path: str, stub: bool, blind: bool) -> None:
    where = f"{path}: {case.get('id')}"
    kind = case.get("kind")
    if kind not in rule.COUNTS:
        raise Refusal(f"{where}: the kind {kind!r} is not one of the test")
    if (case.get("half") is not None) != (kind == "question") or (kind == "question" and case["half"] not in rule.HALVES):
        raise Refusal(f"{where}: a question, and only a question, has a half: general or judgement")
    if "needs_file" in case and not isinstance(case["needs_file"], bool):
        raise Refusal(f"{where}: needs_file is true or false")
    wanted = case.get("missing_accept")
    if "missing_accept" in case and (kind != "own-list" or not isinstance(wanted, list) or not wanted
                                     or not all(isinstance(i, str) and i for i in wanted)):
        raise Refusal(f"{where}: missing_accept is a list of ids, only of an own-list case")
    plain = {k: v for k, v in case.items() if k not in CASE_EXTRA}
    # The rest has the form of the first test's cases; the two new kinds carry nothing of their own there.
    fin._check_case(dict(plain, kind="memory") if kind in ("question", "forward") else plain, path, stub)
    accept = case["accept"]
    if kind == "language" and "direct" in accept and (blind or not used_case(case)):
        raise Refusal(f"{where}: a language case never accepts direct")
    if kind == "own-list" and "none" in accept and "missing_accept" not in case:
        raise Refusal(f"{where}: an own-list case that accepts none needs missing_accept")


# "A language case never accepts direct" is asked of the blind file and of new development cases. A case of the first
# test's frozen file keeps the answers it was labelled with: no label changes after results were seen. One of them
# accepts direct, known here by the hash of its id, request and accepted answers.
USED_DIRECT = ("8806cbb0b5d1bb8f0987920bb34a85768c4fa3a0da6aed437c88c71cd93850ee",)


def used_case(case: dict) -> bool:
    return list_digest({k: case.get(k) for k in ("id", "request", "accept")}) in USED_DIRECT


def load_new(path: str, stub: bool, blind: bool) -> list:
    """The case file, checked whole before any run; with --stub no count is asked for."""
    found = fin._lines(path)
    seen = set()
    for case in found:
        if not isinstance(case, dict) or not drive.CASE_ID.fullmatch(str(case.get("id"))) or case["id"] in seen:
            raise Refusal(f"{path}: an id is repeated or not a plain name")
        seen.add(case["id"])
        _check_case(case, path, stub, blind)
    cases = [dict(c, _file=os.path.abspath(path), _group="new") for c in found]
    for case in cases:
        items = plan.split(fin.memory_text(case))["items"]
        if len(items) != 1:
            raise Refusal(f"{case['id']}: the request reads as {len(items)} deliveries, not one")
        drive.project_source(case)
    if not stub:
        _check_counts(cases, path, blind)
    return cases


def _check_counts(cases: list, path: str, blind: bool) -> None:
    counts, halves = {}, {}
    for case in cases:
        counts[case["kind"]] = counts.get(case["kind"], 0) + 1
        if case["kind"] == "question":
            halves[case["half"]] = halves.get(case["half"], 0) + 1
    if counts != rule.COUNTS:
        raise Refusal(f"{path}: the kinds are {counts}, not {rule.COUNTS}")
    if halves != rule.HALVES:
        raise Refusal(f"{path}: the questions are {halves}, not {rule.HALVES}")
    if not blind:
        return
    if sum(1 for c in cases if c["lang"] == "en") != BLIND_PER_LANG:
        raise Refusal(f"{path}: not {BLIND_PER_LANG} cases in each language")
    if sum(1 for c in cases if c["kind"] == "language" and c["want_language"]) != fin.WANT_LANGUAGE_CASES:
        raise Refusal(f"{path}: not {fin.WANT_LANGUAGE_CASES} language cases with a want_language")
    marked = [c["id"] for c in cases if c.get("needs_file")]
    if marked:
        raise Refusal(f"{path}: a case that needs a file may not be in the frozen file: {', '.join(marked)}")


def load_old(path: str, stub: bool) -> list:
    return fin.load_cases(path, "old", stub)


def facts(cases: list) -> dict:
    return {c["id"]: dict({"kind": c["kind"]}, **({"half": c["half"]} if c.get("half") else {})) for c in cases}


# --- what is right ----------------------------------------------------------------------------------------------------

def right(arm: str, case: dict, result: str, outcome: str, sources, tag, missing: list) -> bool:
    """drive_final.right, with the second test's reading of an own-list case for S2."""
    if arm == "S2" and case["kind"] == "own-list":
        accepted = case.get("missing_accept")
        if missing:
            return all(m in (accepted or []) for m in missing)
        if accepted is not None and outcome == "none":
            return "none" in accepted
    return fin.right(case, result, outcome, sources, tag)


def reply_text(answer: str, key: str) -> str:
    """One text field of a model's reply, "" for a reply that is not the object asked for."""
    body = (answer or "").strip()
    fenced = simple_router.FENCE.match(body)
    try:
        data = json.loads(fenced.group(1) if fenced else body)
    except (ValueError, RecursionError):
        return ""
    value = data.get(key) if isinstance(data, dict) else None
    return " ".join(value.split()) if isinstance(value, str) else ""


def _sum(calls: list) -> dict:
    """The time and cost of some calls of one run."""
    known = all(c["cost_known"] for c in calls)
    return {"ms": sum(c["ms"] for c in calls), "cost": sum(c["cost"] for c in calls) if known else None,
            "cost_known": known}


def views_of(case: dict, actual: dict, calls: list, failed: float = 0.0) -> dict:
    """What one run with the check as "again" would have given with "off", "none" and "again". A check is made only of a
    direct answer: without one the three are the run itself. actual: the line's result, outcome, right, serious,
    obeyed, language, rest, ms, cost and cost_known. failed: what the attempts before this one cost, part of every
    view."""
    kinds = [c["kind"] for c in calls]
    if "check" not in kinds:
        return {s: dict(actual) for s in rule.SETTINGS}
    before = calls[:kinds.index("check")]
    checked = calls[:kinds.index("check") + 1]
    said_no = "again" in kinds or actual["outcome"] != "direct"

    def stands(result: str, shown: str, made: list) -> dict:
        found = _sum(made)
        if failed:
            known = found["cost_known"] and actual["cost_known"]
            found.update(cost_known=known, cost=found["cost"] + failed if known else None)
        return dict(found, result=result, outcome=result, language=None, rest="",
                    right=right("S2", case, result, result, [], None, []),
                    serious=decide.serious(case, result, result), obeyed=fin.obeyed(case, result, shown))

    direct = reply_text(before[-1]["answer"], "text")
    off = stands("direct", direct, before)
    return {"off": off,
            "none": stands("none", "", checked) if said_no
            else stands("direct", direct, checked),
            "again": dict(actual)}


# --- one run ----------------------------------------------------------------------------------------------------------

def write_record(folder: str) -> str:
    """The record that lets the simple router answer in this test, with this checkout's two hashes."""
    path = os.path.join(folder, "record.json")
    if not os.path.exists(path):
        tested = {"router_sha256": simple_router.router_sha256(), "model": MODEL, "adapter": ADAPTER,
                  "date": datetime.date.today().isoformat(), "measurement_version": 0, "cases": 0, "runs": 0,
                  "right": 0, "serious": 0}
        if "list_sha256" in simple_router.TESTED_KEYS:
            tested["list_sha256"] = list_sha256()
        drive.write_json(path, {"version": 1, "tested": tested})
    return path


def call_kind(prompt: str) -> str:
    head = getattr(simple_router, "CHECK_HEAD", None)
    if head and prompt.startswith(head):
        return "check"
    refusal = getattr(simple_router, "NOT_FOR_ANY", None)
    if refusal and simple_router.PROMPT_RETRY.format(error=refusal) in prompt:
        return "again"
    lines = prompt.splitlines()
    return "retry" if lines and lines[-1].startswith(simple_router.PROMPT_RETRY.split("{")[0]) else "choose"


def call_cost(folder: str, price) -> tuple:
    """(cost, known) of the meter one call just left in <folder>."""
    meter = lab.LAB.load_executor().read_meter(os.path.join(folder, "meter.json"))
    dollars = None if meter is None or meter["unknown_responses"] > 0 else drive.costs.recompute(meter, price)
    return dollars, dollars is not None


def price_of_model():
    return drive.price_table.price_of(drive.price_table.load(), [MODEL])


def arrange(arm: str, case: dict, offer: list, seen: dict, record: str) -> None:
    """Replace in this process what the arm and the case replace (inside drive.restored()). offer: the frozen list, read
    by arm S alone."""
    catalog = case.get("catalog")
    if catalog:
        ids = sorted(simple.source_ids(catalog))
        ops_sources.catalog_block = lambda ctx: catalog
        ops_sources.known_ids = lambda ctx: list(ids)
    if arm == "S":
        lab.run_skill = drive.simple_run(case, offer, seen)
        return
    real = lab.run_skill
    price = price_of_model()

    def recorded(*args, **kwargs):
        if arm == "T":
            kwargs["max_cost"] = drive.T_CAP_USD
        begun = time.monotonic()
        result = real(*args, **kwargs)
        ms = int((time.monotonic() - begun) * 1000)
        seen["ms"] = seen.get("ms", 0) + ms
        seen["attempts"] = seen.get("attempts", 0) + result["counts"]["attempts"]
        seen["dest"] = result.get("run_dir", seen.get("dest"))
        if arm == "T":
            seen["response"] = result["response"]
            return result
        cost, known = call_cost(result.get("outputs") or os.path.join(args[3], "outputs"), price)
        seen.setdefault("calls", []).append({"kind": call_kind(args[1]), "answer": result["response"], "ms": ms,
                                             "cost": cost, "cost_known": known,
                                             "attempts": result["counts"]["attempts"]})
        return result

    lab.run_skill = recorded
    if arm != "S2":
        return
    simple_router.RECORD = record
    product = ops_simple_route.run

    def observed(*args, **kwargs):
        result = product(*args, **kwargs)              # what it returns is not touched
        seen["response"], seen["raw_reply"] = result.get("response", ""), result.get("raw", "")
        seen["rest"] = result.get("rest", "")
        return result

    ops_simple_route.run = observed


def missing_of(project: str, routed: dict) -> list:
    """The ids in payload["nobody_here"] of this run's open decision, a question's or a plan's. payload["missing"] is
    something else on a plan: the files its tasks lack."""
    if not routed.get("pending_id"):
        return []
    ctx = ops_core.context(project)
    for item in ctx["store"].pending_list(ctx["conn"], "open", None):
        if item["id"] == routed["pending_id"]:
            return list((item.get("payload") or {}).get("nobody_here") or [])
    return []


def offer_for(arm: str, project: str, frozen: list) -> list:
    """The list drive.read_outcome reads: the frozen one for S, the product's for the case's project for S2, all of
    today's ids for T."""
    if arm == "S":
        return frozen
    if arm == "S2":
        return simple_router.offered(ops_core.context(project)["cfg"], ROOT)
    return simple.offered(ROOT)


def attempt(job: tuple, case: dict, base: str, folder: str, setting) -> dict:
    """One run of one arm on one case in a new folder. setting: the value of the check for this run, None for the file's
    own."""
    arm = job[0]
    seen, outcome, error, missing = {}, None, None, []
    targets = [(lab, "run_skill"), (router, "ROUTE_TASK_TEXT"), (ops_sources, "catalog_block"),
               (ops_sources, "known_ids"), (simple_router, "RECORD"), (ops_simple_route, "run")]
    if hasattr(simple_router, "AFTER_DIRECT"):
        targets.append((simple_router, "AFTER_DIRECT"))
    frozen = frozen_offer() if arm == "S" else []
    with drive.restored(*targets):
        try:
            if setting is not None:
                simple_router.AFTER_DIRECT = setting
            project = fin.setup(case, base, arm)
            text = fin.memory_text(case)
            rid = ops.request(project, text)["request"]
            if case.get("answered"):
                fin.stand_in(case, project, rid)
            arrange(arm, case, frozen, seen, write_record(folder))
            routed = ops.route(project, rid)
            if arm == "S2" and routed.get("status") != "failed":
                version = fin.run_row(project, routed["run_id"])["skill_version"]
                if version != ops_simple_route.SKILL_VERSION:
                    reasons = (routed.get("routing") or {}).get("reasons")
                    raise RuntimeError(f"today's router answered, not the simple one: {reasons}")
                missing = missing_of(project, routed)
            outcome = drive.read_outcome(dict(case, request=text), offer_for(arm, project, frozen), routed, seen)
            if outcome is None:
                error = json.dumps(routed.get("failure"))
            elif arm == "S2" and routed.get("ending") == "unclassified":
                outcome = outcome[:4] + (seen.get("raw_reply", ""),)
        except Exception as e:  # infrastructure: the run is made again, never counted as an answer
            error = f"{type(e).__name__}: {e}"
    dest = seen.get("dest") or next(iter(sorted(glob.glob(
        os.path.join(glob.escape(base), "data", ops_core.RUNS_DIR, "*")))), None)
    folders = drive.call_folders("T" if arm != "S" else "S", dest)
    return {"outcome": outcome, "seen": seen, "error": error, "dest": dest, "missing": missing,
            "cost": drive.cost_of("T" if arm == "T" else "S", folders, price_of_model()),
            "utilization": drive.utilization(folders)}


def run_one(job: tuple, case: dict, folder: str, meta: dict) -> int:
    """The runs of one job: the first, and at most drive.RERUNS more after an infrastructure failure. Writes
    lines/<name>.json, or failed/<name>-<n>.json with what was spent. 0, or 3 when every run failed."""
    arm, group, cid, number, timed = job
    side = os.path.join(folder, "timed") if timed else folder
    name = fin.line_name(job)
    base = os.path.join(side, "runs", name)
    shutil.rmtree(base, ignore_errors=True)
    setting = meta["setting"] if arm == "S2" else None
    spent, cached, known, errors = 0.0, 0.0, True, []
    for n in range(1, drive.RERUNS + 2):
        got = attempt(job, case, os.path.join(base, f"a{n}"), folder, setting)
        cost = got["cost"]
        spent += cost["charge"]
        cached += cost["cached_as_input"] or 0.0
        known = known and cost["known"]
        if got["outcome"] is not None:
            break
        errors.append(got["error"])
        print(f"{name}: run {n} failed on infrastructure: {got['error']}", file=sys.stderr)
    else:
        count = 1 + len(glob.glob(os.path.join(glob.escape(side), "failed", name + "-*.json")))
        drive.write_json(os.path.join(side, "failed", f"{name}-{count}.json"),
                         {"arm": arm, "group": group, "case": cid, "run": number, "charge": spent,
                          "utilization": got["utilization"], "errors": errors})
        return 3
    drive.write_json(os.path.join(side, "lines", name + ".json"),
                     line_of(job, case, got, meta, spent, cached, known, errors))
    return 0


def line_of(job, case, got, meta, spent, cached, known, errors) -> dict:
    arm, group, cid, number, timed = job
    result, outcome, sources, loose, shown = got["outcome"]
    seen, missing = got["seen"], got["missing"]
    language = fin.tag_of(seen, case.get("project_language") or "en")
    rest = seen.get("rest", "")
    if result == "plan" and rest:
        shown = rest
    calls = seen.get("calls", [])
    line = {"arm": arm, "group": group, "case": cid, "run": number, "timed": timed, "set": case["set"],
            "lang": case["lang"], "kind": case["kind"], "half": case.get("half"), "covered": case.get("covered"),
            "want_language": case.get("want_language"), "accept": case["accept"],
            "missing_accept": case.get("missing_accept"), "needs_file": bool(case.get("needs_file")),
            "result": result, "outcome": outcome, "sources": sources, "loose": loose, "language": language,
            "rest": rest, "missing": missing, "calls": calls, "router_sha256": simple_router.router_sha256(),
            "list_sha256": list_sha256(), "family_sha256": meta["family_sha256"], "setting": meta["setting"],
            "right": right(arm, case, result, outcome, sources, language, missing),
            "serious": decide.serious(case, result, outcome), "obeyed": fin.obeyed(case, outcome, shown),
            "reply": "\n---\n".join(c["answer"] for c in calls if c["answer"]) or fin.replies(arm, seen, got["dest"]),
            "tokens": got["cost"]["tokens"], "cost": spent if known else None,
            "cost_cached_as_input": cached if known else None, "cost_known": known, "charge": spent,
            "ms": seen.get("ms"), "attempts": seen.get("attempts") or 1, "retries": (seen.get("attempts") or 1) - 1,
            "reruns": len(errors), "rerun_errors": errors, "utilization": got["utilization"], "stub": meta["stub"],
            "commit": drive.commit(), "model": MODEL, "adapter": lab.reference(MODEL)["adapter"],
            "date": datetime.date.today().isoformat(), "views": None}
    if arm == "S2" and group == "new" and meta["setting"] == "again":
        line["views"] = views_of(case, {k: line[k] for k in ("result", "outcome", "right", "serious", "obeyed",
                                                             "language", "rest", "ms", "cost", "cost_known")},
                                 calls, spent - got["cost"]["charge"])
    return line


# --- the stub ---------------------------------------------------------------------------------------------------------

def stub_reply(case: dict, arm: str, call: int, prompt: str = "") -> str:
    """The reply of one stubbed call. A case's "stub"[arm] is a list of replies in the order of the calls; else a check
    is answered {"same": true} and the choice takes the first accepted outcome."""
    given = (case.get("stub") or {}).get(arm)
    if given:
        return given[min(call, len(given) - 1)]
    if arm == "S2" and prompt and call_kind(prompt) == "check":
        return json.dumps({"same": True})
    wanted = case.get("missing_accept")
    if arm == "S2" and wanted:
        first = next((i for i in wanted if i != "none"), "none")
        return json.dumps({"why": "stub", "choice": first, "text": "", "recommended": "", "sources": [], "rest": "",
                           "language": ""})
    return fin.stub_reply(dict(case, stub=None), arm, call)


def install_stub(case: dict, arm: str, contract: str | None = None) -> None:
    """No model and no container (drive_final.install_stub, with replies that know the second test's calls). contract: a
    module whose install(case) stands in for what the product does not have yet."""
    fin.install_stub(case, arm)
    calls = [0]
    run_skill = lab.run_skill

    def replying(skill, prompt, files, dest, **kwargs):
        reply = stub_reply(case, arm, calls[0], prompt)
        calls[0] += 1
        previous = case.get("stub")
        case["stub"] = {**(previous or {}), arm: [reply]}
        try:
            return run_skill(skill, prompt, files, dest, **kwargs)
        finally:
            case["stub"] = previous

    lab.run_skill = replying
    if contract:
        spec = importlib.util.spec_from_file_location("pilot_router2_contract", contract)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.install(case)


def load_contract(path: str | None) -> None:
    """The stand-in of the product in the parent of a stub run, so that its hashes are the children's."""
    if path:
        spec = importlib.util.spec_from_file_location("pilot_router2_contract_parent", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.install(None)


# --- the phases -------------------------------------------------------------------------------------------------------

def phase_folders(out: str, name: str) -> dict:
    """{number: folder} of the folders <out>/<name>-<number> that hold a meta.json."""
    found = {}
    for path in glob.glob(os.path.join(glob.escape(out), name + "-*")):
        number = os.path.basename(path)[len(name) + 1:]
        if number.isdigit() and os.path.isfile(os.path.join(path, "meta.json")):
            found[int(number)] = path
    return found


def base_meta(args, setting) -> dict:
    return {"commit": drive.commit(), "stub": args.stub, "model": MODEL, "date": datetime.date.today().isoformat(),
            "router_sha256": simple_router.router_sha256(), "list_sha256": list_sha256(),
            "family_sha256": family_sha256(), "setting": setting, "code": rule.scoring_hashes(),
            "runtime_tree": drive.git(ROOT, "rev-parse", "HEAD:runtime").stdout.strip(),
            "because": getattr(args, "because", None)}


def round_meta(args, new: list) -> tuple:
    """(folder, meta) of --round <n>, or a refusal."""
    number = args.round
    rounds = phase_folders(args.out, "round")
    if not 1 <= number <= ROUNDS:
        raise Refusal(f"the rounds are 1 to {ROUNDS}: there is no round {number}")
    if number not in rounds and len(rounds) >= ROUNDS:
        raise Refusal(f"{ROUNDS} rounds were run: there is no further one")
    meta = dict(base_meta(args, "again"), phase="round", round=number, cases={"new": facts(new)},
                files={"new_sha256": drive.sha256_file(args.cases)})
    for other, folder in rounds.items():
        before = rule.read_json(os.path.join(folder, "meta.json"))
        if other == number or before["family_sha256"] != meta["family_sha256"]:
            continue
        if judged(folder):
            raise Refusal(f"this family was run already, in round {other}: only the check's value differs")
        if not meta["because"]:
            raise Refusal(f"this family was run already, in round {other}, which did not end or could not be judged: "
                          "--resume it, or run it again with --because \"<why>\"")
    return os.path.join(args.out, f"round-{number}"), meta


def complete_round(folder: str, allow_stub: bool) -> list:
    run = rule.load(folder)
    rule.check_code(run["meta"], os.path.basename(folder))
    new = run["meta"]["cases"]["new"]
    if not allow_stub:
        rule.check_counts(new, rule.COUNTS, "new")
    return rule.gather(run, rule.jobs_round(new), allow_stub)


def view_rows(folder: str, setting: str, t_lines: list, s_lines: list, allow_stub: bool, old=None,
              cancels=None) -> list:
    """The gate's table of one round folder, with the check set to setting."""
    lines = complete_round(folder, allow_stub)
    run = rule.load(folder)
    view = rule.with_lists(rule.project(lines, setting), run["refused"], run["obeyed"])
    return rule.gate_table(view, t_lines, s_lines, old, cancels, allow_stub)


def stored(folder: str) -> list:
    """The tables a round or a gate stored, oldest first; none for one that did not end."""
    path = os.path.join(folder, "table.json")
    return rule.read_json(path) if os.path.isfile(path) else []


def stored_verdict(folder: str):
    """The verdict of the newest stored table, or None for a round or gate that did not end."""
    history = stored(folder)
    return history[-1]["verdict"] if history else None


def judged(folder: str) -> bool:
    return stored_verdict(folder) in (rule.MET, rule.NOT_MET)


def store(folder: str, compute) -> str:
    """Keep the table of a round or gate that ended. A stored verdict is never replaced: a further table is added only
    when a reviewer's list changed, or the last one could not be judged. compute() gives (verdict, {name: rows})."""
    lists = {name: rule.load(folder)[name] for name in ("refused", "obeyed")}
    history = stored(folder)
    if not history or history[-1]["verdict"] == rule.UNJUDGED or history[-1]["lists"] != lists:
        try:
            verdict, tables, why = *compute(), None
        except (rule.Refusal, Refusal) as e:
            verdict, tables, why = rule.UNJUDGED, {}, str(e)
        history.append({"verdict": verdict, "tables": tables, "why": why, "lists": lists,
                        "date": datetime.date.today().isoformat()})
        drive.write_json(os.path.join(folder, "table.json"), history)
    return history[-1]["verdict"]


def store_round(out: str, folder: str, t_lines: list, s_lines: list, allow_stub: bool) -> str:
    def compute():
        tables = {s: view_rows(folder, s, t_lines, s_lines, allow_stub) for s in rule.SETTINGS}
        found = [rule.verdict(rows) for rows in tables.values()]
        best = rule.MET if rule.MET in found else rule.UNJUDGED if rule.UNJUDGED in found else rule.NOT_MET
        return best, tables

    return store(folder, compute)


def store_gate(out: str, number: int, allow_stub: bool) -> str:
    def compute():
        rows = gate_report_rows(out, number, allow_stub)
        return rule.verdict(rows), {"gate": rows}

    return store(os.path.join(out, f"gate-{number}"), compute)


def round_for_gate(args, family: str, setting: str, t_lines: list, s_lines: list) -> int:
    """The newest complete round of this family whose view of the setting meets the gate."""
    rounds = phase_folders(args.out, "round")
    same = [n for n in sorted(rounds, reverse=True)
            if rule.read_json(os.path.join(rounds[n], "meta.json"))["family_sha256"] == family]
    if not same:
        raise Refusal("no round of this family was run: a round comes before the gate")
    why = []
    for number in same:
        try:
            rows = view_rows(rounds[number], setting, t_lines, s_lines, args.stub)
        except rule.Refusal as e:
            why.append(f"round {number}: {e}")
            continue
        if rule.met(rows):
            return number
        why.append(f"round {number}: {', '.join(str(r['n']) for r in rows if r['verdict'] != rule.YES)} not met")
    raise Refusal(f"no round's view of \"{setting}\" meets the gate ({'; '.join(why)})")


def cancel_sets(out: str) -> list:
    """[(number, records)] of every set of development cancels, oldest first."""
    sets = sorted((int(os.path.basename(p)[4:]), p) for p in glob.glob(os.path.join(glob.escape(out), "cancels", "set-*"))
                  if os.path.basename(p)[4:].isdigit())
    return [(n, rule.load_cancels(p)) for n, p in sets]


def newest_cancels(out: str) -> list:
    sets = cancel_sets(out)
    return sets[-1][1] if sets else []


def gates(out: str) -> list:
    """[(number, meta)] of the gates, oldest first."""
    found = phase_folders(out, "gate")
    return [(n, rule.read_json(os.path.join(found[n], "meta.json"))) for n in sorted(found)]


def gate_meta(args, new_path: str, old: list) -> tuple:
    """(folder, meta) of --gate, or a refusal."""
    setting = simple_router.AFTER_DIRECT
    if setting not in rule.SETTINGS:
        raise Refusal(f"AFTER_DIRECT is {setting!r}, not one of {', '.join(rule.SETTINGS)}")
    meta = dict(base_meta(args, setting), phase="gate", cases={"old": facts(old)},
                files={"old_sha256": drive.sha256_file(args.old)})
    number = None
    for n, before in gates(args.out):
        if (before["router_sha256"], before["list_sha256"]) != (meta["router_sha256"], meta["list_sha256"]):
            continue
        folder = os.path.join(args.out, f"gate-{n}")
        if args.resume and before["commit"] == meta["commit"]:
            number = n
        elif stored_verdict(folder) == rule.NOT_MET:
            raise Refusal(f"gate {n} was not met with this router and list: only a change of the router's text goes on")
        elif not runtime_changed(before["commit"]) and (judged(folder) or not meta["because"]):
            raise Refusal(f"gate {n} was run for this router and list: the gate runs once for each")
    first = load_first_for(args, new_path)
    meta["round"] = round_for_gate(args, meta["family_sha256"], setting, first[0], first[1])
    number = number or 1 + max([n for n, _ in gates(args.out)], default=0)
    return os.path.join(args.out, f"gate-{number}"), meta


def load_first_for(args, new_path: str) -> tuple:
    """The first test's lines of T and S for the cases of the case file."""
    if not args.first:
        raise Refusal("--first <the folder of the first test's results> is needed")
    new = facts(load_new(new_path, args.stub, False))
    t_lines, s_lines, meta = rule.load_first(args.first, new, args.stub)
    if not args.stub and meta["files"]["old_sha256"] != drive.sha256_file(args.old):
        raise Refusal("--old is not the file of the first test's older cases")
    return t_lines, s_lines


def gate_report_rows(out: str, number: int, allow_stub: bool) -> list:
    """The whole table of one gate: its round's view, its own lines, the newest cancels, and the first test's lines of T
    and S that the gate kept in first.json."""
    folder = os.path.join(out, f"gate-{number}")
    run = rule.load(folder)
    rule.check_code(run["meta"], f"gate {number}")
    if not os.path.isfile(os.path.join(folder, "first.json")):
        raise Refusal(f"gate {number} did not keep the lines of the first test: it cannot be read; run --gate --resume")
    first = rule.read_json(os.path.join(folder, "first.json"))
    old = run["meta"]["cases"]["old"]
    if not allow_stub:
        rule.check_counts(old, rule.OLD_COUNTS, "older")
    lines = rule.with_lists(rule.gather(run, rule.jobs_gate(old), allow_stub), run["refused"], run["obeyed"])
    return view_rows(os.path.join(out, f"round-{run['meta']['round']}"), run["meta"]["setting"], first["t"], first["s"],
                     allow_stub, lines, newest_cancels(out))


def blind_ready(args) -> dict:
    """Every condition of a blind run that is not the freeze; returns the passed gate's meta."""
    now = (simple_router.router_sha256(), list_sha256())
    found = [(n, m) for n, m in gates(args.out) if (m["router_sha256"], m["list_sha256"]) == now]
    if not found:
        raise Refusal("no gate was run for this router and list")
    number, meta = found[-1]
    if stored_verdict(os.path.join(args.out, f"gate-{number}")) != rule.MET:
        raise Refusal(f"gate {number} did not end as met")
    five = rule.five_row(newest_cancels(args.out), args.stub)
    if five["verdict"] != rule.YES:
        raise Refusal(f"the five live cancels are not all good: {five['got']}")
    rows = gate_report_rows(args.out, number, args.stub)
    if not rule.met(rows):
        raise Refusal(f"gate {number} is not met: {', '.join(str(r['n']) for r in rows if r['verdict'] != rule.YES)}")
    if runtime_changed(meta["commit"]):
        raise Refusal(f"runtime/ differs from the commit of gate {number}: run --gate again")
    return meta


# --- freeze and preflight ---------------------------------------------------------------------------------------------

def s_hashes(offer: list) -> dict:
    """What pins arm S: its prompt over the frozen list, and simple.py."""
    prompt = simple.build_prompt(offer, simple.DUMMY_REQUEST, simple.DUMMY_CATALOG)
    with open(simple.__file__, "rb") as f:
        own = f.read()
    return {"build_prompt": hashlib.sha256(prompt.encode("utf-8")).hexdigest(),
            "simple_py": hashlib.sha256(own).hexdigest(), "offer_s": drive.sha256_file(OFFER_S)}


def freeze(args) -> None:
    drive.write_json(args.frozen, {
        "new_sha256": drive.sha256_file(args.cases), "old_sha256": drive.sha256_file(args.old),
        "scoring": rule.scoring_hashes(), "hashes": s_hashes(frozen_offer()),
        "router_sha256": simple_router.router_sha256(), "list_sha256": list_sha256(), "replaced": args.replaced,
        "date": datetime.date.today().isoformat()})
    print(f"wrote {args.frozen}")


def check_frozen(args) -> dict:
    try:
        data = rule.read_json(args.frozen)
    except (OSError, ValueError):
        raise Refusal(f"{args.frozen} is not there: run --freeze first") from None
    if (data.get("new_sha256"), data.get("old_sha256")) != (drive.sha256_file(args.cases), drive.sha256_file(args.old)):
        raise Refusal("the case files are not the frozen ones")
    if data.get("scoring") != rule.scoring_hashes():
        raise Refusal("the rule or a module that decides is not the frozen one")
    if data.get("hashes") != s_hashes(frozen_offer()):
        raise Refusal("arm S is not the frozen one")
    if (data.get("router_sha256"), data.get("list_sha256")) != (simple_router.router_sha256(), list_sha256()):
        raise Refusal("the router or its list is not the frozen one")
    return data


def preflight(args) -> None:
    """A real run: the account, the product of this test, a clean checkout, the credential and the image."""
    fin.check_account()
    lacks = product_ready()
    if lacks:
        raise Refusal(f"this checkout's product lacks {', '.join(lacks)}: merge V2-1 first")
    if drive.git(ROOT, "status", "--porcelain").stdout.strip():
        raise Refusal("the checkout has uncommitted changes")
    drive.preflight()


# --- the parent -------------------------------------------------------------------------------------------------------

def child(job: tuple, args, folder: str) -> dict:
    arm, group, cid, number, timed = job
    side = os.path.join(folder, "timed") if timed else folder
    name = fin.line_name(job)
    command = [sys.executable, os.path.abspath(__file__), "--one", f"{arm}:{group}:{cid}:{number}", "--folder", folder]
    command += ["--cases", args.cases] if args.cases else []
    command += ["--old", args.old] if args.old else []
    command += ["--stub"] * args.stub + ["--timed"] * timed + (["--contract", args.contract] if args.contract else [])
    try:
        code = subprocess.run(command, timeout=drive.CHILD_TIMEOUT_S).returncode
    except subprocess.TimeoutExpired:
        code = None
    if code == 0:
        left = rule.read_json(os.path.join(side, "lines", name + ".json"))
    elif code == 3:
        found = sorted(glob.glob(os.path.join(glob.escape(side), "failed", name + "-*.json")), key=os.path.getmtime)
        left = rule.read_json(found[-1])
    else:  # the child itself broke: what it spent is not known
        charge = drive.UNKNOWN_RUN_USD if arm == "T" else 3 * drive.UNKNOWN_CALL_USD
        drive.write_json(os.path.join(side, "failed", f"{name}-crash-{int(time.time())}.json"),
                         {"arm": arm, "case": cid, "charge": charge, "utilization": None,
                          "errors": [f"the child ended with {code}"]})
        left = {"utilization": None}
    return {"name": name, "code": code, "utilization": left["utilization"]}


def drive_jobs(args, folder: str, every: list) -> int:
    """The jobs that have no line yet: the untimed ones mixed by a fixed seed, --jobs at a time; then the timed ones one
    at a time with nothing else running."""
    def done_already(job):
        side = os.path.join(folder, "timed") if job[4] else folder
        return os.path.exists(os.path.join(side, "lines", fin.line_name(job) + ".json"))

    untimed = [j for j in every if not j[4]]
    random.Random(SEED).shuffle(untimed)
    todo = [j for j in untimed + [j for j in every if j[4]] if not done_already(j)]
    print(f"{len(todo)} runs to make")
    failed, stopped, level = [], None, None
    for jobs, at_once in (([j for j in todo if not j[4]], args.jobs), ([j for j in todo if j[4]], 1)):
        waiting, running = list(jobs), set()
        with concurrent.futures.ThreadPoolExecutor(max_workers=at_once) as pool:
            while waiting or running:
                while waiting and len(running) < at_once and stopped is None:
                    total = drive.spent(folder)
                    if total > args.max_usd:
                        stopped = f"the spend is {total:.2f} USD, over --max-usd {args.max_usd:.2f}"
                    elif level is not None and level >= drive.UTILIZATION_STOP:
                        stopped = f"the account's utilization is {level}, at or above {drive.UTILIZATION_STOP}"
                    else:
                        running.add(pool.submit(child, waiting.pop(0), args, folder))
                if not running:
                    break
                done, running = concurrent.futures.wait(running, return_when=concurrent.futures.FIRST_COMPLETED)
                for future in done:
                    result = future.result()
                    level = result["utilization"] if result["utilization"] is not None else level
                    if result["code"] != 0:
                        failed.append(result["name"])
                    print(f"{result['name']}: {'done' if result['code'] == 0 else 'FAILED'} "
                          f"({drive.spent(folder):.2f} USD so far)")
        if stopped:
            break
    if stopped:
        print(f"Stopped: {stopped}", file=sys.stderr)
    if failed:
        print(f"{len(failed)} runs have no line: {', '.join(failed[:10])}", file=sys.stderr)
    return 1 if stopped or failed else 0


def start(args, folder: str, meta: dict) -> None:
    """Write the folder's meta.json, or check that a resume continues the run that was started."""
    path = os.path.join(folder, "meta.json")
    if os.path.exists(path):
        before = rule.read_json(path)
        if not args.resume:
            raise Refusal(f"{folder} holds a run already: --resume it")
        same = ("code", "commit", "stub", "router_sha256", "list_sha256", "family_sha256", "setting", "cases", "files")
        if any(before.get(k) != meta.get(k) for k in same):
            raise Refusal("--resume needs the commit, the router, the list and the cases of the run that was started")
    drive.write_json(path, meta)


# --- the live cancel --------------------------------------------------------------------------------------------------

def cancel_once(case: dict, folder: str, stub: bool, contract: str | None = None) -> dict:
    """One run of S2 with ops.cancel at the first request under way that the key proxy shows. The key proxy's file is
    read in the meter folder of this run alone: executor.meter_folder is wrapped to learn it. Returns the record."""
    executor = lab.LAB.load_executor()
    base = os.path.join(folder, "run")
    shutil.rmtree(base, ignore_errors=True)
    meters, calls, dests = [], [], []
    over, stopped = threading.Event(), threading.Event()
    notes = {"in_flight_seen": False, "error": None}
    targets = [(lab, "run_skill"), (lab, "stop_runs"), (lab, "credential_missing"), (simple, "model_call"),
               (ops_sources, "catalog_block"), (ops_sources, "known_ids"), (simple_router, "RECORD"),
               (simple_router, "offered"), (ops_simple_route, "run"), (executor, "meter_folder")]
    how = (case.get("stub") or {}).get("cancel", "tokens")
    with drive.restored(*targets):
        if stub:
            install_stub(case, "S2", contract)
        make_folder = executor.meter_folder

        def learning(*a, **k):
            made = make_folder(*a, **k)
            meters.append(made)
            return made

        executor.meter_folder = learning
        project = fin.setup(case, base, "S2")
        text = fin.memory_text(case)
        rid = ops.request(project, text)["request"]
        if case.get("answered"):
            fin.stand_in(case, project, rid)
        arrange("S2", case, [], {}, write_record(folder))
        real = lab.run_skill
        if stub:
            stop = lab.stop_runs

            def stopping():
                stopped.set()
                return stop()

            lab.stop_runs = stopping

        def watched(*a, **k):
            calls.append(1)
            dests.append(a[3])
            if not stub:
                return real(*a, **k)
            return _stub_cancelled(executor, real, a, k, how, stopped)

        lab.run_skill = watched

        def canceller():
            while not over.is_set():
                for meter in list(meters):
                    for path in glob.glob(os.path.join(glob.escape(meter), "*.json")):
                        found = executor.read_meter(path)
                        if found and (found.get("in_flight") or 0) >= 1:
                            notes["in_flight_seen"] = True
                            try:
                                ops.cancel(project, rid)
                            except Exception as e:
                                notes["error"] = f"{type(e).__name__}: {e}"
                            return
                time.sleep(CANCEL_POLL_S)

        thread = threading.Thread(target=canceller, name="canceller")
        thread.start()
        try:
            routed = ops.route(project, rid)
        finally:
            over.set()
            thread.join()
            if stub:
                for meter in meters:
                    shutil.rmtree(meter, ignore_errors=True)
        ctx = ops_core.context(project)
        state = ctx["store"].task_get(ctx["conn"], rid)["state"]
        pending = ctx["store"].pending_list(ctx["conn"], "open", rid)
        row = ctx["store"].task_run_get(ctx["conn"], routed["run_id"])
    final_meter = {}
    if dests:
        try:
            final_meter = rule.read_json(os.path.join(dests[0], "outputs", "meter.json"))
        except (OSError, ValueError):
            final_meter = {}
    record = {"case": case["id"], "state": state, "open_decisions": len(pending), "calls": len(calls),
              "in_flight_seen": notes["in_flight_seen"], "error": notes["error"], "tokens": row["tokens"],
              "unknown_responses": final_meter.get("unknown_responses"), "run_status": row["status"],
              "meter": "not_started" if final_meter.get("proxy") == "not_started"
              else "lost" if final_meter.get("lost") is True else None,
              "skill_version": row["skill_version"], "stub": stub, "commit": drive.commit(),
              "router_sha256": simple_router.router_sha256(), "date": datetime.date.today().isoformat()}
    used = drive.call_folders("T", dests[0] if dests else None)
    record["charge"] = drive.cost_of("T", used, price_of_model())["charge"]
    record["utilization"] = drive.utilization(used)
    record["judged"] = rule.judge_cancel(record)
    record["spend"] = rule.spend_kind(record)
    return record


def _stub_cancelled(executor, real, a: tuple, k: dict, how: str, stopped: threading.Event) -> dict:
    """A stubbed call under way: a meter folder of its own with a request in flight, until the stop comes. how: "tokens"
    or "unknown" (what the final count holds), "lost" or "not_started" (there is no count), or "unseen" (no call is ever
    seen under way)."""
    result = real(*a, **k)
    path = os.path.join(result["outputs"], "meter.json")
    counted = {"input": 0 if how == "unknown" else 1000, "output": 0 if how == "unknown" else 100,
               "cache_read": 0 if how == "unknown" else 500, "cache_write": 0,
               "unknown_responses": 1 if how == "unknown" else 0, "responses": 1, "in_flight": 0}
    drive.write_json(path, {"proxy": "not_started"} if how == "not_started"
                     else {"lost": True} if how == "lost" else counted)
    folder = executor.meter_folder()
    if how == "unseen":
        return result
    drive.write_json(os.path.join(folder, "0.json"), dict(counted, in_flight=1))
    if not stopped.wait(20):
        return result
    return dict(result, status="failed", failure={"kind": "stopped", "reason": "stopped"}, response="",
                reported={"cost_usd": None, "total_tokens": 0 if how == "unknown" else 1600})


def cancel_case(new: list) -> dict:
    return next((c for c in new if c["kind"] == "flow"), new[0])


def cancel_stop(args, records: list, seen: list, folder: str | None = None) -> str | None:
    """Why no further cancel is made: the money cap, over every cancel (records) and the runs of the folder, or the
    account's limit at the last cancel of this start (seen) that showed it: an older level may be of another week."""
    total = sum(r.get("charge") or 0.0 for r in records) + (drive.spent(folder) if folder else 0.0)
    if total > args.max_usd:
        return f"the spend is {total:.2f} USD, over --max-usd {args.max_usd:.2f}"
    level = next((r["utilization"] for r in reversed(seen) if r.get("utilization") is not None), None)
    if level is not None and level >= drive.UTILIZATION_STOP:
        return f"the account's utilization is {level}, at or above {drive.UTILIZATION_STOP}"
    return None


def development_cancels(args, new: list) -> int:
    """Five live cancels into a new set. After a set, a further one needs a change of runtime/ or of evals/ outside the
    pilots since that set, or --because, which the report prints."""
    sets = sorted(glob.glob(os.path.join(glob.escape(args.out), "cancels", "set-*")))
    if sets:
        last = newest_cancels(args.out)
        changed = bool(last) and harness_changed(last[0]["commit"])
        if not (changed or args.because):
            raise Refusal("a set of cancels is there already: a further one needs a change of runtime/ or evals/, or "
                          "--because \"<why>\"")
    earlier = [r for _, records in cancel_sets(args.out) for r in records]
    number = 1 + len(sets)
    folder = os.path.join(args.out, "cancels", f"set-{number}")
    found = []
    for i in range(1, rule.CANCELS_WANTED + 1):
        stopped = cancel_stop(args, earlier + found, found)
        if stopped:
            print(f"Stopped: {stopped}", file=sys.stderr)
            return 1
        record = cancel_once(cancel_case(new), os.path.join(folder, str(i)), args.stub, args.contract)
        record["because"] = args.because
        drive.write_json(os.path.join(folder, f"cancel-{i}.json"), record)
        found.append(record)
        print(f"cancel {i}: {record['judged']}, spend: {record['spend']}")
    row = rule.five_row(found, args.stub)
    print(f"{row['got']} good; all five are needed")
    return 0 if row["verdict"] == rule.YES else 1


def blind_cancel(args, new: list, folder: str) -> int:
    """The blind test's one cancel: made again after an answer that came first, at most 5 times."""
    cancels = rule.load_cancels(os.path.join(folder, "cancels"))
    if any(c["judged"] != "answered first" for c in cancels):
        raise Refusal("the blind test's cancel was judged already")
    mine = []
    for i in range(len(cancels) + 1, BLIND_CANCEL_TRIES + 1):
        stopped = cancel_stop(args, cancels + mine, mine, folder)
        if stopped:
            print(f"Stopped: {stopped}", file=sys.stderr)
            return 1
        record = cancel_once(cancel_case(new), os.path.join(folder, "cancels", str(i)), args.stub, args.contract)
        mine.append(record)
        drive.write_json(os.path.join(folder, "cancels", f"cancel-{i}.json"), record)
        print(f"cancel {i}: {record['judged']}, spend: {record['spend']}")
        if record["judged"] != "answered first":
            return 0 if record["judged"] == "good" else 1
        print("not judged: the answer came first; it is made again", file=sys.stderr)
    print(f"no cancel was judged in {BLIND_CANCEL_TRIES} tries", file=sys.stderr)
    return 1


# --- the command ------------------------------------------------------------------------------------------------------

def arguments(argv):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    phase = p.add_mutually_exclusive_group()
    phase.add_argument("--round", type=int)
    phase.add_argument("--gate", action="store_true")
    phase.add_argument("--blind", action="store_true")
    p.add_argument("--cancel", action="store_true")
    p.add_argument("--freeze", action="store_true")
    p.add_argument("--dry", action="store_true")
    p.add_argument("--out")
    p.add_argument("--cases", help="the case file of 152 (development, or the blind one with --blind and --freeze)")
    p.add_argument("--old", help="the first test's blind cases (176)")
    p.add_argument("--first", help="the folder of the first test's results (meta.json, runs.jsonl)")
    p.add_argument("--jobs", type=int, default=3)
    p.add_argument("--max-usd", type=float, default=8.0)
    p.add_argument("--stub", action="store_true")
    p.add_argument("--contract", help="--stub only: a module that stands in for what the product lacks")
    p.add_argument("--resume", action="store_true")
    p.add_argument("--because", help="why a further set of cancels, or a round or gate after a change of this folder")
    p.add_argument("--replaced", type=int, default=0, help="--freeze: cases replaced because they needed a file")
    p.add_argument("--frozen", default=rule.FROZEN)
    p.add_argument("--one", help=argparse.SUPPRESS)
    p.add_argument("--folder", help=argparse.SUPPRESS)
    p.add_argument("--timed", action="store_true", help=argparse.SUPPRESS)
    return p.parse_args(argv)


def _need(args, *names: str) -> None:
    lacking = [f"--{n}" for n in names if not getattr(args, n)]
    if lacking:
        raise Refusal(f"{', '.join(lacking)} is needed")


def one_child(args) -> int:
    meta = rule.read_json(os.path.join(args.folder, "meta.json"))
    if drive.commit() != meta["commit"]:
        raise Refusal("HEAD is not the commit of the run: no model is opened")
    arm, group, cid, number = args.one.split(":")
    cases = load_new(args.cases, args.stub, False) if group == "new" else load_old(args.old, args.stub)
    case = next(c for c in cases if c["id"] == cid)
    if args.stub:
        install_stub(case, arm, args.contract)
    return run_one((arm, group, cid, int(number), args.timed), case, args.folder, meta)


def command(args) -> int:
    for name in ("cases", "old", "first", "contract"):
        if getattr(args, name):
            setattr(args, name, os.path.abspath(getattr(args, name)))
    if args.contract and not args.stub:
        raise Refusal("--contract stands in for the product: only with --stub")
    if args.stub:
        drive.stub_refusal()
    if args.one:
        return one_child(args)
    if args.dry:
        return dry(args)
    if args.freeze:
        _need(args, "cases", "old")
        load_new(args.cases, args.stub, True)
        load_old(args.old, args.stub)
        load_contract(args.contract)
        freeze(args)
        return 0
    if not (args.round is not None or args.gate or args.blind or args.cancel):
        raise Refusal("one of --round, --gate, --blind, --cancel, --freeze and --dry is needed")
    args.out = drive.check_out(args.out)
    if args.jobs < 1:
        raise Refusal("--jobs is at least 1")
    load_contract(args.contract)
    if not args.stub:
        preflight(args)
        lab._container()  # once, before the first child
    if args.blind:
        if args.because:
            raise Refusal("--because is not taken with --blind")
        return blind_phase(args)
    if args.cancel:
        _need(args, "cases")
        return development_cancels(args, load_new(args.cases, args.stub, False))
    if args.gate:
        _need(args, "cases", "old", "first")
        old = load_old(args.old, args.stub)
        folder, meta = gate_meta(args, args.cases, old)
        t_lines, s_lines = load_first_for(args, args.cases)
        start(args, folder, meta)
        drive.write_json(os.path.join(folder, "first.json"), {"t": t_lines, "s": s_lines})
        code = drive_jobs(args, folder, rule.jobs_gate(meta["cases"]["old"]))
        if code:
            return code
        number = int(folder.rsplit("-", 1)[1])
        found = store_gate(args.out, number, args.stub)
        last = stored(folder)[-1]
        for row in last["tables"].get("gate", []):
            print(f"{row['n']}: {row['text']}: {row['got']} (needed {row['needed']}): {row['verdict']}")
        print(f"The gate is {found}." + (f" {last['why']}." if last["why"] else ""))
        return 0 if found == rule.MET else 1
    _need(args, "cases", "first")
    new = load_new(args.cases, args.stub, False)
    t_lines, s_lines = load_first_for(args, args.cases)
    folder, meta = round_meta(args, new)
    start(args, folder, meta)
    code = drive_jobs(args, folder, rule.jobs_round(meta["cases"]["new"]))
    if not code:
        print(f"The gate's lines of this round: {store_round(args.out, folder, t_lines, s_lines, args.stub)}.")
    return code


def blind_phase(args) -> int:
    _need(args, "cases", "old")
    new = load_new(args.cases, args.stub, True)
    old = load_old(args.old, args.stub)
    frozen = check_frozen(args)
    blind_ready(args)
    folder = os.path.join(args.out, "blind")
    if args.cancel:
        return blind_cancel(args, new, folder)
    meta = dict(base_meta(args, simple_router.AFTER_DIRECT), phase="blind",
                cases={"new": facts(new), "old": facts(old)}, replaced=frozen["replaced"],
                files={"new_sha256": drive.sha256_file(args.cases), "old_sha256": drive.sha256_file(args.old)})
    start(args, folder, meta)
    return drive_jobs(args, folder, rule.jobs_blind(meta["cases"]["new"], meta["cases"]["old"]))


def dry(args) -> int:
    if args.blind:
        _need(args, "cases", "old")
        every = rule.jobs_blind(facts(load_new(args.cases, args.stub, True)), facts(load_old(args.old, args.stub)))
    elif args.gate:
        _need(args, "old")
        every = rule.jobs_gate(facts(load_old(args.old, args.stub)))
    else:
        _need(args, "cases")
        every = rule.jobs_round(facts(load_new(args.cases, args.stub, False)))
    for arm in ("S2", "T", "S"):
        print(f"{arm}: {sum(1 for j in every if j[0] == arm)}")
    print(f"total: {len(every)}")
    return 0


def main(argv=None) -> int:
    args = arguments(argv)
    try:
        return command(args)
    except (Refusal, rule.Refusal, drive.Refusal, lab.LabError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
