#!/usr/bin/env python3
"""Check the video identity: its JSON against the closed schema and the aggregate, and its document against the JSON.

`--identity <json>` `--doc <md>` `--aggregate <json>` (the saved output of aggregate_facts.py). Exit 0 when everything holds, 1 with the problems listed one a
line on stdout, 2 on a usage error. No model, no network; standard library only. The closed token list is `../references/tokens.json`.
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
FAMILIES = ("Pacing", "Hook", "Captions", "Motion", "Colour", "Length")
CITE = re.compile(r"\((?P<key>[a-z_0-9.]+), (?P<source>own|reference), n=(?P<n>\d+)\)")
FIGURE = re.compile(r"(?<![\w.\-])\d+(?:\.\d+)?(?![\w\-])")
LINK = re.compile(r"https?://|www\.|[0-9a-f]{16}", re.I)
COUNT = {"own": re.compile(r"Own videos:\s*(\d+)"), "reference": re.compile(r"Reference videos:\s*(\d+)")}


def _number(value) -> bool:
    return type(value) in (int, float)


def expected_token(agg: dict) -> dict:
    """What the JSON must hold for one token of the aggregate."""
    if agg["status"] == "unknown":
        return {"value": None, "source": None, "n": agg["n"], "method": None, "status": "unknown"}
    if agg.get("split"):
        return {"value": None, "source": agg["source"], "n": agg["n"], "method": agg["method"], "status": "open"}
    return {"value": agg["value"], "source": agg["source"], "n": agg["n"], "method": agg["method"], "status": "measured"}


def check_json(identity, aggregate: dict, spec: dict) -> list:
    problems = []
    if not isinstance(identity, dict):
        return ["the identity JSON is not an object"]
    for extra in sorted(set(identity) - TOP_KEYS):
        problems.append(f"the JSON has a key outside the schema: {extra}")
    for missing in sorted(TOP_KEYS - set(identity)):
        problems.append(f"the JSON lacks the key {missing}")
    if identity.get("schema_version") != 1 or type(identity.get("schema_version")) is bool:
        problems.append("schema_version is not 1")
    raw = json.dumps(identity)
    if LINK.search(raw):
        problems.append("the JSON holds a link or a reference id")
    sources = identity.get("sources")
    counts = aggregate.get("files", {})
    if not isinstance(sources, dict) or set(sources) != {"own", "reference"}:
        problems.append("sources is not {own, reference}")
    elif sources != counts:
        problems.append(f"sources {sources} differs from the aggregate's {counts}")
    group = identity.get("group")
    only = aggregate.get("only")
    if group is None:
        if only is not None:
            problems.append("the aggregate was run on a chosen group (--only) but the JSON names no group")
    elif not isinstance(group, dict) or set(group) != GROUP_KEYS:
        problems.append("group is not null or {token, side, videos}")
    else:
        if group["token"] not in {t["key"] for t in spec["tokens"]}:
            problems.append(f"group names a token outside the list: {group['token']}")
        if group["side"] not in ("lower", "upper"):
            problems.append("group side is not lower or upper")
        total = counts.get("own", 0) + counts.get("reference", 0)
        if only is None:
            problems.append("the JSON names a group but the aggregate was not run with --only")
        elif group["videos"] != total or len(only) != total:
            problems.append(f"group videos {group['videos']} differs from the {total} videos of the aggregate run on the group")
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
        agg = aggregate.get("tokens", {}).get(key)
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
    """[(heading or None, [(line number, line)])] with the lines outside code fences."""
    out, current, fenced = [(None, [])], None, False
    for number, line in enumerate(text.splitlines(), 1):
        if line.strip().startswith("```"):
            fenced = not fenced
            continue
        if fenced:
            continue
        heading = re.match(r"^##\s+(.*?)\s*$", line)
        if heading:
            out.append((heading.group(1), []))
            continue
        out[-1][1].append((number, line))
    return out


def check_doc(text: str, identity: dict) -> list:
    problems = []
    tokens = identity.get("tokens", {}) if isinstance(identity, dict) else {}
    if LINK.search(text):
        problems.append("the document holds a link or a reference id")
    heads = [h for h, _ in sections(text) if h]
    for family in FAMILIES + ("Sources", "Assumptions"):
        if not any(h.lower().startswith(family.lower()) for h in heads):
            problems.append(f"the document has no section {family}")
    for heading, lines in sections(text):
        family = heading is not None and any(heading.lower().startswith(f.lower()) for f in FAMILIES)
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
            cites = list(CITE.finditer(line))
            position = 0
            for cite in cites:
                before = re.sub(r"^\s*(?:[-*]\s+|\d+\.\s+)", "", line[position:cite.start()])
                position = cite.end()
                key = cite.group("key")
                entry = tokens.get(key)
                if entry is None:
                    problems.append(f"line {number}: cites {key}, which is not a token of the JSON")
                    continue
                if entry.get("status") != "measured":
                    problems.append(f"line {number}: states a figure for {key}, which is {entry.get('status')} in the JSON")
                    continue
                if entry["source"] != cite.group("source"):
                    problems.append(f"line {number}: {key} source is {cite.group('source')}, the JSON says {entry['source']}")
                if entry["n"] != int(cite.group("n")):
                    problems.append(f"line {number}: {key} n is {cite.group('n')}, the JSON says {entry['n']}")
                figures = FIGURE.findall(before)
                if not figures:
                    problems.append(f"line {number}: no figure before the citation of {key}")
                elif abs(float(figures[-1]) - entry["value"]) > 1e-9:
                    problems.append(f"line {number}: {key} is {figures[-1]} here, {entry['value']} in the JSON")
            if family and not line.lstrip().startswith("#"):
                rest = CITE.sub("", line)
                rest = re.sub(r"^\s*(?:[-*]\s+|\d+\.\s+)", "", rest)
                if FIGURE.search(rest) and not cites:
                    problems.append(f"line {number}: states a figure with no citation `(<key>, <source>, n=<n>)`")
                elif FIGURE.search(rest) and cites:
                    # a figure left after the citations are removed must itself be followed by one: every figure of the line is checked against the last
                    tail = CITE.split(line)[-1]
                    if FIGURE.search(re.sub(r"^\s*(?:[-*]\s+|\d+\.\s+)", "", tail)):
                        problems.append(f"line {number}: a figure after the last citation has none of its own")
    return problems


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Check the video identity JSON and document against the closed schema and the aggregate (no model, no network).")
    parser.add_argument("--identity", required=True)
    parser.add_argument("--doc", required=True)
    parser.add_argument("--aggregate", required=True)
    parser.add_argument("--report", help="write the check's report (JSON) to this path")
    args = parser.parse_args(argv)
    try:
        spec = json.loads(TOKENS_FILE.read_text(encoding="utf-8"))
        identity = json.loads(Path(args.identity).read_text(encoding="utf-8"))
        aggregate = json.loads(Path(args.aggregate).read_text(encoding="utf-8"))
        doc = Path(args.doc).read_text(encoding="utf-8")
    except (OSError, ValueError) as e:
        print(f"check_identity: cannot read an input: {e}", file=sys.stderr)
        return 2
    problems = check_json(identity, aggregate, spec) + check_doc(doc, identity)
    ok = not problems
    cites = len(CITE.findall(doc))
    summary = f"ok: the identity JSON and document match the aggregate ({len(spec['tokens'])} tokens, {cites} citations)" if ok else f"problems: {len(problems)}"
    for line in problems:
        print(line)
    print(summary)
    if args.report:
        arguments = {"identity": args.identity, "doc": args.doc, "aggregate": args.aggregate}
        report = {"script": "check_identity.py", "date": time.strftime("%Y-%m-%d"), "arguments": arguments, "ok": ok, "summary": summary, "errors": problems,
                  "counts": {"tokens": len(spec["tokens"]), "citations": cites, "problems": len(problems)}}
        Path(args.report).parent.mkdir(parents=True, exist_ok=True)
        Path(args.report).write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
