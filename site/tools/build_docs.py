#!/usr/bin/env python3
"""Build the Docs page of the website from the settings guide: docs/project-settings.md -> the block of site/docs.html.

The page keeps its header, footer and head by hand. Between `<!-- docs:begin project-settings -->` and `<!-- docs:end project-settings -->` it holds the guide
as HTML, and nothing inside the block is edited by hand: this tool writes it. A relative link of the guide becomes a link to the file on the main branch of
the repository; a link to a file that is not in the checkout is refused. The tool renders headings, paragraphs, **bold**, code spans, links, bare URLs,
lists with nesting, fenced code and tables. It refuses, with the line number, what it knows it would render wrong: a quote, an image, italic, a rule or an
underlined heading, an autolink, a link to an anchor no heading has, a backslash escape (an escaped pipe included), a list marked `1)` or `+`, a table row outside a table, and a link or a
backtick it cannot read. HTML of the guide is never passed through: it is shown as escaped text.

Usage (from the repository root):
  python3 site/tools/build_docs.py --write     # rewrite the block of site/docs.html
  python3 site/tools/build_docs.py --check     # exit 1 when the block differs from what --write would write
  python3 site/tools/build_docs.py --stdout    # print the block
Options: --source <md> (default docs/project-settings.md), --page <html> (default site/docs.html), --source-dir <dir> (where the guide's relative links start;
default: the folder of --source).
Exit code: 0 ok, 1 the page differs (--check), 2 the tool cannot run (diagnostics on stderr).
"""
import argparse
import html
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
REPO_URL = "https://github.com/chrissgon/openhora"
NAME = "project-settings"
BEGIN = f"<!-- docs:begin {NAME} -->"
END = f"<!-- docs:end {NAME} -->"
FIX = "python3 site/tools/build_docs.py --write"

LIST_ITEM = re.compile(r"^( *)([-*]|\d+\.) +(.*)$")
FENCE = re.compile(r"^( *)```(\w*)\s*$")
HEADING = re.compile(r"^(#{1,6}) +(.*?) *$")
TABLE_RULE = re.compile(r"^ *\|?( *:?-+:? *\|)+ *:?-*:? *$")
# Whole lines the tool cannot render, and inline constructs, read with code spans and link targets taken out.
REFUSED_LINES = (
    (re.compile(r"^ *>"), "a quote (>)"),
    (re.compile(r"^ *([-*_])( *\1){2,} *$"), "a rule, or an underlined heading (---)"),
    (re.compile(r"^ *=+ *$"), "an underlined heading (===)"),
    (re.compile(r"^ *\d+\) "), "a list marked 1)"),
    (re.compile(r"^ *\+ "), "a list marked +"),
    (re.compile(r"^ *~~~"), "a ~~~ fence"),
)
# read before the links are taken out of the probe (they would hide these two)
REFUSED_FIRST = (
    (re.compile(r"!\["), "an image"),
    (re.compile(r"<(?:[a-z][a-z0-9+.-]*:|[^<>@\s]+@)[^<>\s]*>", re.I), "an autolink (<...>)"),
)
REFUSED_INLINE = (
    (re.compile(r"\\[!-/:-@\[-`{-~]"), "a backslash escape"),
    (re.compile(r"(?<![\w*])\*(?![\s*])[^*]*[^\s*]\*(?![\w*])"), "italic (*...*)"),
    (re.compile(r"(?<!\w)_(?![\s_])[^_]*[^\s_]_(?!\w)"), "italic or bold with underscores"),
    (re.compile(r"~~"), "struck text (~~)"),
    (re.compile(r"`"), "a backtick with no pair"),
    (re.compile(r"\]\(|\]\[|\]:"), "a link the tool cannot read"),
)
LINK = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")
BARE_URL = re.compile(r"https?://[^\s<>\x00]*[^\s<>\x00.,;:!?)'\"*]")


class DocsError(Exception):
    pass


def slug(text, seen):
    s = re.sub(r"[^a-z0-9]+", "-", re.sub(r"`", "", text.lower())).strip("-") or "section"
    base, n = s, 2
    while s in seen:
        s, n = f"{base}-{n}", n + 1
    seen.add(s)
    return s


def link_target(url, source_dir):
    """The href of a link of the guide: an absolute URL or an anchor stays, a relative path becomes a link to the main branch."""
    if re.match(r"^(https?://|mailto:|#)", url):
        return url
    path, _, frag = url.partition("#")
    target = (source_dir / path).resolve()
    try:
        rel = target.relative_to(REPO)
    except ValueError:
        raise DocsError(f"link {url!r} leaves the repository")
    if not target.exists():
        raise DocsError(f"link {url!r} points at {rel}, which is not in the checkout")
    kind = "tree" if target.is_dir() else "blob"
    return f"{REPO_URL}/{kind}/main/{rel.as_posix()}" + (f"#{frag}" if frag else "")


def refuse(line, what):
    raise DocsError(f"line {line}: {what} is not rendered by this tool; write it another way")


def check_inline(text, line):
    """Refuse an inline construct the tool cannot render; `line` is the line of the guide where `text` starts."""
    probe = re.sub(r"`[^`]+`", lambda m: "x" + "\n" * m.group(0).count("\n"), text)

    def search(patterns):
        for pattern, what in patterns:
            m = pattern.search(probe)
            if m:
                refuse(line + probe[:m.start()].count("\n"), what)

    search(REFUSED_FIRST)
    probe = LINK.sub(lambda m: m.group(1), probe)
    probe = BARE_URL.sub("x", probe)
    probe = re.sub(r"\*\*(?!\s)(.+?)(?<!\s)\*\*", r"\1", probe, flags=re.S)
    search(REFUSED_INLINE)


def inline(text, source_dir, line=1):
    check_inline(text, line)
    held = []

    def hold(markup):
        held.append(markup)
        return f"\x00{len(held) - 1}\x00"

    def restore(s):
        while "\x00" in s:
            s = re.sub(r"\x00(\d+)\x00", lambda m: held[int(m.group(1))], s)
        return s

    text = re.sub(r"`([^`]+)`", lambda m: hold(f"<code>{html.escape(m.group(1), quote=False)}</code>"), text)
    text = html.escape(text, quote=False)

    def a(m):
        href = html.escape(link_target(html.unescape(m.group(2)), source_dir), quote=True)
        return hold(f'<a href="{href}">{m.group(1)}</a>')

    def bare(m):
        url = html.unescape(m.group(0))
        return hold(f'<a href="{html.escape(url, quote=True)}">{html.escape(url, quote=False)}</a>')

    text = LINK.sub(a, text)
    text = BARE_URL.sub(bare, text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text, flags=re.S)
    return restore(text).replace("\n", " ")


def split_row(line):
    cells = line.strip().strip("|").split("|")
    return [c.strip() for c in cells]


def starts_block(line):
    return bool(FENCE.match(line) or HEADING.match(line) or LIST_ITEM.match(line) or line.lstrip().startswith("|"))


def blocks(lines, ctx, first=1):
    """The HTML blocks of `lines`; `first` is the line of the guide that lines[0] is."""
    source_dir, seen = ctx["dir"], ctx["seen"]
    out, i = [], 0
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        m = FENCE.match(line)
        if m:
            indent, lang = len(m.group(1)), m.group(2)
            body, i = [], i + 1
            while i < len(lines) and not FENCE.match(lines[i]):
                body.append(lines[i][indent:] if lines[i][:indent].strip() == "" else lines[i].lstrip())
                i += 1
            if i >= len(lines):
                raise DocsError("a code fence is not closed")
            i += 1
            cls = f' class="language-{lang}"' if lang else ""
            out.append(f"<pre><code{cls}>{html.escape(chr(10).join(body) + chr(10), quote=False)}</code></pre>")
            continue
        for pattern, what in REFUSED_LINES:
            if pattern.match(line):
                refuse(first + i, what)
        m = HEADING.match(line)
        if m:
            level = len(m.group(1))
            out.append(f'<h{level} id="{slug(m.group(2), seen)}">{inline(m.group(2), source_dir, first + i)}</h{level}>')
            ctx["headings"].append((level, m.group(2)))
            i += 1
            continue
        if line.lstrip().startswith("|") and i + 1 < len(lines) and TABLE_RULE.match(lines[i + 1]):
            def row(n, tag, labels=()):
                if "\\|" in lines[n]:
                    refuse(first + n, "an escaped pipe in a table")
                out_cells = ""
                for k, c in enumerate(split_row(lines[n])):
                    label = f' data-label="{html.escape(labels[k])}"' if k < len(labels) else ""
                    out_cells += f"<{tag}{label}>{inline(c, source_dir, first + n)}</{tag}>"
                return out_cells

            names = [LINK.sub(lambda m: m.group(1), c).replace("`", "").replace("**", "") for c in split_row(line)]
            th, i = row(i, "th"), i + 2
            tr = ""
            while i < len(lines) and lines[i].lstrip().startswith("|"):
                tr += f"<tr>{row(i, 'td', names)}</tr>"
                i += 1
            out.append(f'<div class="docs-table"><table><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table></div>')
            continue
        if line.lstrip().startswith("|"):
            refuse(first + i, "a table row outside a table")
        m = LIST_ITEM.match(line)
        if m:
            ordered = m.group(2)[0].isdigit()
            base = len(m.group(1))
            start = int(m.group(2)[:-1]) if ordered else 1
            items = []
            while i < len(lines):
                j = i
                while j < len(lines) and not lines[j].strip():
                    j += 1
                m = LIST_ITEM.match(lines[j]) if j < len(lines) else None
                if not m or len(m.group(1)) != base or m.group(2)[0].isdigit() != ordered:
                    break
                cw = base + len(m.group(2)) + 1
                at = first + j
                item, i = [m.group(3)], j + 1
                while i < len(lines):
                    nxt = lines[i]
                    if not nxt.strip():
                        j = i
                        while j < len(lines) and not lines[j].strip():
                            j += 1
                        if j < len(lines) and len(lines[j]) - len(lines[j].lstrip()) >= cw:
                            item.extend([""] * (j - i))
                            i = j
                            continue
                        break
                    if len(nxt) - len(nxt.lstrip()) >= cw:
                        item.append(nxt[cw:])
                        i += 1
                        continue
                    break
                inner = blocks(item, ctx, at)
                if inner and inner[0].startswith("<p>"):
                    inner[0] = inner[0][3:-4]
                items.append("<li>" + "".join(inner) + "</li>")
            tag = "ol" if ordered else "ul"
            attr = f' start="{start}"' if ordered and start != 1 else ""
            out.append(f"<{tag}{attr}>{''.join(items)}</{tag}>")
            continue
        start_line, para = first + i, [line.strip()]
        i += 1
        while i < len(lines) and lines[i].strip() and not starts_block(lines[i]):
            for pattern, what in REFUSED_LINES:
                if pattern.match(lines[i]):
                    refuse(first + i, what)
            para.append(lines[i].strip())
            i += 1
        out.append(f"<p>{inline(chr(10).join(para), source_dir, start_line)}</p>")
    return out


def render(markdown, source_dir):
    """The guide as the HTML of the block: a contents list of its sections, then the guide itself."""
    ctx = {"dir": Path(source_dir).resolve(), "seen": set(), "headings": []}
    body = blocks(markdown.splitlines(), ctx)
    for anchor in re.findall(r'<a href="#([^"]*)"', "".join(body)):
        if anchor not in ctx["seen"]:
            at = next((n for n, text in enumerate(markdown.splitlines(), 1) if f"](#{html.unescape(anchor)})" in text), 1)
            refuse(at, f"a link to #{html.unescape(anchor)}, which is no heading of the guide,")
    h2 = [t for lvl, t in ctx["headings"] if lvl == 2]
    ids = re.findall(r'<h2 id="([^"]+)"', "".join(body))
    toc = ""
    if h2:
        items = "".join(f'<li><a href="#{i}">{inline(t, ctx["dir"])}</a></li>' for i, t in zip(ids, h2))
        toc = f'<nav class="docs-toc" aria-label="Sections of this page"><ol>{items}</ol></nav>'
    if body and body[0].startswith("<h1"):
        return "\n".join([body[0], toc, *body[1:]]) if toc else "\n".join(body)
    return "\n".join([toc, *body]) if toc else "\n".join(body)


def wrap(inner):
    return f'{BEGIN}\n<article class="docs" id="docs-body">\n{inner}\n</article>\n{END}'


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--source", type=Path, default=REPO / "docs" / "project-settings.md")
    ap.add_argument("--page", type=Path, default=REPO / "site" / "docs.html")
    ap.add_argument("--source-dir", type=Path, default=None)
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--stdout", action="store_true")
    args = ap.parse_args()
    try:
        block = wrap(render(args.source.read_text(encoding="utf-8"), args.source_dir or args.source.parent))
    except (OSError, DocsError) as e:
        print(f"build_docs: {e}", file=sys.stderr)
        return 2
    if args.stdout:
        print(block)
        return 0
    try:
        page = args.page.read_text(encoding="utf-8")
    except OSError as e:
        print(f"build_docs: {e}", file=sys.stderr)
        return 2
    pattern = re.compile(re.escape(BEGIN) + r".*?" + re.escape(END), re.S)
    if len(pattern.findall(page)) != 1:
        print(f"build_docs: {args.page} must hold exactly one block {BEGIN} ... {END}", file=sys.stderr)
        return 2
    new = pattern.sub(lambda _: block, page)
    if args.check:
        if new != page:
            print(f"build_docs: the block of {args.page} differs from what {args.source} gives. Fix: {FIX}", file=sys.stderr)
            return 1
        return 0
    args.page.write_text(new, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
