"""Tests of the new page's layers (`interface/js/app/layers.js`, package A-2 of the new interface): the Escape order of world-layout REQ-19, one layer
per press; the opener stack of the designs' decision 26 ("Back to <opener>", one step per press, kept in memory and lost on a reload); and the
close-to-parent rule of the plan's section 2.3 (`history.back()` when the app's own trail says the previous entry is the parent, else
`location.replace(parent)`, so that Back never reopens what was just closed). The module is pure, so it runs under Node with no fake document.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_layers.py
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
LAYERS = REPO / "interface" / "js" / "app" / "layers.js"
NODE = shutil.which("node")
needs_node = pytest.mark.skipif(NODE is None, reason="node is not installed")

# A fictional project id (12 hex digits, the service's rule) and the routes the cases use, in the route table's forms (plan section 2.1).
P = "#/p/0123456789ab"
CITY = "#/"


def run(tmp_path: Path, body: str) -> dict:
    """Run `body`, an ES module that imports the layers as `L` and sets `out`, under Node; return `out`."""
    script = tmp_path / "check.mjs"
    script.write_text(f'import * as L from "{LAYERS.as_uri()}";\nconst P = {json.dumps(P)}, CITY = {json.dumps(CITY)};\nconst out = {{}};\n'
                      f"{body}\nconsole.log(JSON.stringify(out));\n", encoding="utf-8")
    done = subprocess.run([NODE, str(script)], capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout.strip().splitlines()[-1])


# --- the module stays pure --------------------------------------------------------------------------------------------------------------------


def test_the_module_is_type_checked_and_pure():
    text = LAYERS.read_text(encoding="utf-8")
    assert text.startswith("// @ts-check\n"), "a new module of js/app carries the pragma"
    code = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith(("//", "*", "/**")))
    assert not re.search(r"^\s*import\b", code, re.M), "the layers import nothing: they know no route form and reach no service"
    for word in ("document", "window", "location", "history", "localStorage", "sessionStorage", "fetch(", "setTimeout", "addEventListener"):
        assert word not in code, f"the layers are pure: `{word}` is the shell's"


# --- REQ-19: the order, one layer per press ---------------------------------------------------------------------------------------------------


@needs_node
def test_each_press_closes_the_first_layer_of_the_order_and_the_order_is_req_19(tmp_path):
    out = run(tmp_path, r"""
out.order = L.ORDER;
out.openerRank = L.OPENER_RANK;
// everything open at once (most recently opened last), the drawer's content over an opener; each press removes what it closed
let layers = [
  { kind: "building", parent: CITY }, { kind: "follow" }, { kind: "edit", parent: P, changed: true }, { kind: "replay", parent: P },
  { kind: "drawer", parent: P }, { kind: "popover" }, { kind: "dialog" },
];
let openers = [{ hash: P + "/agent/Ada", name: "Ada", over: P + "/card/7" }];
let hash = P + "/card/7";
out.steps = [];
for (let i = 0; i < 10; i += 1) {
  const step = L.escapeStep({ layers, openers, hash });
  out.steps.push(step);
  if (step.step === "none") break;
  if (step.step === "opener") { const back = L.popOpener(openers, hash); openers = back.openers; hash = back.hash; continue; }
  const at = layers.lastIndexOf(layers.filter((l) => l.kind === step.kind).pop());
  layers = layers.filter((_, n) => n !== at);
  if (step.hash !== undefined) { hash = step.hash; openers = L.sync(openers, hash); }
}
""")
    assert out["order"] == {"dialog": 1, "popover": 1, "tour": 1, "drawer": 3, "audit": 3, "team": 3, "replay": 4, "edit": 5, "follow": 6, "building": 7}
    assert out["openerRank"] == 2, "the opener's step stands between the dialogs and the drawer"
    assert out["steps"] == [
        {"step": "dialog", "kind": "dialog"},                       # the last opened of step 1 first
        {"step": "dialog", "kind": "popover"},
        {"step": "opener", "hash": P + "/agent/Ada"},                # the card goes back to the agent's drawer
        {"step": "drawer", "kind": "drawer", "hash": P},             # then the drawer closes at the building
        {"step": "replay", "kind": "replay", "hash": P},             # a replay back to live
        {"step": "edit", "kind": "edit", "hash": P, "ask": True},    # the edit mode, asking first: its draft changed
        {"step": "follow", "kind": "follow"},                       # the follow stops; no route changes
        {"step": "city", "kind": "building", "hash": CITY},          # a building with no other layer: the city
        {"step": "none"},                                           # on the city nothing is left
    ]


@needs_node
def test_a_draft_keeps_escape_and_a_dialog_in_flight_holds(tmp_path):
    out = run(tmp_path, r"""
const all = [{ kind: "building", parent: CITY }, { kind: "drawer", parent: P }, { kind: "dialog" }];
out.draft = L.escapeStep({ layers: all, hash: P + "/agent/Ada", draft: true });
out.busy = L.escapeStep({ layers: [{ kind: "building", parent: CITY }, { kind: "dialog", busy: true }] });
out.tour = L.escapeStep({ layers: [{ kind: "building", parent: CITY }, { kind: "tour" }, { kind: "drawer", parent: P }] });
out.editClean = L.escapeStep({ layers: [{ kind: "edit", parent: P }] });
out.audit = L.escapeStep({ layers: [{ kind: "audit", parent: P }], hash: P + "/audit?agent=Ada" });
out.team = L.escapeStep({ layers: [{ kind: "building", parent: CITY }, { kind: "team", parent: P }], hash: P + "/team" });
out.inboxOverCity = L.escapeStep({ layers: [{ kind: "drawer", parent: CITY }], hash: "#/inbox" });
out.city = L.escapeStep({ layers: [] });
out.unknown = L.escapeStep({ layers: [{ kind: "toString" }, { kind: "menu" }] });
out.empty = L.escapeStep({});
""")
    assert out["draft"] == {"step": "field"}, "a focused field with typed text keeps Escape before any layer"
    assert out["busy"] == {"step": "held", "kind": "dialog"}, "a dialog whose request is in flight takes the press and stays"
    assert out["tour"] == {"step": "dialog", "kind": "tour"}, "the tour is step 1, before the drawer"
    assert out["editClean"] == {"step": "edit", "kind": "edit", "hash": P, "ask": False}
    assert out["audit"] == {"step": "drawer", "kind": "audit", "hash": P}, "the audit screen closes at the drawer's place"
    assert out["team"] == {"step": "drawer", "kind": "team", "hash": P}, "on the team route the tab closes and the route returns to the building"
    assert out["inboxOverCity"] == {"step": "drawer", "kind": "drawer", "hash": CITY}
    assert out["city"] == out["unknown"] == out["empty"] == {"step": "none"}


@needs_node
def test_a_field_keeps_escape_only_when_it_holds_typed_text(tmp_path):
    out = run(tmp_path, r"""
out.cases = [
  L.keepsEscape({ tagName: "INPUT", type: "text", value: "a draft" }),
  L.keepsEscape({ tagName: "input", type: "search", value: "ada" }),
  L.keepsEscape({ tagName: "INPUT", value: "" }),
  L.keepsEscape({ tagName: "INPUT", type: "checkbox", value: "on" }),
  L.keepsEscape({ tagName: "INPUT", type: "button", value: "Close" }),
  L.keepsEscape({ tagName: "TEXTAREA", value: "a message" }),
  L.keepsEscape({ tagName: "TEXTAREA", value: "" }),
  L.keepsEscape({ tagName: "DIV", isContentEditable: true, textContent: "notes" }),
  L.keepsEscape({ tagName: "DIV", isContentEditable: true, textContent: "  " }),
  L.keepsEscape({ tagName: "BUTTON" }),
  L.keepsEscape(null),
];
""")
    assert out["cases"] == [True, True, False, False, False, True, False, True, False, False, False]


# --- the opener stack (decision 26) -----------------------------------------------------------------------------------------------------------


@needs_node
def test_each_nested_content_goes_back_to_its_opener_one_step_at_a_time(tmp_path):
    out = run(tmp_path, r"""
const inbox = P + "/inbox", card = P + "/card/7", task = P + "/task/12";
// the inbox, then a card from it, then a task from the card
let s = L.pushOpener([], { hash: inbox, name: "Inbox", over: card });
s = L.pushOpener(s, { hash: card, name: "Plan the launch", over: task });
out.heads = [L.openerOf(s, task), L.openerOf(s, card), L.openerOf(s, inbox)];
const one = L.popOpener(s, task);
const two = L.popOpener(one.openers, one.hash);
const three = L.popOpener(two.openers, two.hash);
out.pops = [one.hash, two.hash, three.hash, three.openers.length];
out.frozen = Object.isFrozen(s) && Object.isFrozen(s[0]);
// the examples of REQ-19: a source over the Archive, Connections over a channel panel
const src = L.pushOpener([], { hash: P + "/object/archive/sources", name: "Archive", over: P + "/object/source/src-1" });
out.source = L.escapeStep({ layers: [{ kind: "building", parent: CITY }, { kind: "drawer", parent: P }], openers: src, hash: P + "/object/source/src-1" });
const con = L.pushOpener([], { hash: P + "/object/channel/mail", name: "Mail", over: P + "/control/connections" });
out.connections = L.escapeStep({ layers: [{ kind: "drawer", parent: P }], openers: con, hash: P + "/control/connections" });
// a reload keeps the route but not the stack: the head shows Close only, and Escape closes the drawer
out.reload = [L.openerOf([], card), L.escapeStep({ layers: [{ kind: "drawer", parent: P }], openers: [], hash: card })];
out.self = L.pushOpener(s, { hash: task, name: "x", over: task }) === s;
""")
    inbox, card, task = P + "/inbox", P + "/card/7", P + "/task/12"
    assert out["heads"] == [{"hash": card, "name": "Plan the launch", "over": task}, None, None], "only the content on top shows Back to its opener"
    assert out["pops"] == [card, inbox, None, 0], "each Back pops one step, and the inbox, opened from nothing, has none"
    assert out["frozen"]
    assert out["source"] == {"step": "opener", "hash": P + "/object/archive/sources"}
    assert out["connections"] == {"step": "opener", "hash": P + "/object/channel/mail"}
    assert out["reload"] == [None, {"step": "drawer", "kind": "drawer", "hash": P}]
    assert out["self"], "content opened over itself changes nothing"


@needs_node
def test_the_stack_follows_a_route_change_it_did_not_make(tmp_path):
    out = run(tmp_path, r"""
const agent = P + "/agent/Ada", card = P + "/card/7", task = P + "/task/12";
let s = L.pushOpener([], { hash: agent, name: "Ada", over: card });
s = L.pushOpener(s, { hash: card, name: "Plan the launch", over: task });
out.same = L.sync(s, task) === s;
out.backToCard = L.sync(s, card).map((o) => o.over);               // the browser's Back from the task: the card's own opener stays
out.backToAgent = L.sync(s, agent).length;                         // back at the first opener: nothing above it remains
out.elsewhere = L.sync(s, "#/p/ba9876543210/agent/Ada").length;    // a project switch: the stack empties
// opening from content below the top drops what does not lead to it
const fromCard = L.pushOpener(s, { hash: card, name: "Plan the launch", over: P + "/request/3" });
out.fromCard = fromCard.map((o) => [o.hash, o.over]);
// opening from content that is no nested content starts a new stack
out.fresh = L.pushOpener(s, { hash: P + "/object/board/marketing", name: "Marketing", over: card }).map((o) => o.name);
out.inputKept = s.length;
""")
    card = P + "/card/7"
    assert out["same"], "a route the top stands for keeps the stack as it is"
    assert out["backToCard"] == [card]
    assert out["backToAgent"] == 0
    assert out["elsewhere"] == 0
    assert out["fromCard"] == [[P + "/agent/Ada", card], [card, P + "/request/3"]]
    assert out["fresh"] == ["Marketing"]
    assert out["inputKept"] == 2, "the functions never change the stack they are given"


# --- the close-to-parent rule (section 2.3) and the app's own trail ---------------------------------------------------------------------------


@needs_node
def test_a_close_goes_back_when_the_parent_is_the_previous_entry_else_it_replaces(tmp_path):
    out = run(tmp_path, r"""
const agent = P + "/agent/Ada";
// opened from the building: the parent is the entry before, so the close is history.back()
let t = L.pushTrail(L.startTrail(P), agent);
out.opened = [t.entries, t.index, L.closeTo(t, P)];
t = L.seenTrail(t, P);                                   // the hashchange of that back
out.afterBack = [t.entries, t.index];
// a deep link straight to the drawer: no entry before it, so the close replaces it, and Back cannot reopen it
let d = L.startTrail(agent);
out.deep = L.closeTo(d, P);
d = L.replaceTrail(d, P);
out.afterReplace = [d.entries, d.index];
// the drawer reached from another drawer (Back would give that one, not the building): replace
const c = L.pushTrail(L.pushTrail(L.startTrail(P), P + "/inbox"), agent);
out.nested = L.closeTo(c, P);
out.opener = L.closeTo(c, P + "/inbox");                 // "Back to Inbox" goes back
""")
    agent = P + "/agent/Ada"
    assert out["opened"] == [[P, agent], 1, {"how": "back"}]
    assert out["afterBack"] == [[P, agent], 0]
    assert out["deep"] == {"how": "replace", "hash": P}
    assert out["afterReplace"] == [[P], 0]
    assert out["nested"] == {"how": "replace", "hash": P}
    assert out["opener"] == {"how": "back"}


@needs_node
def test_the_trail_reads_back_forward_and_new_routes_and_stays_bounded(tmp_path):
    out = run(tmp_path, r"""
let t = L.pushTrail(L.pushTrail(L.startTrail(CITY), P), P + "/agent/Ada");
out.same = L.pushTrail(t, P + "/agent/Ada") === t && L.seenTrail(t, P + "/agent/Ada") === t && L.replaceTrail(t, P + "/agent/Ada") === t;
const back = L.seenTrail(t, P);
const forward = L.seenTrail(back, P + "/agent/Ada");
out.moves = [back.index, forward.index, forward.entries.length];
const typed = L.seenTrail(back, P + "/team");            // a new route from the middle drops the forward entry
out.typed = [typed.entries, typed.index];
out.frozen = Object.isFrozen(t) && Object.isFrozen(t.entries);
let long = L.startTrail(CITY);
for (let i = 0; i < L.TRAIL_LIMIT + 25; i += 1) long = L.pushTrail(long, P + "/task/" + i);
out.long = [long.entries.length, long.index, long.entries[long.entries.length - 1], L.TRAIL_LIMIT];
""")
    assert out["same"], "the current route again changes nothing"
    assert out["moves"] == [1, 2, 3]
    assert out["typed"] == [[CITY, P, P + "/team"], 2]
    assert out["frozen"]
    limit = out["long"][3]
    assert out["long"][:3] == [limit, limit - 1, P + f"/task/{limit + 24}"], "the oldest routes go past the limit; the current one stays last"
