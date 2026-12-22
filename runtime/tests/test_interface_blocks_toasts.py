"""Tests of the decision toasts block (UB-06): the stack 16 px left of the world group's column (or of an open drawer), at most three toasts and then
"+N more waiting", each toast's avatar, sentence, name link, Close and Answer, the polite live region, the arrival motion and its reduced-motion rule, the
focus when a toast leaves, and its section of the gallery. Offline: Node and the shared fake document, and the stylesheet's text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_blocks_toasts.py
"""
from __future__ import annotations

import re

from test_interface_blocks import BLOCKS, CSS, EXPECTED_STATES, INTERFACE, declarations, needs_node, rule, run_node, strip_comments

# Every rule of the UB-06 section, in order: (selector, declarations). The canvas's rule each stands for: openhora-bridge.css 323-333 and 2361-2362
# (the stack's place beside the column: 16 px + the column's 46 px (the page's --wb-rail-w, 36 + 8 + 2 x the border) + 16 px = 78 px from the right;
# beside a 380 px drawer that opens --wb-rail-gap (8 px) left of the column: 70 + 380 + 16 = 466 px), and the design system's Motion row "toast arrival".
RULES = [
    ('.wb-blk-toasts', 'position: absolute; z-index: 3; right: calc(var(--wb-edge) + var(--wb-rail-w) + var(--wb-edge)); bottom: var(--wb-blk-wtools-bottom, var(--wb-edge)); display: flex; flex-direction: column; gap: 8px; max-height: calc(100% - var(--wb-scr-top, var(--wb-edge)) - var(--wb-blk-wtools-bottom, var(--wb-edge))); overflow-y: auto;'),
    ('.wb-blk-toasts.is-beside-panel', 'right: calc(var(--wb-edge) + var(--wb-rail-w) + var(--wb-rail-gap) + var(--wb-panel-narrow) + var(--wb-edge));'),
    ('.wb-blk-toast', 'box-sizing: border-box; width: var(--wb-panel-narrow); max-width: 100%; background-color: var(--wb-raised); box-shadow: var(--wb-elev); color: var(--pui-text);'),
    ('.wb-blk-toast-body', 'display: flex; flex-direction: column; gap: 12px; padding: 12px;'),
    ('.wb-blk-toast-row', 'flex-direction: row; align-items: center; justify-content: space-between;'),
    ('.wb-blk-toast-text', 'margin: 0; font-size: 14px; line-height: 1.5;'),
    ('.wb-blk-toast-who', 'display: flex; align-items: center; gap: 8px; min-width: 0;'),
    ('.wb-blk-toast-who .wb-blk-toast-text', 'flex: 1 1 auto; min-width: 0; overflow-wrap: anywhere;'),
    ('.wb-blk-toast-actions', 'display: flex; justify-content: flex-end; gap: 8px;'),
    ('.wb-blk-toast .pui-btn', 'height: var(--wb-control-h); box-sizing: border-box; padding: 0 10px;'),
    ('.wb-blk-toast-term', 'background-color: color-mix(in oklab, var(--pui-error) 12%, var(--wb-raised)); border: 1px solid color-mix(in oklab, var(--pui-error) 45%, var(--wb-raised));'),
    ('.wb-blk-toast-head', 'display: flex; align-items: center; gap: 8px; min-width: 0;'),
    ('.wb-blk-toast-head > .wb-icon', 'flex: none; color: var(--wb-ink-error);'),
    ('.wb-blk-toast-title', 'margin: 0; min-width: 0; font-size: 14px; line-height: 1.5; font-weight: 600; overflow-wrap: anywhere;'),
]
MOTION = [
    "@keyframes wb-blk-toast-in { to { opacity: 0; translate: 0 8px; } }",
    ".wb-blk-toast.is-arriving { animation: wb-blk-toast-in 0.2s ease-in reverse; }",
    "@media (prefers-reduced-motion: reduce) { .wb-blk-toast.is-arriving { animation: none; } }",
]

STATES = ["ub-06/one", "ub-06/three", "ub-06/more", "ub-06/drawer", "ub-06/motion", "ub-06/part-toast", "ub-06/part-more", "ub-06/terminal-accept",
          "ub-06/terminal-unreachable", "ub-06/terminal-stack", "ub-06/terminal-drawer", "ub-06/terminal-copied", "ub-06/part-terminal"]
# The boards' captions, verbatim.
CAPTIONS = {
    "ub-06/one": "One toast, 16 px left of the floating world group's column, its bottom edge level with the group's",
    "ub-06/three": "Three toasts",
    "ub-06/more": 'Three toasts and "+2 more waiting"',
    "ub-06/drawer": "A 380 px drawer open: the stack 16 px left of it, the group staying in its column",
    "ub-06/motion": "With motion: rises 8 px and fades in. Reduced motion: appears in place, no movement.",
    "ub-06/part-toast": "Decision toast",
    "ub-06/part-more": '"+N more waiting"',
    "ub-06/terminal-accept": "Not accepted: the terminal toast alone, the title, the sentence, Copy command and Dismiss",
    "ub-06/terminal-unreachable": "The service unreachable: the title, the sentence, Try again and Dismiss",
    "ub-06/terminal-stack": "The terminal toast in the corner with two decision toasts and “+1 more waiting” above it: it takes one of the three places",
    "ub-06/terminal-drawer": "A 380 px drawer open: the terminal toast 16 px left of it, never over it",
    "ub-06/terminal-copied": "Copy pressed: “Copied” with the check for 2 seconds",
    "ub-06/part-terminal": "Terminal toast",
}
NOT_ACCEPTED_WORDS = "Accept it in the terminal: copy the command and run it there."
NOT_ACCEPTED_TITLE = "Configuration not accepted"
UNREACHABLE_TITLE = "Service unreachable"
UNREACHABLE_WORDS = "The service could not be reached. Is it still running?"
# The boards' sentences, in the order of the stack.
BRUNO = "Bruno needs you in Northwind site: effect"
ADA = "Ada needs you in Harbor app: review"
CLARA = "Clara needs you in Atlas docs: plan"


def ub06_section() -> str:
    css = CSS.read_text(encoding="utf-8")
    start = css.index("/* --- UB-06 toasts --- */")
    rest = css[start + 1:]
    end = rest.find("/* --- UB-")
    return css[start:] if end < 0 else css[start:start + 1 + end]


# --- the rules -----------------------------------------------------------------------------------------------------------------


def test_the_toasts_rules():
    section = strip_comments(ub06_section())
    lines = [ln for ln in section.splitlines() if ln.strip()]
    assert lines == [ln for ln in lines if ln.split(" {", 1)[0] in {s for s, _ in RULES}] + MOTION, "the section holds the rules of the table, then the motion"
    assert [ln.split(" {", 1)[0] for ln in lines[:len(RULES)]] == [s for s, _ in RULES]
    for selector, text in RULES:
        assert rule(selector) == declarations(text), selector
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(|url\(", section)


def test_the_stack_stands_level_with_the_group_and_only_its_arrival_moves():
    # the stack's bottom is the world group's (UB-03 reads the same property), so a screen that raises the group raises the toasts with it
    assert "var(--wb-blk-wtools-bottom, var(--wb-edge))" in rule(".wb-blk-wtools")["bottom"] == rule(".wb-blk-toasts")["bottom"]
    # under reduced motion the toast appears in place: its only animation is off, and nothing else in the section moves (the page's global rule holds too)
    section = strip_comments(ub06_section())
    assert section.count("animation:") == 2 and "transition" not in section


# --- the modules ---------------------------------------------------------------------------------------------------------------


def test_the_modules_draw_with_the_dom_helper_and_reach_nothing():
    toasts = (BLOCKS / "toasts.js").read_text(encoding="utf-8")
    model = (BLOCKS / "toasts-model.js").read_text(encoding="utf-8")
    assert re.findall(r"""from\s+["']([^"']+)["']""", toasts) == ["../dom.js", "./bust.js", "./children.js", "./toasts-model.js", "../frame/icons.js", "./copy.js", "../format.js"]
    assert re.findall(r"""from\s+["']([^"']+)["']""", model) == ["../format.js", "./inbox-model.js"]
    for text in (toasts, model):
        assert text.startswith("// @ts-check")
        assert "innerHTML" not in text and "location" not in text and "setTimeout" not in text, "no markup from a string, no route opened, no timer"
    assert not re.search(r"\bdocument\.\w", model), "the model reads no document"


MODEL = r"""
import "@FAKE@";
import { toastStack, toastSentence, toastRest, moreWords, waitingName, MAX_TOASTS } from "@JS@/blocks/toasts-model.js";
const item = (id, agent, projectName, kind, at) => ({ id, project: projectName.toLowerCase().replace(" ", "-"), projectName, kind, agent, createdAt: `2026-12-17T11:${at}:00Z` });
const items = [item(5, "ada", "Atlas docs", "review", "58"), item(1, "bruno", "Northwind site", "effect", "50"), item(3, "clara", "Atlas docs", "plan", "54"),
  item(2, "ada", "Harbor app", "review", "52"), item(4, "clara", "Harbor app", "question", "54")];
const ids = (s) => ({ shown: s.shown.map((i) => i.id), more: s.more && { count: s.more.count, oldest: s.more.oldest.id } });
console.log(JSON.stringify({
  max: MAX_TOASTS,
  all: ids(toastStack(items)), closedOne: ids(toastStack(items, [2])), closedSet: ids(toastStack(items, new Set([1, 2, 3]))),
  three: ids(toastStack(items.slice(1, 4))), none: ids(toastStack([])),
  sentence: toastSentence(items[1]), rest: toastRest(items[1]), unknownKind: toastSentence({ ...items[1], kind: "your_document" }),
  more: [moreWords(1), moreWords(2), moreWords(12)], waiting: waitingName("bruno"),
}));
"""


@needs_node
def test_the_model_shows_three_and_counts_the_rest(tmp_path):
    o = run_node(tmp_path, MODEL)
    assert o["max"] == 3
    # in the order the decisions opened (then by id); the three oldest are shown, "+N" counts the rest and opens the oldest of them
    assert o["all"] == {"shown": [1, 2, 3], "more": {"count": 2, "oldest": 4}}
    assert o["closedOne"] == {"shown": [1, 3, 4], "more": {"count": 1, "oldest": 5}}, "a closed toast leaves; the next decision takes its place"
    assert o["closedSet"] == {"shown": [4, 5], "more": None}
    assert o["three"] == {"shown": [1, 2, 3], "more": None} and o["none"] == {"shown": [], "more": None}
    assert o["sentence"] == BRUNO and o["rest"] == " needs you in Northwind site: effect"
    assert o["unknownKind"] == "Bruno needs you in Northwind site: your document"
    assert o["more"] == ["+1 more waiting", "+2 more waiting", "+12 more waiting"]
    assert o["waiting"] == "Bruno, waiting for you"


# --- the stack -----------------------------------------------------------------------------------------------------------------

STACK = r"""
import "@FAKE@";
import { createToasts } from "@JS@/blocks/toasts.js";
const items = [
  { id: 41, project: "northwind-site", projectName: "Northwind site", kind: "effect", agent: "bruno", createdAt: "2026-12-17T11:50:00Z" },
  { id: 42, project: "harbor-app", projectName: "Harbor app", kind: "review", agent: "ada", createdAt: "2026-12-17T11:52:00Z" },
  { id: 43, project: "atlas-docs", projectName: "Atlas docs", kind: "plan", agent: "clara", createdAt: "2026-12-17T11:54:00Z" },
  { id: 44, project: "harbor-app", projectName: "Harbor app", kind: "question", agent: "clara", createdAt: "2026-12-17T11:56:00Z" },
  { id: 45, project: "atlas-docs", projectName: "Atlas docs", kind: "review", agent: "ada", createdAt: "2026-12-17T11:58:00Z" },
];
const calls = [];
const t = createToasts({ onAnswer: (i) => calls.push(["answer", i.id]), onClose: (i) => calls.push(["close", i.id]), agentHref: (a, p) => `#/p/${p}/agent/${a}` });
const d = (n) => n.isText ? { text: n.data } : { tag: n.tagName, cls: n.attrs.class || "", attrs: { ...n.attrs }, text: n.textContent, kids: n.children.map(d) };
const toast = (n) => {
  const avatar = n.querySelector(".wb-blk-avatar"), link = n.querySelector(".wb-blk-name-link"), text = n.querySelector(".wb-blk-toast-text");
  return { cls: n.attrs.class, label: n.attrs["aria-label"], arriving: n.classList.contains("is-arriving"), text: text.textContent, textKids: text.children.map(d),
    avatar: avatar && { role: avatar.attrs.role, label: avatar.attrs["aria-label"], title: avatar.attrs.title, kids: avatar.children.map((c) => [c.tagName, c.attrs.class, c.attrs["aria-hidden"] || null]) },
    link: link && { href: link.attrs.href, text: link.textContent },
    buttons: n.querySelectorAll("button").map((b) => [b.textContent, b.attrs.class, b.attrs.type]) };
};
const root = { tag: t.el.tagName, cls: t.el.attrs.class, role: t.el.attrs.role, label: t.el.attrs["aria-label"], live: t.el.attrs["aria-live"], kids: t.el.children.length };
t.set({ items: items.slice(0, 1) });
const one = t.el.children.map(toast);
const bruno = t.el.children[0];
bruno.listeners.animationend.forEach((fn) => fn({}));
const afterEnd = bruno.classList.contains("is-arriving");
t.set({ items: items.slice(0, 3) });
const three = t.el.children.map(toast);
const keptBruno = t.el.children[0] === bruno && !bruno.dropped;
t.set({ items });
const five = t.el.children.map(toast);
for (const b of t.el.querySelectorAll("button")) b.click();
t.set({ items, closed: [42], shifted: true });
const closed = { toasts: t.el.children.map((n) => n.attrs["aria-label"]), shifted: t.el.classList.contains("is-beside-panel") };
t.el.children[0].querySelector("button").click();
t.set({ items, closed: [42, 43] });
const lastOne = { toasts: t.el.children.map((n) => n.attrs["aria-label"]), shifted: t.el.classList.contains("is-beside-panel") };
t.set({ items: [] });
console.log(JSON.stringify({ root, one, afterEnd, three, keptBruno, five, calls, closed, lastOne, empty: t.el.children.length }));
"""


@needs_node
def test_the_stack_its_toasts_their_words_and_buttons(tmp_path):
    o = run_node(tmp_path, STACK)
    assert o["root"] == {"tag": "DIV", "cls": "wb-blk wb-blk-toasts", "role": "region", "label": "Decisions waiting", "live": "polite", "kids": 0}
    [b] = o["one"]
    assert b["cls"] == "pui-card wb-blk-toast is-arriving" and b["arriving"] and b["label"] == BRUNO
    assert b["text"] == BRUNO and b["textKids"][0]["tag"] == "A" and b["textKids"][1] == {"text": " needs you in Northwind site: effect"}
    assert b["link"] == {"href": "#/p/northwind-site/agent/bruno", "text": "Bruno"}
    assert b["avatar"] == {"role": "img", "label": "Bruno, waiting for you", "title": "Bruno, waiting for you",
                           "kids": [["SPAN", "wb-blk-avatar-art", None], ["SPAN", "wb-blk-avatar-mark is-waiting", "true"]]}
    assert b["buttons"] == [["Close", "pui-btn pui-outline pui-surface", "button"], ["Answer", "pui-btn pui-solid pui-theme", "button"]]
    assert o["afterEnd"] is False, "the arrival plays once"
    assert [t["label"] for t in o["three"]] == [BRUNO, ADA, CLARA]
    assert [t["arriving"] for t in o["three"]] == [False, True, True], "only the toasts that join the stack arrive"
    assert o["keptBruno"], "a toast already shown keeps its node: the live region does not announce it again"
    # five open: "+2 more waiting" at the top of the stack, then the three oldest
    assert [t["label"] for t in o["five"]] == ["+2 more waiting", BRUNO, ADA, CLARA]
    more = o["five"][0]
    assert more["text"] == "+2 more waiting" and more["buttons"] == [["Answer", "pui-btn pui-solid pui-theme", "button"]] and more["avatar"] is None
    # the buttons in page order: +N's Answer (the oldest of the two it counts, 44), then Close and Answer of each toast
    assert o["calls"][:7] == [["answer", 44], ["close", 41], ["answer", 41], ["close", 42], ["answer", 42], ["close", 43], ["answer", 43]]
    assert o["closed"] == {"toasts": ["+1 more waiting", BRUNO, CLARA, "Clara needs you in Harbor app: question"], "shifted": True}
    assert o["calls"][7] == ["answer", 45], "with 42 closed, +1 counts 45 alone"
    assert o["lastOne"] == {"toasts": [BRUNO, "Clara needs you in Harbor app: question", "Ada needs you in Atlas docs: review"], "shifted": False}
    assert o["empty"] == 0, "the region stays in the page, empty"


LOOK = r"""
import "@FAKE@";
import { decisionToast } from "@JS@/blocks/toasts.js";
import { LOOKS } from "@DEMO@/gallery-data.js";
const item = { id: 41, project: "northwind-site", projectName: "Northwind site", kind: "effect", agent: "bruno", createdAt: "2026-12-17T11:50:00Z" };
const none = () => {};
const n = decisionToast(item, { onAnswer: none, onClose: none, agentHref: () => "#", agentLook: (a) => LOOKS[a] });
const art = n.querySelector(".wb-blk-avatar").children[0];
let threw = null;
try { decisionToast(item, { onAnswer: none, onClose: none, agentHref: () => "https://northwind.example/" }); } catch (e) { threw = e.message; }
console.log(JSON.stringify({ art: [art.tagName, art.attrs.class, art.attrs["aria-hidden"]], arriving: n.classList.contains("is-arriving"), threw }));
"""


@needs_node
def test_the_avatar_is_the_agents_bust_and_the_name_links_only_inside_the_page(tmp_path):
    o = run_node(tmp_path, LOOK.replace("@DEMO@", (INTERFACE / "demo").as_uri()))
    assert o["art"] == ["CANVAS", "wb-blk-avatar-art wb-blk-bust", "true"]
    assert o["arriving"] is False, "a toast drawn alone (a part) has no arrival"
    assert o["threw"] == "a link on this page is a hash link"


FOCUS = r"""
import "@FAKE@";
import { createToasts } from "@JS@/blocks/toasts.js";
const at = (m) => `2026-12-17T11:${m}:00Z`;
const items = [
  { id: 1, project: "northwind-site", projectName: "Northwind site", kind: "effect", agent: "bruno", createdAt: at("50") },
  { id: 2, project: "harbor-app", projectName: "Harbor app", kind: "review", agent: "ada", createdAt: at("52") },
  { id: 3, project: "atlas-docs", projectName: "Atlas docs", kind: "plan", agent: "clara", createdAt: at("54") },
  { id: 4, project: "harbor-app", projectName: "Harbor app", kind: "question", agent: "clara", createdAt: at("56") },
];
const none = () => {};
const t = createToasts({ onAnswer: none, onClose: none, agentHref: () => "#" });
const where = () => { const a = document.activeElement; let n = a; while (n && !n.classList.contains("wb-blk-toast")) n = n.parent;
  return a ? [n ? n.attrs["aria-label"] : null, a.textContent] : null; };
const button = (label, word) => t.el.children.find((n) => n.attrs["aria-label"] === label).querySelectorAll("button").find((b) => b.textContent === word);
const seen = [];
t.set({ items: items.slice(0, 3) });
button("Ada needs you in Harbor app: review", "Answer").focus();
t.set({ items: items.slice(0, 4) });                       // a decision joins: the focus stays where it was
seen.push(where());
button("Bruno needs you in Northwind site: effect", "Close").focus();
t.set({ items: items.slice(0, 4), closed: [1] });          // the focused toast leaves: the focus goes to the same place, the next toast's Close
seen.push(where());
button("Clara needs you in Harbor app: question", "Answer").focus();
t.set({ items: items.slice(0, 4), closed: [1, 4] });       // the last toast leaves: the focus goes to the last control left
seen.push(where());
t.set({ items: items.slice(0, 4), closed: [1, 2, 3, 4] }); // nothing left: the focus is not moved
seen.push(where());
console.log(JSON.stringify(seen));
"""


@needs_node
def test_the_focus_stays_and_moves_to_the_same_place_when_its_toast_leaves(tmp_path):
    assert run_node(tmp_path, FOCUS) == [
        ["Ada needs you in Harbor app: review", "Answer"],
        ["Ada needs you in Harbor app: review", "Close"],
        ["Clara needs you in Atlas docs: plan", "Answer"],
        ["Clara needs you in Atlas docs: plan", "Answer"],
    ]


# --- the gallery ---------------------------------------------------------------------------------------------------------------

GALLERY = r"""
import "@FAKE@";
import { buildGallery } from "@DEMO@/gallery.js";
const main = document.createElement("main");
buildGallery(main);
await new Promise((r) => setTimeout(r, 0));   // the pressed Copy answers on the next tick
const section = main.querySelector("#ub-06");
const out = { title: section.children[0].textContent, cells: {} };
for (const mode of ["wb-gal-dark", "wb-gal-light"]) {
  out.cells[mode] = section.querySelectorAll(`.${mode} .wb-gal-cell`).map((cell) => {
    const world = cell.querySelector(".wb-gal-tworld");
    const stack = cell.querySelector(".wb-blk-toasts");
    const drawer = cell.querySelector(".wb-gal-wdrawer");
    const group = cell.querySelector(".wb-blk-wtools");
    return {
      state: cell.attrs["data-state"], caption: cell.querySelector("figcaption").textContent,
      world: world ? world.attrs.class : null, order: world ? world.children.map((c) => c.attrs.class.split(" ")[0] === "wb-blk" ? c.attrs.class.split(" ").find((n) => n.startsWith("wb-blk-")) : c.attrs.class) : null,
      shifted: stack ? stack.classList.contains("is-beside-panel") : null, drawer: drawer ? drawer.textContent : null,
      group: group ? group.children.filter((b) => b.tagName === "BUTTON").map((b) => b.attrs["aria-label"]) : null,
      toasts: cell.querySelectorAll(".wb-blk-toast").map((n) => n.attrs["aria-label"]),
      words: cell.querySelectorAll(".wb-blk-toast-text").map((n) => n.textContent),
      buttons: cell.querySelectorAll(".wb-blk-toast button").map((b) => b.textContent),
      busts: cell.querySelectorAll(".wb-blk-bust").length,
    };
  });
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_gallery_draws_every_state_of_the_board(tmp_path):
    assert [s for s in EXPECTED_STATES if s.startswith("ub-06/")] == STATES
    o = run_node(tmp_path, GALLERY.replace("@DEMO@", (INTERFACE / "demo").as_uri()))
    assert o["title"] == "UB-06 · Toasts"
    group = ["Zoom out", "Zoom in", "Fit the world", "Edit the office"]
    for mode in ("wb-gal-dark", "wb-gal-light"):
        cells = {c["state"]: c for c in o["cells"][mode]}
        assert list(cells) == STATES
        for state, c in cells.items():
            assert c["caption"] == CAPTIONS[state], state
            assert c["busts"] == len([t for t in c["toasts"] if "needs you" in t]), "every decision toast shows its agent's bust"
        for state in ("ub-06/one", "ub-06/three", "ub-06/more", "ub-06/drawer", "ub-06/motion"):
            assert cells[state]["group"] == group, "the world group stands in its column"
        assert cells["ub-06/one"]["order"] == ["wb-blk-toasts", "wb-blk-wtools"] and cells["ub-06/one"]["toasts"] == [BRUNO]
        assert cells["ub-06/one"]["world"] == "wb-gal-tworld" and cells["ub-06/one"]["shifted"] is False
        assert cells["ub-06/one"]["buttons"] == ["Close", "Answer"]
        assert cells["ub-06/three"]["toasts"] == [BRUNO, ADA, CLARA]
        assert cells["ub-06/more"]["toasts"] == ["+2 more waiting", BRUNO, ADA, CLARA] and cells["ub-06/more"]["world"] == "wb-gal-tworld is-h500"
        assert cells["ub-06/more"]["words"] == ["+2 more waiting", BRUNO, ADA, CLARA]
        assert cells["ub-06/more"]["buttons"] == ["Answer"] + ["Close", "Answer"] * 3
        drawn = cells["ub-06/drawer"]
        assert drawn["order"] == ["wb-gal-wdrawer", "wb-blk-toasts", "wb-blk-wtools"] and drawn["drawer"] == "drawer, 380 px" and drawn["shifted"] is True
        assert drawn["toasts"] == [BRUNO, ADA, CLARA] and drawn["world"] == "wb-gal-tworld is-h540"
        assert all(cells[s]["drawer"] is None for s in STATES if s not in ("ub-06/drawer", "ub-06/terminal-drawer"))
        # the terminal toast: the last child of the stack, the corner's, in the gallery's six states
        assert cells["ub-06/terminal-accept"]["toasts"] == [NOT_ACCEPTED_TITLE] and cells["ub-06/terminal-accept"]["world"] == "wb-gal-tworld is-h500"
        assert cells["ub-06/terminal-unreachable"]["toasts"] == [UNREACHABLE_TITLE] and cells["ub-06/terminal-unreachable"]["buttons"] == ["Try again", "Dismiss"], "Try again, then Dismiss"
        assert cells["ub-06/terminal-stack"]["toasts"] == ["+1 more waiting", BRUNO, ADA, NOT_ACCEPTED_TITLE], "the notice takes one of the three places"
        drawn = cells["ub-06/terminal-drawer"]
        assert drawn["shifted"] is True and drawn["drawer"] == "drawer, 380 px" and drawn["toasts"] == [NOT_ACCEPTED_TITLE]
        assert cells["ub-06/part-terminal"]["toasts"] == [NOT_ACCEPTED_TITLE] and cells["ub-06/part-terminal"]["world"] is None
        for state in ("ub-06/terminal-accept", "ub-06/terminal-stack", "ub-06/terminal-drawer", "ub-06/part-terminal"):
            assert cells[state]["buttons"][-2:] == ["Copy command", "Dismiss"], state + ": Copy command, then Dismiss"
        assert cells["ub-06/terminal-copied"]["buttons"][-2:] == ["Copied", "Dismiss"], "Copy pressed: Copied"


def test_the_gallery_world_is_the_boards_868_px_area():
    css = (INTERFACE / "demo" / "gallery.css").read_text(encoding="utf-8")
    world = re.search(r"^\.wb-gal-tworld \{ (.*) \}$", css, re.M).group(1)
    assert "position: relative;" in world and "width: 868px;" in world and "height: 416px;" in world and "overflow: hidden;" in world
    assert ".wb-gal-tworld.is-h500 { height: 500px; }" in css and ".wb-gal-tworld.is-h540 { height: 540px; }" in css
    # the drawer stand-in is UB-03's: it opens 8 px left of the column, 70 px from the right edge, as the stack's shifted place assumes
    assert "right: calc(var(--wb-edge) + var(--wb-rail-w) + var(--wb-rail-gap));" in re.search(r"^\.wb-gal-wdrawer \{ (.*) \}$", css, re.M).group(1)
    data = (INTERFACE / "demo" / "gallery-toasts.js").read_text(encoding="utf-8")
    assert "@" not in data and "https://" not in data and "http://" not in data
    assert set(re.findall(r'agent: "([a-z]+)"', data)) == {"ada", "bruno", "clara"}
    assert set(re.findall(r'projectName: "([^"]+)"', data)) == {"Northwind site", "Harbor app", "Atlas docs"}


def test_the_column_and_the_gap_are_the_pages_tokens():
    """The stack stands beside the rail's column by the page's own tokens (base.css), never by a copy of their formula or a literal 46 or 8 px."""
    section = ub06_section()
    assert "--wb-blk-toasts-col" not in CSS.read_text(encoding="utf-8")
    assert "var(--wb-rail-w)" in rule(".wb-blk-toasts")["right"] and "var(--wb-rail-gap)" in rule(".wb-blk-toasts.is-beside-panel")["right"]
    assert not re.search(r"\b(46|8)px\b", " ".join(rule(s)["right"] for s in (".wb-blk-toasts", ".wb-blk-toasts.is-beside-panel"))), section


ARRIVAL = r"""
import { FakeNode } from "@FAKE@";
import { createToasts } from "@JS@/blocks/toasts.js";
// the fake document forgets nothing on removeEventListener: here it removes, as a browser does
FakeNode.prototype.removeEventListener = function (type, fn) { this.listeners[type] = (this.listeners[type] || []).filter((f) => f !== fn); };
const item = (id) => ({ id, project: "northwind-site", projectName: "Northwind site", kind: "effect", agent: "bruno", createdAt: "2026-12-17T11:50:00Z" });
const five = [41, 42, 43, 44, 45].map(item), three = five.slice(0, 3);
const t = createToasts({ onAnswer: () => {}, onClose: () => {}, agentHref: () => "#" });
const counts = [];
let more = null;
// "+N more waiting" joins and leaves the stack again and again; under reduced motion no animation ends its arrival
for (let i = 0; i < 4; i++) {
  t.set({ items: five });
  more = t.el.children[0];
  counts.push([(more.listeners.animationend || []).length, (more.listeners.animationcancel || []).length]);
  t.set({ items: three });
}
t.set({ items: five });
more.listeners.animationend.slice().forEach((fn) => fn({}));
const ended = [more.classList.contains("is-arriving"), more.listeners.animationend.length, more.listeners.animationcancel.length];
console.log(JSON.stringify({ counts, ended }));
"""


@needs_node
def test_a_toast_that_joins_again_never_gathers_listeners(tmp_path):
    o = run_node(tmp_path, ARRIVAL)
    assert o["counts"] == [[1, 1]] * 4, "each arrival of the reused +N node holds one pair of listeners, the earlier pair is removed"
    assert o["ended"] == [False, 0, 0], "the end of the animation removes the class and both listeners"
