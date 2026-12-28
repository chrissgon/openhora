#!/usr/bin/env python3
"""Lint a design results document against its brief.

Usage: python3 lint_result.py --file <results.md> --brief <brief.md> [--root <dir>]
                              [--report <results.lint.json>] [--json]

Checks:
  - required sections (Runs, Critique, Decision, Next) and header lines (Brief, Tool, Mode)
  - Runs has the columns Run, Round, Direction, Status, Pack and Outputs
  - every run row has a status among planned, waiting on user, done, approved
  - every run row names its prompt pack in Pack (a path ending in prompt.md), and that file exists
  - every run marked done or approved lists outputs, and every output path that is not a URL exists
    (paths are relative to --root, default the current directory)
  - every CRIT of the brief has a Critique row, and every done or approved run has a verdict in it:
    pass, partial or fail followed by ':' and evidence
  - when every run of the latest round is done, a Recommendation is written
  - the document status is "waiting on user" when any run is waiting on the user
  - when the brief's type is screen, the tool is the code prototype and a run of round 2 is done (or approved):
    a section Blocks with the columns Block, States, Width, File and Check and at least one row; each File
    exists; each Check is 'ok' or 'finding F-<n>', a finding the Critique section lists as '- F-<n>: …'.
    The two reports of check_page.mjs stand in the run's folder, blocks/check.json and check.json; a row 'ok' is a
    block that blocks/check.json checked and that neither report has a problem for. A finding says 'not checked'
    only when a report has "engine": null (no browser); this holds for the findings a row of Blocks names.
    check.json was run with --blocks on at least one screen page and on every .html of the run's Outputs, and when its ok is false the Critique section lists at least one finding

Prints JSON on stdout: ok, summary (the line a reply quotes), counts, errors. --report <path> also writes
the record of the evidence convention to that file (script, date, arguments, ok, summary, errors, counts),
kept next to the results document as the evidence of the last run. Usage errors go to stderr.
Exit codes: 0 ok, 1 problems found, 2 usage error.
"""
import datetime
import json
import os
import re
import sys

STATUSES = {"planned", "waiting on user", "done", "approved"}
VALUE_FLAGS = ("--file", "--brief", "--root", "--report")
SWITCHES = ("--json",)
COLUMNS = ("Run", "Round", "Direction", "Status", "Pack", "Outputs")
EMPTY = ("", "-", "—")
BLOCK_COLUMNS = ("Block", "States", "Width", "File", "Check")


def section(text, title):
    m = re.search(r"^## " + re.escape(title) + r"\s*$", text, re.M)
    if not m:
        return ""
    rest = text[m.end():]
    n = re.search(r"^## ", rest, re.M)
    return rest[: n.start()] if n else rest


def table(sec):
    rows = []
    for ln in sec.splitlines():
        if ln.startswith("|") and not re.match(r"^\|\s*-", ln):
            rows.append([c.strip() for c in ln.strip().strip("|").split("|")])
    return rows[0] if rows else [], rows[1:]


def read_report(path):
    """A report of check_page.mjs, or None when there is none to read."""
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) and data.get("script") == "check_page.mjs" else None


def rerun(folder, name):
    """The command that writes the report again."""
    pages = f"{folder}/blocks/*.html" if name == "blocks/check.json" else "<the screen pages>"
    return (f"run again: node check_page.mjs --html {pages} --widths <w,w> --modes <light,dark> "
            f"--colours <brief.md> --blocks {folder}/blocks --report {folder}/{name}")


def check_blocks(text, root, folders, outputs):
    """Errors of the table Blocks and of the reports in the folders of the round-2 runs, whose Outputs are given."""
    def real(p):
        return os.path.realpath(os.path.join(root, p))

    def pages_of(data):
        return {real(p) for p in data.get("arguments", {}).get("--html", [])}

    if not re.search(r"^## Blocks\s*$", text, re.M):
        return ["round 2 of a screen in a code prototype needs the section '## Blocks' with its table"]
    head, rows = table(section(text, "Blocks"))
    missing = [c for c in BLOCK_COLUMNS if c not in head]
    if head and missing:
        return ["Blocks lacks the column(s) " + ", ".join(missing)]
    if not rows:
        return ["Blocks has no rows"]
    findings = dict(re.findall(r"^\s*-\s*(F-\d+)\s*:\s*(\S.*)$", section(text, "Critique"), re.M))
    errors, reports = [], []
    for folder in folders:
        for name in ("blocks/check.json", "check.json"):
            path = os.path.join(folder, name)
            data = read_report(os.path.join(root, path))
            if data is None:
                errors.append(f"{path}: no report of check_page.mjs there; {rerun(folder, name)}")
                continue
            reports.append((path, name, data))
            if name != "check.json":
                continue
            if "--blocks" not in data.get("arguments", {}):
                errors.append(f"{path}: written without --blocks, so no block was compared; {rerun(folder, name)}")
            checked_pages = pages_of(data)
            if not any(not p.startswith(real(f"{folder}/blocks") + os.sep) for p in checked_pages):
                errors.append(f"{path}: checked no screen page; {rerun(folder, name)}")
            for p in outputs.get(folder, []):
                if (p.endswith(".html") and not p.startswith(f"{folder}/blocks/") and real(p) not in checked_pages):
                    errors.append(f"{path}: did not check {p}; {rerun(folder, name)}")
            if data.get("ok") is False and not findings:
                errors.append(f"{path}: the check failed and Critique lists no finding 'F-<n>: …'; "
                              f"name what is left, or repair and {rerun(folder, name)}")
    no_engine = any(data.get("engine", "") is None for _, _, data in reports)
    checked = set().union(*(pages_of(d) for _, n, d in reports if n == "blocks/check.json"))
    has_blocks_report = any(n == "blocks/check.json" for _, n, _ in reports)
    if not no_engine:
        cells = (r[head.index("Check")].strip(" `") for r in rows if len(r) >= len(head))
        for fid in dict.fromkeys(m.group(1) for m in (re.match(r"finding\s+(F-\d+)\b", c, re.I) for c in cells) if m):
            if "not checked" in findings.get(fid, "").lower():
                errors.append(f"{fid} says 'not checked', but no report has \"engine\": null (the engine ran); "
                              "run check_page.mjs again and write what it says")
    for r in rows:
        if len(r) < len(head):
            errors.append(f"block row {r[0] if r else '?'} has fewer than {len(head)} cells")
            continue
        name, path, result = (r[head.index(c)].strip(" `") for c in ("Block", "File", "Check"))
        if path in EMPTY:
            errors.append(f"block {name}: File names no file")
        elif not os.path.isfile(os.path.join(root, path)):
            errors.append(f"block {name}: file {path} does not exist")
        named = re.match(r"finding\s+(F-\d+)\b", result, re.I)
        if result.lower() == "ok":
            known = {name.lower(), os.path.splitext(os.path.basename(path))[0].lower()}
            for report, _, data in reports:
                if data.get("engine", "") is None:
                    errors.append(f"block {name}: check is 'ok' but {report} checked nothing: there was no browser")
                if known & {str(b).lower() for b in data.get("failed_blocks", [])}:
                    errors.append(f"block {name}: check is 'ok' but {report} has a problem for it")
            if has_blocks_report and real(path) not in checked:
                errors.append(f"block {name}: check is 'ok' but blocks/check.json did not check {path}")
        if named and named.group(1) not in findings:
            errors.append(f"block {name}: check names {named.group(1)}, which Critique does not list")
        elif not named and result.lower() != "ok":
            errors.append(f"block {name}: check must be 'ok' or 'finding F-<n>', got {result!r}")
    return errors


def parse(argv):
    """The flags given, as {flag: value or True}, and None; or None and the message of a usage error."""
    args, i = {}, 0
    while i < len(argv):
        a = argv[i]
        if a in VALUE_FLAGS:
            if i + 1 >= len(argv):
                return None, f"{a} needs a value"
            args[a] = argv[i + 1]
            i += 2
        elif a in SWITCHES:
            args[a] = True
            i += 1
        else:
            return None, f"unknown argument {a!r}"
    if "--file" not in args or "--brief" not in args:
        return None, "--file and --brief are required"
    return args, None


def check(text, brief, root):
    """(errors, counts) of a results document against its brief."""
    errors = []
    for s in ("Runs", "Critique", "Decision", "Next"):
        if not re.search(r"^## " + s + r"\s*$", text, re.M):
            errors.append(f"missing section '## {s}'")
    for h in ("Brief", "Tool", "Mode"):
        if not re.search(r"^- " + h + r":\s*\S", text, re.M):
            errors.append(f"missing header line '- {h}:'")
    run_head, runs = table(section(text, "Runs"))
    missing = [c for c in COLUMNS if c not in run_head]
    if run_head and missing:
        errors.append("Runs lacks the column(s) " + ", ".join(missing))
    col = {c: run_head.index(c) for c in COLUMNS if c in run_head}

    def cell(row, name):
        return row[col[name]] if name in col and col[name] < len(row) else ""

    run_ids, done_ids, waiting, rounds, packs = [], [], False, {}, 0
    folders, built = [], {}  # of the round-2 runs that are done: their folders, and each folder's Outputs
    for r in runs:
        if len(r) < len(run_head):
            errors.append(f"run row {r[0] if r else '?'} has fewer than {len(run_head)} cells")
            continue
        rid, status, outputs = cell(r, "Run"), cell(r, "Status"), cell(r, "Outputs")
        run_ids.append(rid)
        st = status.lower()
        if st not in STATUSES:
            errors.append(f"{rid}: status {status!r} is not one of {sorted(STATUSES)}")
        rounds.setdefault(cell(r, "Round"), []).append(st)
        if cell(r, "Round") == "2" and st in ("done", "approved"):
            folder = os.path.dirname(cell(r, "Pack").strip(" `"))
            if folder not in folders:
                folders.append(folder)
            built.setdefault(folder, []).extend(
                p.strip(" `") for p in re.split(r"[,;]| and ", outputs))
        if st == "waiting on user":
            waiting = True
        if "Pack" in col:
            pack = cell(r, "Pack").strip(" `")
            if not pack.endswith("prompt.md"):
                errors.append(f"{rid}: Pack must be the path of the run's prompt.md, got {pack!r}")
            elif not os.path.isfile(os.path.join(root, pack)):
                errors.append(f"{rid}: prompt pack {pack} does not exist")
            else:
                packs += 1
        if st in ("done", "approved"):
            done_ids.append(rid)
            paths = [p.strip(" `") for p in re.split(r"[,;]| and ", outputs) if p.strip(" `") not in EMPTY]
            if not paths:
                errors.append(f"{rid}: marked {st} but lists no outputs")
            for p in paths:
                if re.match(r"https?://", p) or " " in p:
                    continue
                if not os.path.exists(os.path.join(root, p)):
                    errors.append(f"{rid}: output {p} does not exist")
    if not run_ids:
        errors.append("Runs has no rows")
    screen = re.search(r"^- Type:\s*screen\b", brief, re.M | re.I)
    if folders and screen and re.search(r"^- Tool:.*code prototype", text, re.M | re.I):
        errors.extend(check_blocks(text, root, folders, built))
    head, crit_rows = table(section(text, "Critique"))
    brief_crits = re.findall(r"^\s*-\s*(CRIT-\d+):", section(brief, "Evaluation criteria"), re.M)
    by_crit = {r[0]: r for r in crit_rows if r}
    for c in brief_crits:
        if c not in by_crit:
            errors.append(f"{c} of the brief has no Critique row")
            continue
        for rid in done_ids:
            if rid not in head:
                errors.append(f"Critique has no column for {rid}")
                continue
            verdict = by_crit[c][head.index(rid)] if head.index(rid) < len(by_crit[c]) else ""
            if not re.match(r"^(pass|partial|fail)\s*:\s*\S", verdict, re.I):
                errors.append(f"{c} × {rid}: verdict must be 'pass|partial|fail: evidence', got {verdict!r}")
    if rounds:
        latest = sorted(rounds, key=lambda x: int(re.sub(r"\D", "", x) or 0))[-1]
        if all(s in ("done", "approved") for s in rounds[latest]):
            if not re.search(r"^- Recommendation:\s*(?!\{)\S", section(text, "Decision"), re.M):
                errors.append("every run of the latest round is done but no Recommendation is written")
    if waiting and not re.search(r"^- Status:\s*waiting on user", text, re.M):
        errors.append("a run is waiting on the user but the document status is not 'waiting on user'")
    counts = {"runs": len(run_ids), "done": len(done_ids), "packs": packs, "criteria": len(brief_crits)}
    return errors, counts


def main(argv):
    if "--help" in argv or "-h" in argv:
        print(__doc__)
        return 0
    args, problem = parse(argv)
    if problem:
        print(f"Error: {problem}. See --help.", file=sys.stderr)
        return 2
    try:
        text = open(args["--file"], encoding="utf-8").read()
        brief = open(args["--brief"], encoding="utf-8").read()
    except OSError as e:
        print(f"Error: cannot read input: {e}", file=sys.stderr)
        return 2
    errors, counts = check(text, brief, args.get("--root", "."))
    ok = not errors
    summary = (f"lint_result {'ok' if ok else 'FAILED'}: {len(errors)} errors; {counts['runs']} runs, "
               f"{counts['done']} done, {counts['packs']} prompt packs, {counts['criteria']} criteria")
    if "--report" in args:
        record = {"script": "lint_result.py", "date": datetime.date.today().isoformat(),
                  "arguments": {k: v for k, v in args.items() if k != "--report"},
                  "ok": ok, "summary": summary, "errors": errors, "counts": counts}
        try:
            with open(args["--report"], "w", encoding="utf-8") as f:
                json.dump(record, f, indent=2)
                f.write("\n")
        except OSError as e:
            print(f"Error: cannot write the report: {e}", file=sys.stderr)
            return 2
    result = {"ok": ok, "summary": summary, "counts": counts, "errors": errors}
    print(json.dumps(result, indent=2 if args.get("--json") else None))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
