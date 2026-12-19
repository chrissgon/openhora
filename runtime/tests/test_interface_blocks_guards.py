"""Guards over every block at once, for four kinds of visual bug the maintainer found in the gallery: a list the boards draw without bullets
that shows the browser's discs (the library's pui-list does not reset list-style), a class of the styling library that the library does not
define (a bare field instead of the library's look), an image the page's policy refuses (a `data:` URL: `img-src 'self' blob:`), and the
library's base size taken over by the page's phone rule inside a block (every control of a block at 16 px under 900 px). And the phone shell's
gallery cells, which `width: min-content` collapsed to nothing. Offline: the files' text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_blocks_guards.py
"""
from __future__ import annotations

import re

from test_interface_blocks import BLOCKS, CSS, DEMO, INTERFACE, rule, strip_comments

VENDOR = INTERFACE / "vendor" / "perfectui"

# the lists the boards draw with bullets (the boards' `wb-agd-list`: several separate statements, a small muted disc and a hanging indent)
BULLETED = {"wb-blk-agd-bullets", "wb-blk-list", "wb-blk-gd-list", "wb-blk-pl-bullets"}

# every rule of the library that draws a `data:` image, and the page's rule that draws the same mark from a file of this folder instead
DATA_IMAGE_OVERRIDES = {
    ".pui-checkbox:checked": '.pui-checkbox:checked:not(:indeterminate) { background-image: url("../icons/check-mark.svg"); }',
}


def _blocks_css() -> str:
    return strip_comments(CSS.read_text(encoding="utf-8"))


def _library_classes() -> set[str]:
    css = "".join(p.read_text(encoding="utf-8") for p in VENDOR.rglob("*.css"))
    js = "".join(p.read_text(encoding="utf-8") for p in VENDOR.rglob("*.js"))
    return set(re.findall(r"\.(pui-[a-zA-Z0-9_-]+)", css)) | set(re.findall(r"pui-[a-zA-Z0-9_-]+", js))


def _block_sources():
    yield from sorted(BLOCKS.glob("*.js"))
    yield from sorted(DEMO.glob("gallery*.js"))


def test_no_block_uses_a_class_of_the_library_that_the_library_does_not_define():
    defined = _library_classes()
    assert {"pui-btn", "pui-input", "pui-list", "pui-checkbox"} <= defined, "the library's classes were read"
    missing = []
    for path in _block_sources():
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            for name in re.findall(r"(?<![\w-])(pui-[a-z0-9-]+)", line):
                if name not in defined:
                    missing.append(f"{path.name}:{number} {name}")
    assert missing == [], f"classes the library does not define draw nothing (a textarea is pui-input): {missing}"


def test_every_list_a_block_builds_says_its_list_style_and_only_the_boards_bulleted_lists_keep_a_disc():
    css = _blocks_css()
    styles: dict[str, str] = {}
    for line in css.splitlines():
        line = re.sub(r"^@media[^{]*\{\s*", "", line.strip())
        if " {" not in line:
            continue
        selector, body = line.split(" {", 1)
        style = re.search(r"(?:^|[ ;])list-style: ([a-z]+)", body)
        if not style:
            continue
        for part in selector.split(","):
            last = re.findall(r"\.(wb-blk-[\w-]+)", part.strip().split(" ")[-1])
            if last and not re.search(r"[>:+~]", part.strip().split(" ")[-1]):
                styles[last[0]] = style.group(1)
    lists = []
    for path in sorted(BLOCKS.glob("*.js")):
        for match in re.finditer(r'h\("(ul|ol)", \{ class: ([^\n]*)', path.read_text(encoding="utf-8")):
            value = re.split(r', "aria-|, id:|, role:|" \}|` \}', match.group(2))[0]   # a literal, a template or a choice of two literals
            classes = re.findall(r"(?<![\w-])((?:wb-blk|pui)-[a-z0-9-]+)", value)
            lists.append((path.name, match.group(1), classes))
    assert len(lists) >= 35, "the blocks' lists were found"   # 39 since UB-08's profile reuses UB-09's builders (B-5)
    for name, tag, classes in lists:
        said = {c: styles[c] for c in classes if c in styles}
        assert said, f"{name}: a {tag} with {classes} sets no list-style: the library's pui-list keeps the browser's disc, on its own line above a flex row"
        for cls, value in said.items():
            assert (value == "disc") == (cls in BULLETED), f"{name}: {cls} is list-style {value}; the boards draw bullets only on {sorted(BULLETED)}"


def test_the_place_panels_lists_reset_their_bullets():
    assert rule(".wb-blk-pl-items, .wb-blk-pl-list, .wb-blk-pl-tasks, .wb-blk-pl-files, .wb-blk-pl-rems") == {"margin": "0", "padding": "0", "list-style": "none"}


def test_no_stylesheet_of_the_page_relies_on_a_data_image():
    sheets = sorted((INTERFACE / "css").glob("*.css")) + [INTERFACE / "scene.css"] + sorted(DEMO.glob("*.css"))
    for path in sheets:
        assert "data:" not in strip_comments(path.read_text(encoding="utf-8")), f"{path.name}: a data: image is refused by the page's policy (img-src 'self' blob:)"
    for path in _block_sources():
        assert not re.search(r"""["'`(]data:""", path.read_text(encoding="utf-8")), f"{path.name}: a data: URL is refused by the page's policy"


def test_every_data_image_of_the_library_is_drawn_from_a_file_of_the_page():
    found = {}
    for path in VENDOR.rglob("*.css"):
        text = path.read_text(encoding="utf-8")
        for match in re.finditer(r"data:", text):
            start = text.rfind("{", 0, match.start())
            selector = re.split(r"[{}]", text[:start])[-1].strip()
            found[selector] = path.name
    assert set(found) == set(DATA_IMAGE_OVERRIDES), f"the library's data: images changed: {found}; draw each from a file of icons/ in base.css"
    base = (INTERFACE / "css" / "base.css").read_text(encoding="utf-8").splitlines()
    for override in DATA_IMAGE_OVERRIDES.values():
        assert override in base, override
        for name in re.findall(r'url\("\.\./icons/([a-z0-9-]+)\.svg"\)', override):
            assert (INTERFACE / "icons" / f"{name}.svg").is_file(), name


def test_the_tick_is_the_librarys_own_mark_on_the_icons_grid():
    text = (INTERFACE / "icons" / "check-mark.svg").read_text(encoding="utf-8")
    assert text == (
        '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" color="#fff" stroke="currentColor" stroke-width="3.6" '
        'stroke-linecap="round" stroke-linejoin="round"><path d="m7.2 12 3.6 3.6 7.2-7.2"/></svg>\n'
    ), "the library's path m6 10 3 3 6-6, stroke 3, on a 20 grid, times 1.2; white, the library's colour, since a background image reads no token"


def test_a_block_keeps_the_librarys_base_size_at_every_width():
    assert rule(".wb-blk")["--pui-font-size"] == "0.875rem", "the scale's Control is 14 / 1.25: the phone rule's 1 rem stops at a block"
    base = (INTERFACE / "css" / "base.css").read_text(encoding="utf-8")
    assert ":root { --pui-font-size: 1rem; }" in base and ".pui-input, .wb-field-input, .wb-select, .wb-file, input, textarea, select { font-size: 16px; }" in base, \
        "a field of a block still takes 16 px under 900 px from base.css's own rule, which stops a phone's zoom"
    for line in _blocks_css().splitlines():
        if re.search(r"textarea|text\b", line.split(" {", 1)[0]) and " {" in line:
            assert "font: inherit" not in line.split(" {", 1)[1], f"a field's `font: inherit` takes its size from the parent, past the 16 px of a phone: {line}"


def test_the_phone_cells_of_the_gallery_are_the_boards_frame_width():
    css = strip_comments((DEMO / "gallery.css").read_text(encoding="utf-8"))
    assert ".wb-gal-pgrid > .wb-gal-cell { width: 390px; max-width: 100%; }" in css
    assert ".wb-gal-pgrid > .wb-gal-cell:has(> .wb-blk > .wb-gal-pframe.is-land) { width: 800px; }" in css
    assert ".wb-gal-pframe { position: relative;" in css, "a phone frame is the containing block of the bar, the list and the sheet inside it"
    for line in css.splitlines():
        if ".wb-gal-cell" in line.split(" {", 1)[0]:
            assert "min-content" not in line, f"a cell's one track is minmax(0, 1fr), so its min-content width is 0: {line}"
