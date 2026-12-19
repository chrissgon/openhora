"""Tests of the "Pair a phone" dialog's model and mount (package C-9 of the new interface): `interface/js/app/models/pair.js` and
`interface/js/app/mount/pair.js`, SCREEN-22 and FLOW-29 up to gap G-38.

The service makes no pairing code yet (`POST /pair-code`, G-38), so the dialog draws the one sentence of a missing read (the plan's answer Q-1) with no
code and no command, never an invented one (D-4); it is offered on the loopback page only, never on the LAN page. The mount runs under Node over the
blocks' fake document, in a frame built as a base builds it (the prelude of `test_interface_app_settings.py`): opened, the dialog stands in the frame's
overlay; Close and Escape close it, give the focus back to the bar's Settings button and draw the page again; an Escape inside it is marked handled so
that the shell closes nothing more with it. It calls nothing of the service.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_pair.py
"""
from __future__ import annotations

from test_interface_app_settings import PID, mount_prelude, node
from test_interface_blocks import needs_node

SENTENCE = "This needs a newer openhora service."


@needs_node
def test_the_dialog_draws_the_sentence_of_a_missing_read_and_is_offered_on_the_loopback_page_only(tmp_path):
    out = node(tmp_path, r"""
import { NEEDS_NEWER, offered, pairOf } from "@JS@/app/models/pair.js";
console.log(JSON.stringify({ sentence: NEEDS_NEWER, model: pairOf(), offered: ["127.0.0.1:8765", "localhost:8765", "[::1]:8765", "", "192.168.1.20:8765"].map(offered) }));
""")
    assert out["sentence"] == SENTENCE
    assert out["model"] == {"refusal": {"sentence": SENTENCE}}, "no code and no command until the service makes codes (G-38)"
    assert out["offered"] == [True, True, True, True, False], "never on the LAN page"


@needs_node
def test_opened_the_dialog_stands_in_the_frame_and_close_gives_the_focus_back_to_settings(tmp_path):
    out = node(tmp_path, mount_prelude(f"#/p/{PID}") + r"""
const early = pairPart.openPair();                 // before the first draw there is no frame to stand in
draw();
const opened = pairPart.openPair();
const stage = frame.overlay.children[0];
const look = { layers: parts.pair.layers(), text: stage ? stage.textContent : "", code: walk(frame.overlay).some((n) => n.cls().includes("wb-blk-code-big")),
  copy: walk(frame.overlay).some((n) => n.tagName === "BUTTON" && n.textContent.includes("Copy")) };
const inside = fire(frame.el, "keydown", keyEvent(walk(frame.overlay).find((n) => n.tagName === "BUTTON")));
const outside = fire(frame.el, "keydown", keyEvent(frame.world));
draw();                                            // a draw of the page keeps the dialog where it stands
const kept = frame.overlay.children[0] === stage;
const close = walk(frame.overlay).find((n) => n.tagName === "BUTTON" && n.textContent === "Close");
close.click();
console.log(JSON.stringify({ early, opened, look, inside: inside.defaultPrevented, outside: outside.defaultPrevented, kept, after: parts.pair.layers(),
  overlay: frame.overlay.children.length, focused: document.activeElement === button(), go: calls.filter((c) => c[0] === "go"), api: apiCalls() }));
""")
    assert out["early"] is False and out["opened"] is True
    assert out["look"]["layers"] == [{"kind": "dialog"}] and "Pair a phone" in out["look"]["text"] and SENTENCE in out["look"]["text"]
    assert out["look"]["code"] is False and out["look"]["copy"] is False, "no invented code, and no command to copy (Q-1)"
    assert out["inside"] is True and out["outside"] is False, "an Escape inside the dialog is the dialog's: the shell closes nothing more with it"
    assert out["kept"] is True
    assert out["after"] == [] and out["overlay"] == 0 and out["focused"] is True, "Close takes the dialog away and gives the focus back to Settings"
    assert out["go"] == [["go", f"#/p/{PID}"]], "the page is drawn again on the same route, so that what the dialog covered gets its place back"
    assert out["api"] == []


@needs_node
def test_escape_from_the_shell_closes_the_dialog_and_dispose_takes_it_away(tmp_path):
    out = node(tmp_path, mount_prelude(f"#/p/{PID}/guide", layout="phone") + r"""
draw();
pairPart.openPair();
const opened = { layers: parts.pair.layers(), overlay: frame.overlay.children.length };
const other = parts.pair.escape({ step: "dialog", kind: "popover" });
const mine = parts.pair.escape({ step: "dialog", kind: "dialog" });
const after = { layers: parts.pair.layers(), overlay: frame.overlay.children.length, focused: document.activeElement === button() };
pairPart.openPair();
parts.pair.dispose();
console.log(JSON.stringify({ opened, other, mine, after, disposed: frame.overlay.children.length, again: pairPart.openPair(),
  go: calls.filter((c) => c[0] === "go"), api: apiCalls() }));
""")
    assert out["opened"] == {"layers": [{"kind": "dialog"}], "overlay": 1}, "on the phone too, in the frame's overlay"
    assert out["other"] is False and out["mine"] is True
    assert out["after"] == {"layers": [], "overlay": 0, "focused": True}
    assert out["disposed"] == 0 and out["again"] is False, "a part taken away leaves nothing in the frame and opens nothing"
    assert out["go"] == [["go", f"#/p/{PID}/guide"]] and out["api"] == []
