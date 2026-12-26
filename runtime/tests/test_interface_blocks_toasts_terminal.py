"""Tests of the terminal toast of the toasts block (TERM-TOAST): a notice about the whole service or project that tells the person to act outside the
page (the configuration not accepted, with its command and Copy, or the service unreachable, with Try again), the stack's last child, one of its three
places, closable, drawn once while its key is the same. Offline: Node and the shared fake document, and the stylesheet's text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_blocks_toasts_terminal.py
"""
from __future__ import annotations

import re

from test_interface_blocks import BLOCKS, CSS, needs_node, rule, run_node, strip_comments
from test_interface_blocks_toasts import ADA, BRUNO, NOT_ACCEPTED_TITLE, NOT_ACCEPTED_WORDS, UNREACHABLE_TITLE, UNREACHABLE_WORDS, ub06_section

COMMAND = "python3 /home/demo/openhora/runtime/cli.py accept-config --project /home/demo/northwind-site --sha256 bf7be128c7d4dc05da04c62f93c864bf00620d58d53613b228ba8085440cf858"

MODEL = r"""
import "@FAKE@";
import { toastStack, noticeSentence, noticeTitle, NOTICE_WORDS, MAX_TOASTS } from "@JS@/blocks/toasts-model.js";
const item = (id, at) => ({ id, project: "p", projectName: "P", kind: "effect", agent: "bruno", createdAt: `2026-12-17T11:${at}:00Z` });
const items = [item(1, "50"), item(2, "52"), item(3, "54"), item(4, "56")];
const ids = (s) => ({ shown: s.shown.map((i) => i.id), more: s.more && { count: s.more.count, oldest: s.more.oldest.id } });
console.log(JSON.stringify({
  words: NOTICE_WORDS, frozen: Object.isFrozen(NOTICE_WORDS), max: MAX_TOASTS,
  titles: [noticeTitle({ key: "k", kind: "not-accepted", command: "c" }), noticeTitle({ key: "u", kind: "unreachable", address: null, retry: true })],
  accept: noticeSentence({ key: "k", kind: "not-accepted", command: "c" }),
  deskLost: noticeSentence({ key: "unreachable", kind: "unreachable", address: null, retry: true }),
  phoneLost: noticeSentence({ key: "unreachable", kind: "unreachable", address: "192.0.2.10:8443", retry: false }),
  full: ids(toastStack(items)), two: ids(toastStack(items, [], 2)), twoThree: ids(toastStack(items.slice(0, 3), [], 2)), twoMany: ids(toastStack(items, [1], 2)),
}));
"""


@needs_node
def test_the_words_the_sentence_and_the_stack_with_one_place_taken(tmp_path):
    o = run_node(tmp_path, MODEL)
    assert o["words"] == {"notAccepted": NOT_ACCEPTED_WORDS, "unreachable": UNREACHABLE_WORDS, "notAcceptedTitle": NOT_ACCEPTED_TITLE,
                          "unreachableTitle": UNREACHABLE_TITLE, "copy": "Copy", "dismiss": "Dismiss", "tryAgain": "Try again"} and o["frozen"]
    assert o["accept"] == NOT_ACCEPTED_WORDS and o["titles"] == [NOT_ACCEPTED_TITLE, UNREACHABLE_TITLE], "the one sentence for both layouts, and a title for each kind"
    assert o["deskLost"] == UNREACHABLE_WORDS and o["phoneLost"] == "Cannot reach the service at 192.0.2.10:8443."
    assert o["max"] == 3 and o["full"] == {"shown": [1, 2, 3], "more": {"count": 1, "oldest": 4}}
    assert o["two"] == {"shown": [1, 2], "more": {"count": 2, "oldest": 3}}, "with the notice in one place, two decisions are shown and the rest counted"
    assert o["twoThree"] == {"shown": [1, 2], "more": {"count": 1, "oldest": 3}} and o["twoMany"] == {"shown": [2, 3], "more": {"count": 1, "oldest": 4}}


TOAST = r"""
import "@FAKE@";
import { createToasts, terminalToast } from "@JS@/blocks/toasts.js";
const none = () => {};
const calls = [];
const handlers = { onAnswer: none, onClose: none, agentHref: () => "#", onCloseNotice: (n) => calls.push(["close", n.key]), onRetry: () => calls.push(["retry"]) };
const dom = (n) => ({ tag: n.tagName, cls: n.attrs.class || "", role: n.attrs.role || null, label: n.attrs["aria-label"] || null, title: n.attrs.title || null, type: n.attrs.type || null, text: n.textContent });
const accept = { key: "not-accepted\nnorthwind-site\nCMD", kind: "not-accepted", command: "CMD" };
const lost = { key: "unreachable", kind: "unreachable", address: null, retry: true };
const phoneLost = { key: "unreachable", kind: "unreachable", address: "192.0.2.10:8443", retry: false };
const shape = (n) => ({
  article: dom(n), body: dom(n.children[0]), head: dom(n.children[0].children[0]), headKids: n.children[0].children[0].children.map(dom),
  sentence: dom(n.children[0].children[1]), actions: dom(n.children[0].children[2]), kids: n.children[0].children.map((c) => c.attrs.class || ""),
  buttons: n.querySelectorAll("button").map((b) => [b.textContent, b.attrs.class, b.attrs.title || null, b.attrs["aria-description"] || null]),
  code: n.querySelector("code"), notes: n.querySelectorAll(".wb-blk-note").length, closeIcon: n.querySelector(".wb-blk-icon-sm"),
});
const a = terminalToast(accept, handlers), l = terminalToast(lost, handlers), p = terminalToast(phoneLost, handlers);
const byText = (n, text) => n.querySelectorAll("button").find((b) => b.textContent === text);
byText(a, "Dismiss").click();
byText(l, "Dismiss").click();
byText(l, "Try again").click();
console.log(JSON.stringify({ accept: shape(a), lost: shape(l), phone: shape(p), calls, copyTitle: a.querySelector(".pui-theme").attrs.title }));
"""


@needs_node
def test_the_toast_dom_its_names_and_its_buttons(tmp_path):
    o = run_node(tmp_path, TOAST.replace("CMD", COMMAND))
    a = o["accept"]
    assert a["article"]["tag"] == "ARTICLE" and a["article"]["cls"] == "pui-card wb-blk-toast wb-blk-toast-term" and a["article"]["label"] == NOT_ACCEPTED_TITLE
    assert a["article"]["role"] == "alert", "announced once, as an alert"
    assert a["body"]["cls"] == "pui-card-content wb-blk-toast-body" and a["head"]["cls"] == "wb-blk-toast-head"
    assert a["notes"] == 0 and a["code"] is None and a["closeIcon"] is None, "the card itself is the error: no nested note, no command box, no ×"
    assert a["headKids"][0]["cls"].startswith("wb-icon wb-icon-circle-alert") and a["headKids"][1]["cls"] == "wb-blk-toast-title" and a["headKids"][1]["text"] == NOT_ACCEPTED_TITLE
    assert a["sentence"]["cls"] == "wb-blk-toast-text" and a["sentence"]["text"] == NOT_ACCEPTED_WORDS
    assert a["kids"][:3] == ["wb-blk-toast-head", "wb-blk-toast-text", "wb-blk-toast-actions"]
    assert [b[0] for b in a["buttons"]] == ["Dismiss", "Copy"] \
        and [b[1] for b in a["buttons"]] == ["pui-btn pui-outline pui-surface", "pui-btn pui-solid pui-theme"], "Dismiss is the outline button, Copy the solid theme one, at the right"
    assert a["buttons"][1][2] == COMMAND and a["buttons"][1][3] == COMMAND and o["copyTitle"] == COMMAND, "the whole command can be read before it is pasted"
    assert a["buttons"][0][1] == "pui-btn pui-outline pui-surface" and a["buttons"][0][2] is None
    lost = o["lost"]
    assert lost["article"]["label"] == UNREACHABLE_TITLE and lost["sentence"]["text"] == UNREACHABLE_WORDS
    assert [b[0] for b in lost["buttons"]] == ["Dismiss", "Try again"] and lost["buttons"][1][1] == "pui-btn pui-solid pui-theme"
    phone = o["phone"]
    assert phone["sentence"]["text"] == "Cannot reach the service at 192.0.2.10:8443." and [b[0] for b in phone["buttons"]] == ["Dismiss"], \
        "the phone names the address and has no Try again (it polls each second)"
    assert o["calls"] == [["close", f"not-accepted\nnorthwind-site\n{COMMAND}"], ["close", "unreachable"], ["retry"]], "Dismiss hands the notice to its handler; the block keeps nothing"


STACK = r"""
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
const calls = [];
let focusAfter = null;
const outside = document.createElement("button");
const t = createToasts({ onAnswer: none, onClose: none, agentHref: () => "#", onCloseNotice: (n) => calls.push(["close", n.key]), focusAfter: () => focusAfter, copy: async () => true, later: none });
const accept = { key: "a", kind: "not-accepted", command: "CMD" }, other = { key: "b", kind: "not-accepted", command: "CMD2" };
const labels = () => t.el.children.map((n) => n.attrs["aria-label"]);
const out = {};
t.set({ items: items.slice(0, 1), notice: accept });
out.one = labels();
const node = t.el.children[1];
out.arriving = node.classList.contains("is-arriving");
t.set({ items: items.slice(0, 1), notice: accept });
out.kept = t.el.children[1] === node;
t.set({ items: items.slice(0, 1), notice: accept, shifted: true });
out.keptShifted = t.el.children[1] === node && t.el.classList.contains("is-beside-panel");
// Copy pressed: Copied stays through a redraw with the same key
node.querySelector(".pui-theme").click();
await new Promise((r) => setTimeout(r, 0));
t.set({ items: items.slice(0, 1), notice: accept });
out.copied = t.el.children[1].querySelector(".pui-theme").textContent;
t.set({ items: items.slice(0, 1), notice: other });
out.replaced = t.el.children[1] !== node && t.el.children[1].querySelector(".pui-theme").attrs.title;
out.copyReset = t.el.children[1].querySelector(".pui-theme").textContent;
// the places: two decisions, "+N" and the notice in the corner
t.set({ items, notice: accept });
out.full = labels();
t.set({ items: items.slice(0, 2), notice: accept });
out.two = labels();
t.set({ items: [], notice: accept });
out.alone = labels();
t.set({ items: items.slice(0, 2), notice: null });
out.none = labels();
// the focus after a close: the nearest decision toast's first control, else focusAfter(), else not moved
const closeButton = () => t.el.children[t.el.children.length - 1].querySelector(".pui-theme");
const where = () => { const a = document.activeElement; let n = a; while (n && !(n.classList && n.classList.contains("wb-blk-toast"))) n = n.parent; return a ? [n ? n.attrs["aria-label"] : null, a.attrs["aria-label"] || a.textContent] : null; };
t.set({ items: items.slice(0, 2), notice: accept });
closeButton().focus();
t.set({ items: items.slice(0, 2), notice: null });
out.focusDecision = where();
t.set({ items: [], notice: accept });
closeButton().focus();
focusAfter = outside;
t.set({ items: [], notice: null });
out.focusFrame = document.activeElement === outside;
t.set({ items: [], notice: accept });
closeButton().focus();
focusAfter = null;
const before = document.activeElement;
t.set({ items: [], notice: null });
out.focusKept = document.activeElement !== before;
// a focus elsewhere in the stack is not taken by the notice's coming or going
t.set({ items: items.slice(0, 2) });
t.el.children[0].querySelector("button").focus();
t.set({ items: items.slice(0, 2), notice: accept });
const stays = where();
t.set({ items: items.slice(0, 2), notice: null });
out.stays = [stays, where()];
// a decision toast closes with the focus on it and only the notice is left: the notice's first control, never the body
t.set({ items: items.slice(0, 1), notice: accept });
t.el.children[0].querySelector("button").focus();
t.set({ items: [], notice: accept });
out.onlyNotice = [where(), document.activeElement !== document.body];
// the notice's key changes while its Copy or × holds the focus: the same control in the new notice
t.set({ items: [], notice: accept });
t.el.children[0].querySelector(".pui-theme").focus();
const oldNode = t.el.children[0];
t.set({ items: [], notice: other });
out.sameControl = [t.el.children[0] !== oldNode, t.el.children[0].contains(document.activeElement), document.activeElement.textContent];
t.el.children[0].querySelectorAll("button")[0].focus();
t.set({ items: [], notice: accept });
out.sameClose = [t.el.children[0].contains(document.activeElement), document.activeElement.textContent];
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_notice_is_the_last_child_keeps_its_node_and_takes_one_of_the_three_places(tmp_path):
    o = run_node(tmp_path, STACK.replace("CMD2", "second command").replace("CMD", COMMAND))
    assert o["one"] == [BRUNO, NOT_ACCEPTED_TITLE], "the notice is the last child: the toast nearest the corner"
    assert o["arriving"] is True and o["kept"] and o["keptShifted"], "a set with the same key keeps the node: announced once, not rebuilt"
    assert o["copied"] == "Copied", "Copy's Copied state survives a redraw with the same key"
    assert o["replaced"] == "second command" and o["copyReset"] == "Copy", "a new key is a new node"
    assert o["full"] == ["+2 more waiting", BRUNO, ADA, NOT_ACCEPTED_TITLE], "the notice takes one of the three places: two decisions, then the rest counted"
    assert o["two"] == [BRUNO, ADA, NOT_ACCEPTED_TITLE] and o["alone"] == [NOT_ACCEPTED_TITLE] and o["none"] == [BRUNO, ADA]
    assert o["focusDecision"] == [ADA, "Ada"], "the focus goes to the nearest decision toast's first control (its agent link)"
    assert o["focusFrame"], "with no toast left it goes to what the frame gives"
    assert o["focusKept"] is False, "if the frame gives none, the focus is not moved"
    assert o["stays"][0] == [BRUNO, "Close"] and o["stays"][1] == o["stays"][0], "a focus on a decision toast is not taken by the notice coming or going"
    assert o["onlyNotice"][1] and o["onlyNotice"][0][0] == NOT_ACCEPTED_TITLE, "with only the notice left the focus goes to it, not to the body"
    assert o["sameControl"] == [True, True, "Copy"], "a new key: the focus follows to the same control in the new notice"
    assert o["sameClose"] == [True, "Dismiss"]


def test_the_toast_never_scrolls_sideways():
    css = CSS.read_text(encoding="utf-8")
    section = strip_comments(ub06_section())
    rest = section.replace("overflow-wrap", "").replace("overflow-y: auto; }\n.wb-blk-toasts.is-beside", "")
    assert rule(".wb-blk-toasts")["overflow-y"] == "auto" and "max-height" in rule(".wb-blk-toasts"), "the stack is bounded and scrolls up and down"
    assert "overflow" not in rest.replace("overflow-y: auto;", "", 1) and rest.count("max-height") == 1, "no sideways scroll, and no bound on a toast itself"
    assert rule(".wb-blk-toast-head")["display"] == "flex" and rule(".wb-blk-toast-title")["color"] == "var(--wb-ink-error)" and ".wb-blk-toast-term" not in section, "the card is neutral; the title and the icon are in the error ink"
    assert ".wb-blk-toast .wb-blk-copy" not in section and ".wb-blk-icon-sm" not in section, "the buttons are the toast's own size: no ×, no small Copy"


def test_the_modules_keep_no_timer_and_the_phone_notice_rules_are_gone():
    for name in ("toasts.js", "toasts-model.js"):
        text = (BLOCKS / name).read_text(encoding="utf-8")
        assert "setTimeout" not in text and "setInterval" not in text and "innerHTML" not in text, name
    css = CSS.read_text(encoding="utf-8")
    for gone in (".wb-blk-pnotice", ".wb-blk-pcommand", ".wb-blk-pcopy"):
        assert gone not in css, gone
    assert ".wb-blk-ptop {" in css and ".wb-blk-phone.is-dim .wb-blk-pworld" in css, "the follow bar's place and the dimming stay"


LATE = r"""
import "@FAKE@";
import { createToasts, terminalToast } from "@JS@/blocks/toasts.js";
const none = () => {};
const calls = [];
const handlers = { onAnswer: none, onClose: none, agentHref: () => "#", onCloseNotice: (n) => calls.push(["close", n.key]), onOpenNotice: (n) => calls.push(["open", n.hash]) };
const late = (order) => ({ key: `late\n${order}`, kind: "late", of: "k", hash: `#/place-${order}`, title: "Your text was not saved", sentence: `It is text ${order}.` });
const n = terminalToast(late(1), handlers);
const buttons = n.querySelectorAll("button").map((b) => [b.textContent, b.attrs.class]);
n.querySelectorAll("button").forEach((b) => b.click());
const t = createToasts(handlers);
t.set({ items: [], notice: late(1) });
const node = t.el.children[0];
t.set({ items: [], notice: late(1) });
const kept = t.el.children[0] === node;
node.querySelectorAll("button")[1].focus();
t.set({ items: [], notice: late(2) });
console.log(JSON.stringify({ role: n.attrs.role, label: n.attrs["aria-label"], text: n.querySelector(".wb-blk-toast-text").textContent, buttons, calls, kept,
  next: [t.el.children[0] !== node, t.el.children[0].contains(document.activeElement), document.activeElement.textContent] }));
"""


@needs_node
def test_a_late_refusal_is_an_alert_with_dismiss_and_open(tmp_path):
    o = run_node(tmp_path, LATE)
    assert o["role"] == "alert" and o["label"] == "Your text was not saved" and o["text"] == "It is text 1."
    assert o["buttons"] == [["Dismiss", "pui-btn pui-outline pui-surface"], ["Open", "pui-btn pui-solid pui-theme"]]
    assert o["calls"] == [["close", "late\n1"], ["open", "#/place-1"]], "each button hands the notice to its handler"
    assert o["kept"], "one key, one node: announced once"
    assert o["next"] == [True, True, "Open"], "the next one takes the focus on the same control"
