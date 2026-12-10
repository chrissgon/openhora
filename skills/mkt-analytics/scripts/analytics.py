#!/usr/bin/env python3
"""The record, the comparison and the check of the weekly analysis of a social account.

Subcommands (the figures are the person's: the script never reads a platform):

  week-of  --date <YYYY-MM-DD or an ISO time with offset> --tz <IANA zone> (--calendar <file>)... [--origin <YYYY-MM-DD>]
      Prints the number of the week (Monday to Sunday, in the zone) that holds the date. The weeks are the
      headings of the calendar or of the analysis, read by slots.py (`week_headings`, `week_of`): the number a
      heading carries is the number, and a date after the last heading continues from it, one per week.
      With no heading at all, --origin names a date whose week is week 1. A date before the first week is refused.

  record   --log <jsonl> --platform <name> --platform-file <json> [--correction]   (JSON lines on stdin)
      Checks every line and, only when all pass, appends them to the log. A line is
      {"week", "post_key", "post_url", "metric", "value", "as_shown", "read", "source"}:
      read is `exact` (value is the number, as_shown the text copied as shown), or `not given`, `unreadable`,
      `as shown` (value is null). `exact` is refused for a text that can be read two ways (1.234, 1.2K, 1,2 mil).
      post_key is a ledger key, `account` (no address) or `not in the ledger` (the address is kept). An address is
      checked against the platform's data file. A key (week, post, metric) already in the log or twice in the input is
      refused unless --correction, and the comparison then reads the last line of a key. Prints the log line numbers.

  compare  --log <jsonl> --week <n> [--previous <n>]
      Per metric, over the posts that have an exact figure: the week's sum and count, the previous week's sum and
      count, the difference and the percent change (`n/a` when the previous sum is 0). Prints markdown; --json prints
      the same as data. Figures that are not exact are listed as gaps, never counted as 0.

  check    --log <jsonl> --analysis <analytics.md> --week <n> [--previous <n>] [--report <json>]
           [--comparison-heading <text>] [--recommendations-heading <text>] [--proposals-heading <text>]
      Checks the analysis against the log: every row of a week's table (the sections headed `Week <n>: <Monday>`)
      has 6 cells (post, metric, as shown, read, source, log) and cites a log line that says the same, the
      comparison section holds every line of `compare`, at most 3 recommendations, and every recommendation and
      strategy proposal cites a log line (`log:<n>`). The three headings default to the English ones; pass the
      headings the file is written with. Prints one JSON line (ok, summary, counts, errors); exit 1 names each failure. --report writes the
      check's record (the evidence convention).

Exit 2 on a usage error. Standard library only; no network.
"""
import argparse
import json
import math
import re
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

sys.path.insert(0, str(Path(__file__).resolve().parent))
import slots  # noqa: E402  (the calendar's own week rule, the copy next to this file)

KEYS = ["week", "post_key", "post_url", "metric", "value", "as_shown", "read", "source"]
READS = ["exact", "not given", "unreadable", "as shown"]
ACCOUNT = "account"
NOT_IN_LEDGER = "not in the ledger"
FEW = 3
SOURCE = re.compile(r"^(typed \d{4}-\d{2}-\d{2}|file \S.*|screenshot \d+ \d{4}-\d{2}-\d{2})$")
WEEK_TITLE = re.compile(r"^[^\d\n]*?(\d+): \d{4}-\d{2}-\d{2}")


def fail(message: str, code: int = 2) -> None:
    print(f"error: {message}", file=sys.stderr)
    sys.exit(code)


def monday_of(day: date) -> date:
    return day - timedelta(days=day.weekday())


def to_day(text: str, tz: ZoneInfo) -> date:
    text = text.strip()
    if "T" in text or " " in text:
        try:
            moment = datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError:
            fail(f"bad date or time: {text!r}")
        return (moment.astimezone(tz) if moment.tzinfo else moment).date()
    try:
        return date.fromisoformat(text)
    except ValueError:
        fail(f"bad date: {text!r}")


def zone(name: str) -> ZoneInfo:
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        fail(f"unknown timezone {name!r}")


def read_log(path: str) -> list:
    """The log's lines as dicts with the line number added as `n`; a missing file is an empty log."""
    p = Path(path)
    if not p.exists():
        return []
    out = []
    for i, raw in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
        if not raw.strip():
            continue
        try:
            row = json.loads(raw)
        except ValueError:
            fail(f"{path} line {i} is not JSON", 1)
        row["n"] = i
        out.append(row)
    return out


def key_of(row: dict) -> tuple:
    return (row["week"], row["post_key"], row.get("post_url", ""), row["metric"].strip().casefold())


def latest(rows: list) -> list:
    """The last line of each key (a correction replaces the line before it)."""
    seen = {}
    for r in rows:
        seen[key_of(r)] = r
    return sorted(seen.values(), key=lambda r: r["n"])


def parse_plain(text: str):
    """The number a text states without doubt, or None. `1.234` and `1,234` can be read two ways: None."""
    t = text.strip().rstrip("%").strip()
    if re.fullmatch(r"\d+", t):
        return int(t)
    m = re.fullmatch(r"(\d+)[.,](\d{1,2})", t)
    if m:
        return float(f"{m.group(1)}.{m.group(2)}")
    return None


def numeric(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def fmt(x) -> str:
    if x is None:
        return "-"
    if isinstance(x, float) and x == int(x):
        x = int(x)
    return f"{x:.2f}".rstrip("0").rstrip(".") if isinstance(x, float) else str(x)


# ---- week-of ---------------------------------------------------------------------------------------------------

def cmd_week_of(a) -> int:
    day = to_day(a.date, zone(a.tz))
    weeks = []
    for path in a.calendar or []:
        try:
            weeks += slots.week_headings(Path(path).read_text(encoding="utf-8"))
        except OSError as e:
            fail(f"--calendar: {e}")
    try:
        print(slots.week_of(day, weeks))
        return 0
    except ValueError as e:
        if any(h["n"] is not None for h in weeks):
            fail(f"{e}: ask the person which week it belongs to", 1)
    if a.origin:
        base = monday_of(to_day(a.origin, zone(a.tz)))
        if monday_of(day) < base:
            fail(f"{day} is before the origin week ({base})", 1)
        print(1 + (monday_of(day) - base).days // 7)
        return 0
    fail("no week heading found and no --origin given: ask the person which week this is", 1)


# ---- record ----------------------------------------------------------------------------------------------------

def check_url(url: str, data: dict) -> str:
    """An empty string when the address fits the platform's data file, else what is wrong."""
    rule = data.get("post", {}).get("url", {})
    parts = urlsplit(url)
    if parts.scheme != rule.get("scheme", "https"):
        return f"the address {url!r} does not use {rule.get('scheme', 'https')}"
    if (parts.hostname or "") not in rule.get("hosts", []):
        return f"the host of {url!r} is not one of {rule.get('hosts', [])}"
    if not rule.get("allows_query", False) and parts.query:
        return f"the address {url!r} carries a query"
    if not rule.get("allows_fragment", False) and parts.fragment:
        return f"the address {url!r} carries a fragment"
    if not re.search(rule.get("path_pattern", ".*"), parts.path):
        return f"the path of {url!r} is not the shape of a post"
    return ""


def check_line(row, data: dict) -> list:
    if not isinstance(row, dict):
        return ["the line is not an object"]
    errs = []
    if sorted(row) != sorted(KEYS):
        return [f"keys must be exactly {KEYS}, got {sorted(row)}"]
    if not isinstance(row["week"], int) or isinstance(row["week"], bool) or row["week"] < 1:
        errs.append("week must be a whole number from 1")
    for k in ("post_key", "metric", "as_shown", "source", "post_url"):
        if not isinstance(row[k], str):
            errs.append(f"{k} must be text")
    if errs:
        return errs
    if not row["post_key"].strip():
        errs.append("post_key is empty")
    if not row["metric"].strip():
        errs.append("metric is empty")
    if row["post_key"] == ACCOUNT:
        if row["post_url"]:
            errs.append("an account figure has no post_url")
    elif not row["post_url"]:
        errs.append("a post figure needs its post_url")
    else:
        bad = check_url(row["post_url"], data)
        if bad:
            errs.append(bad)
    if not SOURCE.match(row["source"]):
        errs.append("source must be `typed <date>`, `file <name>` or `screenshot <n> <date>`")
    read = row["read"]
    if read not in READS:
        errs.append(f"read must be one of {READS}")
        return errs
    if read == "exact":
        plain = parse_plain(row["as_shown"])
        if not numeric(row["value"]):
            errs.append("an exact figure needs a number as value")
        elif plain is None:
            errs.append(f"as_shown {row['as_shown']!r} can be read two ways or is abbreviated: record it as `as shown`, "
                        "and ask the person")
        elif float(plain) != float(row["value"]):
            errs.append(f"value {row['value']} is not what as_shown {row['as_shown']!r} states")
    else:
        if row["value"] is not None:
            errs.append(f"a figure that is `{read}` has value null, never a number")
        if read == "as shown" and not row["as_shown"].strip():
            errs.append("`as shown` keeps the text as shown")
        if read == "not given" and row["as_shown"]:
            errs.append("`not given` has no as_shown")
    return errs


def cmd_record(a) -> int:
    try:
        data = json.loads(Path(a.platform_file).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        fail(f"--platform-file: {e}")
    if data.get("platform") != a.platform:
        fail(f"--platform {a.platform!r} but the file is for {data.get('platform')!r}")
    log = read_log(a.log)
    taken = {key_of(r) for r in log}
    rows, errors = [], []
    for i, raw in enumerate(sys.stdin.read().splitlines(), 1):
        if not raw.strip():
            continue
        try:
            row = json.loads(raw)
        except ValueError:
            errors.append(f"input line {i}: not JSON")
            continue
        errs = check_line(row, data)
        if not errs and not a.correction:
            k = key_of(row)
            if k in taken:
                errs.append("this week, post and metric are already in the log (the person's earlier figure stays); "
                            "if the person corrected it, record it with --correction, otherwise ask which is right")
            taken.add(k)
        errors += [f"input line {i}: {e}" for e in errs]
        rows.append(row)
    if not rows and not errors:
        fail("nothing on stdin")
    if errors:
        for e in errors:
            print(e, file=sys.stderr)
        print(f"nothing appended: {len(errors)} problem(s)", file=sys.stderr)
        return 1
    p = Path(a.log)
    p.parent.mkdir(parents=True, exist_ok=True)
    start = len(log)
    with p.open("a", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps({k: r[k] for k in KEYS}, ensure_ascii=False) + "\n")
    print(f"appended {len(rows)} line(s): log:{start + 1} to log:{start + len(rows)}")
    return 0


# ---- compare ---------------------------------------------------------------------------------------------------

def percent(new, old):
    if old == 0:
        return None
    return round((new - old) / old * 100, 1)


def week_metrics(rows: list, week: int):
    """({metric: [(post, value)]} for exact post figures, {metric: value} for exact account figures, gap rows, labels)."""
    posts, account, gaps, label = {}, {}, [], {}
    for r in latest(rows):
        if r["week"] != week:
            continue
        m = r["metric"].strip().casefold()
        label.setdefault(m, r["metric"].strip())
        if r["read"] != "exact":
            gaps.append(r)
        elif r["post_key"] == ACCOUNT:
            account[m] = r["value"]
        else:
            posts.setdefault(m, []).append((r["post_key"] + " " + r["post_url"], r["value"]))
    return posts, account, gaps, label


def compare(rows: list, week: int, previous: int) -> dict:
    posts, account, gaps, label = week_metrics(rows, week)
    pposts, paccount, _, plabel = week_metrics(rows, previous)
    label.update({k: v for k, v in plabel.items() if k not in label})
    has_previous = bool(pposts or paccount)
    table = []
    for m in sorted(posts):
        s, c = sum(v for _, v in posts[m]), len(posts[m])
        ps, pc = sum(v for _, v in pposts.get(m, [])), len(pposts.get(m, []))
        row = {"metric": label[m], "sum": s, "posts": c, "previous_sum": ps if pc else None, "previous_posts": pc}
        notes = []
        if not pc:
            row.update(difference=None, percent=None)
            notes.append("no previous week to compare")
        else:
            row.update(difference=s - ps, percent=percent(s, ps))
            if ps == 0:
                notes.append("previous sum is 0, change n/a")
            if c != pc:
                notes.append(f"{c} posts against {pc}: not the same posts")
        if min(c, pc or c) < FEW:
            notes.append(f"over few posts (under {FEW}): the change may be noise")
        row["notes"] = notes
        table.append(row)
    acc = []
    for m in sorted(account):
        v, pv = account[m], paccount.get(m)
        acc.append({"metric": label[m], "value": v, "previous": pv,
                    "difference": None if pv is None else v - pv,
                    "percent": None if pv is None else percent(v, pv),
                    "notes": [] if pv is not None else ["no previous week to compare"]})
    return {"week": week, "previous_week": previous, "has_previous": has_previous, "posts": table, "account": acc,
            "gaps": [{"log": g["n"], "post": g["post_key"], "metric": g["metric"], "read": g["read"],
                      "as_shown": g["as_shown"]} for g in gaps]}


def pct(x) -> str:
    return "n/a" if x is None else f"{x:+.1f}%"


def comparison_lines(result: dict) -> list:
    out = []
    if not result["has_previous"]:
        out.append(f"No data for week {result['previous_week']}: no previous week to compare.")
    if result["posts"]:
        out += [f"| Metric | Week {result['week']} sum | Posts | Week {result['previous_week']} sum | Posts | Difference | Change | Note |",
                "|---|---|---|---|---|---|---|---|"]
        for r in result["posts"]:
            out.append(f"| {r['metric']} | {fmt(r['sum'])} | {r['posts']} | {fmt(r['previous_sum'])} | {r['previous_posts']} | "
                       f"{fmt(r['difference'])} | {pct(r['percent'])} | {'; '.join(r['notes'])} |")
    if result["account"]:
        out += ["", f"| Account metric | Week {result['week']} | Week {result['previous_week']} | Difference | Change | Note |",
                "|---|---|---|---|---|---|"]
        for r in result["account"]:
            out.append(f"| {r['metric']} | {fmt(r['value'])} | {fmt(r['previous'])} | {fmt(r['difference'])} | "
                       f"{pct(r['percent'])} | {'; '.join(r['notes'])} |")
    return out


def cmd_compare(a) -> int:
    previous = a.previous if a.previous is not None else a.week - 1
    result = compare(read_log(a.log), a.week, previous)
    if a.json:
        json.dump(result, sys.stdout, ensure_ascii=False, indent=1)
        print()
        return 0
    lines = comparison_lines(result)
    print("\n".join(lines) if lines else f"No exact figure in week {a.week}.")
    if result["gaps"]:
        print("\nGaps:")
        for g in result["gaps"]:
            print(f"- log:{g['log']} {g['post']} {g['metric']}: {g['read']}" + (f" ({g['as_shown']})" if g["as_shown"] else ""))
    return 0


# ---- check -----------------------------------------------------------------------------------------------------

def sections(text: str) -> list:
    """[(heading, body)] split at the `## ` headings."""
    parts = re.split(r"^## (.*)$", text, flags=re.M)
    return [(parts[i].strip(), parts[i + 1]) for i in range(1, len(parts) - 1, 2)]


def cites(text: str) -> list:
    return [int(n) for n in re.findall(r"log:(\d+)", text)]


def items(body: str) -> list:
    return [ln for ln in body.splitlines() if re.match(r"^\s*(\d+\.|-)\s+\S", ln)]


def run_check(log: list, text: str, week: int, previous: int, names: dict) -> tuple:
    errors, counts = [], {"rows": 0, "recommendations": 0, "proposals": 0}
    by_n = {r["n"]: r for r in log}
    heads = sections(text)
    for title, body in heads:
        m = WEEK_TITLE.match(title)
        if not m:
            continue
        w = int(m.group(1))
        table = [ln for ln in body.splitlines() if ln.strip().startswith("|")]
        for ln in table[2:]:
            cells = [c.strip() for c in ln.strip().strip("|").split("|")]
            counts["rows"] += 1
            if len(cells) < 6:
                errors.append(f"week {w}: the row `{ln.strip()[:60]}` has {len(cells)} cells; a figure row has 6 "
                               "(post, metric, as shown, read, source, log)")
                continue
            nums = cites(cells[5])
            if len(nums) != 1 or nums[0] not in by_n:
                errors.append(f"week {w}, row `{cells[0]} | {cells[1]}`: the last cell must cite one line of the log (log:<n>)")
                continue
            r = by_n[nums[0]]
            same = (r["week"] == w and cells[0] in (r["post_key"], r["post_url"], f"{r['post_key']} {r['post_url']}".strip())
                    and r["metric"].strip().casefold() == cells[1].casefold() and r["as_shown"] == cells[2]
                    and r["read"] == cells[3] and r["source"] == cells[4])
            if not same:
                errors.append(f"week {w}, row `{cells[0]} | {cells[1]}`: log:{nums[0]} does not say the same "
                              "(week, post, metric, as shown, read, source)")
    wanted = comparison_lines(compare(log, week, previous))
    comparison = next((b for t, b in heads if t.casefold() == names["comparison"].casefold()), None)
    if comparison is None:
        errors.append(f"there is no `## {names['comparison']}` section")
    else:
        have = {ln.strip() for ln in comparison.splitlines()}
        for ln in wanted:
            if ln.strip() and ln.strip() not in have:
                errors.append(f"the {names['comparison']} section lacks the line of `compare`: {ln}")
    for key, cap in (("recommendations", 3), ("proposals", None)):
        body = next((b for t, b in heads if t.casefold() == names[key].casefold()), None)
        if body is None:
            errors.append(f"there is no `## {names[key]}` section")
            continue
        its = items(body)
        counts[key] = len(its)
        if cap and len(its) > cap:
            errors.append(f"{len(its)} recommendations: at most {cap}")
        for ln in its:
            nums = cites(ln)
            if not nums:
                errors.append(f"`{ln.strip()[:60]}` cites no log line (log:<n>)")
            for n in nums:
                if n not in by_n:
                    errors.append(f"`{ln.strip()[:60]}` cites log:{n}, which is not in the log")
    return errors, counts


def cmd_check(a) -> int:
    previous = a.previous if a.previous is not None else a.week - 1
    try:
        text = Path(a.analysis).read_text(encoding="utf-8")
    except OSError as e:
        fail(f"--analysis: {e}")
    names = {"comparison": a.comparison_heading, "recommendations": a.recommendations_heading,
             "proposals": a.proposals_heading}
    errors, counts = run_check(read_log(a.log), text, a.week, previous, names)
    summary = (f"check ok: {counts['rows']} figure rows, {counts['recommendations']} recommendations, "
               f"{counts['proposals']} proposals" if not errors else f"check failed: {len(errors)} problem(s)")
    print(json.dumps({"ok": not errors, "summary": summary, "counts": counts, "errors": errors}, ensure_ascii=False))
    if a.report:
        arguments = {"--log": a.log, "--analysis": a.analysis, "--week": str(a.week)}
        if a.previous is not None:
            arguments["--previous"] = str(a.previous)
        for flag, value, default in (("--comparison-heading", a.comparison_heading, "Comparison"),
                                     ("--recommendations-heading", a.recommendations_heading,
                                      "Recommendations for next week"),
                                     ("--proposals-heading", a.proposals_heading, "Strategy proposals")):
            if value != default:
                arguments[flag] = value
        Path(a.report).write_text(json.dumps({"script": "analytics.py", "date": date.today().isoformat(),
                                              "arguments": arguments, "ok": not errors, "summary": summary,
                                              "errors": errors, "counts": counts}, ensure_ascii=False, indent=1) + "\n",
                                  encoding="utf-8")
    return 1 if errors else 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    w = sub.add_parser("week-of")
    w.add_argument("--date", required=True)
    w.add_argument("--tz", required=True)
    w.add_argument("--calendar", action="append")
    w.add_argument("--origin")
    r = sub.add_parser("record")
    r.add_argument("--log", required=True)
    r.add_argument("--platform", required=True)
    r.add_argument("--platform-file", required=True)
    r.add_argument("--correction", action="store_true")
    c = sub.add_parser("compare")
    c.add_argument("--log", required=True)
    c.add_argument("--week", type=int, required=True)
    c.add_argument("--previous", type=int)
    c.add_argument("--json", action="store_true")
    k = sub.add_parser("check")
    k.add_argument("--log", required=True)
    k.add_argument("--analysis", required=True)
    k.add_argument("--week", type=int, required=True)
    k.add_argument("--previous", type=int)
    k.add_argument("--comparison-heading", default="Comparison")
    k.add_argument("--recommendations-heading", default="Recommendations for next week")
    k.add_argument("--proposals-heading", default="Strategy proposals")
    k.add_argument("--report")
    a = p.parse_args(argv)
    return {"week-of": cmd_week_of, "record": cmd_record, "compare": cmd_compare, "check": cmd_check}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
