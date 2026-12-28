"""Tests of the agent drawer block (UB-08): its pure words, the drawer in its states (Now, Chat, Profile, Settings, loading, paused, the reception, an agent
not in the configuration), the keys, the composer, the command block, the erase dialogs, its icons, its rules and its gallery section. Offline: Node and the
shared fake document, and the stylesheet's text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_blocks_agent_drawer.py
"""
from __future__ import annotations

import re

from test_interface_blocks import BLOCKS, CSS, EXPECTED_STATES, INTERFACE, declarations, needs_node, rule, run_node, strip_comments

MODULES = ["agent-model.js", "agent-parts.js", "agent-now.js", "agent-chat.js", "agent-profile.js", "agent-settings.js", "agent-drawer.js"]
DEMO_MODULE = INTERFACE / "demo" / "gallery-agent_drawer.js"

WRAPPER = '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
# the boards' own drawings of the twelve new icons (UB-08 and UB-08b), as files of icons/
ICONS = {
    "arrow-right": '<path d="M5 12h14"/><path d="m12 5 7 7-7 7"/>',
    "book-open": '<path d="M2 3h6a4 4 0 0 1 4 4v14a3 3 0 0 0-3-3H2z"/><path d="M22 3h-6a4 4 0 0 0-4 4v14a3 3 0 0 1 3-3h7z"/>',
    "circle": '<circle cx="12" cy="12" r="10"/>',
    "circle-check": '<circle cx="12" cy="12" r="10"/><path d="m9 12 2 2 4-4"/>',
    "circle-pause": '<circle cx="12" cy="12" r="10"/><line x1="10" x2="10" y1="15" y2="9"/><line x1="14" x2="14" y1="15" y2="9"/>',
    "circle-x": '<circle cx="12" cy="12" r="10"/><path d="m15 9-6 6"/><path d="m9 9 6 6"/>',
    "eye": '<path d="M2.062 12.348a1 1 0 0 1 0-.696 10.75 10.75 0 0 1 19.876 0 1 1 0 0 1 0 .696 10.75 10.75 0 0 1-19.876 0"/><circle cx="12" cy="12" r="3"/>',  # the one eye.svg, shared with UB-11
    "layers": '<path d="M12.83 2.18a2 2 0 0 0-1.66 0L2.6 6.08a1 1 0 0 0 0 1.83l8.58 3.91a2 2 0 0 0 1.66 0l8.58-3.9a1 1 0 0 0 0-1.83z"/><path d="m22 17.65-9.17 4.16a2 2 0 0 1-1.66 0L2 17.65"/><path d="m22 12.65-9.17 4.16a2 2 0 0 1-1.66 0L2 12.65"/>',
    "pause": '<rect x="14" y="4" width="4" height="16" rx="1"/><rect x="6" y="4" width="4" height="16" rx="1"/>',
    "play": '<polygon points="6 3 20 12 6 21 6 3"/>',
    "trash-2": '<path d="M3 6h18"/><path d="M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6"/><path d="M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2"/><line x1="10" x2="10" y1="11" y2="17"/><line x1="14" x2="14" y1="11" y2="17"/>',
    "users": '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
}


def ub08_section() -> str:
    css = CSS.read_text(encoding="utf-8")
    start = css.index("/* --- UB-08 agent drawer --- */")
    rest = css[start + 1:]
    end = rest.find("/* --- UB-")
    return css[start:] if end < 0 else css[start:start + 1 + end]


# --- the rules and the icons ---------------------------------------------------------------------------------------------------


def test_the_section_holds_one_line_rules_of_its_own_namespace_and_no_literal():
    lines = [ln for ln in strip_comments(ub08_section()).splitlines() if ln.strip()]
    assert len(lines) > 100
    for line in lines:
        assert re.fullmatch(r"[^{}]+ \{ [^{}]+ \}", line), f"one one-line rule: {line!r}"
        selector = line.split(" {", 1)[0]
        for part in selector.split(","):
            assert ".wb-blk-agd" in part, f"{part!r}: every selector of UB-08 names a class of its own (wb-blk-agd-), so parallel blocks never collide"
        rule(selector)   # exactly one rule with this selector in the whole stylesheet
    section = strip_comments(ub08_section())
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(|url\(|data:", section)
    assert "--wb-ink-" not in section, "the inks are the library's --pui-*-ink tokens"
    for token in re.findall(r"var\((--[a-z0-9-]+)", section):
        assert token.startswith(("--pui-", "--wb-")), token


def test_the_rules_the_boards_set():
    assert rule(".wb-blk-agd-tab[aria-selected=\"true\"]") == declarations("border-bottom-color: var(--pui-theme); color: var(--pui-text); font-weight: 600;")
    assert rule(".wb-blk-agd-tab")["flex"] == "1 1 0" and rule(".wb-blk-agd-tab")["height"] == "var(--wb-control-h)"
    assert rule(".wb-blk-agd-body")["overflow-y"] == "auto" and rule(".wb-blk-agd-body")["min-height"] == "0"
    assert rule(".wb-blk-agd-row")["min-height"] == "var(--wb-control-h)"
    assert rule(".wb-blk-agd-state-badge") == declarations("min-width: 72px; justify-content: center;")
    for copy in (".wb-blk-agd-command", ".wb-blk-agd-copy", ".wb-blk-agd-note", ".wb-blk-agd-dialog", ".wb-blk-agd-bullets", ".wb-blk-agd-lead", ".wb-blk-agd-check"):
        assert copy not in ub08_section(), f"{copy}: the drawer draws UB-09's component, not a copy of it"
    assert rule(".wb-blk-agd-composer-text")["resize"] == "none" and rule(".wb-blk-agd-composer-text")["overflow-y"] == "hidden"
    assert rule(".wb-blk-agd-composer-text.is-max")["overflow-y"] == "auto"
    assert rule(".wb-blk-agd-composer:has(.wb-blk-agd-composer-text:focus-visible)") == declarations("outline: 2px solid var(--pui-theme); outline-offset: 2px;")
    assert rule(".wb-blk-agd-send") ["width"] == "32px" and rule(".wb-blk-agd-send")["height"] == "32px"
    assert rule(".wb-blk-agd-msg-text.is-clamped")["-webkit-line-clamp"] == "3"
    assert rule(".wb-blk-agd-chip")["flex"] == "none", "the room chip is never cut"
    assert rule(".wb-blk-agd-tl-state")["flex"] == "0 10 auto", "the state word cuts first"
    assert rule(".wb-blk-agd-doing") == declarations("color: var(--wb-kind-doing);")
    assert rule(".wb-blk-agd-ended[open] > summary > .wb-icon") == declarations("rotate: 90deg;")
    assert rule(".wb-blk-agd-fill")["left"] == "var(--wb-x, 0%)" and rule(".wb-blk-agd-fill")["width"] == "var(--wb-share, 0%)"


def test_the_twelve_new_icons_are_files_and_names():
    listed = (INTERFACE / "js" / "frame" / "icons.js").read_text(encoding="utf-8")
    base = (INTERFACE / "css" / "base.css").read_text(encoding="utf-8")
    for name, shape in ICONS.items():
        assert (INTERFACE / "icons" / f"{name}.svg").read_text(encoding="utf-8") == WRAPPER + shape + "</svg>\n", name
        assert f'"{name}"' in listed
        assert f'.wb-icon-{name} {{ -webkit-mask-image: url("../icons/{name}.svg"); mask-image: url("../icons/{name}.svg"); }}' in base


def test_the_modules_are_checked_and_reach_nothing():
    for name in MODULES:
        text = (BLOCKS / name).read_text(encoding="utf-8")
        assert text.startswith("// @ts-check"), name
        assert "<svg" not in text and "innerHTML" not in text and "outerHTML" not in text, name
        for spec in re.findall(r'from "([^"]+)"', text):
            assert spec in {"../dom.js", "../format.js", "../frame/icons.js"} or re.fullmatch(r"\./[a-z-]+\.js", spec), (name, spec)


# --- the pure words ---------------------------------------------------------------------------------------------------------------

WORDS = r"""
import { TABS, tabForKey, drawerName, avatarName, lineWord, slotsWords, taskRowName, actingWords, meterName, cardsName, profileCount, approvalLine } from "@JS@/blocks/agent-model.js";
console.log(JSON.stringify({
  tabs: TABS, keys: ["ArrowRight", "ArrowLeft", "Home", "End", "x"].map((k) => tabForKey("Now", k)), wrap: tabForKey("Settings", "ArrowRight"),
  names: [drawerName({ name: "Ada", tab: "Now" }), drawerName({ name: "Ada", tab: "Now", paused: true }), drawerName({ name: "Ada", tab: "Now", loading: true }),
    drawerName({ name: "Clara", tab: "Now", outside: true })],
  avatars: [avatarName("Ada", "working"), avatarName("Bruno", "waiting"), avatarName("Ada", "loading"), avatarName("Clara", undefined)],
  lines: ["working", "waiting", "held", "off"].map(lineWord), slots: slotsWords(2, 3), task: taskRowName({ state: "ready", title: "Resize the hero image" }),
  acting: actingWords({ mode: "supervised", configured: "autonomous" }),
  meters: [meterName({ label: "Runs today", used: "3", cap: "20", pct: "15%", split: true, parts: [{ text: "2 subscription" }, { text: "1 metered" }] }),
    meterName({ label: "Spend today", used: "$0.84", cap: "$2.00", pct: "42%", parts: [{ text: "$0.70 recorded" }] })],
  cards: cardsName([{ n: 3, word: "slots" }, { n: 1, word: "queued" }, { n: 1, word: "held" }]),
  count: profileCount("Ada builds the pages of the Northwind site. She asks before she changes a price and never publishes on her own."),
  approval: approvalLine({ bounds: "policies/telegram-posts.json", expires: "30 Nov", actions: 2 }),
}));
"""


@needs_node
def test_the_words_of_the_drawer(tmp_path):
    o = run_node(tmp_path, WORDS)
    assert o["tabs"] == ["Now", "Chat", "Profile", "Settings"]
    assert o["keys"] == ["Chat", "Settings", "Now", "Settings", None] and o["wrap"] == "Now"
    assert o["names"] == ["Ada, agent drawer, Now", "Ada, paused, Now", "Ada, loading", "Agent drawer"]
    assert o["avatars"] == ["Ada, working", "Bruno, waiting for you", "Ada, state loading", "Clara"]
    assert o["lines"] == ["Working", "Waiting for you", "Held", "Off"]
    assert o["slots"] == "2 of 3 slots in use" and o["task"] == "ready, Resize the hero image"
    assert o["acting"] == "Acting as supervised (set to autonomous)"
    assert o["meters"] == ["Runs today, 3 of 20, 15%: 2 subscription, 1 metered", "Spend today, $0.84 of $2.00, 42%"]
    assert o["cards"] == "Tasks: 3 slots, 1 queued, 1 held"
    assert o["count"] == "111 / 2,000"
    assert o["approval"] == "policies/telegram-posts.json · expires 30 Nov · 2 actions today"


# --- the drawer -------------------------------------------------------------------------------------------------------------------

DRAWER = r"""
import "@FAKE@";
import { createAgentDrawer } from "@JS@/blocks/agent-drawer.js";
const calls = [];
const log = (name) => (...args) => calls.push([name, ...args]);
const handlers = { onClose: log("close"), onFollow: log("follow"), onPause: log("pause"), onResume: log("resume"), onTab: log("tab"), onSend: log("send"),
  onOpenDecision: log("decision"), onOpenTask: log("task"), onShowMore: log("more"), onShowReply: log("reply"), onCopy: () => true, href: (k, id) => `#/${k}/${id}`,
  onSaveProfile: log("save"), onAccept: log("accept"), onReject: log("reject"), onFilter: log("filter"), onEditMemory: log("edit"), onEraseMemory: log("erase"),
  onSaveMemory: log("savemem"), onCancelMemory: log("cancelmem"), onEraseChat: log("erasechat"), onEraseAll: log("eraseall"), onMode: log("mode"), onModel: log("model"), onConsent: log("consent") };
const press = (el, key, extra = {}) => (el.listeners.keydown || []).forEach((fn) => fn({ key, preventDefault() {}, stopPropagation() {}, ...extra }));
const cls = (n) => (n.attrs && n.attrs.class) || "";
const ADA = { name: "Ada", role: "engineering", state: "working" };
const NOW = { needs: [{ id: 1, kind: "question", title: "Which plans go on the pricing page?", age: "3 min" }],
  now: { state: "working", since: "12 min", slots: { used: 2, total: 3 }, acting: { mode: "supervised", configured: "autonomous" },
    running: [{ id: 12, title: "Write the pricing page", age: "4 min", mark: "by consent", step: { kind: "writing", target: "site/pricing.html" } }] },
  tasks: [{ id: 15, state: "ready", title: "Add the questions to the pricing page", age: "20 min", held: true }],
  timeline: { days: [{ label: "Today", entries: [{ agent: "Ada", state: "working", room: "Engineering", time: "10:20", task: { id: 12, title: "Build the pricing page" },
    step: { kind: "waiting for a reply", target: "" }, with: { agent: "Clara", state: "idle" } }] }], more: true } };
const d = createAgentDrawer(handlers);
d.set({ state: "ready", agent: ADA, tab: "Now", now: NOW });
const el = d.el;
const head = el.children[0], bar = el.children[1], body = el.children[2];
const texts = (n) => [...n.walk()].filter((x) => x.children.every((c) => !(c.walk))).map((x) => x.textContent).filter(Boolean);
const now = {
  label: el.attrs["aria-label"], role: el.attrs.role, parts: el.children.map(cls), headText: head.textContent,
  avatar: head.querySelector(".wb-blk-agd-av").attrs["aria-label"], mark: cls(head.querySelector(".wb-blk-agd-mark")),
  bar: head.querySelectorAll(".wb-blk-agd-act").map((b) => [b.attrs["aria-label"], b.textContent]),
  tabs: d.tabs.map((t) => [t.textContent, t.attrs.role, t.attrs["aria-selected"], t.attrs.tabindex]), tablist: [bar.attrs.role, bar.attrs["aria-label"]],
  panel: [body.attrs.role, body.attrs["aria-label"]], sections: body.children.map((s) => s.attrs["aria-label"]),
  rows: body.querySelectorAll(".wb-blk-agd-row").map((r) => r.attrs["aria-label"]),
  slots: body.querySelector(".wb-blk-agd-squares").attrs["aria-label"], text: body.textContent,
  tlSub: body.querySelector(".wb-blk-agd-tl-sub").attrs.title, links: body.querySelectorAll("a").map((a) => a.attrs.href), composer: el.querySelectorAll(".wb-blk-agd-composer").length,
};
// the handlers: Close, Follow, Pause, the rows, Show more, Escape, the tab keys
head.querySelector(".wb-blk-icon-sm").click();
head.querySelectorAll(".wb-blk-agd-act").forEach((b) => b.click());
body.querySelectorAll(".wb-blk-agd-row").forEach((b) => b.click());
body.querySelectorAll("button").filter((b) => b.textContent === "Show more")[0].click();
press(el, "Escape");
d.tabs[0].focus(); press(bar, "ArrowRight"); const focus1 = document.activeElement.textContent;
press(bar, "End"); const focus2 = document.activeElement.textContent;
press(bar, "ArrowLeft"); press(bar, "Home"); press(bar, "a");
const clicked = calls.slice();
// paused: Resume in Pause's place
calls.length = 0;
const pauseBtn = head.querySelectorAll(".wb-blk-agd-act")[1];
d.set({ state: "ready", agent: { ...ADA, state: "off", stopped: true }, tab: "Now", now: { ...NOW, needs: [], now: { state: "off", since: "5 min" } } });
const paused = { label: el.attrs["aria-label"], resume: [pauseBtn.attrs["aria-label"], pauseBtn.textContent], same: head.querySelectorAll(".wb-blk-agd-act")[1] === pauseBtn,
  needs: el.children[2].children[0].textContent };
pauseBtn.click();
paused.calls = calls.slice();
// chat: the composer at the foot, its draft kept across a re-render
calls.length = 0;
d.set({ state: "ready", agent: ADA, tab: "Chat", chat: { messages: [], lane: { text: "not measured yet" } } });
const c = d.composer();
const send = c.send, field = c.field;
const chat = { parts: el.children.map(cls), empty: el.children[2].textContent, disabled: send.disabled, field: [field.attrs["aria-label"], field.attrs.placeholder, field.attrs.rows],
  group: c.el.attrs["aria-label"], lane: el.children[3].textContent };
field.value = "Yes, add the Pro plan"; (field.listeners.input || []).forEach((fn) => fn({}));
chat.enabled = !send.disabled;
d.set({ state: "ready", agent: ADA, tab: "Chat", chat: { messages: [{ id: 1, from: "person", text: "<b>x</b>", time: "10:40" }], lane: null } });
chat.kept = d.composer() === c && field.value === "Yes, add the Pro plan" && el.children[3].children.length === 1;
chat.textOnly = ![...el.walk()].some((n) => n.tagName === "B");
press(field, "Enter", { shiftKey: true }); press(field, "Enter"); send.click();
field.value = "   "; (field.listeners.input || []).forEach((fn) => fn({})); press(field, "Enter");
chat.calls = calls.slice(); chat.disabledAgain = send.disabled;
// loading and not in the configuration
const l = createAgentDrawer(handlers); l.set({ state: "loading", agent: { name: "Ada", role: "" } });
const loading = { label: l.el.attrs["aria-label"], busy: l.el.attrs["aria-busy"], parts: l.el.children.map(cls), text: l.el.textContent,
  avatar: l.el.querySelector(".wb-blk-agd-av").attrs["aria-label"], acts: l.el.querySelectorAll(".wb-blk-agd-act").length };
const o = createAgentDrawer(handlers);
o.set({ state: "ready", agent: { name: "Clara", role: "design", inConfig: false }, tab: "Now", now: { needs: [{ id: 5, kind: "question", title: "Which banner goes on the guides?", age: "1 h" }] } });
const outside = { label: o.el.attrs["aria-label"], acts: o.el.querySelectorAll(".wb-blk-agd-act").length, avatar: o.el.querySelector(".wb-blk-agd-av").attrs["aria-label"],
  marks: o.el.querySelectorAll(".wb-blk-agd-mark").length, text: o.el.textContent };
const r = createAgentDrawer(handlers);
r.set({ state: "ready", agent: { name: "Reception", role: "reception", state: "idle", reception: true }, tab: "Now", now: NOW });
const links = r.el.querySelector(".wb-blk-agd-links");
const reception = [links.attrs.role, links.attrs["aria-label"], links.children.map((a) => [a.textContent, a.attrs.href]), links.attrs.class, links.children.map((a) => [a.attrs["aria-label"], a.attrs.title])];
console.log(JSON.stringify({ now, clicked, focus1, focus2, paused, chat, loading, outside, reception }));
"""


@needs_node
def test_a_chat_answer_about_two_decisions_draws_a_row_for_each(tmp_path):
    o = run_node(tmp_path, r"""
import "@FAKE@";
import { chatSection } from "@JS@/blocks/agent-chat.js";
const opened = [];
const handlers = { onOpenDecision: (id) => opened.push(id), onShowReply() {}, href: () => "#/x" };
const rows = [{ id: 4, kind: "question", title: "Which plans?", age: "3 min" }, { id: 9, kind: "plan", title: "Move the guides", age: "1 h" }];
const section = chatSection([{ id: 1, from: "agent", text: "#4 question: Which plans?", time: "10:00", decisions: rows }], { name: "Ada", state: "idle" }, handlers);
const found = section.querySelectorAll(".wb-blk-agd-row");
found.forEach((row) => row.click());
const bare = chatSection([{ id: 2, from: "agent", text: "t", time: "10:01", decisions: [{ id: 3, kind: "effect", title: "#3 \u00b7 Post", label: "effect #3 \u00b7 Post" }] }], { name: "Ada" }, handlers);
console.log(JSON.stringify({ names: found.map((row) => row.attrs["aria-label"]), opened,
  bare: [bare.querySelector(".wb-blk-agd-row").attrs["aria-label"], bare.querySelectorAll(".wb-blk-agd-age").length] }));
""")
    assert o == {"names": ["Which plans?", "Move the guides"], "opened": [4, 9], "bare": ["effect #3 \u00b7 Post", 0]}, "a row with no age draws no place for one"


@needs_node
def test_the_drawer_its_states_and_its_keys(tmp_path):
    o = run_node(tmp_path, DRAWER)
    n = o["now"]
    assert n["label"] == "Ada, agent drawer, Now" and n["role"] == "region"
    assert n["parts"] == ["pui-card-header wb-blk-agd-head", "wb-blk-agd-tabs", "pui-card-content wb-blk-agd-body"]
    assert n["headText"] == "Ada·workingengineeringFollowPause" and n["avatar"] == "Ada, working" and n["mark"] == "wb-blk-agd-mark is-working"
    assert n["bar"] == [["Follow Ada", "Follow"], ["Pause Ada", "Pause"]]
    assert n["tabs"] == [["Now", "tab", "true", "0"], ["Chat", "tab", "false", "-1"], ["Profile", "tab", "false", "-1"], ["Settings", "tab", "false", "-1"]]
    assert n["tablist"] == ["tablist", "Agent drawer"] and n["panel"] == ["tabpanel", "Now"]
    assert n["sections"] == ["Needs you", "Now", "Tasks", "Timeline"]
    assert n["rows"] == ["Which plans go on the pricing page?", "ready, Add the questions to the pricing page"]
    assert n["slots"] == "2 of 3 slots in use"
    for words in ("Working for 12 min", "One slot runs one task. The agent runs as many tasks at once as it has slots.", "Acting as supervised (set to autonomous)",
                  "Running now", "#12 · 4 min", "by consent", "writingsite/pricing.html", "held20 min", "Today", "#12 · Build the pricing page", "Show more"):
        assert words in n["text"], words
    assert n["tlSub"] == "waiting for a reply Clara"
    assert "#/agent/Ada" in n["links"] and "#/agent/Clara" in n["links"] and "#/task/12" in n["links"]
    assert n["composer"] == 0, "the composer is on the Chat tab only"
    assert o["clicked"] == [["close"], ["follow"], ["pause"], ["decision", 1], ["task", 15], ["more"], ["close"], ["tab", "Chat"], ["tab", "Settings"],
                            ["tab", "Profile"], ["tab", "Now"]]
    assert o["focus1"] == "Chat" and o["focus2"] == "Settings"
    p = o["paused"]
    assert p["label"] == "Ada, paused, Now" and p["resume"] == ["Resume Ada", "Resume"] and p["same"], "the button is made once and keeps its focus"
    assert p["needs"] == "Needs you0" and p["calls"] == [["resume"]]
    c = o["chat"]
    assert c["parts"] == ["pui-card-header wb-blk-agd-head", "wb-blk-agd-tabs", "pui-card-content wb-blk-agd-body", "wb-blk-agd-foot"]
    assert c["empty"] == "No message with Ada yet." and c["disabled"] and c["enabled"] and c["disabledAgain"]
    assert c["field"] == ["Message to Ada", "Message Ada", "1"] and c["group"] == "Write to Ada" and c["lane"].startswith("not measured yet")
    assert c["kept"] and c["textOnly"]
    assert c["calls"] == [["send", "Yes, add the Pro plan"], ["send", "Yes, add the Pro plan"]], "Enter and Send send; Shift+Enter and blank text do not"
    l = o["loading"]
    assert l["label"] == "Ada, loading" and l["busy"] == "true" and l["avatar"] == "Ada, state loading" and l["acts"] == 0
    assert l["parts"] == ["pui-card-header wb-blk-agd-head", "pui-card-content wb-blk-agd-body"] and l["text"] == "AdaLoading Ada..."
    x = o["outside"]
    assert x["label"] == "Agent drawer" and x["acts"] == 0 and x["avatar"] == "Clara" and x["marks"] == 0
    assert "not in the configuration" in x["text"] and 'Clara is not in the configuration. Their open decision still counts in "waiting for you".' in x["text"]
    assert "Which banner goes on the guides?" in x["text"]
    assert o["reception"] == ["group", "Reception links", [["Team", "#/team/Reception"], ["Setup guide", "#/guide/Reception"], ["Messages", "#/audit/Reception"]], "wb-blk-agd-links wb-blk-agd-links-row", [["Team", "Team"], ["Setup guide", "Setup guide"], ["Messages between agents", "Messages between agents"]]]


# --- the parts: the command block, the dialogs, Profile, Settings -----------------------------------------------------------------


KEEPER = r"""
import "@FAKE@";
import { createFieldKeeper } from "@JS@/blocks/agent-profile.js";
const out = {};
const look = (f) => ({ value: f.area.value, guard: f.guard });
const type = (f, text) => { f.area.value = text; (f.area.listeners.input || []).forEach((fn) => fn({})); };
// untouched and not focused: the field follows a newer text, and takes that text's guard with it
let keeper = createFieldKeeper();
out.first = look(keeper.field("profile", "Profile text", "A", 5, "", true, "hash-A"));
out.followed = look(keeper.field("profile", "Profile text", "B", 5, "", true, "hash-B"));
// a draft typed over B stays when C arrives, and keeps B's guard: the hash of the text it was typed over
type(keeper.field("profile", "Profile text", "B", 5, "", true, "hash-B"), "B and a line typed");
out.draft = look(keeper.field("profile", "Profile text", "C", 5, "", true, "hash-C"));
// the draft saved: the newer answer is the draft's own text, so the field takes its guard
out.saved = look(keeper.field("profile", "Profile text", "B and a line typed", 5, "", true, "hash-D"));
// untouched but focused: the field still shows the older text, so it keeps the older guard; once left, it follows
keeper = createFieldKeeper();
const area = keeper.field("profile", "Profile text", "A", 5, "", true, "hash-A");
area.area.focus();
out.focused = look(keeper.field("profile", "Profile text", "B", 5, "", true, "hash-B"));
document.activeElement = null;
out.left = look(keeper.field("profile", "Profile text", "B", 5, "", true, "hash-B"));
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_profile_field_keeps_the_guard_of_the_text_it_was_filled_from(tmp_path):
    """SEC-1: a base hash belongs to the text it guards. A newer profile answer moves the field's guard only when the field shows that answer's text; a
    draft, or an older text still shown in a focused field, keeps the guard of the text it came from, so a save of it over a changed file is refused."""
    o = run_node(tmp_path, KEEPER)
    assert o["first"] == {"value": "A", "guard": "hash-A"}
    assert o["followed"] == {"value": "B", "guard": "hash-B"}, "an untouched field follows the newer text and its guard"
    assert o["draft"] == {"value": "B and a line typed", "guard": "hash-B"}, "a draft keeps the guard of the text it was typed over, not the newer one"
    assert o["saved"] == {"value": "B and a line typed", "guard": "hash-D"}, "the answer that holds the draft's own text gives the field its guard"
    assert o["focused"] == {"value": "A", "guard": "hash-A"}, "a focused field still showing the older text keeps the older guard"
    assert o["left"] == {"value": "B", "guard": "hash-B"}, "once left, the field follows the newer text and its guard"

PARTS = r"""
import "@FAKE@";
import { commandBlock } from "@JS@/blocks/agent-parts.js";
import { eraseChatDialog, eraseMemoryDialog, eraseAllDialog, memorySection, profileSection, statsSection } from "@JS@/blocks/agent-profile.js";
import { modeSection, modelSection, autonomySection } from "@JS@/blocks/agent-settings.js";
globalThis.setTimeout = (fn) => { globalThis.later = fn; return 1; }; globalThis.clearTimeout = () => {};
const press = (el, key) => (el.listeners.keydown || []).forEach((fn) => fn({ key, preventDefault() {}, stopPropagation() {} }));
const tick = () => new Promise((r) => setImmediate(r));
const calls = [];
const log = (name) => (...args) => calls.push([name, ...args]);
const ok = commandBlock("openhora run-next --project northwind-site", (t) => { calls.push(["copy", t]); return true; });
const okBtn = ok.querySelector("button"); okBtn.click(); await tick();
const copied = [okBtn.attrs["aria-label"], okBtn.textContent, ok.querySelector("p").textContent, ok.querySelector(".wb-blk-command") !== null];
globalThis.later(); const back = [okBtn.attrs["aria-label"] || null, okBtn.textContent];
const bad = commandBlock("openhora lane on --project northwind-site", () => { throw new Error("no clipboard"); });
bad.querySelector("button").click(); await tick();
const failed = [bad.querySelector("p").attrs.role, bad.querySelector("p").textContent, bad.querySelector("button").textContent];
// the dialogs
const chat = eraseChatDialog({ agent: "Ada", memories: 3, onCancel: log("cancel"), onErase: log("erase") });
const opener = document.createElement("button");
chat.open(opener); const focused = document.activeElement.textContent;
const box = chat.el.querySelector("input"); box.checked = true;
chat.el.querySelectorAll("button").filter((b) => b.textContent === "Erase")[0].click();
(chat.el.listeners.cancel || []).forEach((fn) => fn({ preventDefault() {} }));
const titleId = chat.el.attrs["aria-labelledby"];
const dialogs = {
  chat: [chat.el.tagName, chat.el.querySelector(`#${titleId}`).textContent, chat.el.textContent], focused, back: document.activeElement === opener, open: chat.el.open,
  acts: calls.filter((c) => c[0] === "erase" || c[0] === "cancel"),
  none: eraseChatDialog({ agent: "Ada", memories: 0, onCancel: log("c"), onErase: log("e") }).el.querySelectorAll("input").length,
  memory: eraseMemoryDialog({ text: "The prices are listed in pricing-notes.", onCancel: log("c"), onErase: log("e") }).el.textContent,
  all: [0, 1, 2, 4].map((count) => eraseAllDialog({ agent: "Ada", count, onCancel: log("c"), onErase: log("e") }).el.querySelector(".wb-blk-lead").textContent),
  chatOne: eraseChatDialog({ agent: "Ada", memories: 1, onCancel: log("c"), onErase: log("e") }).el.querySelector(".wb-blk-lead").textContent,
};
const H = { onCopy: () => true, href: () => "#", onSaveProfile: log("save"), onAccept: log("accept"), onReject: log("reject"), onFilter: log("filter"), onEditMemory: log("edit"),
  onEraseMemory: log("erasemem"), onSaveMemory: log("savemem"), onCancelMemory: log("cancelmem"), onEraseChat: log("erasechat"), onEraseAll: log("eraseall"),
  onMode: log("mode"), onModel: log("model"), onPick: log("pick"), onConsent: log("consent") };
const items = [{ id: 1, text: "The pricing page shows three plans: Starter, Pro and Team.", date: "24 Nov", source: "chat with Dana", writer: { agent: "Ada" } },
  { id: 2, text: "The prices are listed in pricing-notes.", date: "24 Nov", source: "pricing-notes", writer: { agent: "Ada" }, external: true }, { tomb: "erased on 23 Nov by Dana" }];
calls.length = 0;
const mem = memorySection({ items }, { name: "Ada" }, H);
const toggle = mem.querySelector(".wb-blk-agd-toggle");
toggle.click(); mem.querySelectorAll("button").filter((b) => b.attrs["aria-label"] === "Erase memory")[1].click();
mem.querySelectorAll("button").filter((b) => b.textContent === "Erase all memories")[0].click();
const filtered = memorySection({ items, filter: true }, { name: "Ada" }, H);
const memory = { pressed: toggle.attrs["aria-pressed"], text: mem.textContent, filtered: [filtered.querySelector(".wb-blk-agd-toggle").attrs["aria-pressed"], filtered.querySelectorAll(".wb-blk-agd-mem").length,
  filtered.querySelectorAll(".wb-blk-agd-btns").length], none: memorySection({ items: [] }, { name: "Ada" }, H).textContent, calls: calls.slice() };
calls.length = 0;
const prof = profileSection({ text: "Ada builds the pages.", base: "BASE-OF-THE-TEXT", error: "Not saved: the profile changed since you read it. Your text is kept; the new version is below.",
  newVersion: "Ada builds the pages and asks Dana.", proposal: { by: "Clara", state: "idle", text: "Ada builds the pages and checks the copy." } }, H);
const area = prof.querySelector("textarea"); area.value = "x".repeat(2001); (area.listeners.input || []).forEach((fn) => fn({}));
prof.querySelectorAll("button").filter((b) => b.textContent !== "Discard changes").forEach((b) => b.click());
const profile = { alert: prof.querySelector(".wb-blk-note").attrs.role, count: prof.querySelector("small").textContent, over: prof.querySelector("small").attrs.class,
  card: prof.querySelector("article").attrs["aria-label"], text: prof.textContent, calls: calls.slice() };
const stats = statsSection({ meters: [{ label: "Runs today", used: "3", cap: "20", value: "3 / 20", pct: "15%", split: true, parts: [{ share: 10, text: "2 subscription" }, { share: 5, text: "1 metered" }] }],
  cards: [{ icon: "layers", n: 3, word: "slots" }] });
const fills = stats.querySelectorAll(".wb-blk-agd-fill").map((f) => f.style.props);
calls.length = 0;
const mode = modeSection({ mode: "autonomous", description: "d", narrower: ["milestones", "supervised", "stopped"], wider: [{ mode: "autonomous-with-policy", command: "openhora set-mode ada autonomous-with-policy" }],
  approvals: [{ name: "telegram-posts", covers: false, why: "Outside the hours of the bounds file", bounds: "policies/telegram-posts.json", expires: "30 Nov", actions: 2, command: "openhora revoke-policy telegram-posts --agent ada" }],
  ended: [{ name: "docs-posts", how: "expired", date: "2 Nov" }] }, H);
mode.querySelectorAll(".wb-blk-agd-mode").forEach((b) => b.click());
const models = [{ id: "example-model-c", band: "needs a test", cost: "$0.01" }];
const WARNING = "Each run of this agent on its fixed model <b>is</b> recorded as autonomy by consent.";
const given = { model: "example-model-c", command: "openhora give-consent ada --model example-model-c", warning: WARNING };
const consent = modelSection({ fixed: "example-model-a", chosen: "example-model-c", models, consent: { ...given, button: true } }, H);
consent.querySelectorAll("button").filter((b) => b.textContent === "I consent")[0].click();
(consent.querySelectorAll("input")[0].listeners.change || []).forEach((fn) => fn({}));
const noButton = modelSection({ fixed: "example-model-a", chosen: "example-model-c", models, consent: { ...given, button: false } }, H);
const limitless = modelSection({ fixed: "example-model-a", chosen: "example-model-c", models, consent: { ...given, noLimit: "No limit in money, as you chose.", button: true } }, H);
const drawn = (section) => ({ notes: section.querySelectorAll(".wb-blk-note-text").map((n) => n.textContent), buttons: section.querySelectorAll("button").map((b) => b.textContent),
  command: section.textContent.includes("openhora give-consent ada --model example-model-c") });
const consentDrawn = { withButton: drawn(consent), without: drawn(noButton), limitless: { ...drawn(limitless), order: [WARNING, "No limit in money, as you chose.", "I consent"].map((t) => limitless.textContent.indexOf(t)) } };
const settings = { mode: mode.textContent, ended: [mode.querySelector("details").open || "open" in mode.querySelector("details").attrs, mode.querySelector(".wb-blk-agd-ended-row").attrs["aria-label"]],
  group: mode.querySelector("[role]").attrs.role, consent: consent.textContent, radios: consent.querySelectorAll("input").map((i) => [i.attrs["aria-label"], "checked" in i.attrs]),
  auto: modelSection({ fixed: "auto", chosen: "auto", models }, H).textContent, autonomyAuto: autonomySection({ onAuto: true, holders: "The terminal", project: "Northwind site" }, H).textContent,
  noEstimate: autonomySection({ holders: "The terminal", project: "Northwind site" }, H).textContent, calls: calls.slice(), consentDrawn };
calls.length = 0;
const fixing = modelSection({ fixed: "auto", chosen: "example-model-c", models, fix: { label: "Fix example-model-c", note: "The fix's own sentence." } }, H);
fixing.querySelectorAll("button").filter((b) => b.textContent === "Fix example-model-c")[0].click();
const fixDrawn = { text: fixing.textContent, calls: calls.slice(), unfixed: modelSection({ fixed: "auto", chosen: "example-model-c", models }, H).querySelectorAll("button").length };
console.log(JSON.stringify({ copied, back, failed, dialogs, memory, profile, fills, settings, fixDrawn }));
"""


@needs_node
def test_the_command_block_the_dialogs_and_the_sections(tmp_path):
    o = run_node(tmp_path, PARTS)
    assert o["copied"] == ["Copied", "Copied", "", True] and o["back"] == [None, "Copy"], "UB-09's Copy field: Copied for 2 seconds, then Copy again"
    assert o["failed"] == ["status", "Could not copy. Select the command and copy it.", "Copy"], "the failure is written into the status, so it is announced"
    d = o["dialogs"]
    assert d["chat"][:2] == ["DIALOG", "Erase the chat with Ada"] and d["focused"] == "Cancel", "UB-09's native dialog, the focus on Cancel when it opens"
    assert d["back"] is True and d["open"] is False, "Escape closes it and gives the focus back to the opener"
    assert d["acts"] == [["erase", True], ["cancel"]], "Erase carries the check box; Escape cancels"
    for words in ("This erases the whole chat with you up to now for good. 3 memories were made from it.", "Erase these memories too", "The erasure does not reach:",
                  "Copies of the text inside messages between agents stay.", "Copies inside review records stay.", "An export made before the erasure is not reached.",
                  "Copies already sent to the model provider in earlier turns are not erased.", "Replies that agents wrote after receiving the text stay.", "CancelErase"):
        assert words in d["chat"][2], words
    assert d["none"] == 0
    assert "Erase “The prices are listed in pricing-notes.” for real." in d["memory"]
    assert d["all"] == ["This erases all 0 memories of Ada for good.", "This erases the 1 memory of Ada for good.", "This erases all 2 memories of Ada for good.",
                        "This erases all 4 memories of Ada for good."]
    assert d["chatOne"] == "This erases the whole chat with you up to now for good. 1 memory was made from it."
    m = o["memory"]
    assert m["pressed"] == "false" and "24 Nov · source: chat with Dana · written by Ada" in m["text"] and "erased on 23 Nov by Dana" in m["text"]
    assert "from external content" in m["text"] and "Erase the chat with Ada" in m["text"]
    assert m["filtered"] == ["true", 1, 0] and m["none"] == "MemoryThis agent has no memory yet"
    assert m["calls"] == [["filter", True], ["erasemem", 2], ["eraseall"]]
    p = o["profile"]
    assert p["alert"] == "alert" and p["count"] == "2,001 / 2,000" and "is-over" in p["over"] and p["card"] == "Proposal from Clara"
    assert "The new version" in p["text"] and "Proposed by" in p["text"]
    assert p["calls"] == [["save", "x" * 2001, "BASE-OF-THE-TEXT"], ["reject"], ["accept"]], "Save gives back the draft with the base of the text it was typed over"
    assert o["fills"] == [{"--wb-x": "0%", "--wb-share": "10%"}, {"--wb-x": "10%", "--wb-share": "5%"}]
    s = o["settings"]
    for words in ("A wider mode is set in the terminal, not on this page.", "openhora set-mode ada autonomous-with-policy", "Standing approvals", "does not cover now",
                  "policies/telegram-posts.json · expires 30 Nov · 2 actions today", "Why not now: Outside the hours of the bounds file", "It is ended in the terminal.",
                  "Ended1", "Standing approvals this agent no longer holds", "expired · 2 Nov"):
        assert words in s["mode"], words
    assert s["ended"] == [False, "Ended standing approval docs-posts"], "Ended is closed by default"
    # the Model section draws the warning it is given, verbatim and as text, and no sentence of its own (H-1: the consent covers the text the person read)
    warning = "Each run of this agent on its fixed model <b>is</b> recorded as autonomy by consent."
    c = s["consentDrawn"]
    assert c["limitless"]["notes"] == [warning, "No limit in money, as you chose."] and c["limitless"]["order"] == sorted(c["limitless"]["order"]) and -1 not in c["limitless"]["order"], "read before the button"
    assert c["withButton"]["notes"] == [warning] and "I consent" in c["withButton"]["buttons"] and c["withButton"]["command"]
    assert "Runs of this agent on example-model-c" not in s["consent"] and "I consent" in s["consent"]
    # where the page cannot hash what it drew (no crypto.subtle), the block draws no consent button, only the command
    assert c["without"]["notes"] == [warning] and "I consent" not in c["without"]["buttons"] and c["without"]["command"]
    assert s["radios"] == [["auto", False], ["default, auto", False], ["example-model-c", True]]
    assert "Consent does not apply to an agent on auto: only proof releases its plans." in s["auto"] and "I consent" not in s["auto"]
    assert s["autonomyAuto"].startswith("Autonomous workConsent does not apply to an agent on auto") and "Open the holders table" in s["autonomyAuto"]
    assert "no estimate yet" in s["noEstimate"] and "give-consent" not in s["noEstimate"]
    assert s["calls"] == [["mode", "milestones"], ["mode", "supervised"], ["mode", "stopped"], ["consent"], ["pick", "auto"]]
    f = o["fixDrawn"]
    assert "The fix's own sentence." in f["text"] and f["calls"] == [["model", "example-model-c"]], "the Fix press sends the picked row, once"
    assert f["unfixed"] == 0, "with nothing to fix, the section draws no button"


# --- a redraw keeps what the person did -------------------------------------------------------------------------------------------

REDRAW = r"""
import { FakeNode } from "@FAKE@";
import { createAgentDrawer } from "@JS@/blocks/agent-drawer.js";
// a browser drops the focus of a node taken out of the page; the shared fake document does not, so this script does
const replace = FakeNode.prototype.replaceChildren;
FakeNode.prototype.replaceChildren = function (...items) {
  const at = document.activeElement;
  if (at && this.children.some((c) => typeof c.contains === "function" && c.contains(at))) document.activeElement = null;
  return replace.apply(this, items);
};
globalThis.setTimeout = () => 1;   // the Copied state stays for the test
const tick = () => new Promise((r) => setImmediate(r));
const none = () => {};
const H = { onClose: none, onFollow: none, onPause: none, onResume: none, onTab: none, onSend: none, onOpenDecision: none, onOpenTask: none, onShowMore: none,
  onShowReply: none, onSaveProfile: none, onAccept: none, onReject: none, onFilter: none, onEditMemory: none, onEraseMemory: none, onSaveMemory: none,
  onCancelMemory: none, onEraseChat: none, onEraseAll: none, onMode: none, onModel: none, onConsent: none, onCopy: () => true, href: () => "#" };
const ADA = { name: "Ada", role: "engineering", state: "working" };
const textareas = (d, label) => d.el.querySelectorAll("textarea").filter((t) => t.attrs["aria-label"] === label);
const profile = (extra = {}, memory = { items: [] }) => ({ profile: { text: "Server text", ...extra }, stats: { meters: [], cards: [] }, memory });
const d = createAgentDrawer(H);
d.set({ state: "ready", agent: ADA, tab: "Profile", profile: profile() });
const area = textareas(d, "Profile text")[0];
area.value = "Person typed a new profile"; (area.listeners.input || []).forEach((fn) => fn({})); area.focus();
// a poll that changes the head alone: the body is not drawn again
d.set({ state: "ready", agent: { ...ADA, state: "waiting" }, tab: "Profile", profile: profile() });
const poll = { same: textareas(d, "Profile text")[0] === area, value: area.value, focus: document.activeElement === area, dropped: area.dropped || 0 };
// a redraw whose data changed (the save was refused): the same field, the typed text, the focus, and the count of the typed text
d.set({ state: "ready", agent: ADA, tab: "Profile", profile: profile({ error: "Not saved: the profile changed since you read it." }) });
const refused = { same: textareas(d, "Profile text")[0] === area, value: area.value, focus: document.activeElement === area,
  note: d.el.querySelector(".wb-blk-note").textContent, count: d.el.querySelector("small").textContent };
// the Memory editor: kept while it is open, made again from its item's text once it closed
d.set({ state: "ready", agent: ADA, tab: "Profile", profile: profile({}, { items: [], editing: { text: "Old memory" } }) });
const mem = textareas(d, "Memory text")[0];
mem.value = "New memory"; mem.focus();
d.set({ state: "ready", agent: ADA, tab: "Profile", profile: profile({}, { items: [], editing: { text: "Old memory", error: "Not saved: the service did not answer." } }) });
const memory = { same: textareas(d, "Memory text")[0] === mem, value: mem.value, focus: document.activeElement === mem, profileKept: textareas(d, "Profile text")[0] === area };
d.set({ state: "ready", agent: ADA, tab: "Profile", profile: profile() });
d.set({ state: "ready", agent: ADA, tab: "Profile", profile: profile({}, { items: [], editing: { text: "Another memory" } }) });
memory.fresh = [textareas(d, "Memory text")[0] !== mem, textareas(d, "Memory text")[0].value];
// a field the person did not change follows the service's text; another agent gets its own fields
document.activeElement = null;
const e = createAgentDrawer(H);
e.set({ state: "ready", agent: ADA, tab: "Profile", profile: profile() });
const first = textareas(e, "Profile text")[0];
e.set({ state: "ready", agent: ADA, tab: "Profile", profile: profile({ text: "Saved elsewhere" }) });
const follows = [textareas(e, "Profile text")[0] === first, first.value];
e.set({ state: "ready", agent: { name: "Bruno", role: "marketing", state: "idle" }, tab: "Profile", profile: profile({ text: "Bruno's profile" }) });
follows.push(textareas(e, "Profile text")[0] !== first, textareas(e, "Profile text")[0].value);
// Settings: the open Ended and the Copied state outlive a redraw
const SETTINGS = (actions) => ({ mode: { mode: "autonomous", description: "d", narrower: [], wider: [], approvals: [{ name: "telegram-posts", covers: true, bounds: "policies/telegram-posts.json",
  expires: "30 Nov", actions, command: "openhora revoke-policy telegram-posts --agent ada" }], ended: [{ name: "docs-posts", how: "expired", date: "2 Nov" }] },
  model: { fixed: "auto", chosen: "auto", models: [] }, autonomy: { onAuto: true, holders: "The terminal", project: "Northwind site" } });
const s = createAgentDrawer(H);
s.set({ state: "ready", agent: ADA, tab: "Settings", settings: SETTINGS(2) });
s.el.querySelector("details").open = true;
const copy = s.el.querySelector(".wb-blk-copy");
copy.click(); await tick();
s.set({ state: "ready", agent: { ...ADA, state: "waiting" }, tab: "Settings", settings: SETTINGS(2) });
const settings = { copied: [s.el.querySelector(".wb-blk-copy") === copy, copy.textContent], openAfterPoll: s.el.querySelector("details").open };
s.set({ state: "ready", agent: ADA, tab: "Settings", settings: SETTINGS(3) });
settings.openAfterChange = s.el.querySelector("details").open;
settings.newText = s.el.textContent.includes("3 actions today");
s.set({ state: "ready", agent: ADA, tab: "Now", now: { needs: [], now: { state: "working", since: "1 min" }, tasks: [], timeline: { days: [] } } });
s.set({ state: "ready", agent: ADA, tab: "Settings", settings: SETTINGS(3) });
settings.closedOnReturn = s.el.querySelector("details").open;
console.log(JSON.stringify({ poll, refused, memory, follows, settings }));
"""


@needs_node
def test_a_redraw_keeps_the_typed_text_the_focus_the_open_ended_and_copied(tmp_path):
    o = run_node(tmp_path, REDRAW)
    assert o["poll"] == {"same": True, "value": "Person typed a new profile", "focus": True, "dropped": 0}, "a poll of the head leaves the body alone"
    r = o["refused"]
    assert r["same"] and r["value"] == "Person typed a new profile" and r["focus"], "the person's text is always kept (UB-08b, errors), and the focus"
    assert r["note"] == "Not saved: the profile changed since you read it." and r["count"] == "26 / 2,000"
    m = o["memory"]
    assert m["same"] and m["value"] == "New memory" and m["focus"] and m["profileKept"]
    assert m["fresh"] == [True, "Another memory"], "a closed editor is made again from its item's text"
    assert o["follows"] == [True, "Saved elsewhere", True, "Bruno's profile"], "an untouched field follows the service; each agent has its own"
    st = o["settings"]
    assert st["copied"] == [True, "Copied"] and st["openAfterPoll"] is True
    assert st["openAfterChange"] is True and st["newText"] is True, "the person's open Ended stays open when the data changes"
    assert st["closedOnReturn"] is False, "back on the tab, Ended is as the model says"


REVIEW = r"""
import "@FAKE@";
import { createAgentDrawer, outsideWords } from "@JS@/blocks/agent-drawer.js";
import { timelineEntry } from "@JS@/blocks/agent-now.js";
import { statsSection } from "@JS@/blocks/agent-profile.js";
const calls = [];
const none = () => {};
const H = { onClose: () => calls.push("close"), onFollow: none, onPause: none, onResume: none, onTab: none, onSend: none, onOpenDecision: none, onOpenTask: none,
  onShowMore: none, onShowReply: none, onCopy: () => true, href: () => "#" };
const d = createAgentDrawer(H);
d.set({ state: "ready", agent: { name: "Ada", role: "engineering", state: "working" }, tab: "Now", now: { needs: [], now: { state: "working", since: "1 min" }, tasks: [], timeline: { days: [] } } });
const press = (extra) => d.el.listeners.keydown.forEach((fn) => fn({ key: "Escape", target: d.el, ...extra }));
press({ defaultPrevented: true }); press({ isComposing: true }); press({ target: { closest: (sel) => (sel.includes("dialog") ? {} : null) } });
const escapes = calls.slice();
press({});
escapes.push(...calls.slice(escapes.length));
const words = [0, 1, 2].map((n) => outsideWords("Bruno", n));
const b = createAgentDrawer(H);
b.set({ state: "ready", agent: { name: "Bruno", role: "marketing", inConfig: false }, tab: "Now", now: { needs: [] } });
const BUILD = { id: 12, title: "Build the pricing page" };
const marker = (state) => timelineEntry({ agent: "Ada", state, room: "Engineering", time: "10:55", task: BUILD, step: { kind: "running a check", target: "" } }, { href: () => "#" })
  .children[0];
const stats = statsSection({ meters: [{ label: "Runs today", used: "3", cap: "20", value: "3 / 20", pct: "15%", split: true, parts: [{ share: 10, text: "2 subscription" }] }],
  cards: [{ icon: "layers", n: 3, word: "slots" }] });
console.log(JSON.stringify({ escapes, words, outside: b.el.querySelector(".wb-blk-note").textContent,
  failed: [marker("failed").attrs.class, marker("failed").children[0].attrs.class], working: marker("working").children[0].attrs.class,
  groups: stats.querySelectorAll(".wb-blk-agd-meter").map((m) => [m.attrs.role, m.attrs["aria-label"]]) }));
"""


@needs_node
def test_escape_the_outside_note_the_failed_marker_and_the_named_meters(tmp_path):
    o = run_node(tmp_path, REVIEW)
    assert o["escapes"] == ["close"], "a used Escape, a composition's Escape and a dialog's Escape do not close the drawer"
    assert o["words"] == ["Bruno is not in the configuration.", 'Bruno is not in the configuration. Their open decision still counts in "waiting for you".',
                          'Bruno is not in the configuration. Their 2 open decisions still count in "waiting for you".'], "no pronoun of the board's agent"
    assert o["outside"] == "Bruno is not in the configuration."
    assert o["failed"] == ["pui-checkpoint-icon pui-error pui-soft", "wb-icon wb-icon-circle-x wb-i12"], "a failed entry draws circle-x whatever its step"
    assert o["working"] == "wb-icon wb-icon-circle-check wb-i12"
    assert o["groups"] == [["group", "Runs today, 3 of 20, 15%: 2 subscription"], ["group", "Tasks: 3 slots"]], "a named group, so the name reaches the reader"


# --- the gallery ------------------------------------------------------------------------------------------------------------------

GALLERY = r"""
import "@FAKE@";
import { ub08 } from "@DEMO@/gallery-agent_drawer.js";
const col = document.createElement("div");
ub08(col);
const cells = col.querySelectorAll(".wb-gal-cell");
console.log(JSON.stringify({ states: cells.map((c) => c.attrs["data-state"]), captions: cells.map((c) => c.querySelector("figcaption").textContent),
  approve: col.textContent.includes("Approve") }));
"""


@needs_node
def test_the_gallery_draws_every_state_of_the_boards(tmp_path):
    out = run_node(tmp_path, GALLERY.replace("@DEMO@", (INTERFACE / "demo").as_uri()))
    assert out["states"] == [s for s in EXPECTED_STATES if s.startswith("ub-08/")]
    assert len(out["states"]) == 64 and all(out["captions"])


def test_the_gallery_section_is_fictional_and_one_line_in_the_gallery():
    text = DEMO_MODULE.read_text(encoding="utf-8")
    assert "https://" not in text and "http://" not in text and "@" not in text
    for domain in set(re.findall(r"\b(?:[a-z0-9-]+\.)+(?:com|org|net|io|dev|app|ai|co|example|test)\b", text)):
        assert domain == "northwind.example", domain
    gallery = (INTERFACE / "demo" / "gallery.js").read_text(encoding="utf-8")
    assert gallery.count("gallery-agent_drawer.js") == 1 and gallery.count("draw: ub08") == 1


@needs_node
def test_an_agent_with_no_task_says_so(tmp_path):
    out = run_node(tmp_path, DRAWER.split("const d = createAgentDrawer(handlers);")[0] + r"""
const d = createAgentDrawer(handlers);
d.set({ state: "ready", agent: ADA, tab: "Now", now: { ...NOW, tasks: [] } });
const some = createAgentDrawer(handlers);
some.set({ state: "ready", agent: ADA, tab: "Now", now: NOW });
console.log(JSON.stringify([d.el.textContent.includes("No task yet."), some.el.textContent.includes("No task yet.")]));
""")
    assert out == [True, False]


@needs_node
def test_a_note_that_arrives_after_the_drawer_opened_replaces_the_first(tmp_path):
    out = run_node(tmp_path, r"""
import "@FAKE@";
import { createAgentDrawer } from "@JS@/blocks/agent-drawer.js";
const d = createAgentDrawer({ href: () => "#" });
const said = { kind: "closed", text: "This project's settings wait to be accepted. Until then its agents do not work.", retry: false };
const model = { state: "closed", agent: { name: "Ada" }, tab: "Chat", said };
d.set(model);
const before = d.el.textContent;
d.set({ ...model, said: { ...said, text: "The saved work of this project cannot be read." } });
console.log(JSON.stringify({ before, after: d.el.textContent }));
""")
    assert "wait to be accepted" in out["before"]
    assert "cannot be read" in out["after"] and "wait to be accepted" not in out["after"], out["after"]
