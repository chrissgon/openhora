"""Tests of the chain audit view (package C-5 of the new interface, drawn from its read by package MOCK): its model (`interface/js/app/models/chain.js`)
and its mount (`interface/js/app/mount/chain.js`) over SCREEN-9, `screens/chain_audit.js` (FLOW-15).

The view draws the chain read (`api.chain`, G-34: the chain's head and its messages between agents, G-33). The answers here are the mock world's
(`interface/js/mocks/world.js`, the page's one fictional dataset, read through its own handler, never typed): the model turns chain 1 of the
northwind site into the head's figures and its four messages, oldest first. A failed read draws the error state: a route the service does not have
(a 404 with no sentence of its own, or the service's default one) the plan's Q-1 sentence, "This needs a newer openhora service.", with no Try again;
another 404 its own sentence; any other failure "This could not be read." with Try again. The mount registers the one read, sends nothing, stands in the base's
frame (the drawer on a computer, the sheet on a phone) and closes once on Close and Escape. Last, the shell opens a chain's route in the building's drawer.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_chain.py
"""
from __future__ import annotations

from test_interface_app_detail import PID, node, prelude
from test_interface_blocks import INTERFACE, needs_node

NOT_AVAILABLE = "This needs a newer openhora service."
NORTHWIND = "3f9a1c07d2b4"     # the world's northwind site (js/mocks/content.js)

# The mock world's answers, read through its own handler; `fromWorld(path)` answers as the client does (an ApiError for a refusal).
WORLD = r"""
import { createWorld } from "@MOCKS@/world.js";
const world = createWorld();
const fromWorld = async (path, query = {}) => {
  const params = new URLSearchParams(Object.entries(query).filter(([, v]) => v !== undefined && v !== null).map(([k, v]) => [k, String(v)]));
  const got = await world.handle("GET", `/api/v1/projects/@NW@/${path}`, params, null);
  if (got.status !== 200) throw Object.assign(new Error(got.body.message), { status: got.status, word: got.body.error });
  return got.body;
};
""".replace("@MOCKS@", (INTERFACE / "js" / "mocks").as_uri()).replace("@NW@", NORTHWIND)


def mount_prelude(**failing) -> str:
    """The mounts' prelude with `api.chain` answering from the world (or failing as `failing["chain"]` says)."""
    return prelude(failing=failing) + WORLD + r"""
known.chain = async (p, id) => { calls.push(["chain", p, id]); if (FAILING.chain) throw new ApiError(...FAILING.chain); return fromWorld(`chains/${id}`); };
await fromWorld("chains/1");     // the world builds its state on its first answer: built before the mount reads, so a settle is enough
"""


@needs_node
def test_the_model_draws_the_chain_reads_head_and_its_messages_oldest_first(tmp_path):
    out = node(tmp_path, WORLD + r"""
import { chainView, WAITS_FOR } from "@JS@/app/models/chain.js";
import { NEWER } from "@JS@/app/models/panel-state.js";
const PID = "000000000000";
const answer = await fromWorld("chains/1");
const read = { loaded: true, value: answer, error: null };
const states = new Map([["planning", "idle"], ["ada", "working"], ["bruno", "waiting"], ["clara", "idle"]]);
console.log(JSON.stringify({ answer, view: chainView({ project: PID, chain: 1, read, states }), loading: chainView({ project: PID, chain: 1 }),
  noStates: chainView({ project: PID, chain: 1, read }).messages[0].from, NEWER, WAITS_FOR }));
""")
    answer, view = out["answer"], out["view"]
    assert view["state"] == "ready" and "notice" not in view and view["auditHref"] == "#/p/000000000000/audit?chain=1"
    assert view["chain"] == {"starter": answer["starter"], "hops": answer["hop_count"], "hopLimit": answer["hop_limit"], "spend": answer["spent_usd"],
                             "budget": answer["budget_usd"], "stop": None}
    rows = sorted(answer["messages"], key=lambda m: m["id"])
    assert len(view["messages"]) == len(rows) == 4
    for row, message in zip(rows, view["messages"]):
        assert message["text"] == row["text"] and message["kind"] == row["kind"] and message["provenance"] == row["provenance"]
        assert message["from"]["id"] == row["sender"] and message["to"]["id"] == row["receiver"] and message["paths"] == row["artifacts"]
        assert message.get("level") == row["level"]
    first = view["messages"][0]
    assert first["from"] == {"id": "planning", "name": "Reception", "state": "idle"} and first["to"] == {"id": "bruno", "name": "bruno", "state": "waiting"}
    assert out["noStates"]["state"] == "idle", "with the agents not read, no agent is drawn as gone"
    assert out["loading"] is None, "with no answer there is no view: the mount says why"
    assert out["NEWER"] == NOT_AVAILABLE and out["WAITS_FOR"] == ["G-33", "G-34"]


@needs_node
def test_a_failed_read_says_not_available_only_for_a_route_the_service_lacks(tmp_path):
    out = node(tmp_path, WORLD + r"""
import { chainView } from "@JS@/app/models/chain.js";
import { failureOf, goneWords } from "@JS@/app/models/panel-state.js";
const PID = "000000000000";
const failed = (status, word, message) => failureOf({ status, word, message });
let missing = null;
try { await fromWorld("chains/3"); } catch (e) { missing = { status: e.status, word: e.word, message: e.message }; }
const kept = chainView({ project: PID, chain: 1, read: { loaded: true, value: await fromWorld("chains/1"), error: { status: 0, word: "network", message: "lost" } } });
console.log(JSON.stringify({ bare: failed(404, "not_found", "not_found"), route: failed(404, "not_found", "no such route, project or file"), missing,
  chain3: failureOf(missing, goneWords("chain", 3)), other: failed(500, "internal", "boom"), kept: [kept.state, kept.messages.length],
  none: chainView({ project: PID, chain: 3, read: { loaded: true, value: null, error: missing } }) }));
""")
    newer = {"kind": "newer", "text": NOT_AVAILABLE, "retry": False}
    assert out["bare"] == newer
    assert out["route"] == newer, "the service's default 404 sentence is an unknown path: a route it lacks"
    assert out["missing"]["status"] == 404 and out["chain3"] == {"kind": "gone", "text": "There is no chain #3 in this project.", "retry": False}, "no such chain: the page's words"
    assert out["other"] == {"kind": "failed", "text": "This could not be read.", "retry": True}, "any other failure: its own words are not drawn, and Try again"
    assert out["kept"] == ["ready", 4], "a later failure keeps the last answer drawn"
    assert out["none"] is None, "a chain that is not there has no view"


@needs_node
def test_a_message_waiting_on_an_open_decision_links_its_card_and_one_an_agent_resolved_says_who(tmp_path):
    out = node(tmp_path, WORLD + r"""
import { messageOf } from "@JS@/app/models/chain.js";
const PID = "000000000000";
const row = (await fromWorld("chains/2")).messages[0];
const states = new Map([["planning", "idle"], ["ada", "idle"], ["bruno", "idle"], ["clara", "working"]]);
const open = messageOf({ ...row, pending: 7 }, { project: PID, states, pending: [{ id: 7, status: "open", title: "pricing-cards: question" }] });
const delegated = messageOf({ ...row, pending: 101 }, { project: PID, states, pending: [{ id: 101, status: "resolved", resolving_agent: "clara", delegation: "clara-1" }],
  delegations: [{ id: "clara-1", words: "Answer a question about a pricing card." }] });
const gone = messageOf({ ...row, sender: "dora" }, { project: PID, states });
console.log(JSON.stringify({ open, delegated, gone: gone.from }));
""")
    assert out["open"]["waiting"] == {"title": "pricing-cards: question", "href": "#/p/000000000000/card/7"}
    assert out["delegated"]["resolution"] == {"by": "delegation", "agent": {"id": "clara", "name": "clara", "state": "working"}, "delegation": "Answer a question about a pricing card."}
    assert "waiting" not in out["delegated"]
    assert out["gone"] == {"id": "dora", "name": "dora", "state": "gone"}, "an agent no longer configured"


@needs_node
def test_the_mount_reads_the_chain_once_and_draws_its_head_and_messages(tmp_path):
    out = node(tmp_path, mount_prelude() + r"""
import { mount } from "@JS@/app/mount/chain.js";
const at = `#/p/${PID}/chain/1`;
const frame = createDesktopFrame({ backdrop });
const m = mount(context(at, { frame }));
m.update(context(at, { frame }));
await settle();
m.update(context(at, { frame }));
m.update(context(at, { frame }));
const el = frame.overlay.children[0];
const seen = { place: frame.overlay.attrs.class, region: el.attrs["aria-label"], failed: el.querySelectorAll(".wb-blk-tfail").length,
  entries: el.querySelectorAll(".pui-checkpoint").map((e) => e.textContent), head: el.querySelector(".wb-blk-cv-figs").textContent,
  audit: el.querySelector(".wb-blk-cv-audit").attrs.href, links: el.querySelectorAll(".wb-blk-name-link").map((a) => a.attrs.href) };
const escaped = esc(el);
const afterEscape = nav.slice();
nav.length = 0;
m.update(context(at, { frame }));
frame.overlay.children[0].querySelector(".wb-blk-icon-sm").click();
const afterClose = nav.slice();
m.dispose();
console.log(JSON.stringify({ seen, escaped, afterEscape, afterClose, registered, calls, released, gone: frame.overlay.children.length,
  chain: await fromWorld("chains/1") }));
""")
    seen, chain = out["seen"], out["chain"]
    assert seen["place"] == "wb-scr-overlay is-drawer" and seen["region"] == "Messages of this chain" and seen["failed"] == 0
    assert len(seen["entries"]) == len(chain["messages"]) == 4
    for entry, row in zip(seen["entries"], sorted(chain["messages"], key=lambda m: m["id"])):
        assert row["text"] in entry and row["kind"] in entry
    assert f"{chain['hop_count']} of {chain['hop_limit']}" in seen["head"] and chain["starter"] in seen["head"]
    assert seen["audit"] == f"#/p/{PID}/audit?chain=1"
    assert f"#/p/{PID}/agent/bruno" in seen["links"], "each agent's name links its drawer"
    assert out["escaped"] is True and out["afterEscape"] == [["close"]] and out["afterClose"] == [["close"]]
    assert out["registered"] == [[PID, "chain", PID, 1]], "one read, registered once over several draws"
    assert out["calls"] == [["chain", PID, 1]], "read once and nothing sent"
    assert out["released"] == [[PID, "chain"]] and out["gone"] == 0


@needs_node
def test_the_mount_says_not_available_with_no_try_again_when_the_service_lacks_the_route(tmp_path):
    out = node(tmp_path, mount_prelude(chain=[404, "not_found", "no such route, project or file"]) + r"""
import { mount } from "@JS@/app/mount/chain.js";
const at = `#/p/${PID}/chain/31`;
const frame = createDesktopFrame({ backdrop });
const m = mount(context(at, { frame }));
m.update(context(at, { frame }));
await settle();
m.update(context(at, { frame }));
const el = frame.overlay.children[0];
console.log(JSON.stringify({ note: el.querySelector(".wb-blk-pl-empty").textContent,
  shown: el.querySelectorAll("button").filter((b) => b.textContent === "Try again" && !b.hidden).length, text: el.textContent }));
""")
    assert out["note"] == NOT_AVAILABLE and out["shown"] == 0, "Q-1: one sentence, no command and no Try again"
    assert "This could not be read." not in out["text"]


@needs_node
def test_any_other_failure_draws_the_read_failed_with_try_again_which_reads_again(tmp_path):
    out = node(tmp_path, mount_prelude(chain=[500, "internal", "boom"]) + r"""
import { mount } from "@JS@/app/mount/chain.js";
const at = `#/p/${PID}/chain/1`;
const frame = createDesktopFrame({ backdrop });
const m = mount(context(at, { frame }));
m.update(context(at, { frame }));
await settle();
m.update(context(at, { frame }));
const el = frame.overlay.children[0];
const note = el.querySelector(".wb-blk-tfail .wb-blk-note-text").textContent;
const retry = el.querySelectorAll(".wb-blk-tfail button").filter((b) => !b.hidden);
FAILING.chain = null;
retry[0].click();
await settle();
m.update(context(at, { frame }));
console.log(JSON.stringify({ note, shown: retry.length, calls: calls.length, after: frame.overlay.children[0].querySelectorAll(".pui-checkpoint").length }));
""")
    assert out == {"note": "This could not be read.", "shown": 1, "calls": 2, "after": 4}


@needs_node
def test_the_mount_opens_the_view_in_the_phones_sheet(tmp_path):
    out = node(tmp_path, mount_prelude() + r"""
import { mount } from "@JS@/app/mount/chain.js";
const at = `#/p/${PID}/chain/2`;
const phone = createPhoneFrame({ backdrop });
const m = mount(context(at, { frame: phone, layout: "phone" }));
m.update(context(at, { frame: phone, layout: "phone" }));
await settle();
m.update(context(at, { frame: phone, layout: "phone" }));
const sheet = phone.shell.sheet.content();
console.log(JSON.stringify({ name: sheet.name, entries: sheet.el.querySelectorAll(".pui-checkpoint").length }));
""")
    assert out == {"name": "Messages of this chain", "entries": 2}


@needs_node
def test_the_shell_opens_a_chains_route_in_the_buildings_drawer(tmp_path):
    from test_interface_app_shell import prelude as shell_prelude
    out = node(tmp_path, shell_prelude(f"#/p/{PID}/chain/31") + r"""
// every client function the shell's prelude does not answer is a route this older service lacks: a 404 with the service's default sentence
const real = await import("@JS@/api.js");
for (const name of Object.keys(real)) if (name !== "threadsOpen" && !(name in api)) api[name] = async () => { throw new ApiError(404, "not_found", "no such route, project or file"); };
app.start();
await settle();
const s = app.state();
const drawer = one(".wb-scr-overlay");
console.log(JSON.stringify({ base: s.base, overlay: s.overlay, place: drawer.attrs.class, note: drawer.querySelector(".wb-blk-pl-empty").textContent }));
""")
    assert out == {"base": "world", "overlay": "chain", "place": "wb-scr-overlay is-drawer", "note": NOT_AVAILABLE}
