#!/usr/bin/env python3
"""Lint a UX flows document written from assets/flows-template.md against its PRD.

Usage: python3 lint_flows.py --file <flows.md> --prd <prd.md> [--phase P-n] [--report <lint.json>] [--json]

Prints JSON on stdout: ok, summary (the line a reply quotes), counts, errors. --report <path> also writes
the record of the evidence convention to that file (script, date, arguments, ok, summary, errors, counts),
so a reviewer can check the lint ran and what it checked. Usage errors, an unknown flag among them, go to
stderr with exit 2 and write no report.

Checks:
  - required sections are present; ids (IA, SCREEN, FLOW, ASSUMPTION, OPEN) are unique
  - every IA has Parent:, URL:, Filled by: and Source:
  - every SCREEN has Purpose:, Regions:, States:, Breakpoints: and Source:
  - screen-states: every SCREEN names at least one state called `empty` or `error` in States: (for a
    message such as an email or a notification, the error state is the delivery failure)
  - every FLOW has Actor: U-n, Trigger:, Steps:, End:, Failures:, Keyboard: and Source:, and its
    steps name at least one SCREEN- that exists
  - the header has `- Entry: SCREEN-n`, a listed screen
  - every FLOW has Frequency: often | sometimes | rarely and Access: from SCREEN-n, region <name>;
    <k> actions; narrow: <k> actions
  - every numbered step (a number after `Steps:`, `;` or at a line start, or before `on SCREEN-n`) reads `<n>. on SCREEN-n: <action>`
  - access-start: step 1 is on the screen that Access: names
  - access-count: the first <k> of Access: is the number of numbered steps; the narrow one is not smaller
  - access-region: the region of Access: is in the Regions: of that screen
  - access-often: a flow done often starts on the Entry screen, in one of its first three regions, or has
    a `Why not first:` with a reason
  - every SCREEN is named by at least one FLOW
  - every must/should feature of the PRD (in the given phase, when --phase is set) has a Coverage line
  - every Coverage line names FLOW-/SCREEN- ids that exist, or "no screen:" with a reason
  - spec-pending-line: the header has a `- Spec pending:` line whose value is `none` or a list of F-n ids
  - spec-pending-steps: every step of a FLOW whose Source: names a listed F-n carries the words `spec pending`
  - every OPEN has Blocks: and Recommended:

Exit codes: 0 ok, 1 problems found, 2 usage error.
"""
import datetime
import json
import re
import sys

SECTIONS = ["## Summary", "## Sources", "## Information architecture", "## Screens", "## Flows", "## Coverage",
            "## Assumptions", "## Open questions", "## Readiness"]
STATES_RE = re.compile(r"States:\s*(.*?)(?=\s*(?:Purpose|Regions|Breakpoints|Source):|$)")
FREQUENCY_RE = re.compile(r"Frequency:\s*(often|sometimes|rarely)\b", re.I)
ACCESS_RE = re.compile(r"Access:\s*from\s+(SCREEN-\d+),\s*region\s+(.+?);\s*(\d+)\s+actions?;\s*narrow:\s*(\d+)\s+actions?")
STEP_RE = re.compile(r"\d+\.\s+on (SCREEN-\d+)\s*(?:\([^)]*\)\s*)?:")
STEP_START_RE = re.compile(r"(?:;\s*|\s+)(?=\d+\.\s+(?i:on\s+SCREEN-\d+))|(?:;|\n)\s*(?:[-*]\s+)?(?=\d+\.\s)")
REGIONS_RE = re.compile(r"Regions:\s*(.*?)(?=\s*(?:Purpose|States|Breakpoints|Source):|$)")
FIELDS = r"(?:Actor|Trigger|Frequency|Access|Steps|End|Failures|Keyboard|Source):"
WHY_RE = re.compile(r"Why not first:\s*(.*?)(?=\s*" + FIELDS + r"|$)")
ID_RE = re.compile(r"^\s*-\s*((?:IA|SCREEN|FLOW|ASSUMPTION|OPEN|F)-\d+)\s*:", re.M)


def blocks(text, prefixes, join=" "):
    out, cur = {}, None
    for ln in text.splitlines():
        m = ID_RE.match(ln)
        if m and m.group(1).startswith(prefixes):
            cur = m.group(1)
            out[cur] = [ln]
        elif cur and ln.startswith("  "):
            out[cur].append(ln)
        else:
            cur = None
    return {k: join.join(v) for k, v in out.items()}


def section(text, title):
    m = re.search(r"^## " + re.escape(title) + r"\s*$", text, re.M)
    if not m:
        return ""
    rest = text[m.end():]
    n = re.search(r"^## ", rest, re.M)
    return rest[: n.start()] if n else rest


def items(value):
    """The items of Regions:, split outside parentheses: at semicolons when there is one, else at commas."""
    depth, marks = 0, []
    for n, c in enumerate(value):
        depth += (c == "(") - (c == ")")
        if depth <= 0 and c in ",;":
            marks.append((n, c))
    sep = ";" if any(c == ";" for _, c in marks) else ","
    cuts = [-1] + [n for n, c in marks if c == sep] + [len(value)]
    return [value[a + 1:b] for a, b in zip(cuts, cuts[1:])]


def region_name(item):
    """A region as compared: without quotes, a leading number or "the", its note in parentheses, its final
    period, its case or extra spaces."""
    name = " ".join(re.sub(r"\(.*\)|[\"'`\u2018\u2019\u201c\u201d]", " ", item).split()).lower()
    name = re.sub(r"^(?:\d+[.)]?\s+)?(?:the\s+)?", "", name)
    return name.rstrip(".").strip()


def short_name(name):
    """The part of a region before its colon or before " with "."""
    return re.split(r":| with ", name)[0].strip()


def steps_of(block):
    """The numbered steps of a flow, from the block with its line breaks. A step starts at a number after
    `Steps:`, after `;` or at a line start, and wherever `<n>. on SCREEN-n` appears."""
    sm = re.search(r"Steps:\s*(.*?)\s*(?:End:|$)", block, re.S)
    parts = STEP_START_RE.split(sm.group(1)) if sm else []
    return [" ".join(p.split()) for p in parts if re.match(r"\d+\.", p)]


def access_errors(flow, lines, screens, entry):
    out = []
    block = lines.replace("\n", " ")
    frequency = FREQUENCY_RE.search(block)
    if not frequency:
        out.append(f"{flow} lacks Frequency: often, sometimes or rarely")
    steps = steps_of(lines)
    for step in steps:
        if not STEP_RE.match(step):
            n = step.split(".")[0]
            out.append(f'{flow} step {n} must read "{n}. on SCREEN-n: <action>"')
    access = ACCESS_RE.search(block)
    if not access:
        out.append(f"{flow} lacks Access: from SCREEN-n, region <name>; <k> actions; narrow: <k> actions")
        return out
    screen, region, wide, narrow = access.group(1), access.group(2), int(access.group(3)), int(access.group(4))
    if wide != len(steps):
        out.append(f"access-count: {flow} Access: says {wide} actions, its Steps: has {len(steps)} numbered steps")
    if narrow < wide:
        out.append(f"access-count: {flow} Access: says {narrow} actions on narrow, fewer than the {wide} on wide")
    first = STEP_RE.match(steps[0]) if steps else None
    if first and first.group(1) != screen:
        out.append(f"access-start: {flow} Access: says {screen}, but step 1 is on {first.group(1)}; add the steps that "
                   "lead there, or correct Access:")
    if screen not in screens:
        return out  # reported as a screen that is not listed
    listed = REGIONS_RE.search(screens[screen])
    regions = [region_name(r) for r in items(listed.group(1))] if listed else []
    name = region_name(region)
    place = next((n for n, r in enumerate(regions) if name in (r, short_name(r))), None)
    if place is None:
        out.append(f"access-region: {flow} names the region {region!r}, which is not in Regions: of {screen}; "
                   f"write one of: {' | '.join(short_name(r) for r in regions)}")
    if not frequency or frequency.group(1).lower() != "often" or not entry:
        return out
    why = WHY_RE.search(block)
    if why and why.group(1).strip().rstrip(".").lower() not in ("", "none", "n/a", "-"):
        return out
    if screen != entry:
        out.append(f"access-often: {flow} is done often and starts on {screen}, not on the Entry screen {entry}, "
                   "with no 'Why not first:' reason")
    elif place is not None and place >= 3:
        out.append(f"access-often: {flow} is done often and starts in region {region!r}, not one of the first three "
                   f"of {screen}, with no 'Why not first:' reason")
    return out


VALUE_FLAGS = ("--file", "--prd", "--phase", "--report")
SWITCHES = ("--json",)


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
    return args, None


def main(argv):
    if "--help" in argv or "-h" in argv:
        print(__doc__)
        return 0
    args, problem = parse(argv)
    if problem:
        print(f"Error: {problem}. See --help.", file=sys.stderr)
        return 2
    as_json = bool(args.get("--json"))
    path, prd, phase, report = args.get("--file"), args.get("--prd"), args.get("--phase"), args.get("--report")
    if not path or not prd:
        print("Error: --file <flows.md> and --prd <prd.md> are required. See --help.", file=sys.stderr)
        return 2
    try:
        text = open(path, encoding="utf-8").read()
        prd_text = open(prd, encoding="utf-8").read()
    except OSError as e:
        print(f"Error: cannot read input: {e}", file=sys.stderr)
        return 2
    errors = []
    for s in SECTIONS:
        if s not in text:
            errors.append(f"missing section {s!r}")
    ids = [i for i in ID_RE.findall(text) if not i.startswith("F-")]
    dup = {i for i in ids if ids.count(i) > 1}
    if dup:
        errors.append(f"duplicate ids: {sorted(dup)}")
    ia = blocks(section(text, "Information architecture"), ("IA-",))
    screens = blocks(section(text, "Screens"), ("SCREEN-",))
    flow_lines = blocks(section(text, "Flows"), ("FLOW-",), "\n")
    flows = {k: v.replace("\n", " ") for k, v in flow_lines.items()}
    for i, b in ia.items():
        for part in ("Parent:", "URL:", "Filled by:", "Source:"):
            if part not in b:
                errors.append(f"{i} lacks {part}")
    for i, b in screens.items():
        for part in ("Purpose:", "Regions:", "States:", "Breakpoints:", "Source:"):
            if part not in b:
                errors.append(f"{i} lacks {part}")
        sm = STATES_RE.search(b)
        if sm and not re.search(r"\b(?:empty|error)\b", sm.group(1), re.I):
            errors.append(f"screen-states: {i} names no empty or error state in States: "
                          "(for a message, the error state is the delivery failure)")
    em = re.search(r"^-\s*Entry:[ \t]*(.*)$", text, re.M)
    entry = em.group(1).strip().rstrip(".") if em else None
    if entry is None:
        errors.append('missing the "- Entry: SCREEN-n" header line')
    elif entry not in screens:
        errors.append("Entry: must be one SCREEN-n that is listed")
        entry = None
    crossed = set()
    for i, b in flows.items():
        errors.extend(access_errors(i, flow_lines[i], screens, entry))
        for part in ("Trigger:", "Steps:", "End:", "Failures:", "Keyboard:", "Source:"):
            if part not in b:
                errors.append(f"{i} lacks {part}")
        if not re.search(r"Actor:\s*U-\d+", b):
            errors.append(f"{i} lacks Actor: U-n")
        named = set(re.findall(r"\bSCREEN-\d+\b", b))
        if not named:
            errors.append(f"{i} names no SCREEN- in its steps")
        for s in named:
            if s not in screens:
                errors.append(f"{i} names {s}, which is not listed under Screens")
        crossed |= named
    for s in screens:
        if s not in crossed:
            errors.append(f"{s} is crossed by no flow")
    prd_feats = {}
    for fid, body in blocks(prd_text, ("F-",)).items():
        pm = re.search(r"Priority:\s*(must|should|later)\b", body)
        ph = re.search(r"Phase:\s*(P-\d+)", body)
        prd_feats[fid] = (pm.group(1) if pm else "unknown", ph.group(1) if ph else None)
    coverage = blocks(section(text, "Coverage"), ("F-",))
    for fid, (pr, ph) in prd_feats.items():
        if pr in ("must", "should") and (phase is None or ph == phase):
            if fid not in coverage:
                errors.append(f"{fid} ({pr}, {ph}) has no Coverage line")
    for fid, b in coverage.items():
        if fid not in prd_feats:
            errors.append(f"Coverage names {fid}, which the PRD does not define")
        refs = re.findall(r"\b(?:FLOW|SCREEN)-\d+\b", b)
        if not refs and "no screen:" not in b:
            errors.append(f"Coverage line for {fid} names no FLOW/SCREEN and gives no 'no screen:' reason")
        for r in refs:
            if r not in flows and r not in screens:
                errors.append(f"Coverage for {fid} names {r}, which does not exist")
    for i, b in blocks(text, ("OPEN-",)).items():
        for part in ("Blocks:", "Recommended:"):
            if part not in b:
                errors.append(f"{i} lacks {part}")
    sp = re.search(r"^-\s*Spec pending:[ \t]*(.*)$", text, re.M)
    if not sp:
        errors.append('missing the "- Spec pending:" header line')
    else:
        value = sp.group(1).strip()
        pending = re.findall(r"\bF-\d+\b", value)
        if value.lower().rstrip(".") != "none" and not pending:
            errors.append('spec-pending-line: "- Spec pending:" must be none or a list of F-n ids')
        for fid in pending:
            for i, b in flows.items():
                src = re.search(r"Source:(.*)$", b)
                if not src or not re.search(r"\b" + re.escape(fid) + r"\b", src.group(1)):
                    continue
                for step in steps_of(flow_lines[i]):
                    if not re.search(r"spec pending", step, re.I):
                        n = re.match(r"(\d+)\.", step).group(1)
                        errors.append(f'spec-pending-steps: {i} step {n} lacks "spec pending" ({fid} has no spec)')
    ok = not errors
    counts = {"IA": len(ia), "SCREEN": len(screens), "FLOW": len(flows), "covered": len(coverage)}
    summary = (f"lint_flows {'ok' if ok else 'FAILED'}: {len(errors)} errors; {counts['IA']} IA nodes, "
               f"{counts['SCREEN']} screens, {counts['FLOW']} flows, {counts['covered']} features covered"
               + (f"; phase {phase}" if phase else "; every phase"))
    result = {"ok": ok, "summary": summary, "counts": counts, "errors": errors}
    if report:
        record = {"script": "lint_flows.py", "date": datetime.date.today().isoformat(),
                  "arguments": {k: v for k, v in args.items() if k != "--report"},
                  "ok": ok, "summary": summary, "errors": errors, "counts": counts}
        try:
            with open(report, "w", encoding="utf-8") as f:
                json.dump(record, f, indent=2)
                f.write("\n")
        except OSError as e:
            print(f"Error: cannot write the report: {e}", file=sys.stderr)
            return 2
    print(json.dumps(result, indent=2 if as_json else None))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
