"""Tests of the terminal toast of the toasts block (TERM-TOAST): a notice about the whole service or project that tells the person to act outside the
page (the configuration not accepted, with its command and Copy, or the service unreachable, with Try again), the stack's last child, one of its three
places, closable, drawn once while its key is the same. Offline: Node and the shared fake document, and the stylesheet's text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_blocks_toasts_terminal.py
"""
from __future__ import annotations

import re

from test_interface_blocks import BLOCKS, CSS, needs_node, rule, run_node, strip_comments
from test_interface_blocks_toasts import ADA, BRUNO, NOT_ACCEPTED_WORDS, UNREACHABLE_WORDS, ub06_section

COMMAND = "python3 /home/demo/openhora/runtime/cli.py accept-config --project /home/demo/northwind-site --sha256 bf7be128c7d4dc05da04c62f93c864bf00620d58d53613b228ba8085440cf858"

MODEL = r"""
import "@FAKE@";
import { toastStack, noticeSentence, NOTICE_WORDS, MAX_TOASTS } from "@JS@/blocks/toasts-model.js";
const item = (id, at) => ({ id, project: "p", projectName: "P", kind: "effect", agent: "bruno", createdAt: `2026-12-17T11:${at}:00Z` });
const items = [item(1, "50"), item(2, "52"), item(3, "54"), item(4, "56")];
const ids = (s) => ({ shown: s.shown.map((i) => i.id), more: s.more && { count: s.more.count, oldest: s.more.oldest.id } });
console.log(JSON.stringify({
  words: NOTICE_WORDS, frozen: Object.isFrozen(NOTICE_WORDS), max: MAX_TOASTS,
  accept: noticeSentence({ key: "k", kind: "not-accepted", command: "c" }),
  deskLost: noticeSentence({ key: "unreachable", kind: "unreachable", address: null, retry: true }),
  phoneLost: noticeSentence({ key: "unreachable", kind: "unreachable", address: "192.0.2.10:8443", retry: false }),
  full: ids(toastStack(items)), two: ids(toastStack(items, [], 2)), twoThree: ids(toastStack(items.slice(0, 3), [], 2)), twoMany: ids(toastStack(items, [1], 2)),
}));
"""


@needs_node
def test_the_words_the_sentence_and_the_stack_with_one_place_taken(tmp_path):
    o = run_node(tmp_path, MODEL)
    assert o["words"] == {"notAccepted": NOT_ACCEPTED_WORDS, "unreachable": UNREACHABLE_WORDS, "close": "Close the notice", "copyName": "Copy: accept the configuration",
                          "tryAgain": "Try again"} and o["frozen"]
    assert o["accept"] == NOT_ACCEPTED_WORDS, "the one sentence for both layouts, with the straight apostrophe"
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
  note: dom(n.querySelector(".wb-blk-note")), close: dom(n.querySelector(".wb-blk-icon-sm")), buttons: n.querySelectorAll("button").map((b) => [b.attrs["aria-label"] || b.textContent, b.textContent]),
  code: n.querySelector("code") ? n.querySelector("code").textContent : null, actions: n.querySelector(".wb-blk-toast-actions") ? n.querySelector(".wb-blk-toast-actions").children.map(dom) : null,
  bodyKids: n.children[0].children.map((c) => c.attrs.class),
});
const a = terminalToast(accept, handlers), l = terminalToast(lost, handlers), p = terminalToast(phoneLost, handlers);
const icon = a.querySelector(".wb-blk-icon-sm").children[0];
a.querySelector(".wb-blk-icon-sm").click();
l.querySelector(".wb-blk-icon-sm").click();
l.querySelectorAll("button").find((b) => b.textContent === "Try again").click();
console.log(JSON.stringify({ accept: shape(a), lost: shape(l), phone: shape(p), calls, icon: icon.attrs.class }));
"""


@needs_node
def test_the_toast_dom_its_names_and_its_buttons(tmp_path):
    o = run_node(tmp_path, TOAST.replace("CMD", COMMAND))
    a = o["accept"]
    assert a["article"]["tag"] == "ARTICLE" and a["article"]["cls"] == "pui-card wb-blk-toast wb-blk-toast-term" and a["article"]["label"] == NOT_ACCEPTED_WORDS
    assert a["body"]["cls"] == "pui-card-content wb-blk-toast-body" and a["head"]["cls"] == "wb-blk-toast-head"
    assert a["headKids"][0]["cls"].startswith("wb-blk-note pui-soft pui-error") and a["headKids"][0]["role"] == "alert" and a["note"]["text"] == NOT_ACCEPTED_WORDS, \
        "the sentence is the soft error, role alert, announced once"
    close = a["close"]
    assert close["tag"] == "BUTTON" and close["type"] == "button" and close["cls"] == "pui-btn pui-link pui-surface wb-blk-icon-sm"
    assert close["label"] == "Close the notice" and close["title"] == "Close the notice", "a real button named for the notice"
    assert a["headKids"][1] == close, "× stands in the head row after the sentence"
    assert a["buttons"] == [["Close the notice", ""], ["Copy: accept the configuration", "Copy"]], "× before Copy in the tab order"
    assert a["code"] == COMMAND and a["actions"] is None, "the full command, and no Try again"
    assert o["icon"].startswith("wb-icon wb-icon-x")
    lost = o["lost"]
    assert lost["article"]["label"] == UNREACHABLE_WORDS and lost["code"] is None
    assert lost["buttons"] == [["Close the notice", ""], ["Try again", "Try again"]] and lost["actions"][0]["cls"] == "pui-btn pui-outline pui-surface"
    phone = o["phone"]
    assert phone["article"]["label"] == "Cannot reach the service at 192.0.2.10:8443." and phone["buttons"] == [["Close the notice", ""]], \
        "the phone names the address and has no Try again (it polls each second)"
    assert o["calls"] == [["close", f"not-accepted\nnorthwind-site\n{COMMAND}"], ["close", "unreachable"], ["retry"]], "× hands the notice to its handler; the block keeps nothing"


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
node.querySelector(".wb-blk-copy").click();
await new Promise((r) => setTimeout(r, 0));
t.set({ items: items.slice(0, 1), notice: accept });
out.copied = t.el.children[1].querySelector(".wb-blk-copy").textContent;
t.set({ items: items.slice(0, 1), notice: other });
out.replaced = t.el.children[1] !== node && t.el.children[1].querySelector("code").textContent;
out.copyReset = t.el.children[1].querySelector(".wb-blk-copy").textContent;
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
const closeButton = () => t.el.children[t.el.children.length - 1].querySelector(".wb-blk-icon-sm");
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
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_notice_is_the_last_child_keeps_its_node_and_takes_one_of_the_three_places(tmp_path):
    o = run_node(tmp_path, STACK.replace("CMD2", "second command").replace("CMD", COMMAND))
    assert o["one"] == [BRUNO, NOT_ACCEPTED_WORDS], "the notice is the last child: the toast nearest the corner"
    assert o["arriving"] is True and o["kept"] and o["keptShifted"], "a set with the same key keeps the node: announced once, not rebuilt"
    assert o["copied"] == "Copied", "Copy's Copied state survives a redraw with the same key"
    assert o["replaced"] == "second command" and o["copyReset"] == "Copy", "a new key is a new node"
    assert o["full"] == ["+2 more waiting", BRUNO, ADA, NOT_ACCEPTED_WORDS], "the notice takes one of the three places: two decisions, then the rest counted"
    assert o["two"] == [BRUNO, ADA, NOT_ACCEPTED_WORDS] and o["alone"] == [NOT_ACCEPTED_WORDS] and o["none"] == [BRUNO, ADA]
    assert o["focusDecision"] == [ADA, "Ada"], "the focus goes to the nearest decision toast's first control (its agent link)"
    assert o["focusFrame"], "with no toast left it goes to what the frame gives"
    assert o["focusKept"] is False, "if the frame gives none, the focus is not moved"
    assert o["stays"][0] == [BRUNO, "Close"] and o["stays"][1] == o["stays"][0], "a focus on a decision toast is not taken by the notice coming or going"


def test_the_commands_code_wraps_and_the_toast_never_scrolls_sideways():
    css = CSS.read_text(encoding="utf-8")
    code = re.search(r"^\.wb-blk-command-code \{ (.*) \}$", css, re.M).group(1)
    assert "overflow-wrap: anywhere" in code and "white-space: pre-wrap" in code, "a long command wraps onto lines"
    section = strip_comments(ub06_section())
    assert "overflow" not in section.replace("overflow-wrap", "") and "max-height" not in section, "no overflow, no max-height on the toast"
    assert rule(".wb-blk-toast-head")["display"] == "flex" and rule(".wb-blk-toast .wb-blk-icon-sm")["width"] == "24px"
    assert rule(".wb-blk-toast .wb-blk-copy")["height"] == "28px", "× and Copy keep their own sizes inside the toast"


def test_the_modules_keep_no_timer_and_the_phone_notice_rules_are_gone():
    for name in ("toasts.js", "toasts-model.js"):
        text = (BLOCKS / name).read_text(encoding="utf-8")
        assert "setTimeout" not in text and "setInterval" not in text and "innerHTML" not in text, name
    css = CSS.read_text(encoding="utf-8")
    for gone in (".wb-blk-pnotice", ".wb-blk-pcommand", ".wb-blk-pcopy"):
        assert gone not in css, gone
    assert ".wb-blk-ptop {" in css and ".wb-blk-phone.is-dim .wb-blk-pworld" in css, "the follow bar's place and the dimming stay"
