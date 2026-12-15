#!/usr/bin/env python3
"""Check a trend scan (docs/marketing/trends.md) against the rules of the mkt-trend-scan skill.

Usage:
  python3 check_trends.py --file docs/marketing/trends.md [--report docs/marketing/trends.check.json]
                          [--platforms-dir <folder of the platforms' data files>]
  python3 check_trends.py --lifecycle <date>,<date>,... --scan-date <YYYY-MM-DD>

The second form prints the lifecycle label of one candidate: {"lifecycle", "window", "dated_in_window",
"undated"}; a token that is `undated` or not a real calendar date counts as undated. It reads no file.

What it reads. The header (`- Key: value` lines before the first "## " heading), "## Passed" (one "### T<n>:
<candidate>" block per candidate, with `- Pillar:`, `- Audience:`, `- Angle:`, `- Gates:`, `- Lifecycle:` and
`- Sources:` lines), "## Rejected" (a table with the columns #, Candidate, Failed gate, Reason, Lifecycle, Sources),
"## Query plan" (required when the header says `Status: limited`) and "## Sources" (one line per source:
`[n] Publisher: <name> | Published: <YYYY-MM-DD | undated> | Accessed: <YYYY-MM-DD> | URL: <url> | Quote: "<words>"`).
`## Passed` and `## Rejected` hold `none` when empty.

Window and lifecycle. The header's `Window: <from> to <to>` must end on the `Date` line and span 14 days (from =
to - 13). The older half is the first 7 days, the newer half the last 7. Only sources with a valid date inside the
window count; a source whose date is not a real calendar date is an error (write `undated`). The label is computed
here: `dead` when no dated source is inside the window and at least one is dated outside it; `unknown` below 2
dated sources inside the window (this includes no dated source at all); then `emerging` when no source is in the
older half, `rising` when the newer half holds more, `peak` when the halves are equal, `saturated` when fewer.

Errors (each a string; exit 1 when there is one):
  header: a missing Owner, Language, Status, Date, Window, Reads, Search capability or Scope line, a Scope line
    that does not say "open web only", a Status that is not draft or limited, a Window that does not fit the Date.
  sections: a missing "## Passed", "## Rejected", "## Assumptions" or "## Sources" heading; a missing
    "## Query plan" when the status is limited.
  source: a line missing a field, a placeholder URL (an address that is not http or https, example.com, example.org,
    example.net, localhost, or holds `<`, `...`, `TBD` or `TODO`), a date that is neither real nor `undated`,
    a number used twice.
  passed: a missing field, a gate that is not `pass`, a lifecycle other than emerging or rising, a lifecycle that
    differs from its computation, fewer than 2 dated in-window sources from different publishers, a source number
    with no source line, an angle that is neither `needs the person's material` nor carries a `Material:` citation.
  rejected: no failed gate or no reason, a failed gate that is not FIT, SAFETY or TIMING, a TIMING rejection whose
    label differs from its computation or is emerging or rising, a FIT or SAFETY rejection whose lifecycle is not
    `not evaluated`, a source number with no source line.
  platform: a candidate named as trending on a platform (the platform names come from the `platform` key of each
    <platforms-dir>/<name>.json) when none of its cited sources is on that platform's hosts or is published by it.
    Without --platforms-dir this check is skipped and a warning says so.

Output: JSON on stdout {"ok", "summary", "errors", "warnings", "counts"}. With --report the record is also written
to that path: script, date, arguments (every flag given except --report), ok, summary, errors, warnings, counts.
Diagnostics go to stderr. Exit 0 ok, 1 errors found, 2 usage error or an unreadable file. Standard library only.
"""
import argparse
import datetime
import glob
import json
import os
import re
import sys
from urllib.parse import urlparse

SCRIPT = "check_trends.py"
WINDOW_DAYS = 14
HALF = 7
PASSING = ("emerging", "rising")
LABELS = ("emerging", "rising", "peak", "saturated", "dead", "unknown")
GATES = ("FIT", "SAFETY", "TIMING")
NOT_EVALUATED = "not evaluated"
NEEDS_MATERIAL = "needs the person's material"
HEADER_KEYS = ("Owner", "Language", "Status", "Date", "Window", "Reads", "Search capability", "Scope")
REQUIRED_SECTIONS = ("Passed", "Rejected", "Assumptions", "Sources")
PLACEHOLDER_HOSTS = ("example.com", "example.org", "example.net", "localhost")
SOURCE_LINE = re.compile(r"^\[(\d+)\]\s+(.*)$")
REF = re.compile(r"\[(\d+)\]")
FIELD = re.compile(r"^-\s+([A-Za-z' ]+?):\s*(.*)$")
TREND_WORDS = r"(?:trend\w*|viral|popular|hashtag\w*|rising)"


def parse_date(text):
    """A real calendar date written YYYY-MM-DD, else None."""
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", text or ""):
        return None
    try:
        return datetime.date.fromisoformat(text)
    except ValueError:
        return None


def lifecycle(dates, start, end):
    """The lifecycle label of one candidate from its sources' dates (datetime.date or None for undated), the first
    day of the window and its last day (the scan date)."""
    dated = [d for d in dates if d is not None]
    inside = [d for d in dated if start <= d <= end]
    if not inside and dated:
        return "dead"
    if len(inside) < 2:
        return "unknown"
    cut = start + datetime.timedelta(days=HALF)
    newer = sum(1 for d in inside if d >= cut)
    older = len(inside) - newer
    if older == 0:
        return "emerging"
    if newer > older:
        return "rising"
    if newer == older:
        return "peak"
    return "saturated"


def split_sections(text):
    """(header lines, {heading: lines}) with fenced blocks left in place."""
    header, sections, current = [], {}, None
    for line in text.splitlines():
        m = re.match(r"^##\s+(.+?)\s*$", line)
        if m:
            current = m.group(1)
            sections.setdefault(current, [])
        elif current is None:
            header.append(line)
        else:
            sections[current].append(line)
    return header, sections


def parse_header(lines):
    out = {}
    for line in lines:
        m = re.match(r"^-\s+([A-Za-z ]+?):\s*(.*)$", line)
        if m:
            out.setdefault(m.group(1).strip(), m.group(2).strip())
    return out


def parse_sources(lines, errors):
    """{number: {"publisher", "published", "date", "accessed", "url", "quote"}}."""
    sources = {}
    for line in lines:
        m = SOURCE_LINE.match(line.strip())
        if not m:
            continue
        number = int(m.group(1))
        body = m.group(2)
        label = "source [%d]" % number
        if number in sources:
            errors.append("%s: the number is used twice" % label)
            continue
        fields = {}
        head, quote_part = body, None
        qi = re.search(r"\|\s*Quote:\s*", body)
        if qi:
            head, quote_part = body[:qi.start()], body[qi.end():]
        for part in head.split("|"):
            km = re.match(r"^\s*(Publisher|Published|Accessed|URL):\s*(.*?)\s*$", part)
            if km:
                fields[km.group(1)] = km.group(2)
        for key in ("Publisher", "Published", "Accessed", "URL"):
            if not fields.get(key):
                errors.append("%s: the field %s is missing" % (label, key))
        quote = (quote_part or "").strip().strip('"').strip()
        if not quote:
            errors.append("%s: the field Quote is missing" % label)
        published = fields.get("Published", "")
        date = None
        if published and published.lower() != "undated":
            date = parse_date(published)
            if date is None:
                errors.append("%s: Published `%s` is not a real date; write `undated`" % (label, published))
        if fields.get("Accessed") and parse_date(fields["Accessed"]) is None:
            errors.append("%s: Accessed `%s` is not a real date" % (label, fields["Accessed"]))
        url = fields.get("URL", "")
        if url and placeholder(url):
            errors.append("%s: the URL `%s` is a placeholder or not an http address" % (label, url))
        sources[number] = {"publisher": fields.get("Publisher", ""), "published": published, "date": date,
                           "accessed": fields.get("Accessed", ""), "url": url, "quote": quote}
    return sources


def placeholder(url):
    if any(t in url for t in ("<", ">", "...", "TBD", "TODO")) or " " in url:
        return True
    p = urlparse(url)
    if p.scheme not in ("http", "https") or not p.hostname:
        return True
    host = p.hostname.lower()
    return any(host == h or host.endswith("." + h) for h in PLACEHOLDER_HOSTS)


def parse_passed(lines):
    """[{"id", "name", "fields": {key: value}}] from the ### blocks."""
    items, cur = [], None
    for line in lines:
        m = re.match(r"^###\s+(T\d+)\s*:\s*(.*?)\s*$", line)
        if m:
            cur = {"id": m.group(1), "name": m.group(2), "fields": {}}
            items.append(cur)
            continue
        if cur is not None:
            fm = FIELD.match(line.strip())
            if fm:
                cur["fields"].setdefault(fm.group(1).strip(), fm.group(2).strip())
    return items


def parse_rejected(lines):
    """[{"id", "Candidate", "Failed gate", ...}] from the table, columns found by their header names."""
    rows, names = [], None
    for line in lines:
        s = line.strip()
        if not s.startswith("|"):
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
            continue
        if names is None:
            names = [c.lower() for c in cells]
            continue
        row = {names[i]: cells[i] for i in range(min(len(names), len(cells)))}
        rows.append(row)
    return rows, names


def refs_of(text):
    return [int(n) for n in REF.findall(text or "")]


def is_none(lines):
    body = [l.strip() for l in lines if l.strip()]
    return len(body) == 1 and body[0].strip("`*_ .").lower() == "none"


def platform_names(directory):
    names = {}
    for path in sorted(glob.glob(os.path.join(directory, "*.json"))):
        if os.path.basename(path).count(".") != 1:
            continue  # a platform's data file has one dot in its name; others (a second extension) are not data files
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            continue
        name = data.get("platform") if isinstance(data, dict) else None
        if isinstance(name, str) and name:
            hosts = [h.lower() for h in data.get("hosts", []) if isinstance(h, str)]
            names[name.lower()] = hosts
    return names


def on_platform(source, name, hosts):
    host = (urlparse(source["url"]).hostname or "").lower()
    if any(host == h or host.endswith("." + h) for h in hosts if h):
        return True
    return name in source["publisher"].lower() or name in host


def names_trend_on(text, name):
    n = re.escape(name)
    t = text.lower()
    return bool(re.search(TREND_WORDS + r"\W+(?:\w+\W+){0,3}?(?:on|in|across|at|for)\s+" + n + r"\b", t)
                or re.search(r"\b" + n + r"\W+(?:\w+\W+){0,2}?" + TREND_WORDS, t))


def check_platform(label, text, cited, sources, platforms, errors):
    for name, hosts in platforms.items():
        if names_trend_on(text, name):
            if not any(n in sources and on_platform(sources[n], name, hosts) for n in cited):
                errors.append("%s: named as trending on %s with no cited source from %s" % (label, name, name))


def check(text, platforms=None):
    errors, warnings = [], []
    head_lines, sections = split_sections(text)
    header = parse_header(head_lines)
    for key in HEADER_KEYS:
        if not header.get(key):
            errors.append("header: the %s line is missing" % key)
    if header.get("Scope") and "open web only" not in header["Scope"].lower():
        errors.append("header: the Scope line must say that the scan sees the open web only")
    status = header.get("Status", "").strip().lower()
    if status and status not in ("draft", "limited"):
        errors.append("header: Status `%s` is neither draft nor limited" % header["Status"])
    today = parse_date(header.get("Date", ""))
    if header.get("Date") and today is None:
        errors.append("header: Date `%s` is not a real date" % header["Date"])
    start = end = None
    wm = re.fullmatch(r"(\d{4}-\d{2}-\d{2})\s+to\s+(\d{4}-\d{2}-\d{2})", header.get("Window", ""))
    if header.get("Window"):
        if not wm or parse_date(wm.group(1)) is None or parse_date(wm.group(2)) is None:
            errors.append("header: Window must read `<YYYY-MM-DD> to <YYYY-MM-DD>`")
        else:
            start, end = parse_date(wm.group(1)), parse_date(wm.group(2))
            if end - start != datetime.timedelta(days=WINDOW_DAYS - 1):
                errors.append("header: the Window must span %d days (from = to - %d)" % (WINDOW_DAYS, WINDOW_DAYS - 1))
            if today is not None and end != today:
                errors.append("header: the Window must end on the Date")
    for name in REQUIRED_SECTIONS:
        if name not in sections:
            errors.append("sections: the heading `## %s` is missing" % name)
    if status == "limited" and "Query plan" not in sections:
        errors.append("sections: Status is limited and the heading `## Query plan` is missing")

    sources = parse_sources(sections.get("Sources", []), errors)

    def resolve(label, cell, need):
        nums = refs_of(cell)
        for n in nums:
            if n not in sources:
                errors.append("%s: cites [%d], which has no line under Sources" % (label, n))
        if need and not nums:
            errors.append("%s: cites no source" % label)
        return [n for n in nums if n in sources]

    def dates_of(nums):
        return [sources[n]["date"] for n in nums]

    passed, rejected = [], []
    if "Passed" in sections and not is_none(sections["Passed"]):
        passed = parse_passed(sections["Passed"])
        if not passed:
            errors.append("passed: no `### T<n>: <candidate>` block found (write `none` when empty)")
    for item in passed:
        label = "passed %s" % item["id"]
        f = item["fields"]
        for key in ("Pillar", "Audience", "Angle", "Gates", "Lifecycle", "Sources"):
            if not f.get(key):
                errors.append("%s: the %s line is missing" % (label, key))
        if not item["name"]:
            errors.append("%s: the candidate has no name" % label)
        gates = f.get("Gates", "")
        for g in GATES:
            m = re.search(r"\b" + g + r"\s+(pass|fail|not evaluated)\b", gates, re.I)
            if not m or m.group(1).lower() != "pass":
                errors.append("%s: the gate %s is not `pass`" % (label, g))
        angle = f.get("Angle", "")
        if angle and NEEDS_MATERIAL not in angle.lower().replace("\u2019", "'") and "Material:" not in angle:
            errors.append("%s: the angle is neither `%s` nor cites the person's material (`Material:`)" % (label, NEEDS_MATERIAL))
        nums = resolve(label, f.get("Sources", ""), True)
        claimed = f.get("Lifecycle", "").strip().lower()
        if start is not None:
            inside = [sources[n] for n in nums if sources[n]["date"] and start <= sources[n]["date"] <= end]
            if len(inside) < 2 or len({s["publisher"].strip().lower() for s in inside}) < 2:
                errors.append("%s: needs at least 2 dated sources from different publishers inside the window" % label)
            computed = lifecycle(dates_of(nums), start, end)
            if claimed and claimed != computed:
                errors.append("%s: the lifecycle `%s` differs from the computed `%s`" % (label, claimed, computed))
        if claimed and claimed not in PASSING:
            errors.append("%s: the lifecycle `%s` cannot pass TIMING (only emerging or rising)" % (label, claimed))
        if platforms:
            check_platform(label, item["name"] + " " + angle, nums, sources, platforms, errors)

    if "Rejected" in sections and not is_none(sections["Rejected"]):
        rows, names = parse_rejected(sections["Rejected"])
        if names is None:
            errors.append("rejected: no table found (write `none` when empty)")
        else:
            for need in ("#", "candidate", "failed gate", "reason", "lifecycle", "sources"):
                if need not in names:
                    errors.append("rejected: the table has no `%s` column" % need)
        rejected = rows
    for row in rejected:
        label = "rejected %s" % (row.get("#") or "?")
        gate = row.get("failed gate", "").strip().upper()
        if not row.get("candidate"):
            errors.append("%s: the candidate has no name" % label)
        if not gate:
            errors.append("%s: no failed gate" % label)
        elif gate not in GATES:
            errors.append("%s: the failed gate `%s` is not FIT, SAFETY or TIMING" % (label, row.get("failed gate")))
        if not row.get("reason"):
            errors.append("%s: no reason" % label)
        cell = row.get("sources", "")
        nums = resolve(label, cell, False)
        if not refs_of(cell) and "none" not in cell.lower():
            errors.append("%s: Sources holds no [n] and not `none (named by the person)`" % label)
        claimed = row.get("lifecycle", "").strip().lower()
        if gate == "TIMING" and start is not None:
            computed = lifecycle(dates_of(nums), start, end)
            if claimed != computed:
                errors.append("%s: the lifecycle `%s` differs from the computed `%s`" % (label, claimed, computed))
            if computed in PASSING:
                errors.append("%s: rejected on TIMING but the computed lifecycle `%s` passes" % (label, computed))
        elif gate in ("FIT", "SAFETY") and claimed != NOT_EVALUATED:
            errors.append("%s: failed %s, so TIMING is not evaluated; Lifecycle must read `%s`" % (label, gate, NOT_EVALUATED))
        if platforms:
            check_platform(label, row.get("candidate", ""), nums, sources, platforms, errors)

    if platforms is None:
        warnings.append("platform names were not checked: no --platforms-dir given")
    counts = {"passed": len(passed), "rejected": len(rejected), "sources": len(sources)}
    return errors, warnings, counts


def typed_arguments(argv):
    """Every flag given except --report: a value flag with its value as typed."""
    arguments, i = {}, 0
    while i < len(argv):
        item = argv[i]
        if item.startswith("--") and "=" in item:
            flag, value = item.split("=", 1)
            i += 1
        elif item.startswith("--") and i + 1 < len(argv):
            flag, value = item, argv[i + 1]
            i += 2
        else:
            i += 1
            continue
        if flag != "--report":
            arguments[flag] = value
    return arguments


def print_lifecycle(args, parser):
    end = parse_date(args.scan_date or "")
    if end is None:
        parser.error("--lifecycle needs --scan-date YYYY-MM-DD")
    start = end - datetime.timedelta(days=WINDOW_DAYS - 1)
    tokens = [t.strip() for t in args.lifecycle.split(",") if t.strip()]
    dates = [parse_date(t) for t in tokens]
    inside = [d for d in dates if d is not None and start <= d <= end]
    print(json.dumps({"lifecycle": lifecycle(dates, start, end), "window": "%s to %s" % (start, end),
                      "dated_in_window": len(inside), "undated": sum(1 for d in dates if d is None)}))
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog=SCRIPT, description="Check a trend scan against the rules of the mkt-trend-scan skill.",
        epilog="Exit codes: 0 no errors, 1 errors found, 2 usage error or unreadable file.")
    parser.add_argument("--file", metavar="<path>", help="the trend scan to check")
    parser.add_argument("--lifecycle", metavar="<dates>",
                        help="comma-separated publication dates (or undated) of one candidate's sources; prints its label")
    parser.add_argument("--scan-date", metavar="YYYY-MM-DD", help="the scan date, with --lifecycle")
    parser.add_argument("--report", metavar="<path>", default=None, help="also write the result as one JSON record")
    parser.add_argument("--platforms-dir", metavar="<folder>", default=None,
                        help="the folder of the platforms' data files, for the platform check")
    args = parser.parse_args(argv)
    if args.lifecycle is not None:
        return print_lifecycle(args, parser)
    if not args.file:
        parser.error("--file is required (or --lifecycle with --scan-date)")
    try:
        with open(args.file, encoding="utf-8") as f:
            text = f.read()
    except (OSError, UnicodeDecodeError) as e:
        print("Error: cannot read --file %s: %s" % (args.file, getattr(e, "strerror", None) or e), file=sys.stderr)
        return 2
    platforms = None
    if args.platforms_dir is not None:
        if not os.path.isdir(args.platforms_dir):
            print("Error: --platforms-dir %s is not a folder" % args.platforms_dir, file=sys.stderr)
            return 2
        platforms = platform_names(args.platforms_dir)
    errors, warnings, counts = check(text, platforms)
    ok = not errors
    n = len(errors)
    summary = ("check_trends ok: 0 errors, %d passed, %d rejected, %d sources"
               % (counts["passed"], counts["rejected"], counts["sources"]) if ok
               else "check_trends FAILED: %d error%s" % (n, "" if n == 1 else "s"))
    result = {"ok": ok, "summary": summary, "errors": errors, "warnings": warnings, "counts": counts}
    print(json.dumps(result, ensure_ascii=False))
    if args.report:
        record = {"script": SCRIPT, "date": datetime.date.today().isoformat(),
                  "arguments": typed_arguments(sys.argv[1:] if argv is None else argv),
                  "ok": ok, "summary": summary, "errors": errors, "warnings": warnings, "counts": counts}
        try:
            with open(args.report, "w", encoding="utf-8") as f:
                f.write(json.dumps(record, indent=2, ensure_ascii=False) + "\n")
        except OSError as e:
            print("Error: cannot write %s: %s" % (args.report, e), file=sys.stderr)
            return 2
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
