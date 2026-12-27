"""The focus of a panel that is drawn again is given back by a key and by nothing else (PAGE-STATES): the key says what the control is for and the id of its
thing. So Pause, Follow and Retry never pass to another agent or task, a row whose words change keeps the focus, a field keeps what is typed in it, and a
control whose thing is gone hands the focus to the panel's Close (a field to the panel).

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_focus_rule.py
"""
from __future__ import annotations

import json

import pytest

import test_interface_app_approvals_longform as longform
import test_interface_app_card as cards
import test_interface_app_states_review as review
from test_interface_app_reads import needs_node
from test_interface_app_reads import run_node as run_reads
from test_interface_blocks import run_node

NAMED = 'const named = () => { const a = document.activeElement; return a === document.body ? "body" : a.getAttribute("data-key") || a.getAttribute("aria-label") || a.textContent || a.tagName; };\n'


@needs_node
def test_a_key_is_the_only_way_back(tmp_path):
    seen = run_node(tmp_path, r"""
import "@FAKE@";
import { keepFocus } from "@JS@/blocks/children.js";
import { h } from "@JS@/dom.js";
const run = (before, after, at = 0) => {
  const close = h("button", { "aria-label": "Close" }), body = h("div"), panel = h("section", { class: "wb-blk" }, close, body);
  body.replaceChildren(...before());
  body.children[at].focus();
  keepFocus(body, () => body.replaceChildren(...after()));
  const a = document.activeElement;
  return a === close ? "Close" : a === body ? "panel" : a.getAttribute("data-key") || a.textContent || "body";
};
const b = (key, text, tag = "button") => h(tag, { "data-key": key, text });
console.log(JSON.stringify({
  moved: run(() => [b("a", "one")], () => [b("z", "x"), b("a", "one, 2 min")]),
  gone: run(() => [b("a", "one")], () => [b("b", "one")]),
  twice: run(() => [b("a", "one")], () => [b("a", "one"), b("a", "one")]),
  noKey: run(() => [h("a", { href: "#x", text: "same" })], () => [h("a", { href: "#x", text: "same" })]),
  tab: run(() => [h("button", { role: "tab", text: "Now" })], () => [h("button", { role: "tab", text: "Now" })]),
  field: run(() => [b("a", "", "textarea")], () => [b("b", "", "textarea")]),
}));
""")
    assert seen == {"moved": "a", "gone": "Close", "twice": "Close", "noKey": "Close", "tab": "Close", "field": "panel"}


DRAWER = r"""
import "@FAKE@";
import { createAgentDrawer } from "@JS@/blocks/agent-drawer.js";
const none = () => {};
const drawer = createAgentDrawer({ onClose: none, onTab: none, onFollow: none, onPause: none, onResume: none, onOpenDecision: none, onOpenTask: none, onReadAgain: none,
  onSend: none, onText: none, onCopy: none, onShowMore: none, href: (kind, id) => `#${kind}-${id}`, textOf: () => null });
const need = (id, age) => ({ id, label: `Decision ${id}, ${age}`, title: `Choose ${id}`, kind: "question", age });
const now = (needs) => ({ needs, now: { state: "ready", since: "", slots: { used: 0, total: 1 } }, tasks: [], timeline: { days: [] } });
const model = (name, { needs = [], scope = "p", tab = "Now", state = "ready", stopped = false } = {}) => ({ scope, state: "ready", tab, agent: { name, role: "r", state, stopped },
  now: now(needs), chat: { messages: [] } });
const find = (start) => [...drawer.el.querySelectorAll("button"), ...drawer.el.querySelectorAll("textarea")]
  .find((b) => (b.getAttribute("aria-label") || b.textContent || "").startsWith(start));
""" + NAMED


@needs_node
@pytest.mark.parametrize("word", ["Pause", "Follow"])
def test_pause_and_follow_never_pass_to_another_agent(tmp_path, word):
    seen = run_node(tmp_path, DRAWER + r"""
const word = """ + json.dumps(word) + r""";
const after = (first, next) => { drawer.set(first); find(word).focus(); drawer.set(next); return named(); };
console.log(JSON.stringify({
  same: after(model("ada"), model("ada", { state: "working" })),
  other: after(model("ada"), model("bruno")),
  project: after(model("ada"), model("ada", { scope: "q" })),
}));
""")
    assert seen["same"].startswith(word.lower()), seen
    assert seen["other"] == seen["project"] == "close", seen


@needs_node
def test_a_row_whose_age_and_neighbours_change_keeps_the_focus(tmp_path):
    seen = run_node(tmp_path, DRAWER + r"""
drawer.set(model("ada", { needs: [need(1, "2 h"), need(2, "3 h")] }));
find("Decision 2").focus();
drawer.set(model("ada", { needs: [need(3, "now"), need(1, "3 h"), need(2, "4 h")] }));
const kept = named();
drawer.set(model("ada", { needs: [need(3, "now")] }));
console.log(JSON.stringify({ kept, gone: named() }));
""")
    assert seen["kept"].endswith("decision 2") and seen["gone"] == "close", seen


@needs_node
def test_a_message_never_goes_into_another_agents_field(tmp_path):
    seen = run_node(tmp_path, DRAWER + r"""
drawer.set(model("ada", { tab: "Chat" }));
find("Message to ada").focus();
drawer.set(model("bruno", { tab: "Chat" }));
const a = document.activeElement;
console.log(JSON.stringify({ tag: a.tagName, label: a.getAttribute("aria-label") || "" }));
""")
    assert seen["tag"] != "TEXTAREA", seen


@needs_node
def test_retry_never_passes_to_another_task(tmp_path):
    seen = run_node(tmp_path, r"""
import "@FAKE@";
import { createTaskDetail } from "@JS@/blocks/task-detail.js";
const none = () => {};
const detail = createTaskDetail({ onClose: none, onRetry: none, onCopy: none });
""" + NAMED + r"""
const after = (next) => {
  detail.set({ scope: "p", task: { id: "1", state: "failed", title: "One" } });
  detail.el.querySelector(".wb-blk-tk-retry").focus();
  detail.set({ scope: "p", task: { id: "1", state: "failed", title: "One" }, ...next });
  return named();
};
console.log(JSON.stringify({
  same: after({ task: { id: "1", state: "failed", title: "One, renamed" } }),
  other: after({ task: { id: "2", state: "failed", title: "Two" } }),
  project: after({ scope: "q" }),
}));
""")
    assert seen == {"same": "retry p/1", "other": "close", "project": "close"}


@needs_node
def test_who_types_in_the_archives_search_loses_nothing(tmp_path):
    seen = run_node(tmp_path, r"""
import "@FAKE@";
import { createPlacePanel } from "@JS@/blocks/place-panel.js";
import { archiveView } from "@JS@/blocks/place-archive.js";
const panel = createPlacePanel({ onClose() {} });
const source = (id) => ({ id, type: "file", status: "ok", date: "1 Dec" });
const view = (ids) => archiveView({ state: "ready", sources: ids.map(source), query: "pri", canWrite: true }, {});
panel.set(view(["pricing", "private"]));
const field = () => panel.el.querySelector("input");
field().value = "pri";
field().focus();
panel.set(view(["pricing"]));
console.log(JSON.stringify({ kept: document.activeElement === field(), value: field().getAttribute("value") }));
""")
    assert seen == {"kept": True, "value": "pri"}


@needs_node
@pytest.mark.parametrize("view", ["open", "closed"])
def test_the_new_pill_keeps_the_focus_or_gives_it_to_the_lines(tmp_path, view):
    seen = run_node(tmp_path, r"""
import "@FAKE@";
import { createFeed } from "@JS@/blocks/feed.js";
const none = () => {};
const f = createFeed({ onTab: none, onJumpNew: none, onHandle: none, onDay: none, onSearch: none, onOpenLine: none, onBackToToday: none, onRetry: none, onCopy: none,
  onErase: none, onSend: none, agentHref: (a) => `#${a}` });
const line = { id: "1", time: "10:00", kind: "summary", text: "started", day: "2026-12-01" };
const model = (newCount) => ({ view: """ + json.dumps(view) + r""", tab: "feed", newCount, team: { items: [] },
  feed: { state: "ready", days: [{ value: "2026-12-01", label: "Today" }], day: "2026-12-01", lines: [line] } });
f.set(model(3));
const pill = () => f.el.querySelector(".wb-blk-feed-pill");
pill().focus();
f.set(model(4));
const kept = document.activeElement === pill();
f.set(model(0));
const a = document.activeElement;
console.log(JSON.stringify({ kept, at: a.getAttribute("class") || "", selected: a.getAttribute("aria-selected") }));
""")
    assert seen["kept"], seen
    assert "wb-blk-feed-list" in seen["at"] if view == "open" else seen["selected"] == "true", seen


@needs_node
def test_a_word_of_one_decision_never_passes_to_the_next(tmp_path):
    seen = cards.node(tmp_path, cards.MODEL + r"""
import { createDecisionCard } from "@JS@/blocks/decision-card.js";
const card = createDecisionCard({ onClose() {}, onWord() {}, agentHref: (a) => `#${a}` });
const one = m.cardOf(ITEMS.question, options);
const named = () => { const a = document.activeElement; return a.getAttribute("data-key") || a.tagName; };
const after = (next) => { card.set(one); card.el.querySelector("[data-word]").focus(); card.set(next); return named(); };
console.log(JSON.stringify({ same: after({ ...one, request: "another name" }), other: after({ ...one, id: one.id + 1 }) }));
""")
    assert seen["same"].endswith("answered") and seen["other"].endswith(" close"), seen


# --- what the review's planted faults showed no test held -------------------------------------------------------------------------------------------


@needs_node
def test_the_late_timer_asks_nothing_while_the_page_is_hidden_and_ends_with_the_watch(tmp_path):
    out = run_reads(tmp_path, r"""
const s = service();
s.versions = { [P]: { version: 1 } };
s.projects = [{ id: P, name: "North", config: { accepted: true }, late: true }];
const r = reads.createReads();
const timers = new Map();
let n = 0, away = false;
const w = r.watch({ hidden: () => away, setTimer: (fn, ms) => { timers.set(++n, { fn, ms }); return n; }, clearTimer: (id) => timers.delete(id), now: () => 0 });
const late = () => [...timers].filter(([, t]) => t.ms === 10000);
const wait = () => new Promise((res) => setTimeout(res, 40));
await w.start();
await r.reload("start");
await wait();
away = true;
const [id, t] = late()[0];
timers.delete(id);
const mark = s.log.length;
t.fn();
await wait();
const hidden = { asked: asked(s, mark)["/projects"] || 0, again: late().length };
r.stop();
console.log(JSON.stringify({ hidden, stopped: late().length }));
""")
    assert out == {"hidden": {"asked": 0, "again": 1}, "stopped": 0}


@needs_node
def test_a_decision_taken_here_is_still_told_when_the_read_says_it_is_gone(tmp_path):
    plan = cards.items_of("question")
    (number, item), = plan[review.PID].items()
    card = f"{review.CARD}{item['id']}"
    seen = cards.node(tmp_path, cards.app_prelude(card, items=plan) + review.TOOLS + r"""
app.start();
await settle();
const field = one("input", place()) || one("textarea", place());
type(field, "two loaves");
word("answered", place()).click(); await settle();
win.location.hash = `#/p/""" + review.PID + r"""`; await settle();
FAILING.pendingItem = [404, "not_found", "no pending decision """ + str(item["id"]) + r"""", null];
win.location.hash = """ + json.dumps(card) + r"""; await settle(); await reload(); await settle();
console.log(JSON.stringify({ text: place().textContent, words: all("[data-word]", place()).map((b) => b.getAttribute("data-word")), written: written().length }));
""")
    assert seen["written"] == 1 and "answered" not in seen["words"] and "Question answered" in seen["text"], seen


# What a browser does and the fake document does not: a node taken out of the page or moved loses the focus, and nothing inside a closed `details` takes it.
AS_A_BROWSER = r"""
{
  const proto = Object.getPrototypeOf(document.createElement("div"));
  const lose = (n) => { if (n && n.contains && document.activeElement && n.contains(document.activeElement)) document.activeElement = null; };
  const { focus, remove, replaceChildren, append, insertBefore } = proto;
  proto.focus = function () { for (let at = this.parent; at; at = at.parent) if (at.tagName === "DETAILS" && !at.open && this.tagName !== "SUMMARY") return; focus.call(this); };
  proto.remove = function () { if (this.parent) lose(this); remove.call(this); };
  proto.replaceChildren = function (...items) { this.children.forEach(lose); replaceChildren.apply(this, items); };
  proto.append = function (...items) { items.forEach((n) => { if (n && n.parent) lose(n); }); append.apply(this, items); };
  proto.insertBefore = function (node, ref) { if (node.parent) lose(node); insertBefore.call(this, node, ref); };
}
"""


@needs_node
def test_a_form_of_a_place_panel_keeps_the_focus_and_the_text_when_it_is_drawn_again(tmp_path):
    seen = run_node(tmp_path, r"""
import "@FAKE@";
import { createPlacePanel } from "@JS@/blocks/place-panel.js";
import { h } from "@JS@/dom.js";
""" + AS_A_BROWSER + r"""
const panel = createPlacePanel({ onClose() {} });
const form = h("input", { "data-key": "name" });
const view = (rows) => ({ title: "Routines", name: "Routines", body: [h("p", { text: rows }), form] });
panel.set(view("one"));
form.focus();
form.value = "brief";
panel.set(view("two"));
console.log(JSON.stringify({ focused: document.activeElement === form, value: form.value }));
""")
    assert seen == {"focused": True, "value": "brief"}


@needs_node
def test_new_routine_keeps_the_focus_and_the_text_when_a_routine_arrives(tmp_path):
    out = longform.keys(tmp_path, longform.preview_of(longform.ROUTINES[0], longform.HASH_A), AS_A_BROWSER + r"""
const details = () => panel().querySelector("details");
details().querySelector("summary").click();
details().open = true;
const name = [...details().walk()].find((n) => n.tagName === "INPUT");
name.focus();
type(name, "brief");
S.answers.routines = { routines: [{ ...S.answers.routines.routines[0], id: 70, name: "aaa" }, ...S.answers.routines.routines] };
await reads.reload("write");
await settle();
out.arrived = Boolean(rowOf(panel(), "aaa"));
out.focused = document.activeElement === name;
out.value = name.value;
""")
    assert out["arrived"], out
    assert out["focused"] and out["value"] == "brief", out


@needs_node
def test_two_rows_of_one_minute_never_share_a_key(tmp_path):
    seen = run_node(tmp_path, r"""
import "@FAKE@";
import { createTeam } from "@JS@/blocks/team.js";
import { teamItems } from "@JS@/app/models/team.js";
import { createChainView } from "@JS@/blocks/chain-view.js";
import { messageOf } from "@JS@/app/models/chain.js";
import { createAgentDrawer } from "@JS@/blocks/agent-drawer.js";
import { timelineOf } from "@JS@/app/models/drawer.js";
""" + NAMED + r"""
const none = () => {};
const out = {};
const after = (set, first, next, find) => { set(first); find().focus(); const before = named(); set(next); return [before, named()]; };
const at = (second) => `2026-12-27T10:00:0${second}Z`;
{
  const team = createTeam({ onErase: none, onSend: none, agentHref: (a) => "#" + a });
  const m = (id) => ({ id, role: "assistant", author: "ada", text: `line ${id}`, created_at: at(id) });
  const model = (...rows) => ({ project: "p", items: teamItems({ messages: rows }, { agents: ["ada"] }) });
  out.team = after((x) => team.set(x), model(m(1), m(2)), model(m(1), m(2), m(3)), () => team.el.querySelector("a"));
}
{
  const view = createChainView({ onClose: none, onBack: none, onRetry: none, agentHref: (a) => "#" + a, pathHref: (a) => "#" + a });
  const row = (id) => ({ id, sender: "ada", receiver: "bruno", kind: "request", text: `t${id}`, created_at: at(id), artifacts: [], provenance: "agent" });
  const model = (...rows) => ({ state: "ready", chain: { starter: "x", hops: 1, hopLimit: 5, spend: 0, budget: 1, stop: null },
    messages: rows.map((r) => messageOf(r, { project: "p", states: null })) });
  out.chain = after((x) => view.set(x), model(row(1), row(2)), model(row(1), row(2), row(3)), () => view.el.querySelector("li a"));
}
{
  const drawer = createAgentDrawer({ onClose: none, onTab: none, onFollow: none, onPause: none, onResume: none, onOpenDecision: none, onOpenTask: none,
    onReadAgain: none, onSend: none, onText: none, onCopy: none, onShowMore: none, href: (kind, id) => `#${kind}-${id}`, textOf: () => null });
  const entry = (second) => ({ agent: "ada", state: "working", room: "reception", at: at(second), step_kind: "read", step_target: `f${second}` });
  const model = (...rows) => ({ scope: "p", state: "ready", tab: "Now", agent: { name: "ada", role: "r", state: "working" }, now: { needs: [],
    now: { state: "working", since: "", slots: { used: 0, total: 1 } }, tasks: [],
    timeline: timelineOf("ada", { value: { day: "2026-12-27", entries: rows, opening: [] } }, new Date()) } });
  out.timeline = after((x) => drawer.set(x), model(entry(1), entry(2)), model(entry(1), entry(2), entry(3)), () => drawer.el.querySelector(".wb-blk-agd-tl a"));
}
console.log(JSON.stringify(out));
""")
    for where, (before, now) in seen.items():
        assert before == now and before not in ("close", "body"), (where, seen)
