"""The exact-content guards of the decision card and the inbox (package C-2 of the new interface; the plan's section 7.3, paths 1 and 2, R3-04).

An approval sends the hash the service gave with the content the page drew, never one read at the click (decisions REQ-20, NFR-2):
(1) the card (`interface/js/app/mount/card.js` over `blocks/decision-card.js`): the hash bound in the card's markup when it was drawn, and a re-read
    with another hash draws nothing over it (the click that follows sends nothing). For each kind the hash comes from its own service field: a plan's
    approval carries `payload.plan_sha256`, an effect's `payload_sha256`, never the other field and never an empty string; a plan or an effect whose
    hash is empty or absent sends no approval at all, never one without `sha256` (`runtime/ops.py` approves a plan unchecked when `sha256` is None);
    an acceptance's approval sends no `sha256`.
(2) the inbox (`interface/js/app/mount/inbox.js`): the expanded decision is the card block, so (1) holds there, and no collapsed row carries an action word
    (decisions REQ-48).
A mount that fetched the hash at the click (a read of the decision between the click and the request) fails these guards. They take over what the old
page's guard pinned (`test_interface_files.py`, `test_a_card_sends_the_hash_it_shows_read_back_from_its_own_text_and_nothing_decides_for_the_person`).

The hashes, ids and texts are read from the fixtures (`interface/js/mocks/fixtures/`), never typed.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_approvals_card.py
"""
from __future__ import annotations

import copy
import json

from test_interface_app_card import ITEMS, KINDS, PENDING, PID, PLAN_HASH, EFFECT_HASH, app_prelude, node
from test_interface_blocks import needs_node

PLAN_ID = ITEMS["plan"]["id"]
EFFECT_ID = ITEMS["effect"]["id"]
OTHER = "b" * 64 if PLAN_HASH != "b" * 64 else "c" * 64

# the click, and what the client was asked from the click on: every read of the decision and every write
CLICK = r"""
const mark = calls.length;
const clicked = (w) => { const b = word(w); if (b) b.click(); return Boolean(b); };
const since = () => calls.slice(mark).filter((c) => c[0] === "pendingItem" || writes().includes(c));
"""


@needs_node
def test_a_plans_approval_sends_the_hash_bound_in_the_cards_markup_and_reads_nothing_at_the_click(tmp_path):
    out = node(tmp_path, app_prelude(f"#/p/{PID}/card/{PLAN_ID}") + r"""
app.start();
await settle();
const bound = card().attrs["data-hash"];
// the service's answer changes, unread by the page: a mount that read it at the click would send the new hash
ITEMS[START.slice(4, 16)][String(""" + str(PLAN_ID) + r""")].payload.plan_sha256 = """ + json.dumps(OTHER) + r""";
""" + CLICK + r"""
const pressed = clicked("approved");
const first = since()[0] || null;
await settle();
console.log(JSON.stringify({ bound, pressed, first, approvals: writes().filter((c) => c[0] === "approve") }));
""")
    assert out["bound"] == PLAN_HASH and out["pressed"]
    assert out["first"] == ["approve", PID, PLAN_ID, PLAN_HASH], "the click's first call is the approval, with the hash drawn: no read of the decision first"
    assert out["approvals"] == [["approve", PID, PLAN_ID, PLAN_HASH]]


@needs_node
def test_each_kind_takes_its_hash_from_its_own_field_never_the_other(tmp_path):
    plan = copy.deepcopy(ITEMS["plan"])
    plan["payload_sha256"] = OTHER            # planted: a plan never takes the effect's field
    effect = copy.deepcopy(ITEMS["effect"])
    effect["payload"]["plan_sha256"] = OTHER  # planted: an effect never takes the plan's field
    items = {PID: {str(plan["id"]): plan, str(effect["id"]): effect}}
    out = node(tmp_path, app_prelude(f"#/p/{PID}/card/{PLAN_ID}", items=items) + r"""
app.start();
await settle();
word("approved").click();
await settle();
app.go(routes.cardHash(START.slice(4, 16), """ + str(EFFECT_ID) + r"""));
await settle();
const bound = card().attrs["data-hash"];
word("approved").click();
await settle();
console.log(JSON.stringify({ bound, approvals: writes().filter((c) => c[0] === "approve") }));
""")
    assert out["bound"] == EFFECT_HASH
    assert out["approvals"] == [["approve", PID, PLAN_ID, PLAN_HASH], ["approve", PID, EFFECT_ID, EFFECT_HASH]], \
        "a plan's approval carries payload.plan_sha256 and an effect's payload_sha256, never the other field and never an empty string"


@needs_node
def test_a_reread_with_another_hash_draws_nothing_over_the_card_and_the_click_sends_nothing(tmp_path):
    out = node(tmp_path, app_prelude(f"#/p/{PID}/card/{PLAN_ID}") + r"""
app.start();
await settle();
ITEMS[START.slice(4, 16)][String(""" + str(PLAN_ID) + r""")].payload.plan_sha256 = """ + json.dumps(OTHER) + r""";
writeHook({ method: "POST" });          // a reload: the decision is read again with another hash
await settle();
const kept = card().attrs["data-hash"];
word("approved").click();
await settle();
const after = { approvals: writes().filter((c) => c[0] === "approve").length, failure: one(".wb-blk-dcd .wb-blk-note") ? one(".wb-blk-dcd .wb-blk-note").textContent : "",
  drawn: card().attrs["data-hash"] };
word("approved").click();
await settle();
console.log(JSON.stringify({ kept, after, second: writes().filter((c) => c[0] === "approve") }));
""")
    assert out["kept"] == PLAN_HASH, "the re-read draws nothing over the card the person is reading"
    assert out["after"]["approvals"] == 0 and "out of date" in out["after"]["failure"], "the click on the card drawn before sends nothing"
    assert out["after"]["drawn"] == OTHER, "the card then draws the decision as it was read again"
    assert out["second"] == [["approve", PID, PLAN_ID, OTHER]], "the next click approves what is drawn now"


@needs_node
def test_a_hash_changed_in_the_markup_sends_nothing(tmp_path):
    out = node(tmp_path, app_prelude(f"#/p/{PID}/card/{EFFECT_ID}") + r"""
app.start();
await settle();
card().setAttribute("data-hash", """ + json.dumps(OTHER) + r""");
word("approved").click();
await settle();
console.log(JSON.stringify({ approvals: writes().filter((c) => c[0] === "approve") }));
""")
    assert out["approvals"] == [], "a card whose bound hash is not the decision's sends nothing"


@needs_node
def test_a_plan_or_an_effect_without_its_hash_sends_no_approval_at_all(tmp_path):
    plan = copy.deepcopy(ITEMS["plan"])
    plan["payload"]["plan_sha256"] = ""
    effect = copy.deepcopy(ITEMS["effect"])
    del effect["payload_sha256"]
    items = {PID: {str(plan["id"]): plan, str(effect["id"]): effect}}
    out = node(tmp_path, app_prelude(f"#/p/{PID}/card/{PLAN_ID}", items=items) + r"""
import * as m from "@JS@/app/models/card.js";
app.start();
await settle();
const planWords = all("[data-word]", card()).map((b) => b.attrs["data-word"]);
app.go(routes.cardHash(START.slice(4, 16), """ + str(EFFECT_ID) + r"""));
await settle();
const effectWords = all("[data-word]", card()).map((b) => b.attrs["data-word"]);
const P = ITEMS[START.slice(4, 16)];
const asked = [];
for (const item of [P[String(""" + str(PLAN_ID) + r""")], P[String(""" + str(EFFECT_ID) + r""")], """ + json.dumps(ITEMS["plan"]) + r""", """ + json.dumps(ITEMS["effect"]) + r"""]) {
  for (const hash of ["", undefined, null, "abc", """ + json.dumps(OTHER) + r"""]) asked.push(m.requestOf(item, "approved", { hash }));
}
console.log(JSON.stringify({ planWords, effectWords, asked, approvals: writes().filter((c) => c[0] === "approve") }));
""")
    assert "approved" not in out["planWords"] and "approved" not in out["effectWords"], "no approve control without the hash"
    assert out["approvals"] == []
    for found in out["asked"]:
        assert found is not None and "refusal" in found, f"an approval with no whole hash, or another than the decision's, is refused: {found}"


@needs_node
def test_an_acceptances_approval_sends_no_sha256(tmp_path):
    a = ITEMS["acceptance"]
    out = node(tmp_path, app_prelude(f"#/p/{PID}/card/{a['id']}") + r"""
app.start();
await settle();
const bound = card().attrs["data-hash"];
word("accepted").click();
await settle();
console.log(JSON.stringify({ bound, approvals: writes().filter((c) => c[0] === "approve") }));
""")
    assert out["bound"] == ""
    assert out["approvals"] == [["approve", PID, a["id"]]], "an acceptance carries no hash, and its approval sends none"


@needs_node
def test_the_inboxs_expanded_decision_is_the_card_and_no_collapsed_row_carries_an_action_word(tmp_path):
    rows = sorted(PENDING["pending"], key=lambda r: (r["created_at"], r["id"]))
    first = next(k for k in KINDS if ITEMS[k]["id"] == rows[0]["id"])
    out = node(tmp_path, app_prelude(f"#/p/{PID}/inbox") + r"""
app.start();
await settle();
const hosted = card();
const drawn = { hash: hosted ? hosted.attrs["data-hash"] : null, rows: all(".wb-blk-inbox-row").length,
  ownAnswers: all("[data-value]").length, rowWords: all(".wb-blk-inbox-row").filter((r) => all("[data-word], [data-value]", r).length).length };
ITEMS[START.slice(4, 16)][String(""" + str(rows[0]["id"]) + r""")].payload_sha256 = """ + json.dumps(OTHER) + r""";
ITEMS[START.slice(4, 16)][String(""" + str(rows[0]["id"]) + r""")].payload.plan_sha256 = """ + json.dumps(OTHER) + r""";
""" + CLICK + r"""
const pressed = clicked("approved");
const first = since()[0] || null;
await settle();
console.log(JSON.stringify({ drawn, pressed, first }));
""")
    expected = PLAN_HASH if first == "plan" else EFFECT_HASH if first == "effect" else ""
    assert out["drawn"]["hash"] == expected, "the oldest decision of the first group is expanded as the decision card, its hash bound in its markup"
    assert out["drawn"]["rows"] == len(rows) - 1 and out["drawn"]["rowWords"] == 0, "the other decisions are rows, and no row carries an action word"
    assert out["drawn"]["ownAnswers"] == 0, "the inbox block draws no answer button of its own: its onAnswer carries no hash and is not wired"
    if expected:
        assert out["pressed"] and out["first"] == ["approve", PID, rows[0]["id"], expected], "the expanded card sends the hash it drew, read nothing first"
