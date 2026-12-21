"""Tests of SCREEN-27, the demo copy frame (interface/js/screens/demo_copy_frame.js, its demo interface/demo/screen-demo_copy_frame.js and its section of
interface/css/screens.css): the ribbon (UB-20) first, then the building view's chrome in the height it leaves, on a computer (s27-c) and on the phone
(s27-p), while the autopilot plays; Next step only under reduced motion; the ribbon's buttons call their handlers; the demo draws both registered frames
with the boards' captions. Offline: Node and the shared fake document, and the stylesheet's text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_screens_demo_copy_frame.py
"""
from __future__ import annotations

import re

from test_interface_blocks import INTERFACE, needs_node, run_node
from test_interface_screens import DEMO

CSS = INTERFACE / "css" / "screens.css"
HEADING = "/* --- SCREEN-27 Demo copy frame --- */"


def node(tmp_path, body: str) -> dict:
    return run_node(tmp_path, body.replace("@DEMO@", DEMO.as_uri()))


SCREEN = r"""
import "@FAKE@";
import { createScreen } from "@JS@/screens/demo_copy_frame.js";
import { CHROME, agentLook, dressDesk, dressPhone } from "@DEMO@/screens-data.js";
import { RIBBON_WORDS } from "@DEMO@/screen-demo_copy_frame.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const calls = [];
const handlers = { ribbon: { onNextStep: () => calls.push("next"), onStartOver: () => calls.push("start") }, controls: { onFit: () => calls.push("fit") } };
const texts = (el) => Array.from(el.querySelectorAll("button")).map((b) => b.textContent);
const desk = createScreen({ layout: "desk", backdrop, words: RIBBON_WORDS, handlers, agentLook });
desk.set({ reduced: false });
dressDesk(desk.frame);
const ribboned = desk.el.children[0];
const deskOrder = ribboned.children.map((c) => c.attrs.class);
const ribbon = { role: desk.ribbon.el.attrs.role, label: desk.ribbon.el.attrs["aria-label"], text: desk.ribbon.el.textContent, buttons: texts(desk.ribbon.el) };
const page = ribboned.children[1].children[0];
const deskPage = { cls: page.attrs.class, frame: page.children[0] === desk.frame.el, frameCls: desk.frame.el.attrs.class };
desk.ribbon.startOver.click();
desk.set({ reduced: true });
const reduced = texts(desk.ribbon.el);
desk.ribbon.next.click();
desk.set({ reduced: false });
const back = texts(desk.ribbon.el);
Array.from(desk.frame.controls.el.querySelectorAll("button")).find((b) => b.getAttribute("aria-label") === "Fit the world").click();   // the fake document splits a selector at its spaces
const phone = createScreen({ layout: "phone", backdrop, words: RIBBON_WORDS, handlers, agentLook });
phone.set({ reduced: false });
dressPhone(phone.frame, { toasts: { ...CHROME.toasts, items: [] } });
const pribboned = phone.el.children[0];
phone.set({ reduced: true });
const preduced = texts(phone.ribbon.el);
console.log(JSON.stringify({
  root: desk.el.attrs.class, deskOrder, ribbon, deskPage, reduced, back, calls,
  world: desk.frame.world.children[0].attrs.class,
  top: desk.frame.top.el.textContent.includes("Northwind site"), follow: desk.frame.follow.el.textContent.includes("Add the pricing page"),
  list: desk.frame.list.el.textContent.includes("Back to the city"), rail: desk.frame.rail.el.classList.contains("is-placed"),
  toasts: desk.frame.toasts.el.children.length, feed: desk.frame.panel.el.textContent.includes("writing site/pricing.html"),
  overlay: desk.frame.overlay.hidden,
  proot: phone.el.attrs.class, pframe: pribboned.attrs.class, pribbon: pribboned.children[0] === phone.ribbon.el,
  ppage: pribboned.children[1].children[0].children[0] === phone.frame.el, pworld: phone.frame.shell.el.querySelector(".ground").attrs.class,
  prow: phone.frame.rail.rail.classList.contains("is-row"), pfollow: phone.frame.follow.el.textContent.includes("Add the pricing page"),
  pfeed: phone.frame.panel.el.textContent.includes("writing site/pricing.html"), plist: phone.frame.shell.el.textContent.includes("Back to the city"),
  preduced,
}));
"""


@needs_node
def test_the_ribbon_stands_first_and_the_building_view_under_it(tmp_path):
    out = node(tmp_path, SCREEN)
    assert out["root"] == "wb-scr-27-root"
    assert len(out["deskOrder"]) == 2 and "dm-ribbon" in out["deskOrder"][0] and "dm-page" in out["deskOrder"][1], "the ribbon first, so Tab reaches it first"
    assert out["ribbon"] == {"role": "note", "label": "This is a demo with fictional data", "text": "Demo · fictional dataStart over", "buttons": ["Start over"]}
    assert out["deskPage"] == {"cls": "wb-scr-27-page", "frame": True, "frameCls": "wb-scr-desk has-follow has-panel"}, "the computer frame, feed closed"
    assert out["world"] == "ground is-desk", "the world is the caller's backdrop"
    assert out["top"] and out["follow"] and out["list"] and out["rail"] and out["feed"], "the building view's whole chrome, as s27-c draws it"
    assert out["toasts"] == 1 and out["overlay"] is True, "Bruno's toast, and nothing opened over the building while the autopilot plays"


@needs_node
def test_next_step_shows_only_under_reduced_motion_and_the_buttons_call_their_handlers(tmp_path):
    out = node(tmp_path, SCREEN)
    assert out["reduced"] == ["Next step", "Start over"], "Next step stands between the badge and Start over"
    assert out["back"] == ["Start over"]
    assert out["calls"] == ["start", "next", "fit"], "Start over, Next step and the frame's own controls reach the caller"
    assert out["preduced"] == ["Next step", "Start over"]


@needs_node
def test_on_the_phone_the_ribbon_stands_above_the_phone_shell(tmp_path):
    out = node(tmp_path, SCREEN)
    assert out["proot"] == "wb-scr-27-root is-phone"
    assert "is-phone" in out["pframe"] and out["pribbon"] and out["ppage"], "the phone's ribbon frame: the strip, then the phone frame"
    assert out["pworld"] == "ground is-phone" and out["prow"] and out["pfollow"] and out["pfeed"]
    assert not out["plist"], "the list is not open on the phone while the autopilot plays"


DEMO_FRAMES = r"""
import "@FAKE@";
import { frames } from "@DEMO@/screen-demo_copy_frame.js";
const backdrop = (layout) => { const n = document.createElement("div"); n.setAttribute("class", `ground is-${layout}`); return n; };
const drawn = frames({ backdrop });
const read = (id) => ({ caption: drawn[id].caption, root: drawn[id].el.attrs.class, text: drawn[id].el.textContent });
console.log(JSON.stringify({ ids: Object.keys(drawn), c: read("s27-c"), p: read("s27-p"),
  pToasts: drawn["s27-p"].el.querySelectorAll(".wb-scr-ptoasts").length }));
"""


@needs_node
def test_the_demo_draws_both_frames_with_the_boards_captions(tmp_path):
    out = node(tmp_path, DEMO_FRAMES)
    assert out["ids"] == ["s27-c", "s27-p"]
    assert out["c"]["caption"] == "1440 px, autopilot playing" and out["p"]["caption"] == "390 px, autopilot playing"
    assert out["c"]["root"] == "wb-scr-27-root" and out["p"]["root"] == "wb-scr-27-root is-phone"
    for key in ("c", "p"):
        text = out[key]["text"]
        assert text.startswith("Demo · fictional dataStart over"), "the ribbon leads, with no Next step while motion is not reduced"
        assert "Next step" not in text and "Northwind site" in text and "Add the pricing page" in text and "writing site/pricing.html" in text
    assert "needs you" in out["c"]["text"] and "needs you" not in out["p"]["text"], "Bruno's toast on a computer; the phone board draws none"
    assert "Back to the city" in out["c"]["text"] and "Back to the city" not in out["p"]["text"], "the full list on a computer, closed on the phone"


def test_the_section_is_one_line_rules_in_its_namespace_with_tokens_only():
    text = CSS.read_text(encoding="utf-8")
    body = text.split(HEADING + "\n", 1)[1].split("\n/* --- ", 1)[0]
    rules = [line for line in body.splitlines() if line.strip()]
    assert rules and body.endswith("\n\n")
    for line in rules:
        assert re.fullmatch(r"[^{}]+ \{ [^{}]* \}", line), line
        for selector in line.split(" {", 1)[0].split(","):
            assert ".wb-scr-27-" in selector, selector
        assert not re.search(r"#[0-9A-Fa-f]{3,8}\b|\brgba?\(|\bhsla?\(|\.wb-blk", line), line
    assert ".wb-scr-27-page > .wb-scr-desk { --wb-scr-h: calc(var(--wb-scr-27-h) - 44px); }" in rules, "the page under the 44 px ribbon is that much shorter"


def test_the_screen_names_no_block_class_and_reaches_no_service():
    text = (INTERFACE / "js" / "screens" / "demo_copy_frame.js").read_text(encoding="utf-8")
    assert text.startswith("// @ts-check")
    for word in ("wb-blk", "fetch(", "api.js", "transport.js", "token.js", "localStorage", "matchMedia"):
        assert word not in text, word
