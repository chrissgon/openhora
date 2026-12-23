"""Turns the texts in `docs/site` and `docs/help` into pages.

A small part of Markdown is enough for us: headings, paragraphs, lists, tables, bold,
links and code. Anything else is an error and not a surprise on the site.
"""

import html
import re
from pathlib import Path

INLINE = [
    (re.compile(r"\*\*(.+?)\*\*"), r"<strong>\1</strong>"),
    (re.compile(r"(?<!\*)\*([^*]+)\*(?!\*)"), r"<em>\1</em>"),
    (re.compile(r"`([^`]+)`"), r"<code>\1</code>"),
    (re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)"), r'<a href="\2">\1</a>'),
]


class PageError(ValueError):
    """The text cannot become a page. The message names the line."""


def inline(text):
    out = html.escape(text, quote=False)
    for pattern, replacement in INLINE:
        out = pattern.sub(replacement, out)
    return out


def anchor(heading):
    """'What does it cost?' -> 'what-does-it-cost'. Links from mails use these, so do not change the rule."""
    return re.sub(r"[^a-z0-9]+", "-", heading.lower()).strip("-")


def _cells(line):
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def _table(lines, first_number):
    head = _cells(lines[0])
    if len(lines) < 2 or not re.fullmatch(r"[|\s:-]+", lines[1]):
        raise PageError(f"line {first_number + 1}: a table needs a line of hyphens under its head")
    rows = []
    for offset, line in enumerate(lines[2:], start=2):
        cells = _cells(line)
        if len(cells) != len(head):
            raise PageError(f"line {first_number + offset}: {len(cells)} cells under a head of {len(head)}")
        rows.append(cells)
    out = ["<table>", "<tr>" + "".join(f"<th>{inline(cell)}</th>" for cell in head) + "</tr>"]
    out += ["<tr>" + "".join(f"<td>{inline(cell)}</td>" for cell in row) + "</tr>" for row in rows]
    return out + ["</table>"]


def _block_kind(line):
    if line.startswith("#"):
        return "heading"
    if line.startswith("|"):
        return "table"
    if re.match(r"- ", line):
        return "ul"
    if re.match(r"\d+\. ", line):
        return "ol"
    if line.startswith(("```", ">", "    ")):
        return "forbidden"
    return "p"


def to_html(text, tables=True):
    """The body of the page. `tables=False` for the pages on which decision and taste forbid them."""
    out, lines, index = [], text.splitlines(), 0
    while index < len(lines):
        line = lines[index]
        if not line.strip():
            index += 1
            continue
        kind, start = _block_kind(line), index
        if kind == "forbidden":
            raise PageError(f"line {index + 1}: this form is not allowed on a page")
        if kind == "heading":
            level = len(line) - len(line.lstrip("#"))
            title = line[level:].strip()
            if level > 3 or not title:
                raise PageError(f"line {index + 1}: headings go down to the third level and have a text")
            out.append(f'<h{level} id="{anchor(title)}">{inline(title)}</h{level}>')
            index += 1
            continue
        index += 1
        while index < len(lines) and lines[index].strip() and _block_kind(lines[index]) in (kind, "p"):
            index += 1
        block = lines[start:index]
        if kind == "table":
            if not tables:
                raise PageError(f"line {start + 1}: no tables on this page")
            out += _table(block, start + 1)
        elif kind == "p":
            out.append(f"<p>{inline(' '.join(part.strip() for part in block))}</p>")
        else:
            items = []
            for part in block:
                found = re.match(r"(?:- |\d+\. )(.*)", part)
                if found:
                    items.append(found[1].strip())
                else:
                    items[-1] += " " + part.strip()
            out += [f"<{kind}>", *(f"<li>{inline(item)}</li>" for item in items), f"</{kind}>"]
    return "\n".join(out) + "\n"


def title_of(text):
    for line in text.splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    raise PageError("a page needs a title")


def build(folder, target, tables_on=("pricing", "choosing-a-plan", "leaders-and-deputies")):
    """Write one .html for each .md in `folder`, except the README. Returns the names."""
    folder, target = Path(folder), Path(target)
    target.mkdir(parents=True, exist_ok=True)
    done = []
    for source in sorted(folder.glob("*.md")):
        if source.stem == "README":
            continue
        text = source.read_text(encoding="utf-8")
        try:
            body = to_html(text, tables=source.stem in tables_on)
            title = title_of(text)
        except PageError as error:
            raise PageError(f"{source.name}, {error}") from None
        page = f"<!doctype html>\n<html lang=\"en\">\n<title>{html.escape(title)}</title>\n{body}</html>\n"
        (target / f"{source.stem}.html").write_text(page, encoding="utf-8")
        done.append(source.stem)
    return done
