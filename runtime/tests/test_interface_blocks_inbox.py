"""Tests of the inbox drawer block (UB-02): its pure model (groups, order, the words and the names), the drawer in its states, the expanded card, the keys,
and its rules. Offline: Node and the shared fake document, and the stylesheet's text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_blocks_inbox.py
"""
from __future__ import annotations

import re
from pathlib import Path

from test_interface_blocks import BLOCKS, CSS, EXPECTED_STATES, INTERFACE, declarations, needs_node, rule, run_node

# Every rule of the table of T-ub-2, in order: (selector, declarations).
RULES = [
    ('.wb-blk-drawer', 'box-sizing: border-box; display: flex; flex-direction: column; width: var(--wb-panel-narrow); max-height: 100%; background-color: var(--wb-raised); box-shadow: var(--wb-elev); color: var(--pui-text);'),
    ('.wb-blk-drawer .pui-card-header', 'background-color: transparent; color: var(--pui-text);'),
    ('.wb-blk-drawer .pui-card', 'background-color: var(--wb-raised);'),
    ('.wb-blk-card-head', 'display: flex; align-items: center; gap: 8px; flex: none;'),
    ('.wb-blk-card-head .wb-blk-t-title', 'flex: none;'),
    ('.wb-blk-head-gap', 'flex: 1;'),
    ('.wb-blk-icon-sm', 'width: 24px; height: 24px; box-sizing: border-box; padding: 0; justify-content: center;'),
    ('.wb-blk-drawer-body', 'display: flex; flex-direction: column; gap: 0; flex: 1 1 auto; min-height: 0; overflow-y: auto; scrollbar-width: thin; scrollbar-color: var(--pui-text-muted) transparent;'),
    ('.wb-blk-drawer-body.is-empty', 'align-items: center; justify-content: center; padding: 40px 12px;'),
    ('.wb-blk-empty', 'margin: 0; font-size: 14px; line-height: 1.5; color: var(--pui-text-muted);'),
    ('.wb-blk-group-label', 'margin: 12px 0 4px; padding: 0 4px; font-size: 12px; line-height: 1.5; font-weight: 600; color: var(--pui-text-muted);'),
    ('.wb-blk-group-label:first-child', 'margin-top: 0;'),
    ('.wb-blk-rows', 'margin: 0; padding: 0; list-style: none;'),
    ('.wb-blk-dcard + .wb-blk-rows', 'margin-top: 4px;'),
    ('.wb-blk-row-item', 'padding: 0;'),
    ('.wb-blk-inbox-row', 'box-sizing: border-box; width: 100%; display: grid; grid-template-columns: auto minmax(0, 1fr) auto auto; align-items: center; gap: 8px; min-height: var(--wb-control-h); padding: 8px; border: 1px solid transparent; border-radius: var(--pui-radius); background: transparent; color: var(--pui-text); font: inherit; text-align: left; cursor: pointer;'),
    ('.wb-blk-inbox-row:hover', 'background-color: var(--wb-sunken);'),
    ('.wb-blk-row-title', 'overflow: hidden; text-overflow: ellipsis; white-space: nowrap;'),
    ('.wb-blk-dcard-head', 'display: flex; align-items: center; gap: 8px;'),
    ('.wb-blk-who', 'flex: 1; min-width: 0; display: flex; align-items: center; gap: 6px;'),
    ('.wb-blk-avatar', 'position: relative; box-sizing: border-box; width: 32px; height: 32px; flex: none; display: grid; place-items: center;'),
    ('.wb-blk-avatar-art', 'display: block; width: 30px; height: 30px; border-radius: 4px; background-color: var(--wb-sunken);'),
    ('.wb-blk-avatar-mark', 'position: absolute; top: 0; right: 1px; box-sizing: border-box; width: 8px; height: 8px; border-radius: 2px; background-color: var(--pui-muted); box-shadow: 0 0 0 2px var(--wb-raised);'),
    ('.wb-blk-avatar-mark.is-waiting', 'background-color: var(--pui-warn);'),
    ('.wb-blk-name-link', 'min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: var(--wb-link); text-decoration: underline; text-decoration-thickness: 1px; text-underline-offset: 2px; text-decoration-color: var(--wb-link);'),
    ('.wb-blk-name-link:hover', 'text-decoration-thickness: 2px;'),
    ('.wb-blk-dcard-title', 'margin: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;'),
    ('.wb-blk-exact', 'display: flex; flex-direction: column; gap: 4px;'),
    ('.wb-blk-block', 'box-sizing: border-box; border-radius: var(--pui-radius); background-color: var(--wb-sunken); padding: 8px 10px; font-size: 13px; line-height: 1.5; white-space: pre-wrap; overflow-wrap: anywhere;'),
    ('.wb-blk-actions', 'display: flex; gap: 8px; justify-content: flex-end;'),
    ('.wb-blk-actions > .pui-btn', 'height: var(--wb-control-h); box-sizing: border-box;'),
    ('.wb-blk-tfail', 'display: flex; flex-direction: column; align-items: flex-start; gap: 8px; min-width: 0;'),
]


ITEMS = r"""
const NOW = new Date("2026-12-17T12:00:00Z");
const content = { label: "Exact content of the publish (what will be sent):", name: "Exact content of the publish",
  text: "Telegram · Northwind channel\nThe pricing page is live:  three plans, one clear price list. northwind.example/pricing",
  actions: [["approved", "Approve this content"], ["rejected", "Reject"]] };
const ITEMS = [
  { id: 11, project: "northwind-site", projectName: "Northwind site", kind: "effect", title: "Post the pricing launch on Telegram", agent: "bruno", createdAt: "2026-12-17T11:00:00Z", content },
  { id: 12, project: "northwind-site", projectName: "Northwind site", kind: "question", title: "Which plans go on the pricing page?", agent: "ada", createdAt: "2026-12-17T11:57:00Z" },
  { id: 21, project: "harbor-app", projectName: "Harbor app", kind: "review", title: "Review the release notes for 2.4", agent: "clara", createdAt: "2026-12-17T10:00:00Z" },
  { id: 31, project: "atlas-docs", projectName: "Atlas docs", kind: "plan", title: "Move the guides to the new layout", agent: "ada", createdAt: "2026-12-17T11:35:00Z" },
];
"""

MODEL = ITEMS + r"""
import { inboxGroups, expandedOf, kindLower, rowName, cardName, drawerName } from "@JS@/blocks/inbox-model.js";
const order = (groups) => groups.map((g) => [g.project, g.items.map((i) => i.id)]);
const noContent = ITEMS.map((i) => ({ ...i, content: undefined }));
const tie = [{ ...ITEMS[1], id: 9 }, { ...ITEMS[1], id: 7 }];
console.log(JSON.stringify({
  a: order(inboxGroups(ITEMS, "northwind-site")), b: order(inboxGroups(ITEMS, "atlas-docs")), tie: inboxGroups(tie, "northwind-site")[0].items.map((i) => i.id),
  expanded: expandedOf(inboxGroups(ITEMS, "northwind-site")).id, expandedNull: expandedOf(inboxGroups(noContent, "northwind-site")),
  kinds: ["plan", "question", "review", "effect", "acceptance", "your_document", "other", ""].map(kindLower),
  names: [rowName(ITEMS[1], NOW), rowName(ITEMS[2], NOW), rowName(ITEMS[3], NOW)], card: cardName(ITEMS[0]),
  drawer: [drawerName("ready", 4), drawerName("ready", 1), drawerName("ready", 0), drawerName("loading", 0), drawerName("error", 0)],
}));
"""


@needs_node
def test_the_order_of_the_inbox_and_the_words_and_names(tmp_path):
    o = run_node(tmp_path, MODEL)
    assert o["a"] == [["northwind-site", [11, 12]], ["harbor-app", [21]], ["atlas-docs", [31]]]
    assert o["b"] == [["atlas-docs", [31]], ["harbor-app", [21]], ["northwind-site", [11, 12]]]
    assert o["tie"] == [7, 9] and o["expanded"] == 11 and o["expandedNull"] is None
    assert o["kinds"] == ["plan", "question", "review", "effect", "acceptance", "your document", "other", "decision"]
    assert o["names"] == ["question, Which plans go on the pricing page?, Northwind site, 3 minutes", "review, Review the release notes for 2.4, Harbor app, 2 hours",
                          "plan, Move the guides to the new layout, Atlas docs, 25 minutes"]
    assert o["card"] == "effect from Bruno in Northwind site"
    assert o["drawer"] == ["Waiting for you, 4 decisions", "Waiting for you, 1 decision", "Waiting for you, 0 decisions", "Waiting for you, loading", "Waiting for you, the decisions could not be read"]


DRAWER = ITEMS + r"""
import "@FAKE@";
import { createInbox } from "@JS@/blocks/inbox.js";
const calls = [];
const mk = () => createInbox({ onClose: () => calls.push(["close"]), onOpenItem: (id) => calls.push(["open", id]), onAnswer: (id, v) => calls.push(["answer", id, v]), onRetry: () => calls.push(["retry"]), agentHref: (a) => "#/agent/" + a });
const press = (el, key) => (el.listeners.keydown || []).forEach((fn) => fn({ key, preventDefault() {}, stopPropagation() {} }));
const cls = (n) => (n.attrs && n.attrs.class) || "";
const d = mk(); d.set({ state: "ready", items: ITEMS, chosen: "northwind-site", now: NOW });
const el = d.el;
const body = el.children[1];
const head = el.children[0];
const rowInfo = (li) => { const b = li.children[0]; return { cls: cls(b), label: b.attrs["aria-label"], kids: b.children.map((c) => [cls(c), c.textContent, c.attrs.title || null]) }; };
const rowsOf = (ul) => ul.children.map(rowInfo);
const def = {
  el: [el.tagName, el.attrs.role, el.attrs["aria-label"], cls(el), el.attrs["aria-busy"] || null],
  head: head.children.map((c) => [c.tagName, cls(c), c.textContent, c.attrs["aria-label"] || null, c.attrs.title || null, c.children.map((x) => cls(x))]),
  body: body.children.map((c) => [c.tagName, cls(c), c.attrs.role || null, c.attrs["aria-level"] || null, c.attrs["aria-label"] || null, c.textContent && c.tagName !== "ARTICLE" && c.tagName !== "UL" ? c.textContent : ""]),
  rows: body.children.filter((c) => c.tagName === "UL").map(rowsOf),
};
const card = body.children[1];
const cardHead = card.children[0], cardBody = card.children[1];
const avatar = card.querySelector(".wb-blk-avatar"), link = card.querySelector(".wb-blk-name-link"), block = card.querySelector(".wb-blk-block");
const actions = card.querySelector(".wb-blk-actions").children;
const cardInfo = {
  label: card.attrs["aria-label"], cls: cls(card), headCls: cls(cardHead), headKids: cardHead.children.map((c) => [cls(c), c.textContent]),
  avatar: [avatar.attrs.role, avatar.attrs["aria-label"], avatar.attrs.title, avatar.children.map((c) => [cls(c), c.attrs["aria-hidden"] || null, c.children.length])],
  link: [link.tagName, link.attrs.href, link.textContent, link.attrs.title],
  noClose: card.querySelectorAll("button").map((b) => b.textContent).filter((t) => t === "Close").length, projectInCard: card.textContent.includes("Northwind site"),
  title: [cardBody.children[0].attrs.title, cardBody.children[0].textContent, cls(cardBody.children[0])],
  exactLabel: card.querySelector(".wb-blk-exact").children[0].textContent,
  block: [block.attrs.tabindex, block.attrs["aria-label"], block.textContent],
  actions: [...actions].map((b) => [b.textContent, cls(b)]),
};
actions[0].click(); actions[1].click();
const rowButtons = body.querySelectorAll(".wb-blk-inbox-row").map((b) => b.textContent);
const answered = calls.slice();
// keys
calls.length = 0;
const rows = body.querySelectorAll(".wb-blk-inbox-row");
rows[0].focus(); press(body, "ArrowDown"); const k1 = document.activeElement.attrs["aria-label"].split(",")[1];
press(body, "ArrowDown"); const k2 = document.activeElement.attrs["aria-label"].split(",")[1];
press(body, "Home"); const k3 = document.activeElement.attrs["aria-label"].split(",")[1];
press(body, "End"); const k4 = document.activeElement.attrs["aria-label"].split(",")[1];
press(el, "Escape"); rows[1].click();
const keys = { k: [k1, k2, k3, k4], calls: calls.slice() };
// text only
const x = mk(); x.set({ state: "ready", items: [{ ...ITEMS[0], title: "<b>x</b>", content: { ...ITEMS[0].content, text: "<img src=x>" } }], chosen: "northwind-site", now: NOW });
const tags = [...x.el.walk()].map((n) => n.tagName);
const textOnly = { title: x.el.querySelector(".wb-blk-dcard-title").textContent, block: x.el.querySelector(".wb-blk-block").textContent, tagsOk: !tags.includes("B") && !tags.includes("IMG") };
// the other states
const info = (s) => { const dd = mk(); dd.set(s); const e = dd.el; return { label: e.attrs["aria-label"], busy: e.attrs["aria-busy"] || null, badge: e.children[0].children.filter((c) => cls(c).includes("pui-badge")).map((c) => [cls(c), c.textContent]),
  body: [cls(e.children[1]), e.children[1].children.map((c) => [c.tagName, cls(c), c.attrs.role || null, c.textContent])], note: e.querySelector(".wb-blk-note") && [e.querySelector(".wb-blk-note").attrs.role, e.querySelector(".wb-blk-note").children[0].attrs.class, e.querySelector(".wb-blk-note").textContent], retry: !!e.querySelector(".pui-btn.pui-outline") }; };
calls.length = 0;
const empty = info({ state: "ready", items: [], chosen: "northwind-site", now: NOW });
const closedAtZero = calls.slice();
const loading = info({ state: "loading", items: [], chosen: null, now: NOW });
const err = mk(); err.set({ state: "error", items: [], chosen: null, now: NOW });
calls.length = 0; const retryBtn = err.el.querySelector(".wb-blk-tfail").children[1]; retryBtn.click();
const error = { ...info({ state: "error", items: [], chosen: null, now: NOW }), retryText: retryBtn.textContent, retryCalls: calls.slice() };
// at zero the drawer closes by itself, also when a later read drops the count to 0
calls.length = 0; const live = mk(); live.set({ state: "ready", items: ITEMS, chosen: "northwind-site", now: NOW }); const noneYet = calls.length; live.set({ state: "ready", items: [], chosen: "northwind-site", now: NOW });
console.log(JSON.stringify({ def, cardInfo, rowButtons, answered, keys, textOnly, empty, closedAtZero, loading, error, zeroClose: [noneYet, calls.slice()] }));
"""


@needs_node
def test_the_drawers_states_card_and_keys(tmp_path):
    o = run_node(tmp_path, DRAWER)
    d = o["def"]
    assert d["el"] == ["SECTION", "region", "Waiting for you, 4 decisions", "wb-blk pui-card wb-blk-drawer", None]
    assert [h[0] for h in d["head"]] == ["H2", "SPAN", "SPAN", "BUTTON"]
    assert d["head"][0][1:3] == ["wb-blk-t-title", "Waiting for you"] and d["head"][1][1:3] == ["pui-badge pui-soft pui-theme pui-rounded-full", "4"] and d["head"][2][1] == "wb-blk-head-gap"
    assert d["head"][3][1] == "pui-btn pui-link pui-surface wb-blk-icon-sm" and d["head"][3][3:5] == ["Close", "Close"] and d["head"][3][5][0].split()[1] == "wb-icon-x"
    kinds = [(b[0], b[1], b[2], b[3], b[4]) for b in d["body"]]
    assert kinds[0] == ("DIV", "wb-blk-group-label", "heading", "3", None) and d["body"][0][5] == "Northwind site"
    assert kinds[1][0] == "ARTICLE" and kinds[1][1] == "pui-card wb-blk-dcard" and kinds[1][4] == "effect from Bruno in Northwind site"
    assert [(b[0], b[5] if b[0] == "DIV" else "") for b in d["body"]] == [("DIV", "Northwind site"), ("ARTICLE", ""), ("UL", ""), ("DIV", "Harbor app"), ("UL", ""), ("DIV", "Atlas docs"), ("UL", "")]
    assert d["body"][2][1] == "pui-list wb-blk-rows"
    first = d["rows"][0][0]
    assert first["label"] == "question, Which plans go on the pricing page?, Northwind site, 3 minutes" and first["cls"] == "wb-blk-inbox-row wb-blk-inset-focus"
    assert [k[1] for k in first["kids"]] == ["question", "Which plans go on the pricing page?", "3 min", ""] and first["kids"][1][2] == "Which plans go on the pricing page?"
    assert first["kids"][0][0] == "pui-badge pui-soft pui-warn" and first["kids"][3][0].split()[1] == "wb-icon-chevron-right"
    assert d["rows"][1][0]["kids"][2][1] == "2 h" and d["rows"][2][0]["kids"][2][1] == "25 min"
    c = o["cardInfo"]
    assert c["label"] == "effect from Bruno in Northwind site" and c["headCls"] == "pui-card-header wb-blk-dcard-head"
    assert c["headKids"][0] == ["pui-badge pui-soft pui-warn", "effect"] and c["headKids"][1][0] == "wb-blk-who" and c["headKids"][2] == ["wb-blk-t-small", "1 h"]
    assert c["avatar"] == ["img", "Bruno, waiting for you", "Bruno, waiting for you", [["wb-blk-avatar-art", None, 0], ["wb-blk-avatar-mark is-waiting", "true", 0]]]
    assert c["link"] == ["A", "#/agent/bruno", "Bruno", "Bruno"]
    assert c["noClose"] == 0 and c["projectInCard"] is False
    assert c["title"] == ["Post the pricing launch on Telegram"] * 2 + ["wb-blk-t-name wb-blk-dcard-title"]
    assert c["exactLabel"] == "Exact content of the publish (what will be sent):"
    assert c["block"][0] == "0" and c["block"][1] == "Exact content of the publish" and "The pricing page is live:  three plans" in c["block"][2] and "\n" in c["block"][2]
    assert c["actions"] == [["Reject", "pui-btn pui-outline pui-surface"], ["Approve this content", "pui-btn pui-solid pui-theme"]]
    assert o["answered"] == [["answer", 11, "rejected"], ["answer", 11, "approved"]]
    assert not any("Approve" in t or "Reject" in t for t in o["rowButtons"])
    assert [k.strip() for k in o["keys"]["k"]] == ["Review the release notes for 2.4", "Move the guides to the new layout", "Which plans go on the pricing page?", "Move the guides to the new layout"]
    assert o["keys"]["calls"] == [["close"], ["open", 21]]
    assert o["textOnly"] == {"title": "<b>x</b>", "block": "<img src=x>", "tagsOk": True}
    e = o["empty"]
    assert e["label"] == "Waiting for you, 0 decisions" and e["badge"] == [["pui-badge pui-soft pui-muted pui-rounded-full", "0"]] and "is-empty" in e["body"][0]
    assert e["body"][1] == [["P", "wb-blk-empty", None, "Nothing waits for you."]]
    ld = o["loading"]
    assert ld["label"] == "Waiting for you, loading" and ld["busy"] == "true" and ld["badge"] == [] and ld["body"][1][0][2] == "status" and ld["body"][1][0][3] == "Loading the projects..."
    er = o["error"]
    assert er["label"] == "Waiting for you, the decisions could not be read" and er["badge"] == []
    assert er["note"][0] == "alert" and er["note"][1].split()[1] == "wb-icon-circle-alert" and er["note"][2] == "The decisions could not be read."
    assert er["retryText"] == "Try again" and er["retryCalls"] == [["retry"]]


@needs_node
def test_the_drawer_stays_open_and_empty_when_the_count_drops_to_zero(tmp_path):
    # decided by the maintainer on 2026-12-17, reversing the earlier answer to OPEN-6: no close handler is called at 0
    o = run_node(tmp_path, DRAWER)
    assert o["zeroClose"] == [0, []] and o["closedAtZero"] == []
    e = o["empty"]
    assert e["label"] == "Waiting for you, 0 decisions" and "is-empty" in e["body"][0] and e["body"][1] == [["P", "wb-blk-empty", None, "Nothing waits for you."]]
    assert e["badge"] == [["pui-badge pui-soft pui-muted pui-rounded-full", "0"]]


HOSTED = ITEMS + r"""
import "@FAKE@";
import { createInbox } from "@JS@/blocks/inbox.js";
const calls = [];
const asked = [];
const slot = document.createElement("section");
slot.setAttribute("class", "hosted-card");
slot.append("the caller's card");
const hosted = (id) => { asked.push(id); return id === 21 || id === 11 ? slot : null; };
const mk = (extra) => createInbox({ onClose: () => calls.push(["close"]), onOpenItem: (id) => calls.push(["open", id]), onAnswer: (id, v) => calls.push(["answer", id, v]),
  onRetry: () => calls.push(["retry"]), agentHref: (a) => "#/agent/" + a, ...extra });
const read = (d) => {
  const body = d.el.children[1];
  return { kids: body.children.map((c) => c.tagName + (c.attrs.class ? "." + c.attrs.class.split(" ")[0] : "")), holds: body.contains(slot),
    actions: body.querySelectorAll("button").map((b) => b.textContent).filter((t) => t === "Approve this content" || t === "Reject"),
    cards: body.querySelectorAll("article").length, rows: body.querySelectorAll(".wb-blk-inbox-row").length };
};
// the first decision, hosted: the caller's element stands in the expanded slot, in place of the block's card and its answer buttons
const first = mk({ hosted }); first.set({ state: "ready", items: ITEMS, chosen: "northwind-site", now: NOW });
const firstOut = { ...read(first), asked: asked.slice() };
// a decision with no content of the block's, named by expandedId and hosted: it is expanded all the same
asked.length = 0;
const bare = ITEMS.map((i) => ({ ...i, content: undefined }));
const named = mk({ hosted }); named.set({ state: "ready", items: bare, chosen: "northwind-site", now: NOW, expandedId: 21 });
const namedOut = { ...read(named), asked: asked.slice() };
// the caller hosts nothing for that id: the block's own card as before
const own = mk({ hosted: () => null }); own.set({ state: "ready", items: ITEMS, chosen: "northwind-site", now: NOW });
// null expands none: the caller is not asked
asked.length = 0;
const none = mk({ hosted }); none.set({ state: "ready", items: ITEMS, chosen: "northwind-site", now: NOW, expandedId: null });
console.log(JSON.stringify({ first: firstOut, named: namedOut, own: read(own), none: { ...read(none), asked: asked.slice() }, calls }));
"""


@needs_node
def test_a_hosted_element_stands_in_the_expanded_slot_and_the_block_draws_no_answer_button(tmp_path):
    o = run_node(tmp_path, HOSTED)
    f = o["first"]
    assert f["asked"] == [11] and f["holds"], "the caller is asked for the expanded decision and its element stands in the drawer"
    assert f["kids"][:3] == ["DIV.wb-blk-group-label", "SECTION.hosted-card", "UL.pui-list"], "the hosted element stands where the card stood, before the rows"
    assert f["actions"] == [] and f["cards"] == 0, "the block draws no card and no answer button of its own where a hosted element is given"
    assert f["rows"] == 3
    n = o["named"]
    assert n["asked"] == [21] and n["holds"] and n["actions"] == [] and n["rows"] == 3, "a hosted decision is expanded even without the block's content"
    assert o["own"]["cards"] == 1 and o["own"]["actions"] == ["Reject", "Approve this content"] and not o["own"]["holds"], "no element given: the block's card"
    assert o["none"]["asked"] == [] and o["none"]["cards"] == 0 and o["none"]["rows"] == 4 and not o["none"]["holds"]
    assert o["calls"] == [], "drawing calls no handler"


def strip_comments(text: str) -> str:
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"(?m)//.*$", "", text)


def test_the_drawer_is_text_only_and_sends_nothing():
    for name in ("inbox.js", "inbox-model.js"):
        text = (BLOCKS / name).read_text(encoding="utf-8")
        for target in re.findall(r"""from\s+["']([^"']+)["']""", text):
            assert target in {"../dom.js", "../format.js", "../frame/icons.js", "../frame/arrows.js"} or re.fullmatch(r"\./[a-z-]+\.js", target), f"{name} imports {target}"
            assert "cards.js" not in target and "api.js" not in target
        code = strip_comments(text)
        for word in ("innerHTML", "insertAdjacentHTML", "outerHTML", "sha256"):
            assert word not in code, f"{name} holds {word}"
        assert not re.search(r"\.hash\b|\bhash\s*:", code), name


def test_the_inbox_rules():
    css = CSS.read_text(encoding="utf-8")
    assert len({s for s, _ in RULES}) == len(RULES)
    for selector, text in RULES:
        assert rule(selector, css) == declarations(text), selector
    assert "/* --- UB-02 the inbox --- */" in css and css.index("UB-01 the top bar") < css.index("UB-02 the inbox")


def test_the_gallery_draws_the_open_empty_drawer():
    # decided by the maintainer on 2026-12-17: the open empty drawer is drawn, after the default state
    assert [s for s in EXPECTED_STATES if s.startswith("ub-02/")] == ["ub-02/default", "ub-02/empty", "ub-02/loading", "ub-02/error"]   # a later block's states follow them


# --- the live section of the gallery: the bar and the drawer wired together ---------------------------------------------------

LIVE = r"""
import "@FAKE@";
import { buildLive } from "@DEMO@/gallery.js";
const press = (el, key) => (el.listeners.keydown || []).forEach((fn) => fn({ key, preventDefault() {}, stopPropagation() {} }));
const section = document.createElement("section");
const head = document.createElement("div"); head.setAttribute("class", "wb-gal-live-head"); section.append(head);
const live = buildLive(section);
const button = () => section.querySelector(".wb-blk-inbox");
const box = section.querySelector(".wb-gal-live-drawer");
const snap = () => ({ hidden: box.hidden, expanded: button().attrs["aria-expanded"], rows: section.querySelectorAll(".wb-blk-inbox-row").length, cards: section.querySelectorAll(".wb-blk-dcard").length,
  label: live.inbox.el.attrs["aria-label"], badge: (section.querySelector(".pui-rounded-full") || { textContent: null }).textContent, empty: (section.querySelector(".wb-blk-empty") || { textContent: null }).textContent,
  disabled: "disabled" in button().attrs, focus: document.activeElement && document.activeElement.attrs && document.activeElement.attrs["aria-label"] });
const closedAtStart = snap();
button().click(); const opened = snap();
press(live.inbox.el, "Escape"); const afterEscape = snap();
const buttonFocused = document.activeElement === button();
button().click(); button().click(); const toggled = snap();
button().click(); live.inbox.el.querySelector(".wb-blk-icon-sm").click(); const afterClose = snap();
// open the drawer, open a row into its card and collapse it again
button().click();
section.querySelector(".wb-blk-inbox-row").click(); const rowOpened = section.querySelectorAll(".wb-blk-dcard").length;
const sawCollapse = !!section.querySelector(".wb-blk-dcard .wb-blk-icon-sm");
section.querySelector(".wb-blk-dcard .wb-blk-icon-sm").click(); const collapsed = section.querySelectorAll(".wb-blk-dcard").length;
// answer every decision, one after the other
const counts = [];
for (let i = 0; i < 4; i++) {
  section.querySelector(".wb-blk-inbox-row").click();
  section.querySelector(".wb-blk-actions .pui-solid").click();
  counts.push(section.querySelectorAll(".wb-blk-inbox-row").length);
}
const emptied = snap();
const reset = section.querySelectorAll("button").find((b) => b.textContent === "Reset"); reset.click(); const restored = snap();
console.log(JSON.stringify({ closedAtStart, opened, afterEscape, buttonFocused, toggled, afterClose, rowOpened, sawCollapse, collapsed, counts, emptied, restored }));
"""


@needs_node
def test_the_inbox_button_opens_the_drawer_and_escape_closes_it(tmp_path):
    o = run_node(tmp_path, LIVE.replace("@DEMO@", (INTERFACE / "demo").as_uri()))
    assert o["closedAtStart"]["hidden"] is True and o["closedAtStart"]["expanded"] == "false"
    assert o["opened"]["hidden"] is False and o["opened"]["expanded"] == "true" and o["opened"]["rows"] == 3 and o["opened"]["cards"] == 1 and o["opened"]["badge"] == "4"
    assert o["opened"]["focus"] == "Close", "the focus moves into the drawer when it opens"
    assert o["afterEscape"]["hidden"] is True and o["afterEscape"]["expanded"] == "false" and o["buttonFocused"] is True, "Escape closes it and the focus goes back to the button"
    assert o["toggled"]["hidden"] is True, "the button opens and closes it"
    assert o["afterClose"]["hidden"] is True
    assert o["rowOpened"] == 1 and o["sawCollapse"] is True and o["collapsed"] == 0


@needs_node
def test_answering_every_decision_leaves_the_drawer_open_and_empty(tmp_path):
    # decided by the maintainer on 2026-12-17: the drawer stays open at 0, shows "Nothing waits for you." and the button stays enabled
    o = run_node(tmp_path, LIVE.replace("@DEMO@", (INTERFACE / "demo").as_uri()))
    assert o["counts"] == [3, 2, 1, 0]
    e = o["emptied"]
    assert e["hidden"] is False and e["empty"] == "Nothing waits for you." and e["badge"] == "0" and e["disabled"] is False and e["label"] == "Waiting for you, 0 decisions"
    assert (o["restored"]["rows"], o["restored"]["cards"], o["restored"]["badge"]) == (3, 1, "4")


BUST_JS = """
import "@FAKE@";
import { bust, bustBuf, BUST_ART, BUST_SHOWN } from "@JS@/blocks/bust.js";
import { createInbox } from "@JS@/blocks/inbox.js";
import { LOOKS, INBOX } from "@DEMO@/gallery-data.js";
const hex = (b, x, y) => { const i = (y * b.w + x) * 4; return "#" + [0, 1, 2].map((k) => b.data[i + k].toString(16).padStart(2, "0")).join(""); };
const opaque = (b, x, y) => b.data[(y * b.w + x) * 4 + 3] === 255;
const out = { shown: BUST_SHOWN, size: BUST_ART, looks: {} };
for (const [name, look] of Object.entries(LOOKS)) {
  const b = bustBuf(look);
  const rows = [16, 17, 18, 19].map((y) => { let n = 0, first = -1, last = -1; for (let x = 0; x < b.w; x++) if (opaque(b, x, y)) { n += 1; if (first < 0) first = x; last = x; } return [n, first, last]; });
  const edge = [];
  for (let x = 7; x <= 12; x++) edge.push(hex(b, x, 19));
  edge.push(hex(b, 4, 18), hex(b, 15, 18));
  out.looks[name] = { w: b.w, h: b.h, rows, edge: [...new Set(edge)] };
}
let painted = null;
const canvas = bust(LOOKS.bruno, { paint: (c, b) => { painted = [b.w, b.h]; } });
out.canvas = [canvas.attrs.width, canvas.attrs.height, canvas.attrs.class, canvas.attrs["aria-hidden"], painted];
const none = () => {};
const inbox = createInbox({ onClose: none, onOpenItem: none, onAnswer: none, onRetry: none, agentHref: () => "#", agentLook: (a) => LOOKS[a] });
inbox.set({ state: "ready", chosen: INBOX.chosen, now: new Date(INBOX.now), items: INBOX.items });
const art = inbox.el.querySelector(".wb-blk-avatar").children[0];
out.card = [art.tagName, art.attrs.width, art.attrs.height];
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_bust_is_20_art_pixels_with_a_rounded_closed_bottom_shown_at_30px(tmp_path):
    """OPEN-3 (design-system.md:84, rule 51): the renderer's 20 x 20 bust, its bottom rows 18, 16, 12 and 6 px wide closed in #272b3b, shown whole at 30 px."""
    got = run_node(tmp_path, BUST_JS.replace("@DEMO@", (INTERFACE / "demo").as_uri()))
    assert got["size"] == 20 and got["shown"] == 30
    for name, look in got["looks"].items():
        assert [look["w"], look["h"]] == [20, 20], name
        # the runs kept are 18, 16, 12 and 6 wide; the figure itself is 14 wide at its two upper rows, so those show 14 opaque pixels, never more than the run
        widths = [r[0] for r in look["rows"]]
        assert widths[2:] == [12, 6] and all(w <= k for w, k in zip(widths, [18, 16, 12, 6])), (name, look["rows"])
        assert look["rows"][3][1:] == [7, 12] and look["rows"][2][1:] == [4, 15], (name, look["rows"])
        assert set(look["edge"]) == {"#272b3b"}, (name, look["edge"])
    assert got["canvas"] == ["20", "20", "wb-blk-avatar-art wb-blk-bust", "true", [20, 20]]
    assert got["card"] == ["CANVAS", "20", "20"]
    css = rule(".wb-blk-bust")
    assert css["image-rendering"] == "pixelated" and css["border-radius"] == "0" and css["background-color"] == "transparent"
    assert rule(".wb-blk-avatar-art")["width"] == "30px" and rule(".wb-blk-avatar-art")["height"] == "30px"


def decode_png_rgba(path) -> tuple[int, int, bytes]:
    """The pixels of an 8-bit RGBA, non-interlaced PNG (the only kind the fixture is), with no image library."""
    import struct
    import zlib

    data = path.read_bytes()
    pos, idat, width, height = 8, b"", 0, 0
    while pos < len(data):
        size, kind = struct.unpack(">I4s", data[pos:pos + 8])
        chunk = data[pos + 8:pos + 8 + size]
        if kind == b"IHDR":
            width, height, depth, colour, _, _, interlace = struct.unpack(">IIBBBBB", chunk)
            assert (depth, colour, interlace) == (8, 6, 0)
        if kind == b"IDAT":
            idat += chunk
        pos += 12 + size
    raw, stride, prev, out, at = zlib.decompress(idat), width * 4, bytearray(width * 4), [], 0
    for _ in range(height):
        kind, line, at = raw[at], bytearray(raw[at + 1:at + 1 + width * 4]), at + 1 + stride
        for x in range(stride):
            a = line[x - 4] if x >= 4 else 0
            b = prev[x]
            c = prev[x - 4] if x >= 4 else 0
            if kind == 1:
                line[x] = (line[x] + a) & 255
            elif kind == 2:
                line[x] = (line[x] + b) & 255
            elif kind == 3:
                line[x] = (line[x] + ((a + b) >> 1)) & 255
            elif kind == 4:
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                line[x] = (line[x] + (a if pa <= pb and pa <= pc else (b if pb <= pc else c))) & 255
        out.append(bytes(line))
        prev = line
    return width, height, b"".join(out)


@needs_node
def test_bruno_s_bust_is_the_canvas_s_bust_pixel_for_pixel(tmp_path):
    """The canvas's own 20 x 20 RGBA bust of Bruno (fictional art, kept as a fixture) equals what the renderer, the crop and the rounded bottom give: 0 differing pixels."""
    width, height, expected = decode_png_rgba(Path(__file__).parent / "fixtures" / "bust-bruno-canvas.png")
    assert (width, height) == (20, 20)
    got = run_node(tmp_path, """
import "@FAKE@";
import { bustBuf } from "@JS@/blocks/bust.js";
import { LOOKS } from "@DEMO@/gallery-data.js";
const b = bustBuf(LOOKS.bruno);
console.log(JSON.stringify({ w: b.w, h: b.h, data: Array.from(b.data) }));
""".replace("@DEMO@", (INTERFACE / "demo").as_uri()))
    assert (got["w"], got["h"]) == (20, 20)
    mine = bytes(got["data"])
    differing = [i // 4 for i in range(0, 1600, 4) if mine[i:i + 4] != expected[i:i + 4] and not (mine[i + 3] == 0 and expected[i + 3] == 0)]
    assert differing == [], f"{len(differing)} pixels differ, first at {differing[:5]}"
