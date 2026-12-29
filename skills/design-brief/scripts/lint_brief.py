#!/usr/bin/env python3
"""Lint a design brief written for an AI design tool.

Usage: python3 lint_brief.py --file <brief.md> --type <screen|mockup|logo|presentation|animation|image>
                             --values <inline|loaded> [--messaging <messaging.md>]
                             [--flows <flows.md> --screen SCREEN-n] [--source <file>]...
                             [--report <lint.json>] [--json]

Prints JSON on stdout: ok, summary (the line a reply quotes), counts, errors. --report <path> also writes
the record of the evidence convention to that file (script, date, arguments, ok, summary, errors, counts),
so a reviewer can check the lint ran and what it checked. Usage errors, an unknown flag among them, go to
stderr with exit 2 and write no report.

Checks:
  - required sections are present
  - self-contained: no repository path (`docs/…`, not a site URL `/docs/…`) outside the header, Sources and Attachments
  - Content holds the labels the type profile requires (references/<type>.md)
  - values mode: inline needs, in Visual language, at least one hex colour (when a source has one), one size in
    px, pt, rem or em and one typeface "<Face> for text|titles|code|…" (none when Content says `**Text:** none`); loaded needs the header line
    "Values: loaded: <name>" and at least one hex value (the brand colour restated)
  - with --messaging: every SECTION-n headline of the messaging artifact appears verbatim (screen briefs
    that carry the page's copy)
  - with --flows and --screen: every region and state of the SCREEN is named in Content (lists split outside
    parentheses, on semicolons when the list has one, otherwise on commas)
  - --source, once for each project file that gives a colour or a text: every #RRGGBB anywhere in the brief
    (case-insensitive; #RGB, in a source or in Visual language, counts as its long form) is a value of one of those files, or stands on a
    line `- User, YYYY-MM-DD: …` of Sources, and the summary counts those. Any other colour with no --source
    given fails. A brief or a result is never a source (exit 2)
  - every `Proposed text: "…" From: "…"` line of Content, in an image brief only: the From sentence is in a
    --source file word for word, every number of the proposed text is in that sentence, and the proposed text is
    neither that sentence nor sentences of a post
  - an image brief with a post among its --source files (a file with a ```post block): each post has a `Proposed
    text:` line whose From sentence is in its block, or Sources has one line `Words asked: "…" By: <user, or a
    --source file that holds the quote outside its ```post block>`. A post named in Sources is a --source too
  - Creative direction names at least one "Direction <X>"; when the header does not say one was chosen, two or
    more, and Readiness is not yes: the user has not chosen yet
  - Evaluation criteria has at least 5 `- CRIT-n:` lines; Deliverables has at least one line
  - Prompt has exactly one fenced block of at most 150 lines, and a "Direction:" slot when there are several
  - no TBD, TODO, lorem or {template placeholder} remains
  - every OPEN has Blocks: and Recommended:

Exit codes: 0 ok, 1 problems found, 2 usage error.
"""
import datetime
import json
import os
import re
import sys

SECTIONS = ["Summary", "Sources", "Subject", "Audience and voice", "Creative direction", "Visual language",
            "Content", "Constraints", "Deliverables", "Evaluation criteria", "Attachments", "Prompt",
            "Open questions", "Readiness"]
PATH_EXEMPT = {"Sources", "Attachments"}
PROFILE = {
    "screen": ["Regions", "States", "Breakpoints", "Motion"],
    "mockup": ["Scene", "Placement", "Sizes"],
    "logo": ["Name", "Variants", "Minimum size", "Clear space"],
    "presentation": ["Format", "Slides"],
    "animation": ["Duration", "Timeline", "Final state", "Reduced motion", "Output"],
    "image": ["Size", "Format", "Text"],
}


def section(text, title):
    m = re.search(r"^## " + re.escape(title) + r"\s*$", text, re.M)
    if not m:
        return ""
    rest = text[m.end():]
    n = re.search(r"^## ", rest, re.M)
    return rest[: n.start()] if n else rest


def fenced(sec):
    return re.findall(r"```[^\n]*\n(.*?)```", sec, re.S)


def norm(s):
    return " ".join(s.split())


def straight(s):
    return norm(re.sub("[\u2018\u2019]", "'", re.sub("[\u201c\u201d\u201e\u00ab\u00bb]", '"', s)))


def colours(s, short=False):
    """The #RRGGBB values of a text, in capitals; with short, #RGB too, in its long form."""
    found = {h.upper() for h in re.findall(r"#[0-9A-Fa-f]{6}\b", s)}
    if short:
        found |= {"#" + "".join(c * 2 for c in h.upper()) for h in re.findall(r"#([0-9A-Fa-f]{3})\b", s)}
    return found


BLOCK = r"^```post[^\n]*\n(.*?)^```"


def sentences(s):
    """The sentences of a text, in small letters and without their last mark."""
    lines = "\n".join(straight(ln) for ln in s.splitlines())
    return {p.lower().rstrip(".!?\u2026 ") for p in re.split(r"(?<=[.!?\u2026])\s+|\n", lines)} - {""}


def proposed_texts(content, known):
    """(line, words, From sentence) of each proposed text; words and sentence are None when the form is another. From ends at the
    last quote that leaves a text of a source, so a quote after it, or one inside the sentence, is read right."""
    found = []
    for ln in [straight(ln) for ln in content.splitlines() if "Proposed text:" in ln]:
        m = re.search(r'Proposed text:\**\s*"(.+?)"\s*\**From:\**\s*"(.+)"', ln)
        ends = [m.group(2)] if m else []
        while ends and '"' in ends[-1]:
            ends.append(ends[-1].rpartition('"')[0])
        origin = next((o for o in ends if any(o.rstrip(". ") in s for s in known)), ends[-1] if ends else None)
        found.append((ln, m.group(1) if m else None, origin))
    return found


def proposed_errors(content, kind, sources):
    """(how many proposed texts, the errors of their lines)."""
    known = [straight(s) for s in sources]
    lines, errors = proposed_texts(content, known), []
    if lines and kind != "image":
        errors.append(f"Content proposes a text; only an image brief may, and this one is a {kind}")
    posted = sentences("\n".join(b for s in sources for b in re.findall(BLOCK, s, re.S | re.M)))
    for ln, words, origin in lines:
        if words is None:
            errors.append(f'a proposed text is written \'Proposed text: "<words>" From: "<sentence>"\', got {ln.strip()!r}')
            continue
        if not any(origin.rstrip(".") in s for s in known):
            errors.append(f"proposed text {words!r}: its From sentence is in none of the --source files word for word")
        if sentences(words) <= posted | sentences(origin):
            errors.append(f"proposed text {words!r} is its From sentence again, or a sentence of the post; write words of its own, or drop the mark when the words are copied, not written")
        number = r"\d+(?:[.,]\d+)*"
        for n in sorted(set(re.findall(number, words)) - set(re.findall(number, origin))):
            errors.append(f"proposed text {words!r}: the number {n} is not in its From sentence")
    return len(lines), errors


def title_errors(text, content, paths, sources):
    """One error for each post whose image has neither a title written from it nor somebody's word for other words."""
    named = re.findall(r"docs/marketing/content/[\w.-]+\.md", section(text, "Sources"))
    missing = sorted(set(map(os.path.basename, named)) - set(map(os.path.basename, paths)))
    errors = [f"Sources names the post {p}; pass that file with --source too" for p in missing]
    outside = {os.path.basename(p): straight(re.sub(BLOCK, "", s, flags=re.S | re.M)) for p, s in zip(paths, sources)}
    asked = [straight(ln) for ln in section(text, "Sources").splitlines() if "Words asked:" in ln]
    for ln in asked:
        m = re.search(r'Words asked:\**\s*"(.+)"\s*\**By:\**\s*`?(?:the )?([^\s`]+)', ln)
        who = m.group(2).rstrip(".,;:)") if m else ""
        if m and (who.lower() == "user" or m.group(1) in outside.get(os.path.basename(who), "")):
            return errors
    if asked:
        return errors + ["the line is written 'Words asked: \"<what they said, word for word>\" By: <user, or the file that says it>', in "
                         "Sources; that file is given with --source, and it is not the post's own text"]
    origins = [o.rstrip(". ") for _, _, o in proposed_texts(content, [straight(s) for s in sources]) if o]
    for p, s in zip(paths, sources):
        post = straight(" ".join(re.findall(BLOCK, s, re.S | re.M)))
        if post and not any(o in post for o in origins):
            errors.append(f"the image of {os.path.basename(p)} has no title: write one in Content, in other words than the post, as 'Proposed "
                          "text: \"<words>\" From: \"<sentence of the post>\"'. Only when the user or a document says which words go on the "
                          "image, copy those and add to Sources 'Words asked: \"<what they said>\" By: <user, or the file that says it>'")
    return errors


def split_list(s):
    """Split a Regions: or States: list outside parentheses: on semicolons when there is one (items may then
    hold commas), otherwise on commas, the separator the flows template writes."""
    outside = r"\s*(?![^()]*\))"
    sep = ";" if re.search(";" + outside, s) else ","
    return [it.strip() for it in re.split(sep + outside, s) if it.strip()]


VALUE_FLAGS = ("--file", "--type", "--values", "--messaging", "--flows", "--screen", "--source", "--report")
SWITCHES = ("--json",)


def parse(argv):
    """The flags given, as {flag: value or True; --source: a list}, and None; or None and the message of a usage error."""
    args, i = {}, 0
    while i < len(argv):
        a = argv[i]
        if a in VALUE_FLAGS:
            if i + 1 >= len(argv):
                return None, f"{a} needs a value"
            if a == "--source":
                args.setdefault(a, []).append(argv[i + 1])
            else:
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
    if "--file" not in args or args.get("--type") not in PROFILE or args.get("--values") not in ("inline", "loaded"):
        print("Error: --file, --type <" + "|".join(PROFILE) + "> and --values <inline|loaded> are required.",
              file=sys.stderr)
        return 2
    if ("--flows" in args) != ("--screen" in args):
        print("Error: --flows and --screen go together.", file=sys.stderr)
        return 2
    for path in args.get("--source", []):
        real = os.path.realpath(path)
        if real == os.path.realpath(args["--file"]) or re.search(r"/docs/design/(briefs|results)/", real.replace(os.sep, "/")):
            print(f"Error: --source {path}: a brief or a result is not a source of the project.", file=sys.stderr)
            return 2
    try:
        text = open(args["--file"], encoding="utf-8").read()
        msg = open(args["--messaging"], encoding="utf-8").read() if "--messaging" in args else None
        flows = open(args["--flows"], encoding="utf-8").read() if "--flows" in args else None
        sources = [open(p, encoding="utf-8").read() for p in args.get("--source", [])]
    except (OSError, UnicodeDecodeError) as e:
        print(f"Error: cannot read input: {e}", file=sys.stderr)
        return 2
    errors = []
    for s in SECTIONS:
        if not re.search(r"^## " + re.escape(s) + r"\s*$", text, re.M):
            errors.append(f"missing section '## {s}'")
    for title in [s for s in SECTIONS if s not in PATH_EXEMPT]:
        for path in re.findall(r"(?<![/\w.-])docs/[\w./<>-]+", section(text, title)):
            errors.append(f"{title}: references a repository path ({path}); the tool cannot read it")
    content = section(text, "Content")
    for label in PROFILE[args["--type"]]:
        if not re.search(r"(\*\*|###\s*|^\s*-\s*)" + re.escape(label) + r"\b", content, re.M | re.I):
            errors.append(f"Content lacks the '{label}' part the {args['--type']} profile requires")
    visual = section(text, "Visual language")
    hexes = colours(visual, short=True)
    said = set().union(*[colours(ln, short=True) for ln in re.findall(r"^- User, \d{4}-\d{2}-\d{2}:.*$", section(text, "Sources"), re.M)])
    known = set().union(*[colours(s, short=True) for s in sources])
    if args["--values"] == "inline":
        if (known or said) and not hexes:
            errors.append("Visual language writes out no hex colour; inline mode needs the ones the artifact uses")
        if not re.search(r"\b\d+(?:\.\d+)?\s?(?:px|pt|rem|em)\b", visual):
            errors.append("Visual language writes out no size; inline mode needs the ones the artifact uses")
        wordless = re.search(r"^\W*Text\W+none[.\s]*$", content, re.M | re.I)
        if not wordless and not re.search(r"\b[A-Z][A-Za-z]+(?: (?:[A-Z][A-Za-z]*|\d+))* for (?:text|titles|code|interface|headings|body)", visual):
            errors.append("Visual language must name each typeface it uses as '<Face> for text' (or titles, code, headings, body); "
                          "with no words on the artifact, Content says '- **Text:** none'")
    else:
        if not re.search(r"^- Values:\s*loaded:\s*\S", text, re.M):
            errors.append("loaded mode needs the header line '- Values: loaded: <design system in the tool>'")
        if not hexes:
            errors.append("loaded mode still restates the brand colour as a hex value in Visual language")
    if msg is not None:
        brief_norm = norm(text)
        for sid, body in re.findall(r"^\s*-\s*(SECTION-\d+):(.*)$", msg, re.M):
            hm = re.search(r"Headline:\s*(.*?)\s*Body:", body)
            if hm and norm(hm.group(1)).rstrip(".") not in brief_norm:
                errors.append(f"{sid}: headline {hm.group(1)!r} is not in the brief verbatim")
    if flows is not None:
        sid = args["--screen"]
        m = re.search(r"^\s*-\s*" + re.escape(sid) + r":(.*?)(?=^\s*-\s*(?:SCREEN|FLOW)-\d+:|^## )", flows, re.M | re.S)
        if not m:
            errors.append(f"{sid} not found in the flows")
        else:
            body = norm(m.group(1))
            rm = re.search(r"Regions:\s*(.*?)\.\s*States:", body)
            sm = re.search(r"States:\s*(.*?)\.\s*Breakpoints:", body)
            regions = split_list(rm.group(1)) if rm else []
            states = split_list(sm.group(1)) if sm else []
            low = content.lower()
            for kind, items in (("region", regions), ("state", states)):
                for it in items:
                    key = " ".join(re.sub(r"\(.*?\)", "", it).split()[:2]).lower().strip(" .")
                    if key and key not in low:
                        errors.append(f"{kind} {it!r} of {sid} is not named in Content (looked for {key!r})")
    used = colours(text) | hexes
    if used - said and not sources:
        errors.append("the brief has colours and no --source was given; pass the project's files they come from")
    elif sources:
        for h in sorted(used - known - said):
            errors.append(f"colour {h} is in no source of the project")
    proposed, wrong = proposed_errors(content, args["--type"], sources)
    errors += wrong
    if args["--type"] == "image":
        errors += title_errors(text, content, args.get("--source", []), sources)
    directions = re.findall(r"Direction [A-Z]\b", section(text, "Creative direction"))
    chosen = re.search(r"^- Direction:\s*chosen", text, re.M)
    if not directions:
        errors.append("Creative direction names no 'Direction <X>'")
    elif not chosen:
        if len(set(directions)) < 2:
            errors.append("Creative direction names one direction; write '- Direction: chosen: <name>' in the header, or offer two or three")
        if re.search(r"^- Ready for design-execute:\s*yes", section(text, "Readiness"), re.M):
            errors.append("the directions are open, so Readiness is no until the user chooses one")
    crits = re.findall(r"^\s*-\s*CRIT-\d+:", section(text, "Evaluation criteria"), re.M)
    if len(crits) < 5:
        errors.append(f"Evaluation criteria has {len(crits)} CRIT lines; at least 5 expected")
    if not [ln for ln in section(text, "Deliverables").splitlines() if ln.strip().startswith("-")]:
        errors.append("Deliverables has no lines")
    prompts = fenced(section(text, "Prompt"))
    if len(prompts) != 1:
        errors.append(f"Prompt must have exactly one fenced block, found {len(prompts)}")
    else:
        n = len(prompts[0].strip().splitlines())
        if n > 150:
            errors.append(f"Prompt block has {n} lines; at most 150")
        if len(set(directions)) > 1 and "Direction:" not in prompts[0]:
            errors.append("Prompt has no 'Direction:' slot although the brief names several directions")
    body_wo_sources = re.sub(r"## Sources.*?(?=^## )", "", text, flags=re.S | re.M)
    body_wo_code = re.sub(r"```.*?```", "", body_wo_sources, flags=re.S)
    for marker in re.findall(r"\bTBD\b|\bTODO\b|\blorem\b|\{[^}\n]{1,80}\}", body_wo_code):
        if re.match(r"\{\s*[\w-]+\s*:", marker):
            continue
        errors.append(f"placeholder or marker left in the brief: {marker!r}")
    for oid, rest in re.findall(r"^\s*-\s*(OPEN-\d+)\s*(?:\([^)]*\))?:(.*)$", text, re.M):
        if "Blocks:" not in rest or "Recommended:" not in rest:
            errors.append(f"{oid} lacks Blocks: or Recommended:")
    ok = not errors
    counts = {"hex_colours": len(hexes), "directions": len(set(directions)), "criteria": len(crits),
              "user_colours": len(used & said - known), "proposed_texts": proposed}
    summary = (f"lint_brief {'ok' if ok else 'FAILED'}: {len(errors)} errors; {counts['hex_colours']} hex colours, "
               f"{counts['directions']} directions, {counts['criteria']} criteria")
    summary += f", colours from the user's words: {counts['user_colours']}" if counts["user_colours"] else ""
    summary += f", proposed texts: {proposed}" if proposed else ""
    result = {"ok": ok, "summary": summary, "counts": counts, "errors": errors}
    if "--report" in args:
        record = {"script": "lint_brief.py", "date": datetime.date.today().isoformat(),
                  "arguments": {k: v for k, v in args.items() if k != "--report"},
                  "ok": ok, "summary": summary, "errors": errors, "counts": counts}
        try:
            with open(args["--report"], "w", encoding="utf-8") as f:
                json.dump(record, f, indent=2)
                f.write("\n")
        except OSError as e:
            print(f"Error: cannot write the report: {e}", file=sys.stderr)
            return 2
    print(json.dumps(result, indent=2 if as_json else None))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
