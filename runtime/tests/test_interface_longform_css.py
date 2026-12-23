"""The long-form modules' stylesheet (package L-1): the nine modules of interface/js/longform/ (the videos, the caption review, the storyboard, the
recording checklist, the instructions, the held files and the routines) were moved out of js/views/, and their rules were copied from the old screen
sheets (building.css, floor.css, lobby.css, control.css) into css/longform.css, so that the modules keep their look when the old page and its sheets are
deleted. This guard stays after that deletion: every wb-* class a module of js/longform/ builds has a rule in css/longform.css or css/base.css, read
from those two files directly and not through the sheets index.html links, so a rule that was left behind in an old sheet fails here before that sheet
goes. A class with no rule is a listed hook with its reason; the exemptions are those of the old page's own class guard (test_interface_files.py): the
icon names (`wb-icon*`, `wb-i1*`).

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_longform_css.py
"""
from __future__ import annotations

import re

from interface_kit import INTERFACE

LONGFORM = INTERFACE / "js" / "longform"
SHEET = INTERFACE / "css" / "longform.css"
BASE = INTERFACE / "css" / "base.css"
MODULES = {"lobby-videos.js", "lobby-captions.js", "lobby-captions-model.js", "lobby-video-model.js", "storyboard.js", "video-checklist.js",
           "lobby-instructions.js", "lobby-attachments.js", "lobby-routines.js", "steps-running.js"}
CLASS = re.compile(r"\bwb-[a-z0-9]+(?:-[a-z0-9]+)*")      # the old page's class guard's own pattern (test_interface_files.py)
COMMENT = re.compile(r"/\*.*?\*/", re.S)
COLOUR = re.compile(r"#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(")

# The names no old sheet styled when L-1 moved the modules: the element is drawn by the other classes it carries (wb-steps-note, wb-cr-line,
# wb-cr-item, pui-btn, ...), and the name is kept as a hook the modules and their tests find it by. A rule added for one later takes it off this list.
UNSTYLED = "no old sheet styled it when L-1 moved the modules: the element takes its look from the other classes it carries"
HOOKS = {name: UNSTYLED for name in (
    "wb-at-add", "wb-at-discard", "wb-at-note",
    "wb-cr-audio", "wb-cr-candidate", "wb-cr-credit", "wb-cr-director-field", "wb-cr-director-left", "wb-cr-director-mark", "wb-cr-director-note",
    "wb-cr-director-sent", "wb-cr-director-why", "wb-cr-draft", "wb-cr-draft-label", "wb-cr-explain-by", "wb-cr-explain-finding", "wb-cr-explain-slot",
    "wb-cr-explain-text", "wb-cr-explain-words", "wb-cr-fetch-words", "wb-cr-follow", "wb-cr-look", "wb-cr-look-hint", "wb-cr-look-span", "wb-cr-look-video", "wb-cr-looks",
    "wb-cr-media-slot", "wb-cr-media-words", "wb-cr-no-picture", "wb-cr-notice", "wb-cr-own", "wb-cr-page", "wb-cr-missing", "wb-cr-provided", "wb-cr-running", "wb-cr-scan-clean", "wb-cr-sound-line", "wb-cr-typed", "wb-cr-scan-head",
    "wb-cr-scan-scope", "wb-cr-sheet", "wb-cr-slot-look", "wb-cr-slot-still", "wb-cr-warning", "wb-cr-web", "wb-cr-web-words",
    "wb-in-add", "wb-in-ask", "wb-in-dismiss", "wb-in-reload", "wb-in-save",
    "wb-input",
    "wb-rt-approve", "wb-rt-consent",
    "wb-sb", "wb-sb-advisory", "wb-sb-beat", "wb-sb-error", "wb-sb-line", "wb-sb-list", "wb-sb-note", "wb-sb-result", "wb-sb-sheet", "wb-sb-still",
    "wb-vd-checklist", "wb-vd-checklist-items", "wb-vd-file", "wb-vd-file-box", "wb-vd-link", "wb-vd-post", "wb-vd-stage-name",
)}
HOOKS["wb-cr-title"] = "the id of the review's heading (its dialog's aria-labelledby) and a class with no rule of its own; the heading is drawn by wb-card-title"


def rules_text() -> str:
    """The rules of css/longform.css and css/base.css, without their comments, so that a name in a comment is not a rule."""
    return COMMENT.sub("", SHEET.read_text(encoding="utf-8")) + "\n" + COMMENT.sub("", BASE.read_text(encoding="utf-8"))


def built() -> dict[str, set[str]]:
    """Every wb-* name the modules of js/longform/ build, with the modules that build it."""
    out: dict[str, set[str]] = {}
    for path in sorted(LONGFORM.glob("*.js")):
        for name in set(CLASS.findall(path.read_text(encoding="utf-8"))):
            out.setdefault(name, set()).add(path.name)
    return out


def has_rule(name: str, css: str) -> bool:
    return re.search(re.escape("." + name) + r"(?![A-Za-z0-9_-])", css) is not None


def test_the_nine_long_form_modules_are_in_their_folder_and_none_is_left_in_the_old_views():
    assert {p.name for p in LONGFORM.glob("*.js")} == MODULES
    left = {p.name for p in (INTERFACE / "js" / "views").glob("*.js")} & MODULES      # no folder (after X-1) globs nothing
    assert not left, f"long-form modules still in js/views/: {sorted(left)}"


def test_every_class_the_long_form_modules_build_has_a_rule_in_longform_or_base_or_is_a_listed_hook():
    css = rules_text()
    missing = {}
    for name, files in sorted(built().items()):
        if name.startswith(("wb-icon", "wb-i1")) or name in HOOKS:
            continue
        if not has_rule(name, css):
            missing[name] = sorted(files)
    assert not missing, f"classes the long-form modules build with no rule in css/longform.css or css/base.css (copy the rule, or list the hook with its reason): {missing}"


def test_every_listed_hook_is_still_built_and_still_has_no_rule():
    css = rules_text()
    names = built()
    gone = sorted(name for name in HOOKS if name not in names)
    styled = sorted(name for name in HOOKS if has_rule(name, css))
    assert not gone, f"hooks no module builds any more: take them off the list {gone}"
    assert not styled, f"hooks that have a rule now: take them off the list {styled}"
    assert all(reason.strip() for reason in HOOKS.values()), "every hook says why it has no rule"


def test_the_sheet_is_one_line_rules_in_tokens_only():
    text = COMMENT.sub("", SHEET.read_text(encoding="utf-8"))
    depth = 0
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("@media") and stripped.endswith("{"):
            assert depth == 0, f"a nested @media: {stripped}"
            depth = 1
        elif stripped == "}":
            assert depth == 1, "a closing brace outside an @media"
            depth = 0
        else:
            assert re.fullmatch(r"[^{}]+ \{ [^{}]+; \}", stripped), f"not a one-line rule: {stripped}"
            assert CLASS.search(stripped.split("{")[0]), f"a rule that names no wb-* class: {stripped}"
    assert depth == 0, "an @media is not closed"
    assert not COLOUR.search(text), "css/longform.css sets no colour of its own: tokens only"


def test_the_page_links_the_sheet_after_base_and_before_the_blocks_and_the_screens():
    pages = [p for p in (INTERFACE / "index.html", INTERFACE / "app.html") if p.is_file()]
    assert pages, "no page of the interface"
    for page in pages:
        html = page.read_text(encoding="utf-8")
        linked = re.findall(r'<link\s+rel="stylesheet"\s+href="\./css/([a-z-]+)\.css"\s*>', html)
        assert "longform" in linked, f"{page.name} does not link css/longform.css"
        assert linked.index("base") < linked.index("longform") < linked.index("blocks") < linked.index("screens"), \
            f"{page.name}: longform.css is linked after base.css and before blocks.css, so that blocks.css and screens.css stay the last two: {linked}"
