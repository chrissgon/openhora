"""Tests of the demo copy frame block (UB-20): the ribbon "Demo · fictional data" with Start over, and Next step only under reduced motion; the frame
that puts the strip first in the page's flow; the failure note of the demo's two errors; their rules; and the block's section of the gallery. Offline:
Node and the shared fake document, and the stylesheet's text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_blocks_demo_frame.py
"""
from __future__ import annotations

import re

from test_interface_blocks import BLOCKS, CSS, EXPECTED_STATES, INTERFACE, declarations, needs_node, rule, run_node, strip_comments

DEMO = INTERFACE / "demo"

# Every rule of the UB-20 section, in order: (selector, declarations). The canvas's rules they stand for: openhora-bridge.css 1599-1601 (the ribbon),
# 1605-1609 (the strip, then the page in the height it leaves) and 2589 (the phone's badge at 13.7 px).
RULES = [
    (".wb-blk-dm-frame", "box-sizing: border-box; display: flex; flex-direction: column; height: 100%; min-height: 0;"),
    (".wb-blk-dm-page", "position: relative; flex: 1 1 auto; min-height: 0;"),
    (".wb-blk-dm-ribbon", "box-sizing: border-box; flex: none; display: flex; align-items: center; justify-content: center; gap: 8px; width: 100%; height: 44px; padding: 0 8px; background-color: var(--wb-raised); border-bottom: var(--pui-border-width) solid var(--pui-border); color: var(--pui-text); font-size: 13px; line-height: 1.5;"),
    (".wb-blk-dm-ribbon > .pui-badge", "flex: none; white-space: nowrap;"),
    (".wb-blk-dm-ribbon > .pui-btn", "flex: none; box-sizing: border-box; height: var(--wb-control-h); padding: 0 12px; white-space: nowrap;"),
    (".wb-blk-dm-frame.is-phone > .wb-blk-dm-ribbon > .pui-badge", "font-size: 13.7px;"),
]

# The boards' words, verbatim.
LABEL = "This is a demo with fictional data"
BADGE = "Demo · fictional data"
NOT_IN_DEMO = "Handing a file to a task is not part of the demo: nothing runs here, and nothing leaves this page."
LONGEST = "Going ahead on a task that waits for another request is not part of the demo: nothing runs here, and nothing leaves this page."
OUT_OF_DATE = "This card is out of date. Nothing was sent; it was loaded again."

STATES = [s for s in EXPECTED_STATES if s.startswith("ub-20/")]


def ub20_section() -> str:
    css = CSS.read_text(encoding="utf-8")
    start = css.index("/* --- UB-20 demo copy frame --- */")
    rest = css[start + 1:]
    end = rest.find("/* --- UB-")
    return css[start:] if end < 0 else css[start:start + 1 + end]


# --- the rules -----------------------------------------------------------------------------------------------------------------


def test_the_demo_frame_rules():
    section = strip_comments(ub20_section())
    lines = [ln for ln in section.splitlines() if ln.strip()]
    assert [ln.split(" {", 1)[0] for ln in lines] == [s for s, _ in RULES], "the section holds exactly the rules of the table, in order"
    for selector, text in RULES:
        assert rule(selector) == declarations(text), selector
    # the strip is 44 px: the library's 36 px controls and 4 px above and below, so the 2 px ring at 2 px off stays inside it
    assert rule(".wb-blk-dm-ribbon")["height"] == "44px" and rule(".wb-blk-dm-ribbon > .pui-btn")["height"] == "var(--wb-control-h)"
    # nothing in the strip moves, it is in the page's flow (never fixed over the page), and it holds no literal colour or picture
    assert not re.search(r"animation|transition|position: (fixed|sticky|absolute)", section.split(".wb-blk-dm-ribbon", 1)[1])
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(|url\(", section)


def test_the_module_imports_only_the_dom_and_the_icons_names_no_demo_and_reads_no_media_query():
    text = (BLOCKS / "ribbon-frame.js").read_text(encoding="utf-8")
    assert text.startswith("// @ts-check")
    assert re.findall(r"""from\s+["']([^"']+)["']""", text) == ["../dom.js", "../frame/icons.js"]
    assert "innerHTML" not in text and "<svg" not in text
    assert "matchMedia" not in text and "location" not in text and "setTimeout" not in text, "the screen says whether motion is reduced; the block runs no autopilot"
    # the real page knows nothing of the demo (test_interface_demo.py): the module names it nowhere and takes the ribbon's words from its caller
    assert "demo" not in text.lower()


# --- the ribbon ----------------------------------------------------------------------------------------------------------------

RIBBON = r"""
import "@FAKE@";
import { createRibbon } from "@JS@/blocks/ribbon-frame.js";
import { RIBBON_WORDS } from "@DEMO@/gallery-demo_frame.js";
const calls = [];
const r = createRibbon({ words: RIBBON_WORDS, onNextStep: () => calls.push("next"), onStartOver: () => calls.push("start") });
const d = (n) => ({ tag: n.tagName, cls: n.attrs.class, type: n.attrs.type || null, text: n.textContent });
const kids = () => r.el.children.map(d);
const before = kids();
r.set({ reduced: false });
const plain = kids();
r.set({ reduced: true });
const reduced = kids();
r.set({ reduced: true });
const again = r.el.children.length;
for (const b of r.el.children) if (b.tagName === "BUTTON") b.click();
r.next.focus();
r.set({ reduced: false });
const back = kids();
const focusAfter = document.activeElement === r.startOver;
r.set({ reduced: true });
r.startOver.focus();
r.set({ reduced: false });
const stays = document.activeElement === r.startOver && r.startOver.dropped === undefined;
console.log(JSON.stringify({ root: { cls: r.el.attrs.class, role: r.el.attrs.role, label: r.el.attrs["aria-label"] }, before, plain, reduced, again, calls, back,
  focusAfter, stays, words: RIBBON_WORDS }));
"""


@needs_node
def test_the_ribbon_its_parts_and_next_step_only_under_reduced_motion(tmp_path):
    o = run_node(tmp_path, RIBBON.replace("@DEMO@", DEMO.as_uri()))
    assert o["root"] == {"cls": "wb-blk wb-blk-dm-ribbon", "role": "note", "label": LABEL}
    assert o["words"] == {"label": LABEL, "badge": BADGE, "next": "Next step", "startOver": "Start over"}
    badge = {"tag": "SPAN", "cls": "pui-badge pui-soft pui-warn", "type": None, "text": BADGE}
    button = lambda text: {"tag": "BUTTON", "cls": "pui-btn pui-outline pui-surface", "type": "button", "text": text}  # noqa: E731
    # playing and taken over look the same: the badge and Start over; it shows no step, state or timer
    assert o["before"] == o["plain"] == o["back"] == [badge, button("Start over")]
    # under reduced motion Next step stands between the badge and Start over, once
    assert o["reduced"] == [badge, button("Next step"), button("Start over")] and o["again"] == 3
    assert o["calls"] == ["next", "start"], "each button calls its handler, in the order pressed"
    # Next step leaving while it holds the focus hands it to Start over; a focus on Start over is never moved
    assert o["focusAfter"] is True and o["stays"] is True


FRAME = r"""
import "@FAKE@";
import { createRibbon, createRibbonFrame } from "@JS@/blocks/ribbon-frame.js";
const words = { label: "l", badge: "b", next: "n", startOver: "s" };
const none = () => {};
const page = document.createElement("div");
const computer = createRibbonFrame({ ribbon: createRibbon({ words, onNextStep: none, onStartOver: none }).el, page });
const phone = createRibbonFrame({ ribbon: createRibbon({ words, onNextStep: none, onStartOver: none }).el, phone: true });
const d = (f) => ({ cls: f.el.attrs.class, first: f.el.children[0].attrs.class, second: f.el.children[1].attrs.class, slot: f.el.children[1] === f.page,
  holds: f.page.children.length, n: f.el.children.length });
console.log(JSON.stringify({ computer: { ...d(computer), page: computer.page.children[0] === page }, phone: d(phone) }));
"""


@needs_node
def test_the_frame_puts_the_strip_first_in_the_page_flow(tmp_path):
    o = run_node(tmp_path, FRAME)
    # Tab reaches the strip first, before the top bar: it is the frame's first child, the page in the height it leaves second
    assert o["computer"] == {"cls": "wb-blk wb-blk-dm-frame", "first": "wb-blk wb-blk-dm-ribbon", "second": "wb-blk-dm-page", "slot": True, "holds": 1, "n": 2, "page": True}
    assert o["phone"] == {"cls": "wb-blk wb-blk-dm-frame is-phone", "first": "wb-blk wb-blk-dm-ribbon", "second": "wb-blk-dm-page", "slot": True, "holds": 0, "n": 2}


NOTE = r"""
import "@FAKE@";
import { failureNote } from "@JS@/blocks/ribbon-frame.js";
const n = failureNote("@SENTENCE@");
console.log(JSON.stringify({ cls: n.attrs.class, role: n.attrs.role, kids: n.children.map((c) => [c.tagName, c.attrs.class, c.attrs["aria-hidden"] || null, c.textContent]) }));
"""


@needs_node
def test_the_failure_note_is_the_soft_error_note_with_the_sentence_alone(tmp_path):
    for sentence in (NOT_IN_DEMO, OUT_OF_DATE):
        o = run_node(tmp_path, NOTE.replace("@SENTENCE@", sentence))
        assert o["cls"] == "wb-blk wb-blk-note pui-soft pui-error" and o["role"] == "alert"
        assert o["kids"] == [["SPAN", "wb-icon wb-icon-circle-alert wb-i16", "true", ""], ["SPAN", "wb-blk-note-text", None, sentence]]
    # the long sentence wraps whole in the note, never cut: the note's text may break anywhere and is never ellipsed
    assert rule(".wb-blk-note-text") == {"min-width": "0", "overflow-wrap": "anywhere"}


# --- the gallery ---------------------------------------------------------------------------------------------------------------

GALLERY = r"""
import "@FAKE@";
import { buildGallery } from "@DEMO@/gallery.js";
import { DEMO_FRAME_CAPTIONS, DEMO_FRAME_DATA } from "@DEMO@/gallery-demo_frame.js";
const main = document.createElement("main");
buildGallery(main, ["ub-20"]);
const section = main.querySelector("#ub-20");
const out = { title: section.children[0].textContent, captions: DEMO_FRAME_CAPTIONS, data: DEMO_FRAME_DATA, cells: {} };
for (const mode of ["wb-gal-dark", "wb-gal-light"]) {
  out.cells[mode] = section.querySelectorAll(`.${mode} .wb-gal-cell`).map((cell) => {
    const ribbon = cell.querySelector(".wb-blk-dm-ribbon");
    const frame = cell.querySelector(".wb-blk-dm-frame");
    const note = cell.querySelector(".wb-blk-note-text");
    const actions = cell.querySelector(".wb-blk-actions");
    const buttons = cell.querySelectorAll("button").map((b) => b.textContent);
    return {
      state: cell.attrs["data-state"], caption: cell.querySelector("figcaption").textContent,
      ribbon: ribbon ? ribbon.children.map((c) => c.textContent) : null,
      focus: ribbon ? ribbon.children.filter((b) => b.cls().includes("is-focus")).map((b) => b.textContent) : [],
      frame: frame ? { phone: frame.cls().includes("is-phone"), first: frame.children[0] === ribbon } : null,
      note: note ? note.textContent : null, actions: actions ? actions.children.map((b) => b.textContent) : null, buttons,
      text: cell.textContent,
    };
  });
}
console.log(JSON.stringify(out));
"""

ALONE = ["ub-20/ribbon", "ub-20/ribbon-reduced", "ub-20/ribbon-focus", "ub-20/phone-ribbon", "ub-20/phone-ribbon-reduced", "ub-20/phone-ribbon-focus"]
REDUCED = {"ub-20/ribbon-reduced", "ub-20/phone-ribbon-reduced", "ub-20/phone-ribbon-focus", "ub-20/reduced", "ub-20/phone-reduced"}
PHONE = {"ub-20/phone-playing", "ub-20/phone-taken-over", "ub-20/phone-reduced", "ub-20/error-write-phone", "ub-20/error-hash-phone"}
COMPUTER = {"ub-20/playing", "ub-20/taken-over", "ub-20/reduced", "ub-20/error-write-computer", "ub-20/error-hash-computer"}
WRITE = {"ub-20/error-write", "ub-20/error-write-computer", "ub-20/error-write-phone"}
HASH = {"ub-20/error-hash", "ub-20/error-hash-computer", "ub-20/error-hash-phone"}


@needs_node
def test_the_gallery_draws_every_state_of_the_boards(tmp_path):
    assert len(STATES) == 19 and STATES[0] == "ub-20/ribbon" and STATES[-1] == "ub-20/error-hash-phone"
    o = run_node(tmp_path, GALLERY.replace("@DEMO@", DEMO.as_uri()))
    assert o["title"] == "UB-20 · Demo copy frame"
    assert list(o["captions"]) == STATES
    assert o["data"]["notInDemo"] == NOT_IN_DEMO and o["data"]["longest"] == LONGEST and o["data"]["outOfDate"] == OUT_OF_DATE
    # the approve button keeps today's word (the maintainer's decision of 2026-12-17), the other words are the card's
    assert o["data"]["approve"] == "Approve this content" and o["data"]["reject"] == "Reject" and o["data"]["choose"] == "Choose a file"
    for mode in ("wb-gal-dark", "wb-gal-light"):
        cells = {c["state"]: c for c in o["cells"][mode]}
        assert list(cells) == STATES
        for state, c in cells.items():
            assert c["caption"] == o["captions"][state], state
            if state in ("ub-20/error-write", "ub-20/error-long", "ub-20/error-hash"):
                assert c["ribbon"] is None and c["frame"] is None, state
                continue
            parts = [BADGE, "Next step", "Start over"] if state in REDUCED else [BADGE, "Start over"]
            assert c["ribbon"] == parts, state
            if state in ALONE:
                assert c["frame"] is None, state
            else:
                assert c["frame"] == {"phone": state in PHONE, "first": True}, state
            # neither error shows a hash, and no state shows a step or a timer
            assert not re.search(r"[0-9a-f]{12,}|step \d+ of|\d+:\d\d", c["text"].replace(c["caption"], "")), state
        assert {s for s, c in cells.items() if c["frame"] and not c["frame"]["phone"]} == COMPUTER
        assert cells["ub-20/ribbon-focus"]["focus"] == ["Start over"] and cells["ub-20/phone-ribbon-focus"]["focus"] == ["Next step"]
        assert all(c["focus"] == [] for s, c in cells.items() if s not in ("ub-20/ribbon-focus", "ub-20/phone-ribbon-focus"))
        for state in WRITE:
            assert cells[state]["note"] == NOT_IN_DEMO and "Choose a file" in cells[state]["buttons"] and "To task #31. At most 26.2 MB." in cells[state]["text"], state
        assert cells["ub-20/error-long"]["note"] == LONGEST
        for state in HASH:
            assert cells[state]["note"] == OUT_OF_DATE and cells[state]["actions"] == ["Reject", "Approve this content"], state
        for state in ("ub-20/playing", "ub-20/reduced", "ub-20/phone-playing", "ub-20/phone-reduced"):
            assert cells[state]["note"] is None, state


def test_the_gallery_imports_the_section_with_one_line_and_one_call():
    gallery = (DEMO / "gallery.js").read_text(encoding="utf-8")
    assert gallery.count("gallery-demo_frame.js") == 1 and gallery.count("UB20") == 2
    assert 'import { UB20 } from "./gallery-demo_frame.js";' in gallery and "  UB20,\n" in gallery


def test_the_gallery_section_is_fictional():
    text = (DEMO / "gallery-demo_frame.js").read_text(encoding="utf-8")
    assert "https://" not in text and "http://" not in text and "@" not in text
    assert not re.findall(r"\b(?:[a-z0-9-]+\.)+(?:com|org|net|io|dev|app|ai|co|example|test)\b", text)
    # the only people are the demo's fictional agents
    assert set(re.findall(r"\b([A-Z][a-z]+)(?:’s|'s)\b", text)) <= {"Ada", "Bruno"}
    assert set(re.findall(r"Northwind \w+", text)) <= {"Northwind site"}
