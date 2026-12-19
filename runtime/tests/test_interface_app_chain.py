"""Tests of the chain audit view (package C-5 of the new interface): its model (`interface/js/app/models/chain.js`) and its mount
(`interface/js/app/mount/chain.js`) over SCREEN-9, `screens/chain_audit.js` (FLOW-15).

The service has no read of a chain yet (G-33 for the messages, G-34 for the chain's head), so the view draws its error state worded as the plan's Q-1
answers it: one sentence, "This needs a newer openhora service.", and no command, no Try again. These cases check that it does, that the mount
registers no read and calls no client function, that the view stands in the base's frame (the drawer on a computer, the sheet on a phone) and that
Close and Escape close it once. Last, the shell opens a chain's route in the building's drawer.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_chain.py
"""
from __future__ import annotations

from test_interface_app_detail import PID, node, prelude
from test_interface_blocks import needs_node

NOT_AVAILABLE = "This needs a newer openhora service."


@needs_node
def test_the_model_waits_for_the_chain_reads_and_links_the_audit_screen_on_the_chain(tmp_path):
    out = node(tmp_path, r"""
import { chainView, NOT_AVAILABLE, WAITS_FOR } from "@JS@/app/models/chain.js";
console.log(JSON.stringify({ view: chainView({ project: """ + f'"{PID}"' + r""", chain: 31 }), NOT_AVAILABLE, WAITS_FOR }));
""")
    assert out["view"] == {"open": True, "state": "error", "back": None, "auditHref": f"#/p/{PID}/audit?chain=31"}, "no chain head and no message is drawn"
    assert out["NOT_AVAILABLE"] == NOT_AVAILABLE and out["WAITS_FOR"] == ["G-33", "G-34"]


@needs_node
def test_the_mount_draws_the_not_available_sentence_with_no_try_again_and_reads_nothing(tmp_path):
    out = node(tmp_path, prelude() + r"""
import { mount } from "@JS@/app/mount/chain.js";
const at = `#/p/${PID}/chain/31`;
const frame = createDesktopFrame({ backdrop });
const m = mount(context(at, { frame }));
m.update(context(at, { frame }));
m.update(context(at, { frame }));
await settle();
const el = frame.overlay.children[0];
const buttons = el.querySelectorAll(".wb-blk-tfail button");
const seen = { place: frame.overlay.attrs.class, region: el.attrs["aria-label"], note: el.querySelector(".wb-blk-note-text").textContent,
  shownButtons: buttons.filter((b) => !b.hidden).length, text: el.textContent };
const escaped = esc(el);
const afterEscape = nav.slice();
nav.length = 0;
m.update(context(at, { frame }));
frame.overlay.children[0].querySelector(".wb-blk-icon-sm").click();
const afterClose = nav.slice();
m.dispose();
console.log(JSON.stringify({ seen, escaped, afterEscape, afterClose, registered, calls, gone: frame.overlay.children.length }));
""")
    seen = out["seen"]
    assert seen["place"] == "wb-scr-overlay is-drawer" and seen["region"].startswith("Messages of this chain")
    assert seen["note"] == NOT_AVAILABLE and seen["shownButtons"] == 0, "Q-1: one sentence, no command and no Try again"
    assert "The read failed." not in seen["text"]
    assert out["escaped"] is True and out["afterEscape"] == [["close"]], "Escape closes the view once and tells the shell it was taken"
    assert out["afterClose"] == [["close"]]
    assert out["registered"] == [] and out["calls"] == [], "no read of a chain exists: the mount reads nothing and sends nothing"
    assert out["gone"] == 0


@needs_node
def test_the_mount_opens_the_view_in_the_phones_sheet(tmp_path):
    out = node(tmp_path, prelude() + r"""
import { mount } from "@JS@/app/mount/chain.js";
const at = `#/p/${PID}/chain/31`;
const phone = createPhoneFrame({ backdrop });
const m = mount(context(at, { frame: phone, layout: "phone" }));
m.update(context(at, { frame: phone, layout: "phone" }));
const sheet = phone.shell.sheet.content();
console.log(JSON.stringify({ name: sheet.name, note: sheet.el.querySelector(".wb-blk-note-text").textContent }));
""")
    assert out == {"name": "Messages of this chain", "note": NOT_AVAILABLE}


@needs_node
def test_the_shell_opens_a_chains_route_in_the_buildings_drawer(tmp_path):
    from test_interface_app_shell import prelude as shell_prelude
    out = node(tmp_path, shell_prelude(f"#/p/{PID}/chain/31") + r"""
app.start();
await settle();
const s = app.state();
const drawer = one(".wb-scr-overlay");
console.log(JSON.stringify({ base: s.base, overlay: s.overlay, place: drawer.attrs.class, note: drawer.querySelector(".wb-blk-note-text").textContent }));
""")
    assert out == {"base": "building", "overlay": "chain", "place": "wb-scr-overlay is-drawer", "note": NOT_AVAILABLE}
