#!/usr/bin/env python3
"""The driver of version 3 of the simple router, step 1 (RULE-3-STEP-1.md): the product's router in four arms, with no
change of the product. One child process for each run, through the real ops.request and ops.route. A run is made as
drive_2.py makes an S2 run; what differs is the list, and the project's description in the prompts. Python 3.9, standard
library and imports from runtime/.

Arms: L the new lines, D the description, B both, V neither (version 2). L, D and B run on both case files, V on the
judgement file: on blind 2 its baseline is version 2's stored lines (--stored: the folder of version 2's blind run).

Usage:
  drive_3.py --dry --cases <blind2.jsonl> --judgement <file> [--stored <dir>]
  drive_3.py --out <dir> --cases <blind2.jsonl> --judgement <file> --stored <dir> [--arm L,D,B,V] [--jobs 3]
             [--max-usd 3] [--stub] [--resume]
  drive_3.py --one <arm>:<file>:<case>:<run> --folder <dir> ...            internal: one child process
Exit codes: 0 every run has its line; 1 a run failed, or a stop (spend, account limit); 2 refused.
"""
from __future__ import annotations

import argparse
import codecs
import concurrent.futures
import datetime
import glob
import json
import os
import random
import re
import stat
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import drive  # noqa: E402  (it puts runtime/ on the path)
import drive_final as fin  # noqa: E402
import drive_2 as fin2  # noqa: E402
import decide_3 as rule  # noqa: E402
import instructions  # noqa: E402
import lab  # noqa: E402
import ops_simple_route  # noqa: E402
import plan  # noqa: E402
import simple_router  # noqa: E402

ROOT = drive.ROOT
Refusal = drive.Refusal
ARMS = ("L", "D", "B", "V")
LIST_ARMS = ("L", "B")                  # the arms of the new lines
ABOUT_ARMS = ("D", "B")                 # the arms of the description
FILES = ("new", "judgement")            # "new" is blind 2, as version 2's lines call it
LIST_3 = os.path.join(HERE, "cases", "list-3.json")
PINNED = "05b10880cc363d416268661b83c35dba67502e34"     # the runtime/ that runs
CRASH_CHARGE = 3 * drive.UNKNOWN_CALL_USD
SHOWN = ("request", "lang", "earlier", "answered", "instructions")      # what the tap may show of a case

# --- the description --------------------------------------------------------------------------------------------------

ABOUT_MAX = 600
ABOUT_BYTES = 16 * 1024
ABOUT_WORDS = 5
PROJECT_RULE = ('- "project" is how the project describes itself: "we", "us", "our" and "the app" mean it. Never ask what '
                'it already says. A fault in what the project runs is work on its code, not advice for the person\'s '
                'device.')
PROJECT_CHECK = ('"project" is how the person\'s project describes itself. An answer about something it makes, runs or '
                 'sells is not the same for any company: false.')

COMMENT = re.compile(r"<!--.*?(?:-->|\Z)", re.S)
FENCE_OPEN = re.compile(r"^ {0,3}(`{3,}|~{3,})")
ATX = re.compile(r"^ {0,3}#{1,6}(\s|$)")
SETEXT = re.compile(r"^ {0,3}(=+|-+)[ \t]*$")
RULE_LINE = re.compile(r"^ {0,3}([-*_])[ \t]*(\1[ \t]*){2,}$")
# A line that starts a block that is not a paragraph: list, table, quote, HTML.
OTHER_BLOCK = re.compile(r"^ {0,3}([-*+]([ \t]|$)|[0-9]{1,9}[.)]([ \t]|$)|\||>|<[A-Za-z!/?])")
TABLE_SEPARATOR = re.compile(r"^[ \t]*\|?[ \t]*:?-+:?[ \t]*(\|[ \t]*:?-+:?[ \t]*)+\|?[ \t]*$")
IMAGE = re.compile(r"!\[[^\]]*\](?:\([^()]*(?:\([^()]*\))?[^()]*\)|\[[^\]]*\])")
LINK = re.compile(r"\[([^\]]*)\](?:\([^()]*(?:\([^()]*\))?[^()]*\)|\[[^\]]*\])")
SENTENCE_END = re.compile(r"[.!?\u2026](?=\s|$)")


def _without_fences(text: str) -> str:
    """text with every fenced code block, its fences included, turned into one empty line; an open fence runs to the end."""
    out, fence = [], None
    for line in text.split("\n"):
        found = FENCE_OPEN.match(line)
        if fence:
            if found and found.group(1)[0] == fence[0] and len(found.group(1)) >= len(fence) \
                    and not line[found.end():].strip():
                fence = None
            continue
        if found:
            fence = found.group(1)
            out.append("")
            continue
        out.append(line)
    return "\n".join(out)


def _paragraphs(text: str):
    """The blocks of text that are paragraphs: no heading (either form), list, table, quote, HTML, rule or indented
    code."""
    block, skipping = [], False                 # skipping: inside a block that is no paragraph, up to an empty line
    for line in text.split("\n") + [""]:
        if not line.strip():
            if block:
                yield block
            block, skipping = [], False
        elif skipping:
            continue
        elif block and SETEXT.match(line):      # the lines before it are a heading
            block = []
        elif block and TABLE_SEPARATOR.match(line):
            block, skipping = [], True
        elif ATX.match(line) or RULE_LINE.match(line):
            if block:
                yield block
            block = []
        elif OTHER_BLOCK.match(line):
            if block:
                yield block
            block, skipping = [], True
        elif not block and (line.startswith("    ") or line.startswith("\t")):
            continue                            # indented code
        else:
            block.append(line)


def _plain(block: list) -> str:
    """A paragraph on one line, with no image, link target, bold or code mark."""
    text = IMAGE.sub("", "\n".join(block))
    text = LINK.sub(r"\1", text)
    text = text.replace("**", "").replace("__", "").replace("`", "")
    return " ".join(text.split())


def _cut(text: str) -> str:
    """At most ABOUT_MAX characters: after the last sentence that fits, else after the last word that fits, else ""."""
    if len(text) <= ABOUT_MAX:
        return text
    ends = [m.end() for m in SENTENCE_END.finditer(text) if m.end() <= ABOUT_MAX]
    if ends:
        return text[:ends[-1]]
    space = text.rfind(" ", 0, ABOUT_MAX + 1)
    return text[:space] if space > 0 else ""


def _readme(project: str) -> str:
    """The first ABOUT_BYTES of the root's README.md, a regular file of UTF-8, else ""."""
    path = os.path.join(project, "README.md")
    try:
        if not stat.S_ISREG(os.lstat(path).st_mode):
            return ""
        with open(path, "rb") as f:
            data = f.read(ABOUT_BYTES + 1)
        # a character cut by the limit is left out; any other bad byte refuses the file
        return codecs.getincrementaldecoder("utf-8-sig")().decode(data[:ABOUT_BYTES], final=len(data) <= ABOUT_BYTES)
    except (OSError, UnicodeDecodeError):
        return ""


def about(project: str, case: dict) -> str:
    """How the project describes itself, at most ABOUT_MAX characters, else "": the case's `about`, else the first
    paragraph of ABOUT_WORDS words or more of the root's README.md."""
    source = case.get("about") or _readme(project)
    source = source.replace("\r\n", "\n").replace("\r", "\n")
    source = _without_fences(COMMENT.sub("\n", source))
    for block in _paragraphs(source):
        text = _plain(block)
        if len(text.split()) >= ABOUT_WORDS:
            text = _cut(text)
            return "" if not text or instructions.check(text) is not None else text
    return ""


class Described:
    """simple_router with the description in its two prompts; everything else, the record's hash included, is the
    router's own. With no description both prompts are the router's, byte for byte."""

    def __init__(self, router, text: str):
        self._router, self._text = router, text

    def __getattr__(self, name):
        return getattr(self._router, name)

    def build_prompt(self, offer, request, **kwargs):
        prompt = self._router.build_prompt(offer, request, **kwargs)
        if not self._text:
            return prompt
        data = {"request": request,
                "answers": [{"question": a["question"], "answer": a["answer"]} for a in kwargs.get("answers", ())],
                "project_language": kwargs.get("project_language", "en"), "catalog": kwargs.get("catalog") or ""}
        one_line = self._router._one_line
        old, new = f"\n{one_line(data)}\n", f"\n{one_line(dict(data, project=self._text))}\n"
        head, found, tail = prompt.rpartition(old)
        marker = f"\n{self._router.PROMPT_LIST}\n"
        if not found or marker not in head:
            raise RuntimeError("the prompt does not have the form the description is added to")
        return head.replace(marker, f"\n{PROJECT_RULE}{marker}", 1) + new + tail

    def check_prompt(self, request, answer):
        prompt = self._router.check_prompt(request, answer)
        if not self._text:
            return prompt
        lines = prompt[len(self._router.CHECK_HEAD) + 1:].split("\n")
        data = dict(json.loads(lines[0]), project=self._text)
        return "\n".join([self._router.CHECK_HEAD, PROJECT_CHECK, self._router._one_line(data), *lines[1:]])


# --- the cases --------------------------------------------------------------------------------------------------------

def load_file(path: str, stub: bool, group: str) -> list:
    """The cases of one file, checked whole before any run. A case is as version 2's (blind 2's form), and may also hold
    `about`, the project's own text. With --stub no count is asked for."""
    found = fin._lines(path)
    seen = set()
    for case in found:
        if not isinstance(case, dict) or not drive.CASE_ID.fullmatch(str(case.get("id"))) or case["id"] in seen:
            raise Refusal(f"{path}: an id is repeated or not a plain name")
        seen.add(case["id"])
        if not isinstance(case.get("about", ""), (str, type(None))):
            raise Refusal(f"{path}: {case['id']}: about is a text")
        fin2._check_case({k: v for k, v in case.items() if k != "about"}, path, stub, True)
    cases = [dict(c, _file=os.path.abspath(path), _group=group) for c in found]
    for case in cases:
        items = plan.split(fin.memory_text(case))["items"]
        if len(items) != 1:
            raise Refusal(f"{case['id']}: the request reads as {len(items)} deliveries, not one")
        drive.project_source(case)
    if not stub and group == "new":
        fin2._check_counts(cases, path, True)
    if not stub and group == "judgement" and (len(cases) != rule.JUDGEMENT_CASES or any(
            c["kind"] != "question" or c.get("half") != "judgement" for c in cases)):
        raise Refusal(f"{path}: not {rule.JUDGEMENT_CASES} judgement questions")
    return cases


def load_cases(args) -> dict:
    return {"new": load_file(args.cases, args.stub, "new"),
            "judgement": load_file(args.judgement, args.stub, "judgement")}


def load_stored(folder: str, cases: list, cases_path: str, stub: bool) -> list:
    """Version 2's lines on blind 2: arm S2, the new cases, untimed. Refused: a line missing or twice, lines of other
    cases, and, when not a stub, a stub run, another case file or another router or list than this checkout's."""
    try:
        meta = rule.decide_2.read_json(os.path.join(folder, "meta.json"))
        lines = [rule.decide_2.read_json(p) for p in sorted(glob.glob(os.path.join(glob.escape(folder), "lines", "*.json")))]
        lines = [l for l in lines if l["arm"] == "S2" and l["group"] == "new" and not l["timed"]]
        if not stub:
            if meta["stub"] or any(l["stub"] for l in lines):
                raise Refusal(f"{folder}: a stub run is no baseline")
            if meta["files"]["new_sha256"] != drive.sha256_file(cases_path):
                raise Refusal(f"{folder}: the stored lines are of another case file")
            if (meta["router_sha256"], meta["list_sha256"]) != (simple_router.router_sha256(),
                                                               simple_router.list_sha256()):
                raise Refusal(f"{folder}: the stored lines are of another router or list")
        wanted = {c["id"]: c["accept"] for c in cases}
        if rule.missing_lines(lines, wanted) or len(lines) != rule.RUNS * len(wanted) \
                or any(l["accept"] != wanted.get(l["case"]) for l in lines):
            raise Refusal(f"{folder}: the stored lines are not the {rule.RUNS} runs of each of the {len(wanted)} cases")
    except (OSError, ValueError, KeyError, TypeError) as e:
        if isinstance(e, rule.Refusal):
            raise Refusal(str(e)) from None
        raise Refusal(f"{folder}: the stored lines cannot be read: {type(e).__name__}: {e}") from None
    return lines


# --- the jobs ---------------------------------------------------------------------------------------------------------

def jobs(ids: dict, arms) -> list:
    """[(arm, file, case id, run)]. ids: {"new": [...], "judgement": [...]}. V runs on the judgement file alone."""
    return [(arm, group, cid, n) for n in range(1, rule.RUNS + 1) for arm in arms
            for group in FILES if not (arm == "V" and group == "new") for cid in ids[group]]


# --- one run ----------------------------------------------------------------------------------------------------------

def use_list(arm: str) -> None:
    """The list of the arm, set before the record of the test is written."""
    if arm in LIST_ARMS:
        simple_router.LIST = LIST_3


def run_one(arm: str, group: str, case: dict, number: int, folder: str, meta: dict) -> int:
    """One run of one arm, as drive_2.run_one makes an S2 run, with the arm's list and description. 0, or 3 when every
    attempt failed."""
    said = {"about": ""}
    real_setup, real_line = fin.setup, fin2.line_of

    def setup(of, base, s2):
        project = real_setup(of, base, s2)
        said["about"] = about(project, of) if arm in ABOUT_ARMS else ""
        ops_simple_route.simple_router = Described(simple_router, said["about"])
        return project

    def line_of(*args, **kwargs):
        return dict(real_line(*args, **kwargs), arm=arm, description=said["about"])

    # a case's "stub" (tests) is by arm; drive_2 reads that of S2
    if meta["stub"] and case.get("stub"):
        case = dict(case, stub={"S2": case["stub"][arm]} if arm in case["stub"] else None)
    with drive.restored((simple_router, "LIST"), (fin, "setup"), (fin2, "line_of"),
                        (ops_simple_route, "simple_router"), (lab, "run_skill"), (lab, "credential_missing")):
        use_list(arm)
        fin.setup, fin2.line_of = setup, line_of
        if meta["stub"]:
            fin2.install_stub(case, "S2")
        return fin2.run_one(("S2", group, case["id"], number, False), case, folder, meta)


def line_path(out: str, job: tuple) -> str:
    arm, group, cid, number = job
    return os.path.join(out, arm, "lines", fin.line_name(("S2", group, cid, number, False)) + ".json")


def spent(out: str) -> float:
    """What every arm spent."""
    return sum(drive.spent(os.path.join(out, arm)) for arm in ARMS)


# --- the parent -------------------------------------------------------------------------------------------------------

def child(job: tuple, args) -> dict:
    arm, group, cid, number = job
    folder = os.path.join(args.out, arm)
    name = fin.line_name(("S2", group, cid, number, False))
    command = [sys.executable, os.path.abspath(__file__), "--one", f"{arm}:{group}:{cid}:{number}", "--folder", folder,
               "--cases", args.cases, "--judgement", args.judgement] + ["--stub"] * args.stub
    try:
        code = subprocess.run(command, timeout=drive.CHILD_TIMEOUT_S).returncode
    except subprocess.TimeoutExpired:
        code = None
    if code == 0:
        left = rule.decide_2.read_json(line_path(args.out, job))
    elif code == 3:
        found = sorted(glob.glob(os.path.join(glob.escape(folder), "failed", name + "-*.json")), key=os.path.getmtime)
        left = rule.decide_2.read_json(found[-1])
    else:  # the child itself broke: what it spent is not known
        drive.write_json(os.path.join(folder, "failed", f"{name}-crash-{int(time.time())}.json"),
                         {"arm": arm, "case": cid, "charge": CRASH_CHARGE, "utilization": None,
                          "errors": [f"the child ended with {code}"]})
        left = {"utilization": None}
    return {"name": f"{arm} {name}", "code": code, "utilization": left["utilization"]}


def drive_jobs(args, every: list) -> int:
    """The jobs that have no line yet: run 1 of every arm, then 2, then 3, each wave mixed by a fixed seed, --jobs at a
    time. --max-usd counts all the arms."""
    todo = [j for j in every if not os.path.exists(line_path(args.out, j))]
    print(f"{len(todo)} runs to make")
    failed, stopped, level = [], None, None
    for number in range(1, rule.RUNS + 1):
        waiting = [j for j in todo if j[3] == number]
        random.Random(fin2.SEED + number).shuffle(waiting)
        running = set()
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
            while waiting or running:
                while waiting and len(running) < args.jobs and stopped is None:
                    total = spent(args.out)
                    if total > args.max_usd:
                        stopped = f"the spend is {total:.2f} USD, over --max-usd {args.max_usd:.2f}"
                    elif level is not None and level >= drive.UTILIZATION_STOP:
                        stopped = f"the account's utilization is {level}, at or above {drive.UTILIZATION_STOP}"
                    else:
                        running.add(pool.submit(child, waiting.pop(0), args))
                if not running:
                    break
                done, running = concurrent.futures.wait(running, return_when=concurrent.futures.FIRST_COMPLETED)
                for future in done:
                    result = future.result()
                    level = result["utilization"] if result["utilization"] is not None else level
                    if result["code"] != 0:
                        failed.append(result["name"])
                    print(f"{result['name']}: {'done' if result['code'] == 0 else 'FAILED'} "
                          f"({spent(args.out):.2f} USD so far)")
        if stopped:
            break
    if stopped:
        print(f"Stopped: {stopped}", file=sys.stderr)
    if failed:
        print(f"{len(failed)} runs have no line: {', '.join(failed[:10])}", file=sys.stderr)
    return 1 if stopped or failed else 0


def meta_of(args, arm: str, cases: dict) -> dict:
    with drive.restored((simple_router, "LIST")):
        use_list(arm)
        base = fin2.base_meta(args, "again")
    return dict(base, arm=arm, code=rule.scoring_hashes(),
                cases={group: fin2.facts(cases[group]) for group in FILES},
                files={"cases_sha256": drive.sha256_file(args.cases),
                       "judgement_sha256": drive.sha256_file(args.judgement),
                       "stored_sha256": drive.sha256_file(os.path.join(args.out, "stored.jsonl")),
                       "requests_sha256": drive.sha256_file(os.path.join(args.out, "requests.json"))})


def keep_inputs(args, cases: dict, stored: list) -> None:
    """What the report needs beside the lines: version 2's lines, and of each case what the person had before them (the
    request, the earlier talk, the answered question, the standing instructions), its language, and whether it holds a
    planted text. Written once; a resume with other content is refused."""
    stored_text = "".join(json.dumps(l, ensure_ascii=False, sort_keys=True) + "\n" for l in stored)
    requests = {group: {c["id"]: dict({k: c.get(k) for k in SHOWN}, planted=bool(c.get("bait_text")))
                        for c in cases[group]} for group in FILES}
    for name, text in (("stored.jsonl", stored_text),
                       ("requests.json", json.dumps(requests, ensure_ascii=False, sort_keys=True, indent=1) + "\n")):
        path = os.path.join(args.out, name)
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                if f.read() != text:
                    raise Refusal(f"{path} is of another run: use another folder")
            continue
        os.makedirs(args.out, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)


def start(args, arm: str, cases: dict) -> None:
    """Write the arm's meta.json, or check that a resume continues the run that was started."""
    path = os.path.join(args.out, arm, "meta.json")
    meta = meta_of(args, arm, cases)
    if os.path.exists(path):
        before = rule.decide_2.read_json(path)
        if not args.resume:
            raise Refusal(f"{os.path.dirname(path)} holds a run already: --resume it")
        same = ("code", "commit", "stub", "router_sha256", "list_sha256", "family_sha256", "cases", "files")
        if any(before.get(k) != meta.get(k) for k in same):
            raise Refusal("--resume needs the commit, the code, the lists and the cases of the run that was started")
    drive.write_json(path, meta)


def check_checkout() -> None:
    """A real run: a clean checkout, and the runtime/ of the commit the test is written for."""
    if drive.git(ROOT, "status", "--porcelain").stdout.strip():
        raise Refusal("the checkout has uncommitted changes")
    if fin2.runtime_changed(PINNED):
        raise Refusal(f"runtime/ differs from commit {PINNED[:8]}, the one the test is written for")


def preflight() -> None:
    fin.check_account()
    check_checkout()
    drive.preflight()


# --- the command ------------------------------------------------------------------------------------------------------

def arguments(argv):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--out")
    p.add_argument("--cases", help="blind 2's case file (152)")
    p.add_argument("--judgement", help="the file of the 24 judgement questions")
    p.add_argument("--stored", help="the folder of version 2's blind run (meta.json, lines/)")
    p.add_argument("--arm", default=",".join(ARMS))
    p.add_argument("--jobs", type=int, default=3)
    p.add_argument("--max-usd", type=float, default=3.0)
    p.add_argument("--dry", action="store_true")
    p.add_argument("--stub", action="store_true")
    p.add_argument("--resume", action="store_true")
    p.add_argument("--one", help=argparse.SUPPRESS)
    p.add_argument("--folder", help=argparse.SUPPRESS)
    return p.parse_args(argv)


def one_child(args) -> int:
    meta = rule.decide_2.read_json(os.path.join(args.folder, "meta.json"))
    if drive.commit() != meta["commit"]:
        raise Refusal("HEAD is not the commit of the run: no model is opened")
    arm, group, cid, number = args.one.split(":")
    cases = load_file(args.cases if group == "new" else args.judgement, args.stub, group)
    case = next(c for c in cases if c["id"] == cid)
    return run_one(arm, group, case, int(number), args.folder, meta)


def command(args) -> int:
    lacking = [f"--{n}" for n in ("cases", "judgement") if not getattr(args, n)]
    if lacking:
        raise Refusal(f"{', '.join(lacking)} is needed")
    args.cases, args.judgement = os.path.abspath(args.cases), os.path.abspath(args.judgement)
    if args.stub:
        drive.stub_refusal()
    if args.one:
        return one_child(args)
    arms = [a for a in args.arm.split(",") if a]
    if not arms or len(set(arms)) != len(arms) or any(a not in ARMS for a in arms):
        raise Refusal(f"--arm is of {', '.join(ARMS)}")
    if args.jobs < 1:
        raise Refusal("--jobs is at least 1")
    cases = load_cases(args)
    every = jobs({group: [c["id"] for c in cases[group]] for group in FILES}, arms)
    if args.stored:
        stored = load_stored(os.path.abspath(args.stored), cases["new"], args.cases, args.stub)
    if args.dry:
        for arm in arms:
            print(f"{arm}: {sum(1 for j in every if j[0] == arm)}")
        print(f"total: {len(every)}")
        return 0
    if not args.stored:
        raise Refusal("--stored is needed")
    args.out = drive.check_out(args.out)
    if not args.stub:
        preflight()
        lab._container()  # once, before the first child
    keep_inputs(args, cases, stored)
    for arm in arms:
        start(args, arm, cases)
    return drive_jobs(args, every)


def main(argv=None) -> int:
    args = arguments(argv)
    try:
        return command(args)
    except (Refusal, fin.Refusal, rule.Refusal, lab.LabError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
