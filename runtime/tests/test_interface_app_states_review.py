"""What the review of the states of the panels asked (PAGE-STATES, parts 2, 3 and 6): the focus is never put by its place on a control that acts, a late
project slows nobody, a marked project's decision has no card, a Try again shows that it works, and a decision taken here never offers its words again.

The mounts run in the real shell over the kit's fake document, where a press of Enter is the click of the element that holds the focus.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_states_review.py
"""
from __future__ import annotations

import json

import pytest

import test_interface_app_card as cards
import test_interface_app_inbox as inbox
import test_interface_app_panel_states as panels
from test_interface_app_reads import needs_node
from test_interface_app_reads import run_node

PID, OTHER = inbox.PID, inbox.OTHER_PID
ACTS = ["approve", "reject", "answer", "release", "route", "cancel", "handOver", "verdict"]

# the pending list of one project fails while DOWN holds its id, and answers only its first `KEEP` rows once it answers again
TOOLS = r"""
const DOWN = new Set();
let KEEP = 100;
const pendingWas = api.pending;
api.pending = async (p) => {
  if (DOWN.has(p)) { calls.push(["pending", p]); throw new ApiError(500, "internal", "the service failed"); }
  const out = await pendingWas(p);
  return p === """ + json.dumps(PID) + r""" ? { ...out, pending: out.pending.slice(0, KEEP) } : out;
};
const place = () => one(".wb-scr-overlay");
const button = (label, node = place()) => all("button", node).find((b) => b.textContent === label);
const enter = () => document.activeElement.click();
const named = () => { const a = document.activeElement; return a === document.body ? "body" : a.getAttribute("aria-label") || a.textContent || a.tagName; };
const written = () => calls.filter((c) => """ + json.dumps(ACTS) + r""".includes(c[0])).map((c) => c.slice(0, 3));
const reload = async () => { writeHook({ method: "POST" }); await settle(); };
"""


def two(start: str = f"#/p/{PID}/inbox", **more) -> str:
    return cards.app_prelude(start, projects=inbox.TWO, pending={PID: inbox.PENDING, OTHER: inbox.PENDING}, items=inbox.both_items(), **more) + TOOLS


@needs_node
@pytest.mark.parametrize("keep", range(len(inbox.ROWS) + 1))
def test_a_second_enter_after_try_again_takes_no_decision(tmp_path, keep):
    seen = cards.node(tmp_path, two() + r"""
DOWN.add(""" + json.dumps(PID) + r""");
app.start();
await settle();
const again = button("Try again");
again.focus();
DOWN.clear(); KEEP = """ + str(keep) + r""";
enter(); await settle();
const first = named();
enter(); await settle();
console.log(JSON.stringify({ first, written: written() }));
""")
    assert seen["written"] == [], seen
    assert seen["first"] == "Close", seen


@needs_node
def test_a_focus_on_a_row_that_goes_lands_on_close_not_on_a_word(tmp_path):
    seen = cards.node(tmp_path, two() + r"""
app.start();
await settle();
const row = all(".wb-blk-inbox-row", place())[0];
row.focus();
PENDING[""" + json.dumps(OTHER) + r"""].pending = [];
PENDING[""" + json.dumps(PID) + r"""].pending = PENDING[""" + json.dumps(PID) + r"""].pending.slice(0, 1);
await reload();
console.log(JSON.stringify({ at: named(), written: written() }));
""")
    assert seen == {"at": "Close", "written": []}


@needs_node
@pytest.mark.parametrize("mark", [{"problem": "store", "message": panels.SAID, "config": {"accepted": False}}, {"config": {"accepted": False}}],
                         ids=["marked", "waits"])
def test_a_marked_projects_decision_has_no_card_above_its_note_and_keeps_what_was_typed(tmp_path, mark):
    question = next(iter(cards.items_of("question")[PID].values()))
    row = {**inbox.PENDING["pending"][0], "id": question["id"], "kind": question["kind"], "title": question["title"]}
    seen = cards.node(tmp_path, cards.app_prelude(f"#/p/{PID}/inbox", pending={PID: {"pending": [row]}}, items=cards.items_of("question")) + TOOLS + r"""
app.start();
await settle();
const field = () => one("input", place()) || one("textarea", place());
field().focus(); type(field(), "two loaves");
const entry = { ...ANSWERS.projects.projects[0] };
ANSWERS.projects = { projects: [{ ...entry, ...""" + json.dumps(mark) + r""" }] };
await reload();
const marked = { card: Boolean(one(".wb-blk-dcd", place())), words: all("[data-word]", place()).length, text: place().textContent };
ANSWERS.projects = { projects: [entry] };
await reload(); await settle();
console.log(JSON.stringify({ marked, back: field() ? field().value : null }));
""")
    assert not seen["marked"]["card"] and not seen["marked"]["words"], seen
    assert (panels.SAID if "problem" in mark else panels.WAITS) in seen["marked"]["text"], seen
    assert seen["back"] == "two loaves", seen


@needs_node
def test_a_late_project_is_asked_again_on_a_timer_of_its_own_and_the_signal_keeps_its_pace(tmp_path):
    out = run_node(tmp_path, r"""
const s = service();
const LATE = [{ id: P, name: "North", config: { accepted: true }, late: true }];
s.versions = { [P]: { version: 1 } };
s.projects = LATE;
const r = reads.createReads();
const timers = new Map();
let n = 0;
const w = r.watch({ hidden: () => false, setTimer: (fn, ms) => { timers.set(++n, { fn, ms }); return n; }, clearTimer: (id) => timers.delete(id), now: () => 0 });
const late = () => [...timers.values()].filter((t) => t.ms === 10000).length;
const wait = () => new Promise((res) => setTimeout(res, 40));
await w.start();
await r.reload("start");
await r.reload("change");
await wait();
const one = { late: late(), pace: [...timers.values()].filter((t) => t.ms !== 10000).map((t) => t.ms) };
const fire = async () => { const [id, t] = [...timers].find(([, t]) => t.ms === 10000); timers.delete(id); const mark = s.log.length; t.fn(); await wait(); return asked(s, mark)["/projects"] || 0; };
const again = await fire();
const still = late();
s.projects = [{ id: P, name: "North", config: { accepted: true } }];
const last = await fire();
const after = late();
r.stop();
console.log(JSON.stringify({ one, again, still, last, after }));
""")
    assert out == {"one": {"late": 1, "pace": [1000]}, "again": 1, "still": 1, "last": 1, "after": 0}


@needs_node
@pytest.mark.parametrize("phone", [False, True], ids=["computer", "phone"])
def test_a_service_unreachable_at_the_first_load_is_said_and_nothing_says_loading(tmp_path, phone):
    down = [0, "unreachable", "the service cannot be reached", None]
    body = cards.app_prelude(f"#/p/{PID}", failing={"projects": down, "versions": down})
    if phone:
        body = body.replace("const media = { matches: false", "const media = { matches: true", 1)
    seen = cards.node(tmp_path, body + r"""
app.start();
await settle(); await settle();
console.log(JSON.stringify({ loading: all(".wb-blk-loading").filter((n) => !n.hidden).map((n) => n.textContent), text: root.textContent }));
""")
    assert seen["loading"] == [] and "could not be read" in seen["text"], seen


@needs_node
def test_a_try_again_shows_that_it_works_in_the_inbox_and_the_guide(tmp_path):
    for start in (f"#/p/{PID}/inbox", f"#/p/{PID}/guide"):
        seen = panels.scene(tmp_path, "broke", r"""
await go(""" + json.dumps(start.split(PID, 1)[1]) + r""");
const again = button("Try again");
NOW.answer = null; NOW.ok = {};
const before = NOW.asked.length;
again.click(); await settle();
const busy = { off: button("Try again") ? button("Try again").attrs["aria-disabled"] || null : "gone" };
const asked = NOW.asked.length - before;
(button("Try again") || again).click(); await settle();
console.log(JSON.stringify({ ...busy, more: NOW.asked.length - before - asked }));
""")
        assert seen["off"] in ("true", "gone") and seen["more"] == 0, (start, seen)


@needs_node
def test_a_button_drawn_while_its_reads_are_out_is_born_off_and_comes_back(tmp_path):
    seen = cards.node(tmp_path, r"""
import "@FAKE@";
import { failure } from "@JS@/blocks/place-panel.js";
let done;
let runs = 0;
const retry = () => { runs += 1; return new Promise((res) => { done = res; }); };
const button = (node) => node.querySelector("button");
const first = button(failure("x", retry));
first.click();
const born = button(failure("x", retry));
born.click();
await new Promise((res) => setTimeout(res, 400));
const slow = [first.textContent, born.textContent, born.getAttribute("aria-disabled")];
done(); await new Promise((res) => setTimeout(res, 10));
console.log(JSON.stringify({ runs, slow, after: [born.textContent, born.getAttribute("aria-disabled"), first.getAttribute("aria-disabled")] }));
""")
    assert seen == {"runs": 1, "slow": ["Loading...", "Loading...", "true"], "after": ["Try again", None, None]}


@needs_node
def test_the_note_of_the_inbox_stands_in_one_block_with_its_try_again(tmp_path):
    seen = cards.node(tmp_path, two() + r"""
DOWN.add(""" + json.dumps(PID) + r""");
app.start();
await settle();
const block = button("Try again").parentElement;
console.log(JSON.stringify({ cls: block.getAttribute("class"), text: block.textContent }));
""")
    assert seen["cls"] == "wb-blk-tfail" and "could not be read" in seen["text"], seen


@needs_node
def test_the_receptions_drawer_has_one_name_while_it_loads_and_after(tmp_path):
    seen = cards.node(tmp_path, cards.app_prelude(f"#/p/{PID}/agent/planning") + r"""
let give;
const was = api.agents;
api.agents = (...args) => new Promise((res) => { give = () => res(was(...args)); });
app.start();
await settle();
const read = () => [one(".wb-blk-agd-name").textContent, one(".wb-scr-overlay").textContent.includes("planning")];
const loading = read();
give(); await settle();
console.log(JSON.stringify({ loading: loading[0], after: read()[0] }));
""")
    assert seen == {"loading": "Reception", "after": "Reception"}


@needs_node
def test_the_missing_credential_is_said_once_in_the_drawer(tmp_path):
    sentence = "The credential is in neither the environment nor the secret store."
    seen = cards.node(tmp_path, r"""
import { drawerOf } from "@JS@/app/models/drawer.js";
const loaded = (value) => ({ value, error: null, loaded: true });
const none = { value: null, error: null, loaded: false };
const held = (commands) => drawerOf({ project: "p", agent: "ada", now: new Date("2026-12-27T10:00:00Z"), agents: loaded({ agents: [{ name: "ada", enabled: true, mode: "auto" }] }),
  pending: loaded({ pending: [] }), status: loaded({ tasks: [], requests: [], held: [{ task_id: 1, agent: "ada", reason: "credential", next: """ + json.dumps(sentence) + r""", commands }] }),
  profile: none, conversation: none, memory: {} }).drawer.now.now.held;
console.log(JSON.stringify([held([{ name: "KEY", command: "openhora secret set KEY" }]), held([])]));
""")
    words = f"The access key of the model was not found or cannot be read. {sentence}"
    assert seen == [{"reason": words, "label": "Run in the terminal", "command": "openhora secret set KEY"}, {"reason": words}]


CARD = f"#/p/{PID}/card/"


@needs_node
@pytest.mark.parametrize("then", [[500, "internal", "internal error", None], [404, "not_found", "no pending decision 7", None]], ids=["broke", "gone"])
def test_a_decision_taken_here_and_opened_again_offers_no_word(tmp_path, then):
    plan = cards.items_of("question")
    (number, item), = plan[PID].items()
    seen = cards.node(tmp_path, cards.app_prelude(f"{CARD}{item['id']}", items=plan) + TOOLS + r"""
app.start();
await settle();
const field = one("input", place()) || one("textarea", place());
type(field, "two loaves");
FAILING.pendingItem = """ + json.dumps(then) + r""";
word("answered", place()).click(); await settle();
const taken = all("[data-word]", place()).map((b) => b.getAttribute("data-word"));
win.location.hash = `#/p/""" + PID + r"""`; await settle();
win.location.hash = """ + json.dumps(f"{CARD}{item['id']}") + r"""; await settle();
console.log(JSON.stringify({ taken, words: all("[data-word]", place()).map((b) => b.getAttribute("data-word")), text: place().textContent, written: written().length }));
""")
    assert seen["written"] == 1 and "answered" not in seen["words"], seen
    said = panels.FAILED if then[0] == 500 else f"There is no decision #{item['id']} in this project."
    assert said in seen["text"], seen


@needs_node
@pytest.mark.parametrize("then", [[404, "not_found", "no pending decision 7", None], [409, "refused", "no pending decision 7", None]], ids=["404", "409"])
def test_a_decision_that_is_gone_offers_no_word_though_it_was_read_before(tmp_path, then):
    plan = cards.items_of("question")
    (number, item), = plan[PID].items()
    then = [then[0], then[1], f"no pending decision {item['id']}", None]
    seen = cards.node(tmp_path, cards.app_prelude(f"{CARD}{item['id']}", items=plan) + TOOLS + r"""
app.start();
await settle();
const before = all("[data-word]", place()).length;
FAILING.pendingItem = """ + json.dumps(then) + r""";
await reload(); await settle();
console.log(JSON.stringify({ before, words: all("[data-word]", place()).length, text: place().textContent }));
""")
    assert seen["before"] and not seen["words"] and f"There is no decision #{item['id']} in this project." in seen["text"], seen


@needs_node
def test_a_marked_projects_drawer_keeps_the_focus_on_the_panel(tmp_path):
    seen = panels.scene(tmp_path, "held", r"""
await go("/agent/planning");
NOW.answer = null; NOW.ok = { ...READY, pendingItem: {}, conversation: { messages: [] } }; free(); await settle();
const chat = all('[role="tab"]', desk()).find((t) => t.textContent === "Chat");
chat.click(); await settle(); free(); await settle();
const field = one("textarea", desk());
field.focus();
await markedNow();
console.log(JSON.stringify({ field: Boolean(field), inside: desk().contains(at()), close: at() === closeOf(), said: desk().textContent.includes("cannot be read") }));
""")
    assert seen == {"field": True, "inside": True, "close": False, "said": True}


@needs_node
def test_a_card_that_goes_takes_its_hook_off_the_phones_sheet(tmp_path):
    seen = cards.node(tmp_path, r"""
import "@FAKE@";
import { createScreen } from "@JS@/screens/decision_card.js";
const hooks = new Set();
const frame = { el: document.createElement("div"), shell: {}, setOverlay() {}, overlay: document.createElement("div"),
  onSheetClose(fn) { hooks.add(fn); return () => hooks.delete(fn); } };
const screen = createScreen({ layout: "phone", frame });
const before = hooks.size;
screen.dispose();
console.log(JSON.stringify({ before, after: hooks.size }));
""")
    assert seen == {"before": 1, "after": 0}


# --- what the review planted and no test saw -------------------------------------------------------------------------------------------------------


@needs_node
@pytest.mark.parametrize("phone", [False, True], ids=["computer", "phone"])
def test_the_waiting_panel_of_another_decision_names_it(tmp_path, phone):
    seen = panels.scene(tmp_path, "held", r"""
const panel = () => one(""" + json.dumps(".wb-blk-psheet" if phone else ".wb-scr-overlay") + r""");
await go("/card/901");
const first = panel().textContent;
await go("/card/902");
console.log(JSON.stringify({ first, second: panel().textContent }));
""", phone=phone)
    assert "#901" in seen["first"] and "#902" in seen["second"] and "#901" not in seen["second"], seen


@needs_node
def test_the_waiting_panel_of_a_card_has_the_way_back_to_the_inbox(tmp_path):
    gone = [404, "not_found", "no pending decision 7", None]
    seen = cards.node(tmp_path, cards.app_prelude(f"#/p/{PID}/inbox", failing={"pendingItem": gone}) + TOOLS + r"""
app.start();
await settle();
all(".wb-blk-inbox-row", place()).at(-1).click(); await settle();
console.log(JSON.stringify({ text: place().textContent, back: all("button", place()).some((b) => b.textContent.includes("Back to the inbox")) }));
""")
    assert "There is no decision #" in seen["text"] and seen["back"], seen


@needs_node
def test_the_inbox_shows_no_count_of_nothing_beside_a_project_it_could_not_ask(tmp_path):
    seen = cards.node(tmp_path, cards.app_prelude(f"#/p/{PID}/inbox", projects=inbox.TWO, pending={PID: {"pending": []}, OTHER: {"pending": []}}) + TOOLS + r"""
DOWN.add(""" + json.dumps(OTHER) + r""");
app.start();
await settle();
const head = one(".wb-blk-card-head", place());
console.log(JSON.stringify({ head: head.textContent, text: place().textContent }));
""")
    assert "could not be read" in seen["text"] and "0" not in seen["head"], seen


@needs_node
def test_on_the_phone_the_loading_card_of_the_building_waits_before_it_shows(tmp_path):
    seen = panels.scene(tmp_path, "held", r"""
const invite = all('[role="status"]').find((n) => n.textContent.includes("Loading the agents..."));
console.log(JSON.stringify({ cls: invite ? invite.getAttribute("class") : "none" }));
""", phone=True)
    assert seen["cls"] == "wb-blk-late", seen


@needs_node
def test_a_part_that_asking_again_cannot_help_offers_no_try_again(tmp_path):
    seen = cards.node(tmp_path, r"""
import "@FAKE@";
import { coverPart } from "@JS@/app/mount/control.js";
const draw = (part) => { const panel = document.createElement("div"); const section = document.createElement("section"); section.setAttribute("aria-label", "A"); panel.append(section); coverPart(panel, part, () => {}); return panel.textContent; };
console.log(JSON.stringify([draw({ section: "A", kind: "error", text: "no", retry: false }), draw({ section: "A", kind: "error", text: "no" })]));
""")
    assert "Try again" not in seen[0] and "Try again" in seen[1], seen


@needs_node
def test_a_second_failure_in_the_control_room_leaves_the_focus_on_try_again(tmp_path):
    seen = panels.scene(tmp_path, "broke", r"""
await go("/control/connections");
const again = button("Try again");
again.focus();
NOW.answer = [429, "usage", ""];      // another error: the tab is drawn again
again.click(); await settle();
console.log(JSON.stringify({ drawn: button("Try again") !== again, at: at() === closeOf() ? "Close" : at().textContent }));
""")
    assert seen == {"drawn": True, "at": "Try again"}


@needs_node
def test_a_card_that_waits_is_another_panel_than_the_card_of_another_decision(tmp_path):
    """The focus on a word of one decision does not pass to the panel of another as if the two were the same thing."""
    seen = panels.scene(tmp_path, "held", r"""
NOW.answer = null; NOW.ok = { ...READY, pendingItem: """ + json.dumps(panels.QUESTION) + r""" };
await go("/card/""" + str(panels.QUESTION["id"]) + r""""); free(); await settle();
all("button", desk()).find((b) => b.attrs["data-word"]).focus();
NOW.ok = READY;
await go("/card/901");
console.log(JSON.stringify({ text: desk().textContent.includes("#901"), at: at() === closeOf() ? "Close" : at() === desk() ? "desk" : at().attrs["aria-label"] || at().tagName }));
""")
    assert seen == {"text": True, "at": "Close"}


@needs_node
def test_a_mark_that_comes_while_the_control_room_stands_read_is_drawn(tmp_path):
    """The mount alone, with reads that answer the same values both times: the mark is the one thing that differs between the two drawings."""
    seen = cards.node(tmp_path, r"""
import "@FAKE@";
import { mount } from "@JS@/app/mount/control.js";
import { createDesktopFrame } from "@JS@/screens/frame.js";
const frame = createDesktopFrame({ backdrop: () => document.createElement("div") });
const held = { value: undefined, error: null, loaded: false };
const ctx = (service) => ({ route: { name: "control", project: "p", tab: "connections" }, layout: "desk", frame, service, chrome: null, api: new Proxy({}, { get: () => () => {} }),
  reads: { use: () => ({ state: () => held, release() {}, reload: async () => {} }), project: () => ({}), can: () => true, pending: () => null },
  can: () => true, close() {}, replace() {}, go() {}, reload() {}, agentLook: () => undefined });
const mounted = mount(ctx({ state: "ok" }));
const before = frame.overlay.textContent;
mounted.update(ctx({ state: "ok", problem: true, message: """ + json.dumps(panels.SAID) + r""" }));
console.log(JSON.stringify({ before, after: frame.overlay.textContent }));
""")
    assert panels.SAID not in seen["before"] and panels.SAID in seen["after"], seen


@needs_node
def test_the_drawers_close_keeps_the_focus_when_the_head_is_drawn_again(tmp_path):
    """A browser drops the focus of a node that is moved; the fake document is made to do the same."""
    seen = cards.node(tmp_path, r"""
import { FakeNode } from "@FAKE@";
import { createAgentDrawer } from "@JS@/blocks/agent-drawer.js";
const leaves = (n) => { const a = document.activeElement; if (a && n && n.contains && n.parent && n.contains(a)) document.activeElement = null; };
for (const name of ["append", "replaceChildren"]) {
  const was = FakeNode.prototype[name];
  FakeNode.prototype[name] = function (...items) { if (name === "replaceChildren") this.children.forEach(leaves); items.forEach(leaves); return was.apply(this, items); };
}
{ const was = FakeNode.prototype.insertBefore; FakeNode.prototype.insertBefore = function (node, ref) { leaves(node); return was.call(this, node, ref); }; }
const drawer = createAgentDrawer({ onClose() {}, onTab() {}, onOpenDecision() {}, onReadAgain() {} });
const agent = { name: "ada", role: "" };
drawer.set({ state: "loading", agent });
const close = drawer.el.querySelector('[aria-label="Close"]');
close.focus();
drawer.set({ state: "closed", agent, said: { kind: "closed", text: "no", retry: false } });
console.log(JSON.stringify({ kept: document.activeElement === close }));
""")
    assert seen == {"kept": True}
