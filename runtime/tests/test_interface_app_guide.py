"""Tests of the setup guide's model and mount (package C-9 of the new interface): `interface/js/app/models/guide.js` and
`interface/js/app/mount/guide.js`, SCREEN-24 and FLOW-31 up to gap G-7.

The project's setup read (`GET /projects/{p}/setup`) is not in the service yet (G-7), so the guide registers no read and draws its block's error state,
Try again and no tab, never parts of its own (onboarding EDGE-6; the plan's D-4); a part's link opens the panel onboarding REQ-36 names. The mount runs
under Node over the blocks' fake document, in a frame built as a base builds it (the prelude of `test_interface_app_settings.py`): the guide stands in
the drawer's place on a computer and in the bottom sheet on the phone; Try again asks the page's reads again; Close, Escape in it and the sheet going down
close the route to the building, once; a draw that changes nothing leaves its nodes alone; the route's end takes it away. It calls nothing of the
service. The agents and the project id are read from the demo fixtures.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_guide.py
"""
from __future__ import annotations

import json

from test_interface_app_settings import AGENTS, PID, mount_prelude, node
from test_interface_blocks import needs_node

NAMES = [a["name"] for a in AGENTS["agents"]]


@needs_node
def test_the_guide_draws_its_error_state_until_the_setup_read_lands_and_links_open_their_panels(tmp_path):
    out = node(tmp_path, r"""
import { guideOf, linkHash, LINKS } from "@JS@/app/models/guide.js";
const PID = """ + json.dumps(PID) + r""";
const NAMES = """ + json.dumps(NAMES) + r""";
const agents = NAMES.map((name, i) => ({ name, hasProfile: i !== 1 }));
console.log(JSON.stringify({
  missing: guideOf(null), at: guideOf(null, "sources"), loading: guideOf({ value: null, error: null, loaded: false }),
  failed: guideOf({ value: null, error: { status: 404, word: "not_found", message: "", next: null }, loaded: true }),
  links: LINKS, sources: linkHash(PID, "sources"), phone: linkHash(PID, "phone-pairing"), integrations: linkHash(PID, "integrations"),
  profiles: linkHash(PID, "profiles", agents), allHave: linkHash(PID, "profiles", NAMES.map((name) => ({ name, hasProfile: true }))),
  noAgent: linkHash(PID, "profiles", []), channels: linkHash(PID, "channels"), unknown: linkHash(PID, "agent-chains"), badProject: linkHash("nope", "sources"),
}));
""")
    assert out["missing"] == {"state": "error", "at": None} and out["at"] == {"state": "error", "at": "sources"}, \
        "no setup read in the service (G-7): the guide's error state, never parts of its own"
    assert out["loading"]["state"] == "loading" and out["failed"]["state"] == "error"
    assert out["links"] == ["profiles", "sources", "phone-pairing", "integrations"]
    assert out["sources"] == f"#/p/{PID}/object/archive/sources", "the sources' link opens the Archive's panel (REQ-36)"
    assert out["phone"] == out["integrations"] == f"#/p/{PID}/control/connections", "the Phones section and the integrations, on Connections"
    assert out["profiles"] == f"#/p/{PID}/agent/{NAMES[1]}", "the profiles' link opens the first agent with no profile"
    assert out["allHave"] == f"#/p/{PID}/agent/{NAMES[0]}" and out["noAgent"] is None
    assert out["channels"] is None and out["unknown"] is None and out["badProject"] is None


@needs_node
def test_on_a_computer_the_guide_stands_in_the_drawer_with_try_again_and_closes_once(tmp_path):
    out = node(tmp_path, mount_prelude(f"#/p/{PID}/guide") + r"""
draw();
const guide = guidePart.mount(ctxOf());
guide.update(ctxOf());
const el = frame.overlay.children[0];
const look = { place: frame.overlay.attrs.class, label: el.attrs["aria-label"], text: el.textContent, tabs: walk(el).filter((n) => n.attrs.role === "tab").length,
  tours: walk(el).filter((n) => n.cls().includes("wb-blk-gd-tour")).length };
const retry = walk(el).find((n) => n.tagName === "BUTTON" && n.textContent === "Try again");
retry.click();
guide.update(ctxOf());                             // a draw that changes nothing leaves the guide's nodes alone
const same = walk(el).find((n) => n.tagName === "BUTTON" && n.textContent === "Try again") === retry;
const key = fire(el, "keydown", keyEvent(retry));  // Escape in the guide: the block closes it
const close = walk(el).find((n) => n.tagName === "BUTTON" && n.attrs["aria-label"] === "Close");
if (close) close.click();
guide.update(ctxOf());
guide.dispose();
console.log(JSON.stringify({ look, same, key: key.defaultPrevented, calls, overlay: frame.overlay.children.length }));
""")
    assert out["look"]["place"].endswith("is-drawer") and out["look"]["label"] == "Setup guide, the read failed"
    assert "The read failed." in out["look"]["text"] and "Try again" in out["look"]["text"]
    assert out["look"]["tabs"] == 0 and out["look"]["tours"] == 0, "no tab and no part, so no tour button (flows.md SCREEN-24 error)"
    assert out["same"] is True
    assert out["key"] is True, "an Escape in the guide is closed by the guide: the shell closes nothing more with it"
    assert out["calls"] == [["reload"], ["close"]], "Try again asks the reads again; Escape (then Close) closes the route once; nothing of the service"
    assert out["overlay"] == 0, "the route's end takes the guide away"


@needs_node
def test_on_the_phone_the_guide_fills_the_sheet_and_the_sheet_going_down_closes_the_route(tmp_path):
    out = node(tmp_path, mount_prelude(f"#/p/{PID}/guide", layout="phone") + r"""
draw();
const guide = guidePart.mount(ctxOf());
guide.update(ctxOf());
const content = frame.shell.sheet.content();
const look = { name: content ? content.name : null, text: content ? content.el.textContent : "" };
frame.shell.sheet.close();                         // the sheet's handle, a drag or Escape takes it down
guide.update(ctxOf());
guide.dispose();
console.log(JSON.stringify({ look, calls, after: frame.shell.sheet.content() ? true : false }));
""")
    assert out["look"]["name"] == "Setup guide" and "The read failed." in out["look"]["text"]
    assert out["calls"] == [["close"]], "the sheet going down closes the route, once"
    assert out["after"] is False
