"""Tests of the inbox's speed on the new page: one read per resource, a click that never waits for a read, and a redraw that keeps what the person
was doing. They cover the read cache (`interface/js/app/reads.js`: the reads nobody holds are parked and given back without a read while nothing
moved, `prefetch`, `defer` for the first draw, a registration that joins the read a reload makes now, each answer told as it comes), the inbox's mount
(`interface/js/app/mount/inbox.js`: the expanded decision drawn from its row before its read answers, the other rows' decisions read once ahead, the
hosted card set again only when its model changed and drawn bare inside the drawer), the card's mount (`interface/js/app/mount/card.js`: a card opened
before its read draws its head and title at once with no word to press) and the inbox block (`interface/js/blocks/inbox.js`: one body kept through a
redraw, the same model drawn again touches nothing, the arrow keys of a field inside the hosted card stay the field's).

The reads run over the real client and a stand-in `fetch` (the kit of `test_interface_app_reads.py`); the mounts run in the real shell over the fake
document and client of `test_interface_app_card.py`, the block over the fake document of `test_interface_blocks.py`. No browser, no service.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_inbox_speed.py
"""
from __future__ import annotations

import json

from test_interface_app_card import ITEMS, KINDS, PENDING, PID, app_prelude, node
from test_interface_app_reads import P, accepted, run_node as run_reads
from test_interface_blocks import needs_node

ROWS = sorted(PENDING["pending"], key=lambda r: (r["created_at"], r["id"]))


# --- the read cache ---------------------------------------------------------------------------------------------------------------------------------


@needs_node
def test_a_read_let_go_is_parked_and_given_back_without_a_read_until_its_project_moved(tmp_path):
    out = run_reads(tmp_path, r"""
const s = service();
s.projects = [{ id: P, name: "North", config: { accepted: true } }];
s.versions = { [P]: { version: 3 } };
const r = reads.createReads();
await r.reload("start");
const path = `/projects/${P}/pending/7`;
const a = r.use({ project: P, read: "pending-item" }, api.pendingItem, P, 7);
await a.ready;
const first = a.value;
a.release();
let mark = s.log.length;
await r.reload("screen");
const whileParked = asked(s, mark)[path] || 0;
mark = s.log.length;
const b = r.use({ project: P, read: "pending-item" }, api.pendingItem, P, 7);
const back = { loaded: b.state().loaded, same: JSON.stringify(b.value) === JSON.stringify(first), ready: await b.ready, asked: asked(s, mark)[path] || 0 };
b.release();
s.versions = { [P]: { version: 4 } };          // a write to the project: the parked answer is not current any more
await r.signal();
mark = s.log.length;
const c = r.use({ project: P, read: "pending-item" }, api.pendingItem, P, 7);
const stale = { loaded: c.state().loaded, same: JSON.stringify(c.value) === JSON.stringify(first) };
await c.ready;
await until(() => (asked(s, mark)[path] || 0) === 1);
await new Promise((resolve) => setTimeout(resolve, 20));
console.log(JSON.stringify({ whileParked, back, stale, reread: asked(s, mark)[path] || 0, parked: reads.PARKED }));
""")
    assert out["whileParked"] == 0, "a read nobody holds is never read by a reload"
    assert out["back"] == {"loaded": True, "same": True, "ready": True, "asked": 0}, "held again with nothing moved: drawn at once, no read"
    assert out["stale"] == {"loaded": True, "same": True}, "held again after its project moved: the last answer is drawn at once ..."
    assert out["reread"] == 1, "... and read again once behind it"
    assert out["parked"] >= 16


@needs_node
def test_prefetch_reads_once_and_the_registration_that_follows_asks_nothing(tmp_path):
    out = run_reads(tmp_path, r"""
const s = service();
s.projects = [{ id: P, name: "North", config: { accepted: true } }];
s.versions = { [P]: { version: 1 } };
const r = reads.createReads();
await r.reload("start");
const path = `/projects/${P}/pending/9`;
let mark = s.log.length;
r.prefetch({ project: P, read: "pending-item" }, api.pendingItem, P, 9);
r.prefetch({ project: P, read: "pending-item" }, api.pendingItem, P, 9);   // a second warm-up while the first is in flight asks nothing
await until(() => (asked(s, mark)[path] || 0) === 1);
await new Promise((resolve) => setTimeout(resolve, 20));
const warmed = asked(s, mark)[path] || 0;
mark = s.log.length;
const h = r.use({ project: P, read: "pending-item" }, api.pendingItem, P, 9);
const drawn = h.state().loaded;
await h.ready;
console.log(JSON.stringify({ warmed, drawn, onClick: asked(s, mark)[path] || 0 }));
""")
    assert out == {"warmed": 1, "drawn": True, "onClick": 0}, "the click finds the decision in hand and asks nothing"


@needs_node
def test_the_first_draw_is_read_once_by_the_first_reload_and_each_answer_is_told_as_it_comes(tmp_path):
    out = run_reads(tmp_path, r"""
const s = service();
s.projects = [{ id: P, name: "North", config: { accepted: true } }];
s.versions = { [P]: { version: 1 } };
// the agents' read is slow: it answers only when the test lets it
let letAgents;
const slow = new Promise((resolve) => { letAgents = resolve; });
const real = globalThis.fetch;
globalThis.fetch = async (url, init) => { if (url.endsWith(`/projects/${P}/agents`)) await slow; return real(url, init); };
const r = reads.createReads();
r.defer();
const told = [];
r.subscribe((changed) => told.push(...changed));
const list = r.use({ read: "projects" }, api.projects);
const status = r.use({ project: P, read: "status" }, api.status, P);
const agents = r.use({ project: P, read: "agents" }, api.agents, P);
const before = s.log.length;
const reload = r.reload("start");
await status.ready;                               // the status is ready while the agents' read still waits
const statusToldFirst = told.includes(status.id) && !told.includes(agents.id);
const late = r.use({ project: P, read: "costs" }, api.costs, P);     // registered after the reload took its reads: read alone, at once
await late.ready;
letAgents();
await reload;
await agents.ready;
await list.ready;
console.log(JSON.stringify({ before, asked: asked(s), statusToldFirst, lateLoaded: late.state().loaded }));
""")
    assert out["before"] == 0, "a registration made before the first reload asks nothing alone"
    assert out["asked"] == {"/versions": 1, "/projects": 1, f"/projects/{P}/status": 1, f"/projects/{P}/agents": 1, f"/projects/{P}/costs": 1,
                            f"/projects/{P}/pending": 1}, "each read of the first draw once"
    assert out["statusToldFirst"], "a fast answer is drawn without waiting for the slow one"
    assert out["lateLoaded"] is True


@needs_node
def test_a_registration_while_a_reload_reads_it_joins_that_read(tmp_path):
    out = run_reads(tmp_path, r"""
const s = service();
s.projects = [{ id: P, name: "North", config: { accepted: true } }];
s.versions = { [P]: { version: 1 } };
let open;
const held = new Promise((resolve) => { open = resolve; });
const real = globalThis.fetch;
globalThis.fetch = async (url, init) => { if (url.endsWith(`/projects/${P}/flows`)) await held; return real(url, init); };
const r = reads.createReads();
r.defer();
const a = r.use({ project: P, read: "flows" }, api.flows, P);
const reload = r.reload("start");
await until(() => s.log.includes(`/projects/${P}/flows`));
const b = r.use({ project: P, read: "flows" }, api.flows, P);       // the same read, held a second time while the reload reads it
open();
await reload;
const ready = [await a.ready, await b.ready];
console.log(JSON.stringify({ flows: asked(s)[`/projects/${P}/flows`] || 0, ready, same: a.id === b.id, loaded: b.state().loaded }));
""")
    assert out == {"flows": 1, "ready": [True, True], "same": True, "loaded": True}


# --- the mounts, in the shell -----------------------------------------------------------------------------------------------------------------------


HELD = r"""
// the decisions' reads wait until the test lets them: what the page shows before they answer is what a slow service shows
let letItems;
const itemsHeld = new Promise((resolve) => { letItems = resolve; });
const quick = api.pendingItem;
api.pendingItem = async (...args) => { await itemsHeld; return quick(...args); };
"""


@needs_node
def test_the_first_draw_reads_each_chrome_read_once(tmp_path):
    out = node(tmp_path, app_prelude(f"#/p/{PID}") + r"""
app.start();
await settle();
console.log(JSON.stringify({ projects: reads("projects"), status: reads("status"), agents: reads("agents"), costs: reads("costs"), pending: reads("pending") }))
""")
    assert out == {"projects": 1, "status": 1, "agents": 1, "costs": 1, "pending": 1}, "the first draw's reads are read once, by the first reload"


@needs_node
def test_the_inbox_draws_its_expanded_decision_from_its_row_before_the_read_answers_with_no_word_to_press(tmp_path):
    out = node(tmp_path, app_prelude(f"#/p/{PID}/inbox") + HELD + r"""
app.start();
await settle();
const c = card();
const early = { card: Boolean(c), loading: Boolean(c && one(".wb-blk-loading", c)), words: c ? all("[data-word]", c).length : -1,
  title: c && one(".wb-blk-dcd-title", c) ? one(".wb-blk-dcd-title", c).textContent : "", hash: c ? c.attrs["data-hash"] : null,
  rows: all(".wb-blk-inbox-row").length };
letItems();
await settle();
const late = { loading: Boolean(one(".wb-blk-loading", card())), words: all("[data-word]", card()).length, hash: card().attrs["data-hash"], same: card() === c };
console.log(JSON.stringify({ early, late, writes: writes() }));
""")
    first = ROWS[0]
    assert out["early"]["card"] and out["early"]["loading"], "the drawer shows the expanded decision at once, its content loading"
    assert out["early"]["title"] == first["title"] and out["early"]["words"] == 0 and out["early"]["hash"] == "", \
        "before the read: the title the list gave, no word to press and no hash"
    assert out["early"]["rows"] == len(ROWS) - 1, "the expanded decision is not drawn as a row first (no jump when its read answers)"
    assert not out["late"]["loading"] and out["late"]["words"] > 0 and out["late"]["hash"] and out["late"]["same"]
    assert out["writes"] == []


@needs_node
def test_a_row_and_back_to_the_inbox_ask_no_read_once_the_decisions_were_read_ahead(tmp_path):
    out = node(tmp_path, app_prelude(f"#/p/{PID}/inbox") + r"""
app.start();
await settle();
const opened = reads("pendingItem");
const rows = all(".wb-blk-inbox-row");
rows[0].click();
await settle();
const onCard = { hash: win.location.hash, loading: Boolean(one(".wb-blk-loading", card())), words: all("[data-word]", card()).length };
const afterRow = reads("pendingItem");
one(".wb-blk-dcd-back").click();
await settle();
const afterBack = reads("pendingItem");
rows.length > 1 && all(".wb-blk-inbox-row")[1].click();
await settle();
console.log(JSON.stringify({ opened, afterRow, afterBack, afterSecond: reads("pendingItem"), onCard, ids: calls.filter((c) => c[0] === "pendingItem").map((c) => c[2]) }));
""")
    n = len(ROWS)
    assert out["opened"] == min(n, 9), "opening the inbox reads the expanded decision, then each other row's once"
    assert sorted(out["ids"]) == sorted(r["id"] for r in ROWS), "each decision read once"
    assert out["afterRow"] == out["opened"] and out["afterBack"] == out["opened"] and out["afterSecond"] == out["opened"], \
        "a row, Back to the inbox and another row ask nothing: the decisions are in hand"
    assert out["onCard"]["hash"] == f"#/p/{PID}/card/{ROWS[1]['id']}" and not out["onCard"]["loading"] and out["onCard"]["words"] > 0


@needs_node
def test_a_card_opened_before_its_read_shows_its_head_and_title_at_once(tmp_path):
    out = node(tmp_path, app_prelude(f"#/p/{PID}/card/{ROWS[0]['id']}") + HELD + r"""
app.start();
await settle();
const c = card();
const early = { card: Boolean(c), loading: Boolean(c && one(".wb-blk-loading", c)), words: c ? all("[data-word]", c).length : -1,
  kind: c && one(".wb-blk-dcd-kind", c) ? one(".wb-blk-dcd-kind", c).textContent : "", close: c ? all("button", c).filter((b) => b.attrs["aria-label"] === "Close").length : 0 };
letItems();
await settle();
console.log(JSON.stringify({ early, words: all("[data-word]", card()).length }));
""")
    assert out["early"]["card"] and out["early"]["loading"] and out["early"]["words"] == 0 and out["early"]["close"] == 1
    assert out["early"]["kind"] == ROWS[0]["kind"].replace("_", " ")
    assert out["words"] > 0


@needs_node
def test_the_hosted_card_is_bare_and_a_redraw_that_changed_nothing_leaves_it_as_it_is(tmp_path):
    out = node(tmp_path, app_prelude(f"#/p/{PID}/inbox") + r"""
app.start();
await settle();
const c = card();
const title = one(".wb-blk-dcd-title", c);
const body = one(".wb-blk-drawer-body");
body.scrollTop = 140;
app.drawNow();
app.drawNow();
await settle();
const bare = { close: all("button", c).filter((b) => b.attrs["aria-label"] === "Close").length, project: Boolean(one(".wb-blk-dcd-proj", c)) };
console.log(JSON.stringify({ bare, sameTitle: one(".wb-blk-dcd-title", card()) === title, sameBody: one(".wb-blk-drawer-body") === body,
  scroll: one(".wb-blk-drawer-body").scrollTop, drawerClose: all(".wb-blk-card-head button").filter((b) => b.attrs["aria-label"] === "Close").length }));
""")
    assert out["bare"] == {"close": 0, "project": False}, "inside the drawer the card has no Close and no project of its own (board s29)"
    assert out["drawerClose"] == 1
    assert out["sameTitle"], "a redraw that changed nothing does not draw the card again (its focus, caret and disclosures stay)"
    assert out["sameBody"] and out["scroll"] == 140, "the drawer's body, and its scroll, stay through a redraw"


# --- the inbox block --------------------------------------------------------------------------------------------------------------------------------


@needs_node
def test_the_block_keeps_its_body_draws_nothing_for_the_same_model_and_leaves_a_fields_arrow_keys_alone(tmp_path):
    items = [{"id": i + 1, "project": "north", "projectName": "North", "kind": "question", "title": f"Question {i + 1}", "agent": "ada",
              "createdAt": f"2026-12-0{i + 1}T10:00:00Z"} for i in range(3)]
    out = node(tmp_path, r"""
import "@FAKE@";
import { createInbox } from "@JS@/blocks/inbox.js";
const press = (node, init) => { let stopped = false; (node.listeners.keydown || []).forEach((fn) => fn({ preventDefault() { stopped = true; }, ...init })); return stopped; };
const ITEMS = """ + json.dumps(items) + r""";
const slot = document.createElement("section");
const field = document.createElement("textarea");
slot.append(field);
const box = createInbox({ onClose() {}, onOpenItem() {}, onAnswer() {}, onRetry() {}, agentHref: () => "#", hosted: (id) => (id === 1 ? slot : null) });
const now = new Date("2026-12-10T10:00:00Z");
box.set({ state: "ready", items: ITEMS, chosen: "north", now, expandedId: 1 });
const body = box.el.children[1];
const row = box.el.querySelector(".wb-blk-inbox-row");
box.set({ state: "ready", items: ITEMS, chosen: "north", now, expandedId: 1 });
const untouched = box.el.querySelector(".wb-blk-inbox-row") === row;
box.set({ state: "ready", items: ITEMS.slice(0, 2), chosen: "north", now, expandedId: 1 });
const kept = { body: box.el.children[1] === body, slot: slot.parent === body, rows: box.el.querySelectorAll(".wb-blk-inbox-row").length };
field.focus();
const taken = press(body, { key: "ArrowDown" });
const inField = document.activeElement === field;
box.el.querySelector(".wb-blk-inbox-row").focus();
press(body, { key: "End" });
console.log(JSON.stringify({ untouched, kept, taken, inField, onRow: document.activeElement === box.el.querySelectorAll(".wb-blk-inbox-row")[0] }));
""")
    assert out["untouched"], "the same model drawn again touches nothing"
    assert out["kept"] == {"body": True, "slot": True, "rows": 1}, "a redraw keeps the body (its scroll) and the hosted card in place"
    assert out["taken"] is False and out["inField"], "Down in the hosted card's field stays the field's: the focus does not jump to a row"
    assert out["onRow"], "on a row the arrow keys still move through the rows"
