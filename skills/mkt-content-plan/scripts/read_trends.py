#!/usr/bin/env python3
"""Read a trend scan for the calendar: its age, and which passed candidates a slot may take.

Usage:
  python3 read_trends.py --trends docs/marketing/trends.md --today 2038-10-07 \
      --pillars "Small tools|Database performance|AI for databases"

--today is the planning date: the date the request or the state file states as today, else `date +%F`.
--pillars is the strategy's pillars, as passed to slots.py.

A scan whose `- Date:` is at most 7 days before --today is fresh. A passed candidate (a `### T<n>:` block under
`## Passed`) is usable when the scan is fresh and its `- Pillar:` is one of --pillars (compared without case,
punctuation or extra spaces). A rejected candidate (`## Rejected`) is never usable. Each usable candidate carries
its material (the part of `- Angle:` after `Material:`), `needs_material` (the angle reads "needs the person's
material") and its sources (number, URL, access date, from `## Sources`).

Prints JSON on stdout: {"scan_date", "today", "age_days", "max_age_days", "fresh", "usable": [{"id", "candidate",
"pillar", "angle", "material", "needs_material", "sources": [{"n", "url", "accessed"}]}], "not_taken": [{"id",
"candidate", "pillar", "reason"}], "rejected": ["<R id>: <candidate>"]}.
Exit 0 when the scan is fresh, 1 when it is stale (the JSON is printed all the same), 2 on a usage error (no file,
no Date line, a Date after --today, a bad date, no `## Passed` or `## Sources` heading), with the message on stderr.
Standard library only; no network.
"""
import argparse
import json
import re
import sys
from datetime import date

MAX_AGE_DAYS = 7
NEEDS_MATERIAL = "needs the person's material"


def fail(message):
    print(f"read_trends.py: {message}", file=sys.stderr)
    sys.exit(2)


def norm(text):
    return " ".join(re.sub(r"[^\w\s]", " ", text.lower()).split())


def sections(text):
    """(header lines, {heading: lines}) split on `## ` headings."""
    header, out, current = [], {}, None
    for line in text.splitlines():
        m = re.match(r"^##\s+(.+?)\s*$", line)
        if m:
            current = m.group(1)
            out.setdefault(current, [])
        elif current is None:
            header.append(line)
        else:
            out[current].append(line)
    return header, out


def field(lines, key):
    for line in lines:
        m = re.match(r"^-\s+" + re.escape(key) + r":\s*(.*?)\s*$", line.strip())
        if m:
            return m.group(1)
    return None


def passed(lines):
    items, cur = [], None
    for line in lines:
        m = re.match(r"^###\s+(T\d+)\s*:\s*(.*?)\s*$", line)
        if m:
            cur = {"id": m.group(1), "candidate": m.group(2), "lines": []}
            items.append(cur)
        elif cur is not None:
            cur["lines"].append(line)
    return items


def rejected(lines):
    out = []
    for line in lines:
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) >= 2 and re.fullmatch(r"R\d+", cells[0]):
            out.append(f"{cells[0]}: {cells[1]}")
    return out


def sources(lines):
    out = {}
    for line in lines:
        m = re.match(r"^\[(\d+)\]\s+(.*)$", line.strip())
        if m:
            url = re.search(r"URL:\s*(\S+)", m.group(2))
            accessed = re.search(r"Accessed:\s*(\d{4}-\d{2}-\d{2})", m.group(2))
            out[int(m.group(1))] = {"n": int(m.group(1)), "url": url.group(1) if url else None,
                                    "accessed": accessed.group(1) if accessed else None}
    return out


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--trends", required=True, help="the trend scan, docs/marketing/trends.md")
    p.add_argument("--today", required=True, help="the planning date, YYYY-MM-DD")
    p.add_argument("--pillars", required=True, help="the strategy's pillars, separated by |")
    a = p.parse_args(argv)
    try:
        today = date.fromisoformat(a.today)
    except ValueError:
        fail(f"--today {a.today!r} is not a date YYYY-MM-DD")
    try:
        with open(a.trends, encoding="utf-8") as fh:
            text = fh.read()
    except OSError as e:
        fail(f"cannot read {a.trends}: {e}")
    header, parts = sections(text)
    raw = field(header, "Date")
    if not raw:
        fail(f"{a.trends} has no `- Date:` line")
    try:
        scan = date.fromisoformat(raw[:10])
    except ValueError:
        fail(f"the scan's Date {raw!r} is not a date YYYY-MM-DD")
    age = (today - scan).days
    if age < 0:
        fail(f"the scan's Date {scan} is after the planning date {today}")
    fresh = age <= MAX_AGE_DAYS
    pillars = {norm(x) for x in a.pillars.split("|") if x.strip()}
    for heading in ("Passed", "Sources"):
        if heading not in parts:
            fail(f"{a.trends} has no `## {heading}` section")
    refs = sources(parts["Sources"])
    usable, not_taken = [], []
    for item in passed(parts["Passed"]):
        pillar = field(item["lines"], "Pillar") or ""
        angle = field(item["lines"], "Angle") or ""
        if not fresh:
            reason = f"the scan is {age} days old; at most {MAX_AGE_DAYS}"
        elif norm(pillar) not in pillars:
            reason = f"its pillar {pillar!r} is not a pillar of the strategy"
        else:
            reason = None
        if reason:
            not_taken.append({"id": item["id"], "candidate": item["candidate"], "pillar": pillar, "reason": reason})
            continue
        material = angle.split("Material:", 1)[1].strip() if "Material:" in angle else ""
        nums = [int(n) for n in re.findall(r"\[(\d+)\]", field(item["lines"], "Sources") or "")]
        usable.append({"id": item["id"], "candidate": item["candidate"], "pillar": pillar, "angle": angle,
                       "material": material, "needs_material": NEEDS_MATERIAL in angle.lower(),
                       "sources": [refs.get(n, {"n": n, "url": None, "accessed": None}) for n in nums]})
    json.dump({"scan_date": scan.isoformat(), "today": today.isoformat(), "age_days": age,
               "max_age_days": MAX_AGE_DAYS, "fresh": fresh, "usable": usable, "not_taken": not_taken,
               "rejected": rejected(parts.get("Rejected", []))}, sys.stdout, ensure_ascii=False, indent=1)
    print()
    return 0 if fresh else 1


if __name__ == "__main__":
    sys.exit(main())
