"""Tests of the "Pair a phone" dialog's model and mount (package C-9 of the new interface, and MOCK): `interface/js/app/models/pair.js` and
`interface/js/app/mount/pair.js`, SCREEN-22 and FLOW-29.

Each opening of the dialog asks the service for a one-time code (`POST /pair-code`, G-38, `api.pairCode`, answered by its mock until the service has
it) and reads the phone page's check code and address (`GET /phone-access`, G-38), once each, and draws the code with its state; a service that lacks
the route (404 with no sentence of its own) draws the one sentence of a missing read (the plan's answer Q-1) with no code and no command, never an
invented one (D-4). It is offered on the loopback page only, never on the LAN page. The mount runs under Node over the blocks' fake document, in a frame
built as a base builds it (the prelude of `test_interface_app_settings.py`): opened, the dialog stands in the frame's overlay; Close and Escape close it,
give the focus back to the bar's Settings button and draw the page again; an Escape inside it is marked handled so that the shell closes nothing more.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_pair.py
"""
from __future__ import annotations

import json

from test_interface_app_settings import PID, mount_prelude, node
from test_interface_mocks import LIVE
from test_interface_blocks import needs_node

SENTENCE = "This needs a newer openhora service."

# The page's client with its mocks on (this suite turns them off for its other tests).
MOCKED = r"""
delete process.env.OPENHORA_MOCKS;
const { setToken } = await import("@JS@/token.js");
setToken("t".repeat(64));
const realApi = await import("@JS@/api.js");
const { MOCKS, WORLD, CHECKED } = await import("@JS@/mocks/index.js");
for (const n of @LIVE@) MOCKS[n] = n === "versions" ? CHECKED : WORLD;
const counted = new Proxy(realApi, { get: (target, name) => (...args) => { calls.push(["api", String(name)]); return target[name](...args); } });
const { waitFor } = await import("@FAKE@");
""".replace("@LIVE@", json.dumps(sorted(LIVE)))


@needs_node
def test_the_dialog_draws_the_code_the_service_made_or_the_sentence_of_a_missing_read(tmp_path):
    out = node(tmp_path, r"""
import { NEEDS_NEWER, NOT_ON_LAN, offered, pairOf } from "@JS@/app/models/pair.js";
const now = Date.parse("2026-10-11T12:00:00Z");
const made = { code: "7KQ2MX", made_at: "2026-10-11T12:00:00Z", expires_at: "2026-10-11T12:05:00Z", tries_left: 5, state: "live" };
const access = { lan: true, address: "addr:8766", check_code: "K7Q2", code: { state: "live", expires_at: made.expires_at, tries_left: 5 }, start_line: null };
console.log(JSON.stringify({ sentence: NEEDS_NEWER, loading: pairOf(),
  live: pairOf({ made, access, now }), later: pairOf({ made, access: { ...access, code: null }, now: now + 7 * 60000 }),
  voided: pairOf({ made, access: { ...access, code: { ...access.code, state: "void" } }, now }),
  missing: pairOf({ error: { status: 404, word: "not_found", message: "" } }), refused: pairOf({ error: { status: 409, word: "refused", message: "Pairing is off." } }),
  noLan: pairOf({ made, access: { ...access, lan: false, address: null, check_code: null, start_line: { label: "Start", command: "openhora serve --lan" } }, now }),
  notLan: NOT_ON_LAN, bad: pairOf({ made: {}, access, now }),
  offered: ["127.0.0.1:8765", "localhost:8765", "[::1]:8765", "", "192.168.1.20:8765"].map(offered) }));
""")
    assert out["sentence"] == SENTENCE and out["loading"] == {}, "nothing answered yet: the dialog's loading line"
    assert out["live"] == {"code": {"state": "live", "code": "7KQ2MX", "check": "K7Q2", "address": "addr:8766", "qr": None, "minutes": 5}}, \
        "the code the service made, its check code and address; no QR, since the page ships no encoder"
    assert out["later"]["code"]["state"] == "expired" and out["later"]["code"]["minutes"] == 2
    assert out["voided"]["code"]["state"] == "cancelled", "the service's void (five wrong tries) is the dialog's cancelled"
    assert out["missing"] == {"refusal": {"sentence": SENTENCE}}, "an older service's 404: no code and no command (Q-1)"
    assert out["refused"] == {"refusal": {"sentence": "Pairing is off."}}, "any other refusal: the service's own sentence"
    assert out["noLan"] == {"refusal": {"sentence": out["notLan"], "command": "openhora serve --lan"}}
    assert out["bad"]["refusal"]["sentence"] == "The service's answer could not be read."
    assert out["offered"] == [True, True, True, True, False], "never on the LAN page"


@needs_node
def test_opened_the_dialog_asks_one_code_and_draws_it_from_the_mocks(tmp_path):
    out = node(tmp_path, mount_prelude(f"#/p/{PID}") + MOCKED + r"""
draw({ api: counted });
parts.pair.update(ctxOf({ api: counted }));
pairPart.openPair();
const loading = walk(frame.overlay).some((n) => n.cls().includes("wb-blk-loading"));
const codeBig = () => walk(frame.overlay).find((n) => n.cls().includes("wb-blk-code-big"));
await waitFor(() => codeBig() && apiCalls().length === 2, () => [apiCalls(), frame.overlay.textContent]);      // the mocks hash each project's settings first
for (let i = 0; i < 5; i += 1) await new Promise((r) => setTimeout(r, 10));       // and a few turns more, so that a late third call is seen
parts.pair.update(ctxOf({ api: counted }));
const big = codeBig();
const mid = walk(frame.overlay).find((n) => n.cls().includes("wb-blk-code-mid"));
const addr = walk(frame.overlay).find((n) => n.cls().includes("wb-blk-pair-addr"));
console.log(JSON.stringify({ loading, code: big ? big.textContent : null, check: mid ? mid.textContent : null, address: addr ? addr.textContent : null,
  text: frame.overlay.children[0].textContent, api: apiCalls(), qr: walk(frame.overlay).some((n) => n.cls().includes("wb-blk-qr")) }));
""")
    assert out["loading"] is True, "the loading line while the code is made"
    assert out["code"] and len(out["code"]) == 6 and out["check"] == "K7Q2M9" and out["address"].endswith("192.168.1.20:8766")
    assert "expires in 5 min" in out["text"] and SENTENCE not in out["text"]
    assert out["api"] == [["api", "pairCode"], ["api", "phoneAccess"]], "one code and one read of the access per opening"
    assert out["qr"] is False


@needs_node
def test_with_an_older_service_the_dialog_draws_the_sentence_and_close_gives_the_focus_back_to_settings(tmp_path):
    out = node(tmp_path, mount_prelude(f"#/p/{PID}") + r"""
const lacking = { pairCode: () => { calls.push(["api", "pairCode"]); return Promise.reject(Object.assign(new Error(""), { status: 404, word: "not_found", message: "" })); },
  phoneAccess: () => { calls.push(["api", "phoneAccess"]); return Promise.resolve({}); } };
const early = pairPart.openPair();                 // before the first draw there is no frame to stand in
draw({ api: lacking });
const opened = pairPart.openPair();
for (let i = 0; i < 5; i += 1) await new Promise((r) => setTimeout(r, 0));
const stage = frame.overlay.children[0];
const look = { layers: parts.pair.layers(), text: stage ? stage.textContent : "", code: walk(frame.overlay).some((n) => n.cls().includes("wb-blk-code-big")),
  copy: walk(frame.overlay).some((n) => n.tagName === "BUTTON" && n.textContent.includes("Copy")) };
const inside = fire(frame.el, "keydown", keyEvent(walk(frame.overlay).find((n) => n.tagName === "BUTTON")));
const outside = fire(frame.el, "keydown", keyEvent(frame.world));
draw({ api: lacking });                            // a draw of the page keeps the dialog where it stands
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
    assert out["api"] == [["api", "pairCode"]], "the code refused: no read of the access"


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
    assert out["go"] == [["go", f"#/p/{PID}/guide"]]
    assert [c[1] for c in out["api"]].count("pairCode") == 2 and {c[1] for c in out["api"]} <= {"pairCode", "phoneAccess"}, "each opening asks one code"
