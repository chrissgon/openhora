"""Tests of OH-3: the mark in the page. The brand module runs under Node with a fake document, so what it builds is checked: an image of the
mark file with the alt text, at the size it is asked for. The old page's top bar and token prompt that placed it (frame/header.js,
views/token-prompt.js) are deleted with the old page (X-1); the new page's entry gate gets the mark from the brand module through its mount
(js/app/mount/entry.js), and the screen's own tests check where it stands.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_brand.py
"""
from __future__ import annotations

import re

from interface_kit import INTERFACE, needs_node, run_plates_node as run_node

BRAND = r"""
import { FakeNode, find, all } from "@FAKE@";
import { markImage } from "@JS@/brand.js";

const out = {};
const small = markImage(20);
out.small = { tag: small.tagName, src: small.attrs.src, alt: small.attrs.alt, width: small.attrs.width, height: small.attrs.height, cls: small.attrs.class, style: small.attrs.style || null };
const big = markImage(48);
out.big = { width: big.attrs.width, height: big.attrs.height, alt: big.attrs.alt };
const quiet = markImage(24, "");
out.quiet = { alt: quiet.attrs.alt, width: quiet.attrs.width, src: quiet.attrs.src };
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_mark_is_an_img_of_the_file_with_its_alt_text_at_the_size_asked(tmp_path):
    got = run_node(tmp_path, BRAND)
    assert got["small"] == {"tag": "IMG", "src": "./brand/openhora-mark.svg", "alt": "openhora", "width": "20", "height": "20", "cls": "wb-mark", "style": None}, \
        "an img of the mark file, same origin, sized by attributes and a class, with no style attribute"
    assert (got["big"]["width"], got["big"]["height"], got["big"]["alt"]) == ("48", "48", "openhora"), "the default alt is the product's name"
    assert got["quiet"] == {"alt": "", "width": "24", "src": "./brand/openhora-mark.svg"}, "a decorative mark beside the name has an empty alt"


def test_the_entry_gate_takes_the_mark_from_the_brand_module_as_a_decorative_image():
    entry = (INTERFACE / "js" / "app" / "mount" / "entry.js").read_text(encoding="utf-8")
    assert 'import { markImage } from "../../brand.js";' in entry
    assert re.search(r'markImage\(size, ""\)', entry), "the gate names the product beside the mark, so the image has an empty alt"
