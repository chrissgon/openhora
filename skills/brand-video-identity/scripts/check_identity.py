#!/usr/bin/env python3
"""Check the video identity: its JSON against the closed schema and the aggregate, and its document against the JSON and the aggregate.

`--identity <json>` `--doc <md>` `--aggregate <json>` (the saved output of aggregate_facts.py on every video) and, once the person chose a group of a split,
`--group-aggregate <json>` (the output of the same script run with --only on that group). Exit 0 when everything holds, 1 with the problems listed one a line
on stdout (with --report, one JSON line with ok, summary and errors instead), 2 on a usage error. No model, no network; standard library only. The closed token list is `../references/tokens.json`.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

TOKENS_FILE = Path(__file__).resolve().parent.parent / "references" / "tokens.json"
TOP_KEYS = {"schema_version", "sources", "group", "tokens"}
TOKEN_KEYS = {"value", "source", "n", "method", "status"}
GROUP_KEYS = {"token", "side", "videos"}
FAMILIES = ("Pacing", "Hook", "Captions", "Motion", "Colour", "Sound", "Length")
HEADINGS = FAMILIES + ("Sources", "Open questions", "Assumptions")
CITE = re.compile(r"\((?P<key>[a-z_0-9.]+), (?P<source>own|reference), n=(?P<n>\d+)\)")
IDENTITY_CITE = re.compile(r"\(docs/brand/identity\.md, (?:line \d+|lines \d+ to \d+)\)")
# `<k> <a word of 1 to 5 letters> <n>` or `<k>/<n>`, optionally followed by one word (any letters, accents included); nothing else.
BOOLEAN_FORM = re.compile(r"^\s*(\d+)(?:\s+[^\W\d_]{1,5}\s+|\s*/\s*)(\d+)(?:\s+[^\W\d_]+)?\s*$")
# A figure may be negative (a level in LUFS): a minus sign counts when it stands after a space, a colon or a bracket, never inside a date or a range.
FIGURE = re.compile(r"(?:(?<![\w.\-#])|(?<=[\s(:]))-?\d+(?:\.\d+)?")
LINK = re.compile(r"https?://|www\.|[0-9a-f]{16}", re.I)
COUNT = {"own": re.compile(r"Own videos:\s*(\d+)"), "reference": re.compile(r"Reference videos:\s*(\d+)")}
LIST_MARK = re.compile(r"^\s*(?:[-*]\s+|\d+\.\s+)")
READY = re.compile(r"^\s*[-*]?\s*Ready:\s*(yes|no)\b", re.I | re.M)
OPEN_LINE = re.compile(r"\bOPEN-\d+\b")


def _number(value) -> bool:
    return type(value) in (int, float)


def expected_token(agg: dict) -> dict:
    """What the JSON must hold for one token of the aggregate."""
    if agg["status"] == "unknown":
        return {"value": None, "source": None, "n": agg["n"], "method": None, "status": "unknown"}
    if agg.get("split"):
        return {"value": None, "source": agg["source"], "n": agg["n"], "method": agg["method"], "status": "open"}
    return {"value": agg["value"], "source": agg["source"], "n": agg["n"], "method": agg["method"], "status": "measured"}


def needs_question(agg: dict) -> bool:
    return bool(agg.get("status") == "measured" and (agg.get("split") or agg.get("gap")))


def used_aggregate(identity, aggregate: dict, group_aggregate):
    return group_aggregate if isinstance(identity, dict) and identity.get("group") is not None and group_aggregate else aggregate


def check_json(identity, aggregate: dict, spec: dict, group_aggregate=None) -> list:
    problems = []
    if not isinstance(identity, dict):
        return ["the identity JSON is not an object"]
    for extra in sorted(set(identity) - TOP_KEYS):
        problems.append(f"the JSON has a key outside the schema: {extra}")
    for missing in sorted(TOP_KEYS - set(identity)):
        problems.append(f"the JSON lacks the key {missing}")
    if type(identity.get("schema_version")) is not int or identity.get("schema_version") != 1:
        problems.append("schema_version is not 1")
    if LINK.search(json.dumps(identity)):
        problems.append("the JSON holds a link or a reference id")
    group = identity.get("group")
    if aggregate.get("only") is not None:
        problems.append("--aggregate must be the run on every video; the run on the chosen group is --group-aggregate")
    if group is None:
        if group_aggregate is not None:
            problems.append("--group-aggregate was given but the JSON names no group")
        used = aggregate
    else:
        used = group_aggregate
        if not isinstance(group, dict) or set(group) != GROUP_KEYS:
            problems.append("group is not null or {token, side, videos}")
            used = aggregate
        elif group_aggregate is None:
            problems.append("the JSON names a group but --group-aggregate was not given")
            used = aggregate
        else:
            parent = aggregate.get("tokens", {}).get(group["token"])
            if parent is None:
                problems.append(f"group names a token outside the list: {group['token']}")
            elif not parent.get("split"):
                problems.append(f"group names {group['token']}, which had no split in the run on every video")
            elif group["side"] not in ("lower", "upper"):
                problems.append("group side is not lower or upper")
            else:
                chosen = {i for i in parent["split"][group["side"]]}
                only = group_aggregate.get("only")
                files = group_aggregate.get("files", {})
                total = files.get("own", 0) + files.get("reference", 0)
                if only is None or {i for i in only} != chosen:
                    problems.append("the ids of --group-aggregate are not exactly the videos of the chosen side of the split")
                if group["videos"] != len(chosen) or group["videos"] != total:
                    problems.append(f"group videos {group['videos']} differs from the {len(chosen)} videos of the chosen side ({total} read)")
    sources = identity.get("sources")
    counts = used.get("files", {})
    if not isinstance(sources, dict) or set(sources) != {"own", "reference"}:
        problems.append("sources is not {own, reference}")
    elif sources != counts:
        problems.append(f"sources {sources} differs from the aggregate's {counts}")
    tokens = identity.get("tokens")
    if not isinstance(tokens, dict):
        return problems + ["tokens is not an object"]
    keys = [t["key"] for t in spec["tokens"]]
    for key in sorted(set(tokens) - set(keys)):
        problems.append(f"token outside the closed list: {key}")
    for key in keys:
        entry = tokens.get(key)
        if entry is None:
            problems.append(f"token missing: {key}")
            continue
        if not isinstance(entry, dict) or set(entry) != TOKEN_KEYS:
            problems.append(f"{key}: not {{value, source, n, method, status}}")
            continue
        if entry["status"] not in ("measured", "unknown", "open"):
            problems.append(f"{key}: status is not measured, unknown or open")
        if entry["method"] is not None and entry["method"] not in spec["method_words"]:
            problems.append(f"{key}: method is not a closed word")
        agg = used.get("tokens", {}).get(key)
        if agg is None:
            problems.append(f"{key}: the aggregate has no such token")
            continue
        want = expected_token(agg)
        for field in ("status", "source", "n", "method"):
            if entry[field] != want[field]:
                problems.append(f"{key}: {field} is {entry[field]!r}, the aggregate says {want[field]!r}")
        got, exp = entry["value"], want["value"]
        if (got is None) != (exp is None) or (got is not None and (not _number(got) or abs(got - exp) > 1e-9)):
            problems.append(f"{key}: value is {got!r}, the aggregate says {exp!r}")
    return problems


def sections(text: str):
    """[(heading or None, [(line number, line)])] with the lines outside code fences; the fence lines are returned apart."""
    out, fenced, fences = [(None, [])], False, []
    for number, line in enumerate(text.splitlines(), 1):
        if line.strip().startswith("```"):
            fences.append(number)
            fenced = not fenced
            continue
        if fenced:
            fences.append(number)
            continue
        heading = re.match(r"^##\s+(.*?)\s*$", line)
        if heading:
            out.append((heading.group(1), []))
            continue
        out[-1][1].append((number, line))
    return out, fences


def _allowed_figures(agg: dict) -> set:
    """The figures a question about one token may hold: those the aggregate printed for it. A token whose videos split has no figure across them, so its
    median, quartiles and own and reference medians (all across the split) are not among them."""
    split = agg.get("split")
    fields = ("own_n", "reference_n", "n") if split else ("median", "p25", "p75", "own_median", "reference_median", "reference_spread", "own_n",
                                                           "reference_n", "n", "true_count")
    values = {float(agg[f]) for f in fields if _number(agg.get(f))}
    if split:
        values.update({float(split["lower_median"]), float(split["upper_median"]), float(len(split["lower"])), float(len(split["upper"]))})
    return values


def _heading_ok(heading: str) -> bool:
    return any(heading.lower().startswith(h.lower()) for h in HEADINGS)


def _family(heading) -> bool:
    return heading is not None and any(heading.lower().startswith(f.lower()) for f in FAMILIES)


def check_doc(text: str, identity, aggregate=None) -> list:
    problems = []
    tokens = identity.get("tokens", {}) if isinstance(identity, dict) and isinstance(identity.get("tokens"), dict) else {}
    aggs = (aggregate or {}).get("tokens", {})
    if LINK.search(text):
        problems.append("the document holds a link or a reference id")
    parts, fences = sections(text)
    if fences:
        problems.append(f"line {fences[0]}: the document holds a code fence; it has none")
    heads = [h for h, _ in parts if h]
    for heading in heads:
        if not _heading_ok(heading):
            problems.append(f"the heading `## {heading}` is not one of the template's: {', '.join(HEADINGS)}")
    for wanted in HEADINGS:
        if not any(h.lower().startswith(wanted.lower()) for h in heads):
            problems.append(f"the document has no section {wanted}")
    cited = set()
    open_keys = set()
    for heading, lines in parts:
        family = _family(heading)
        opened = heading is not None and heading.lower().startswith("open questions")
        if heading is not None and heading.lower().startswith("sources") and isinstance(identity, dict):
            body = "\n".join(line for _, line in lines)
            for kind, pattern in COUNT.items():
                found = pattern.search(body)
                want = (identity.get("sources") or {}).get(kind)
                if not found:
                    problems.append(f"the Sources section has no line `{kind.capitalize()} videos: <count>`")
                elif int(found.group(1)) != want:
                    problems.append(f"the Sources section says {found.group(1)} {kind} videos, the JSON says {want}")
        for number, line in lines:
            if opened:
                keys = [k for k in aggs if re.search(r"(?<![\w.])" + re.escape(k) + r"(?![\w])", line)]
                if OPEN_LINE.search(line):
                    open_keys.update(keys)
                figures = FIGURE.findall(line)
                if figures:
                    if not keys:
                        problems.append(f"line {number}: states a figure in an open question without naming the token it is about")
                    else:
                        allowed = set()
                        for k in keys:
                            allowed |= _allowed_figures(aggs[k])
                        for f in figures:
                            if not any(abs(float(f) - a) < 1e-9 for a in allowed):
                                problems.append(f"line {number}: {f} is not a figure the aggregate printed for {', '.join(keys)}")
                continue
            if not family:
                continue
            cites = list(CITE.finditer(line))
            if IDENTITY_CITE.search(line) and not cites:
                continue
            position = 0
            for cite in cites:
                before = LIST_MARK.sub("", line[position:cite.start()]) if position == 0 else line[position:cite.start()]
                position = cite.end()
                key = cite.group("key")
                entry = tokens.get(key)
                if not isinstance(entry, dict):
                    problems.append(f"line {number}: cites {key}, which is not a token of the JSON")
                    continue
                if entry.get("status") != "measured" or not _number(entry.get("value")):
                    problems.append(f"line {number}: states a figure for {key}, which is {entry.get('status')} in the JSON")
                    continue
                cited.add(key)
                if entry.get("source") != cite.group("source"):
                    problems.append(f"line {number}: {key} source is {cite.group('source')}, the JSON says {entry.get('source')}")
                if entry.get("n") != int(cite.group("n")):
                    problems.append(f"line {number}: {key} n is {cite.group('n')}, the JSON says {entry.get('n')}")
                segment = before.rsplit(":", 1)[-1]
                figures = FIGURE.findall(segment)
                boolean = key in aggs and aggs[key].get("true_count") is not None
                if boolean:
                    form = BOOLEAN_FORM.search(segment)
                    if not form or int(form.group(1)) != entry["value"] or int(form.group(2)) != entry["n"]:
                        want_k, want_n = entry["value"], entry["n"]
                        problems.append(f'line {number}: {key} is a yes-or-no token: write `<k> of <n>, with "of" in the document\'s language` '
                                        f"(here `{want_k}` and `{want_n}`) before its citation")
                elif not figures:
                    problems.append(f"line {number}: no figure before the citation of {key}")
                elif len(figures) > 1:
                    problems.append(f"line {number}: more than one figure before the citation of {key}: each figure has a citation of its own")
                elif abs(float(figures[0]) - entry["value"]) > 1e-9:
                    problems.append(f"line {number}: {key} is {figures[0]} here, {entry['value']} in the JSON")
            tail = LIST_MARK.sub("", line) if not cites else line[position:]
            figures = FIGURE.findall(tail)
            if figures and not cites:
                # The reason of an `unknown` or `open` token: the figure 3 and the token's own n, on a line that names the key.
                for key, entry in tokens.items():
                    if isinstance(entry, dict) and entry.get("status") in ("unknown", "open") and key in aggs \
                            and re.search(r"(?<![\w.])" + re.escape(key) + r"(?![\w])", line):
                        allowed = {3.0, float(aggs[key].get("n", -1))}
                        figures = [f for f in figures if float(f) not in allowed]
            if figures:
                problems.append(f"line {number}: states a figure with no citation `(<key>, <source>, n=<n>)`")
    for key, entry in tokens.items():
        if isinstance(entry, dict) and entry.get("status") == "measured" and key not in cited:
            problems.append(f"the measured token {key} is not stated, with its citation, in a family section")
    questions = [k for k, a in aggs.items() if needs_question(a)]
    for key in questions:
        if key not in open_keys:
            problems.append(f"{key} has a split or a gap but no `OPEN-<n>` line in Open questions names it")
    ready = READY.search(text)
    if not ready:
        problems.append("the document has no line `Ready: yes` or `Ready: no`")
    elif questions and ready.group(1).lower() != "no":
        problems.append("a question is open, so the line must say `Ready: no`")
    return problems


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Check the video identity JSON and document against the closed schema and the aggregate (no model, no network).")
    parser.add_argument("--identity", required=True)
    parser.add_argument("--doc", required=True)
    parser.add_argument("--aggregate", required=True, help="the aggregate run on every video")
    parser.add_argument("--group-aggregate", help="the aggregate run with --only on the chosen group of a split")
    parser.add_argument("--report", help="write the check's report (JSON) to this path")
    args = parser.parse_args(argv)
    try:
        spec = json.loads(TOKENS_FILE.read_text(encoding="utf-8"))
        identity = json.loads(Path(args.identity).read_text(encoding="utf-8"))
        aggregate = json.loads(Path(args.aggregate).read_text(encoding="utf-8"))
        group_aggregate = json.loads(Path(args.group_aggregate).read_text(encoding="utf-8")) if args.group_aggregate else None
        doc = Path(args.doc).read_text(encoding="utf-8")
    except (OSError, ValueError) as e:
        print(f"check_identity: cannot read an input: {e}", file=sys.stderr)
        return 2
    problems = check_json(identity, aggregate, spec, group_aggregate)
    problems += check_doc(doc, identity, used_aggregate(identity, aggregate, group_aggregate))
    ok = not problems
    cites = len(CITE.findall(doc))
    summary = f"ok: the identity JSON and document match the aggregate ({len(spec['tokens'])} tokens, {cites} citations)" if ok else f"problems: {len(problems)}"
    if not args.report:
        for line in problems:
            print(line)
        print(summary)
    if args.report:
        arguments = {"--identity": args.identity, "--doc": args.doc, "--aggregate": args.aggregate}
        if args.group_aggregate:
            arguments["--group-aggregate"] = args.group_aggregate
        report = {"script": "check_identity.py", "date": time.strftime("%Y-%m-%d"), "arguments": arguments, "ok": ok, "summary": summary, "errors": problems,
                  "counts": {"tokens": len(spec["tokens"]), "citations": cites, "problems": len(problems)}}
        Path(args.report).parent.mkdir(parents=True, exist_ok=True)
        Path(args.report).write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
        print(json.dumps({"ok": ok, "summary": summary, "errors": problems, "report": args.report}, ensure_ascii=False))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
