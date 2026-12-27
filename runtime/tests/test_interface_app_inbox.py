"""Tests of the inbox of the new page (package C-2 of the new interface): its model, `interface/js/app/models/inbox.js`, and its mount,
`interface/js/app/mount/inbox.js` (SCREEN-29 at `#/inbox` and `#/p/<id>/inbox`; FLOW-4, FLOW-5, FLOW-30).

The model is checked over the pending decisions of the fixtures (`interface/js/mocks/fixtures/pending.json`) for two projects: the fixtures' project and a
second one made from it, whose decisions carry the same ids, as two real projects' do. The mount runs in the real shell over the kit's fake document
with the fake client of `test_interface_app_card.py`. The approval guards of the expanded decision are in `test_interface_app_approvals_card.py`.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_inbox.py
"""
from __future__ import annotations

import copy
import json

from test_interface_app_card import ENTRY, ITEMS, KINDS, PENDING, PID, PROJECTS, app_prelude, fixture, items_of, node, other_id
from test_interface_blocks import needs_node

OTHER_PID = other_id(PID)
SECOND = dict(copy.deepcopy(ENTRY), id=OTHER_PID, name=f"{ENTRY.get('name') or PID} two")
TWO = {"projects": [*PROJECTS["projects"], SECOND]}
ROWS = sorted(PENDING["pending"], key=lambda r: (r["created_at"], r["id"]))


def both_items() -> dict:
    out = items_of(*KINDS)
    out.update(items_of(*KINDS, project=OTHER_PID))
    return out


MODEL = r"""
import "@FAKE@";
import * as m from "@JS@/app/models/inbox.js";
const TWO = """ + json.dumps(TWO) + r""";
const PENDING = """ + json.dumps(PENDING) + r""";
const loaded = (value) => ({ value, error: null, loaded: true });
const pendingOf = (id) => loaded(PENDING);
"""


@needs_node
def test_two_projects_decisions_with_the_same_ids_get_numbers_of_their_own_and_the_chosen_project_comes_first(tmp_path):
    out = node(tmp_path, MODEL + r"""
const read = m.inboxRowsOf(TWO.projects, pendingOf);
const second = TWO.projects[1].id;
const built = m.inboxModelOf(read, { chosen: second, now: new Date(), expanded: { project: second, id: read.rows[0].id } });
console.log(JSON.stringify({ state: read.state, rows: read.rows.length, ids: built.model.items.map((i) => i.id), keys: [...built.keys.entries()],
  groups: built.model.items.map((i) => i.project), expandedId: built.model.expandedId, content: built.model.items.some((i) => "content" in i) }));
""")
    n = len(PENDING["pending"])
    assert out["state"] == "ready" and out["rows"] == 2 * n
    assert out["ids"] == list(range(1, 2 * n + 1)), "every row has a number of its own, though the two projects' decision ids are the same"
    assert out["groups"] == [OTHER_PID] * n + [PID] * n, "the chosen project's group first"
    keys = {k: v for k, v in out["keys"]}
    assert [keys[i]["id"] for i in range(1, n + 1)] == [r["id"] for r in ROWS] and all(keys[i]["project"] == OTHER_PID for i in range(1, n + 1))
    assert out["expandedId"] == 1 and not out["content"], "the expanded row is named by its number; no row carries content of its own"


@needs_node
def test_the_drawer_is_loading_until_every_accepted_project_answered_and_says_an_error_or_nothing_waits(tmp_path):
    out = node(tmp_path, MODEL + r"""
const second = TWO.projects[1].id;
const notAccepted = { ...TWO, projects: [TWO.projects[0], { ...TWO.projects[1], config: { accepted: false } }] };
console.log(JSON.stringify({
  noList: m.inboxRowsOf(null, pendingOf).state, lost: m.inboxRowsOf(null, pendingOf, { failed: true }).state,
  half: m.inboxRowsOf(TWO.projects, (id) => (id === second ? null : loaded(PENDING))).state,
  error: m.inboxRowsOf(TWO.projects, (id) => (id === second ? { value: undefined, error: { status: 500, word: "internal", message: "m", next: null }, loaded: true } : loaded(PENDING))),
  refused: m.inboxRowsOf(TWO.projects, (id) => (id === second ? { value: undefined, error: { status: 412, word: "not_configured", message: "m", next: "c" }, loaded: true } : loaded(PENDING))),
  listed: m.inboxRowsOf(notAccepted.projects, pendingOf).rows.map((r) => r.project),
  empty: m.inboxRowsOf(TWO.projects, () => loaded({ pending: [] })),
}));
""")
    assert out["noList"] == "loading" and out["lost"] == "error" and out["half"] == "loading" and out["error"]["state"] == "ready"
    assert [n["text"] for n in out["error"]["notes"]] == ["The decisions could not be read."] and out["error"]["failed"] is True, \
        "one project that failed hides no other: it is named, and asking again may help"
    assert {r["project"] for r in out["error"]["rows"]} == {PID}
    assert out["refused"]["state"] == "ready" and {r["project"] for r in out["refused"]["rows"]} == {PID}, "a project that answers 412 gives no row"
    assert set(out["listed"]) == {PID}, "a project the list says is not accepted is left out"
    assert [n["text"] for n in out["refused"]["notes"]] == ["This project's settings wait to be accepted. Until then its agents do not work."], "and is named"
    assert out["empty"] == {"state": "ready", "rows": [], "notes": [], "failed": False}


@needs_node
def test_the_expanded_decision_stays_while_listed_and_next_is_the_one_after_it(tmp_path):
    out = node(tmp_path, MODEL + r"""
const rows = m.inboxRowsOf(TWO.projects, pendingOf).rows;
const first = m.expandedOf(rows, null, null, false);
const kept = m.expandedOf(rows, null, rows[1], false);
const gone = m.expandedOf(rows.slice(2), null, rows[0], false);
const held = m.expandedOf(rows.slice(1), null, { project: rows[0].project, id: rows[0].id }, true);
console.log(JSON.stringify({ first, kept, gone, held, next: m.nextOf(rows, null, first), last: m.nextOf(rows.slice(0, 1), null, first) }));
""")
    assert out["first"] == {"project": PID, "id": ROWS[0]["id"]}, "the oldest decision of the first group (on the city, the projects by their oldest)"
    assert out["kept"]["id"] == ROWS[1]["id"] and out["held"]["id"] == ROWS[0]["id"]
    assert out["gone"] != {"project": PID, "id": ROWS[0]["id"]}, "a decision no longer listed and not kept gives way to the first"
    assert out["next"] == {"project": PID, "id": ROWS[1]["id"]} and out["last"] is None


# --- the mount, in the shell -----------------------------------------------------------------------------------------------------------------------


@needs_node
def test_the_inbox_over_a_building_groups_every_accepted_project_and_a_row_opens_its_card_with_back_to_the_inbox(tmp_path):
    out = node(tmp_path, app_prelude(f"#/p/{OTHER_PID}/inbox", projects=TWO, pending={PID: PENDING, OTHER_PID: PENDING}, items=both_items()) + r"""
app.start();
await settle();
const labels = all(".wb-blk-group-label").map((n) => n.textContent);
const head = one(".wb-blk-t-title") ? one(".wb-blk-t-title").textContent : "";
const rows = all(".wb-blk-inbox-row");
const lastRow = rows[rows.length - 1];
const named = lastRow.attrs["aria-label"];
lastRow.click();
await settle();
const opened = { hash: win.location.hash, overlay: app.state().overlay, back: one(".wb-blk-dcd-back") ? one(".wb-blk-dcd-back").textContent : "" };
one(".wb-blk-dcd-back").click();
await settle();
console.log(JSON.stringify({ labels, head, count: rows.length, named, opened, backTo: win.location.hash, overlay: app.state().overlay,
  hosted: Boolean(card()) }));
""")
    assert out["head"] == "Waiting for you" and out["labels"] == [SECOND["name"], ENTRY.get("name") or PID], "the chosen project's group first"
    assert out["count"] == 2 * len(ROWS) - 1, "every decision but the expanded one is a row"
    assert SECOND["name"] not in out["named"] and (ENTRY.get("name") or PID) in out["named"], "the last row is the other project's"
    assert out["opened"]["hash"] == f"#/p/{PID}/card/{ROWS[-1]['id']}" and out["opened"]["overlay"] == "card", \
        "a row opens its own project's decision, though the other project holds a decision with the same id"
    assert out["opened"]["back"] == "Back to the inbox"
    assert out["backTo"] == f"#/p/{OTHER_PID}/inbox" and out["overlay"] == "inbox" and out["hosted"], "Back returns to the inbox"


@needs_node
def test_an_answer_in_the_inbox_keeps_its_resolved_line_and_next_expands_the_next_decision(tmp_path):
    out = node(tmp_path, app_prelude(f"#/p/{PID}/inbox") + r"""
app.start();
await settle();
const before = card().attrs["aria-label"];
word("rejected").click();
await settle();
const resolved = { chip: one(".wb-blk-dcd-chip") ? one(".wb-blk-dcd-chip").textContent : "", next: word("next") ? word("next").textContent : "",
  rows: all(".wb-blk-inbox-row").length };
word("next").click();
await settle();
console.log(JSON.stringify({ before, resolved, after: card().attrs["aria-label"], rows: all(".wb-blk-inbox-row").length, hash: win.location.hash,
  writes: writes() }));
""")
    first = next(ITEMS[k] for k in KINDS if ITEMS[k]["id"] == ROWS[0]["id"])
    assert out["writes"] == [["reject", PID, first["id"], None]]
    assert out["resolved"]["chip"].endswith("rejected") and out["resolved"]["next"] == f"Next decision ({len(ROWS) - 1} left)", \
        "the answered decision stays expanded with its resolved line after it leaves the pending list"
    assert out["after"] != out["before"] and out["rows"] == len(ROWS) - 2 and out["hash"] == f"#/p/{PID}/inbox", "Next expands the next decision in place"


@needs_node
def test_close_goes_to_the_parent_and_the_states_of_the_drawer(tmp_path):
    out = node(tmp_path, app_prelude("#/inbox", pending={PID: {"pending": []}}) + r"""
app.start();
await settle();
const empty = one(".wb-blk-empty") ? one(".wb-blk-empty").textContent : "";
one('.wb-blk-card-head button[aria-label="Close"]').click();
await settle();
console.log(JSON.stringify({ empty, hash: win.location.hash, base: app.state().base, overlay: app.state().overlay }));
""")
    assert out["empty"] == "Nothing waits for you."
    assert out["hash"] == "#/city" and out["base"] == "world" and out["overlay"] is None, "the inbox over the city closes to the city"


@needs_node
def test_a_pending_read_that_fails_draws_the_error_and_try_again_reads_again(tmp_path):
    out = node(tmp_path, app_prelude(f"#/p/{PID}/inbox", failing={"pending": [500, "internal", "the service failed", None]}) + r"""
app.start();
await settle();
const text = one(".wb-scr-overlay").textContent;
const before = reads("pending");
all("button", one(".wb-scr-overlay")).find((b) => b.textContent === "Try again").click();
await settle();
console.log(JSON.stringify({ text, again: reads("pending") > before }));
""")
    assert "The decisions could not be read." in out["text"] and out["again"]


# --- the request a decision is for (LIVE-FIX, issue 1298) --------------------------------------------------------------------------------------

STATUS = fixture("status")


def two_plans() -> tuple:
    """Two plans of one flow, told apart only by their requests: a pending list, the decisions and the status that holds the two requests."""
    plan = copy.deepcopy(ITEMS["plan"])
    rows, items, requests = [], {}, []
    for n, title in ((8, "A caption for a rainy day"), (9, "A caption for the opening week")):
        rows.append({**copy.deepcopy(PENDING["pending"][0]), "id": n, "task_id": n + 20, "title": "Plan: caption (2 tasks)"})
        items[str(n)] = {**plan, "id": n, "task_id": n + 20, "title": "Plan: caption (2 tasks)"}
        requests.append({"id": n + 20, "title": title, "tasks": []})
    return {"pending": rows}, {PID: items}, {**STATUS, "requests": requests}


def with_status(prelude: str, status: dict) -> str:
    return prelude + "ANSWERS.status = " + json.dumps(status) + ";\n"


@needs_node
def test_two_plans_of_one_flow_are_told_apart_by_their_requests(tmp_path):
    pending, items, status = two_plans()
    out = node(tmp_path, with_status(app_prelude(f"#/p/{PID}/inbox", pending={PID: pending}, items=items), status) + r"""
app.start();
await settle();
const rows = all(".wb-blk-inbox-row");
console.log(JSON.stringify({ rows: rows.map((r) => [r.textContent, r.attrs["aria-label"]]), card: one(".wb-blk-dcd").textContent }));
""")
    assert len(out["rows"]) == 1, "the first is expanded as its card"
    text, name = out["rows"][0]
    assert "For request #29: A caption for the opening week" in text and "For request #29: A caption for the opening week" in name
    assert "For request #28: A caption for a rainy day" in out["card"]


@needs_node
def test_a_row_whose_status_is_not_read_names_no_request(tmp_path):
    pending, items, _ = two_plans()
    out = node(tmp_path, app_prelude(f"#/p/{PID}/inbox", pending={PID: pending}, items=items, failing={"status": [500, "internal", "m", None]}) + r"""
app.start();
await settle();
console.log(JSON.stringify({ rows: all(".wb-blk-inbox-row").map((r) => r.textContent), card: one(".wb-blk-dcd").textContent }));
""")
    assert out["rows"] and all("For request" not in t for t in out["rows"]) and "For request" not in out["card"]


@needs_node
def test_the_inbox_lets_the_status_reads_it_holds_go(tmp_path):
    out = node(tmp_path, r"""
import "@FAKE@";
import { mount } from "@JS@/app/mount/inbox.js";
import * as routes from "@JS@/app/routes.js";
import { createDesktopFrame } from "@JS@/screens/frame.js";
const PENDING = """ + json.dumps(PENDING) + r""";
const PROJECTS = """ + json.dumps(TWO) + r""";
const held = {};
const reads = { use: (key) => { if (key.read === "status") held[key.project] = (held[key.project] || 0) + 1;
    return { state: () => ({ value: undefined, error: null, loaded: false }), reload: async () => {}, release() { if (key.read === "status") held[key.project] -= 1; }, ready: Promise.resolve(true) }; },
  pending: () => ({ value: PENDING, error: null, loaded: true }), can: () => true, project: () => null, prefetch() {} };
const ground = () => document.createElement("div");
const ctx = { route: routes.parse("#/inbox"), layout: "desk", reads, api: { status: () => {}, pendingItem: () => {} }, prefs: {}, service: { state: "ready" }, chrome: null,
  projects: PROJECTS.projects, address: "127.0.0.1:1", frame: createDesktopFrame({ backdrop: ground }), handlers: {}, go() {}, replace() {}, close() {}, reload() {}, can: () => true };
const mounted = mount(ctx);
mounted.update(ctx);
const open = { ...held };
mounted.dispose();
console.log(JSON.stringify({ open: Object.values(open), after: Object.values(held) }));
""")
    assert out["open"] and all(n > 0 for n in out["open"]) and set(out["after"]) == {0}, out
