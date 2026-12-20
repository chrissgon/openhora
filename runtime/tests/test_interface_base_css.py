"""base.css holds only rules the interface draws (DEL-4 of the review): every class a selector of base.css names is written by a module or a page
of interface/, so a rule of a deleted screen (the old sheet, viewer, tabs, meters, command block, reply preview) cannot stay behind and mislead a
later change. The icon classes are built from a name (`wb-icon-${name} wb-i${size}` in js/frame/icons.js), so they are checked against that
builder and the icons folder instead. Offline: the files' text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_base_css.py
"""
from __future__ import annotations

import re

from test_interface_blocks import INTERFACE, strip_comments

BASE = INTERFACE / "css" / "base.css"

# a class base.css styles that no module writes today, with the reason it stays
KEPT = {
    # the phone's no-zoom rule names the file field with the other fields; test_interface_blocks_guards.py checks that exact rule
    "wb-file": "the phone's 16 px field rule",
}


def _selectors() -> list[str]:
    css = strip_comments(BASE.read_text(encoding="utf-8"))
    css = re.sub(r"@font-face\s*\{[^}]*\}", "", css)
    return [s for s in re.findall(r"([^{};]+)\{", css) if not s.strip().startswith("@")]


def _sources() -> str:
    files = [p for p in INTERFACE.rglob("*") if p.suffix in (".js", ".html") and "vendor" not in p.parts]
    return "\n".join(p.read_text(encoding="utf-8") for p in files)


def test_every_class_of_base_css_is_written_by_the_interface():
    icons = (INTERFACE / "js" / "frame" / "icons.js").read_text(encoding="utf-8")
    assert "`wb-icon wb-icon-${name} wb-i${size}`" in icons, "the icon builder writes the icon classes from a name and a size"
    sources = _sources()
    classes = {c for s in _selectors() for c in re.findall(r"\.(wb-[A-Za-z0-9_-]+)", s)}
    assert classes, "base.css has class rules"
    unused = []
    for name in sorted(classes):
        if name == "wb-icon" or re.fullmatch(r"wb-i\d+", name) or name in KEPT:
            continue
        if name.startswith("wb-icon-"):
            assert (INTERFACE / "icons" / f"{name[len('wb-icon-'):]}.svg").is_file(), f".{name} draws an icon file that is not in icons/"
            continue
        if not re.search(r"(?<![A-Za-z0-9_-])" + re.escape(name) + r"(?![A-Za-z0-9_-])", sources):
            unused.append(name)
    assert not unused, f"base.css styles classes no module or page of interface/ writes (rules of a deleted screen): {unused}"


def test_no_keyframes_of_base_css_is_left_without_a_rule():
    css = strip_comments(BASE.read_text(encoding="utf-8"))
    every = "".join(strip_comments(p.read_text(encoding="utf-8")) for p in (INTERFACE / "css").glob("*.css"))
    for name in re.findall(r"@keyframes\s+([A-Za-z0-9_-]+)", css):
        assert re.search(r"animation(-name)?\s*:[^;]*\b" + re.escape(name) + r"\b", every), f"@keyframes {name} is named by no animation"
