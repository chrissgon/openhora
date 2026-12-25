"""Tests of the forms and dialogs block (UB-09 and UB-09b): the fields (label above, help under, the error in place of the help with aria-invalid, the
count of a capped text), the search group, the check box and the radio rows, the Copy field and the entry sheet's command block (Copied for 2 seconds,
the failure line), the dialog (its order, the focus on the safe action, Tab held inside, Escape refused in flight, the focus given back), the erase
bodies, the "Pair a phone" body, the LAN pairing sheet, the consent part, its rules and icons, and its section of the gallery. Offline: Node and the
shared fake document, and the stylesheet's text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_blocks_forms_dialogs.py
"""
from __future__ import annotations

import re

from test_interface_blocks import BLOCKS, CSS, EXPECTED_STATES, INTERFACE, declarations, needs_node, rule, run_node, strip_comments

# Every rule of the UB-09 section, in order: (selector, declarations). The canvas's rule each stands for: openhora-bridge.css 77-78, 86, 234, 411-420,
# 426-431, 452-454, 529-537, 540-542, 556-558, 614-674, 1810 (Fix F5), 2068, 2269-2290, 2301-2305, 2329-2334.
RULES = [
    ('.wb-blk-field', 'min-width: 0;'),
    ('.wb-blk-field > label', 'font-size: calc(var(--pui-font-size) * 0.857); line-height: 1.5;'),
    ('.wb-blk-field > small, .wb-blk-field-foot > small', 'line-height: 1.5;'),
    ('.wb-blk-field small.is-error', 'color: var(--pui-error-ink, var(--wb-ink-error));'),
    ('.wb-blk-field-foot', 'display: flex; align-items: flex-start; justify-content: space-between; gap: 8px; min-width: 0;'),
    ('.wb-blk-field-foot > small', 'min-width: 0; font-size: calc(var(--pui-font-size) * 0.857); color: var(--pui-text-muted);'),
    ('.wb-blk-field-foot > .wb-blk-count', 'flex: none; margin-left: auto; font-variant-numeric: tabular-nums;'),
    ('.wb-blk-count.is-error', 'color: var(--pui-error-ink, var(--wb-ink-error));'),
    ('.wb-blk-input, .wb-blk-select', 'box-sizing: border-box; width: 100%; height: var(--wb-control-h);'),
    ('.wb-blk-textarea', 'box-sizing: border-box; width: 100%; line-height: 1.5; resize: none;'),
    ('.wb-blk-mono', 'font-family: var(--wb-font-mono); letter-spacing: 0.08em;'),
    ('.wb-blk-edge', '--pui-edge: var(--pui-muted);'),
    ('.wb-blk-edge[aria-invalid="true"]', '--pui-edge: var(--pui-error);'),
    ('.wb-blk-search.pui-input-group', 'box-sizing: border-box; width: 100%; height: var(--wb-control-h);'),
    ('.wb-blk-search .pui-addon', 'background-color: var(--wb-sunken);'),
    ('.wb-blk-check', 'display: flex; align-items: center; gap: 8px; min-height: 28px; font-size: 14px; line-height: 1.5;'),
    ('.wb-blk-models', 'display: flex; flex-direction: column; gap: 2px;'),
    ('.wb-blk-model', 'box-sizing: border-box; width: 100%; display: grid; grid-template-columns: auto minmax(0, 1fr); column-gap: 8px; row-gap: 2px; align-items: start; align-content: start; min-height: var(--wb-control-h); padding: 8px; border: 1px solid transparent; border-radius: var(--pui-radius); color: var(--pui-text); cursor: pointer;'),
    ('.wb-blk-model:hover', 'background-color: var(--wb-sunken);'),
    ('.wb-blk-model > .pui-radio', 'grid-column: 1; grid-row: 1 / span 2; margin-top: 2px;'),
    ('.wb-blk-model-line', 'grid-column: 2; display: flex; flex-wrap: wrap; align-items: center; gap: 2px 8px; min-width: 0;'),
    ('.wb-blk-model-name', 'flex: 0 1 auto; min-width: 0; max-width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;'),
    ('.wb-blk-model-sub', 'grid-column: 2; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;'),
    ('.wb-blk-cmd', 'display: flex; flex-direction: column; gap: 4px; min-width: 0;'),
    ('.wb-blk-command', 'box-sizing: border-box; display: flex; align-items: flex-start; gap: 8px; min-width: 0; padding: 6px 6px 6px 10px; border-radius: var(--pui-radius); background-color: var(--wb-sunken);'),
    ('.wb-blk-command-code', 'flex: 1 1 auto; min-width: 0; margin: 0; padding-top: 3px; overflow-wrap: anywhere; white-space: pre-wrap;'),
    ('.wb-blk-copy', 'box-sizing: border-box; height: 28px; padding: 0 10px; font-size: 12px; flex: none;'),
    ('.wb-blk-copy-status', 'margin: 0; font-size: 12px; line-height: 1.5;'),
    ('.wb-blk-copy-status.is-error', 'color: var(--pui-error-ink, var(--wb-ink-error));'),
    ('.wb-blk-copy-status:empty', 'display: none;'),
    ('.wb-blk-tok-cmd', 'display: grid; gap: 8px; min-width: 0;'),
    ('.wb-blk-tok-cmd > *', 'min-width: 0;'),
    ('.wb-blk-tok-cmd-head', 'display: flex; align-items: baseline; justify-content: space-between; gap: 12px;'),
    ('.wb-blk-tok-label, .wb-blk-tok-cap', 'font-family: var(--wb-font-mono); font-size: 11px; line-height: 1.5; letter-spacing: 0.12em; text-transform: uppercase; color: var(--pui-text-muted);'),
    ('.wb-blk-tok-cmd-row', 'box-sizing: border-box; display: flex; align-items: center; gap: 8px; min-width: 0; padding: 8px 8px 8px 14px; border: 1px solid var(--pui-border); border-radius: calc(var(--pui-radius) * 1.5); background-color: var(--wb-sunken);'),
    ('.wb-blk-tok-cmd-code', 'flex: 1 1 auto; min-width: 0; margin: 0; font-size: 13px; line-height: 1.5; overflow-wrap: anywhere; white-space: pre-wrap;'),
    ('.wb-blk-tok-cmd .wb-blk-copy', 'display: inline-flex; align-items: center; gap: 6px; height: 36px; padding: 0 12px; font-size: 14px;'),
    ('.wb-blk-tok-cmd .wb-blk-copy.is-done', 'color: var(--pui-success);'),
    ('.wb-blk-tok-help', 'color: var(--pui-text-muted); font-size: 12px; line-height: 1.5;'),
    ('.wb-blk-tok-steps', 'display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); border: 1px solid var(--pui-border); border-radius: calc(var(--pui-radius) * 1.5); overflow: hidden;'),
    ('.wb-blk-tok-steps.is-three', 'grid-template-columns: repeat(3, minmax(0, 1fr));'),
    ('.wb-blk-tok-step', 'display: grid; gap: 6px; min-width: 0; padding: 12px;'),
    ('.wb-blk-tok-step + .wb-blk-tok-step', 'border-left: 1px solid var(--pui-border);'),
    ('.wb-blk-tok-num', 'font-size: 24px; font-weight: 600; line-height: 1; letter-spacing: -0.03em;'),
    ('.wb-blk-dialog', 'box-sizing: border-box; width: var(--wb-panel-narrow); max-width: 100%; background-color: var(--wb-raised); box-shadow: var(--wb-elev); color: var(--pui-text);'),
    ('.wb-blk-dialog .pui-card-header', 'background-color: transparent; color: var(--pui-text);'),
    ('.wb-blk-dialog .pui-card-content', 'gap: 12px;'),
    ('.wb-blk-btn', 'height: var(--wb-control-h); box-sizing: border-box;'),
    ('.wb-blk-wide', 'width: 100%;'),
    ('.wb-blk-lead', 'margin: 0; font-size: 14px; line-height: 1.5; overflow-wrap: anywhere;'),
    ('.wb-blk-plain', 'margin: 0;'),
    ('.wb-blk-list', 'display: block; margin: 0; padding: 0 0 0 18px; list-style: disc;'),
    ('.wb-blk-list > li + li', 'margin-top: 5px;'),
    ('.wb-blk-list > li::marker', 'color: var(--pui-text-muted);'),
    ('.wb-blk-pair-code', 'display: flex; align-items: flex-end; justify-content: space-between; flex-wrap: wrap; gap: 8px 12px; min-width: 0;'),
    ('.wb-blk-pair-line', 'display: flex; flex-direction: column; gap: 2px; min-width: 0;'),
    ('.wb-blk-pair-line.wb-blk-pair-state', 'flex-direction: row; align-items: center; gap: 8px;'),
    ('.wb-blk-code-big', 'font-family: var(--wb-font-mono); font-size: 24px; line-height: 1.25; font-weight: 700; letter-spacing: 0.12em;'),
    ('.wb-blk-code-mid', 'font-family: var(--wb-font-mono); font-size: 18px; line-height: 1.25; font-weight: 700; letter-spacing: 0.1em;'),
    ('.wb-blk-pair-qr', 'display: flex; flex-direction: column; align-items: center; gap: 8px;'),
    ('.wb-blk-pair-addr', 'overflow-wrap: anywhere; text-align: center;'),
    ('.wb-blk-qr', 'box-sizing: border-box; width: 144px; height: 144px; padding: 8px; border-radius: var(--pui-radius); color-scheme: light; background-color: var(--pui-bg); color: var(--pui-text);'),
    ('.wb-blk-qr > svg', 'display: block; width: 100%; height: 100%;'),
    ('.wb-blk-sheet', 'box-sizing: border-box; display: flex; flex-direction: column; gap: 12px; padding: 16px; background-color: var(--wb-raised); border: 1px solid var(--pui-border); border-radius: calc(var(--pui-radius) * 1.5);'),
    ('.wb-blk-sheet .pui-input', 'font-size: 16px;'),
    ('.wb-blk-pair-btn', 'width: 100%; height: 44px; font-weight: 600;'),
    ('.wb-blk-consent', 'display: flex; flex-direction: column; gap: 4px; min-width: 0;'),
]

WRAPPER = '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'
# the canvas's own drawings of the two new icons (the search addon of UB-09, the memory item's Erase memory behind the dialog), as files of icons/
ICONS = {
    "search": '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/></svg>',   # the file UB-11 added first
    "trash-2": '<path d="M3 6h18"/><path d="M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6"/><path d="M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2"/><line x1="10" x2="10" y1="11" y2="17"/><line x1="14" x2="14" y1="11" y2="17"/></svg>',
}
MODULES = ["forms.js", "copy.js", "dialog.js", "pairing.js"]

# The boards' words, verbatim.
NOT_REACHED = [
    "Copies of the text inside messages between agents stay.",
    "Copies inside review records stay.",
    "An export made before the erasure is not reached.",
    "Copies already sent to the model provider in earlier turns are not erased.",
    "Replies that agents wrote after receiving the text stay.",
]
COPY_FAILED = "Could not copy. Select the command and copy it."
PAIR_LINES = ["Type this code on the phone only if the phone shows the same check code.", "Pair a phone only on a network you trust."]
SHEET_LINES = ["Type the code only if this check code matches the one on the computer.", "Pair a phone only on a network you trust."]

STATES = [s for s in EXPECTED_STATES if s.startswith("ub-09/")]


def ub09_section() -> str:
    css = CSS.read_text(encoding="utf-8")
    start = css.index("/* --- UB-09 forms and dialogs --- */")
    rest = css[start + 1:]
    end = rest.find("/* --- UB-")
    return css[start:] if end < 0 else css[start:start + 1 + end]


# --- the rules, the icons and the modules --------------------------------------------------------------------------------------


def test_the_forms_and_dialogs_rules():
    section = strip_comments(ub09_section())
    lines = [ln for ln in section.splitlines() if ln.strip()]
    assert [ln.split(" {", 1)[0] for ln in lines] == [s for s, _ in RULES], "the section holds exactly the rules of the table, in order"
    for selector, text in RULES:
        assert rule(selector) == declarations(text), selector
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(|url\(", section), "tokens only: no colour literal, no address"


def test_the_two_new_icons_are_files_and_names():
    listed = (INTERFACE / "js" / "frame" / "icons.js").read_text(encoding="utf-8")
    base = (INTERFACE / "css" / "base.css").read_text(encoding="utf-8")
    for name, shape in ICONS.items():
        assert (INTERFACE / "icons" / f"{name}.svg").read_text(encoding="utf-8") == WRAPPER + shape + "\n", name
    for name in (*ICONS, "check", "copy", "circle-alert", "triangle-alert", "x", "pencil"):
        assert f'"{name}"' in listed, name
        assert f'.wb-icon-{name} {{ -webkit-mask-image: url("../icons/{name}.svg"); mask-image: url("../icons/{name}.svg"); }}' in base, name


def test_the_modules_draw_with_icon_files_and_reach_nothing():
    for name in MODULES:
        text = (BLOCKS / name).read_text(encoding="utf-8")
        assert text.startswith("// @ts-check"), name
        assert "<svg" not in text and "innerHTML" not in text and "outerHTML" not in text, name
        for target in re.findall(r"""from\s+["']([^"']+)["']""", text):
            assert target in {"../dom.js", "../frame/icons.js"} or re.fullmatch(r"\./[a-z-]+\.js", target), f"{name} imports {target}"
        assert "location" not in text, f"{name}: a block calls its handlers; the screen routes"


# --- the fields ----------------------------------------------------------------------------------------------------------------

FIELDS = r"""
import "@FAKE@";
import { createField, createSearch, createCheck, createRadios, countText } from "@JS@/blocks/forms.js";
const d = (n) => n && ({ tag: n.tagName, cls: n.attrs.class || "", id: n.attrs.id || null, for: n.attrs.for || null, type: n.attrs.type || null, invalid: n.attrs["aria-invalid"] || null,
  described: n.attrs["aria-describedby"] || null, hidden: n.hidden, text: n.textContent, disabled: "disabled" in n.attrs, label: n.attrs["aria-label"] || null, role: n.attrs.role || null });
const out = {};
const token = createField({ label: "Access token", kind: "password", help: "It is kept in this browser tab until you close it, and sent only to this service." });
out.token = token.el.children.map(d);
out.tokenRoot = d(token.el);
token.setError("That does not look like the token.");
out.tokenError = token.el.children.map(d);
token.setError(null);
out.tokenBack = token.el.children.map(d);
const plain = createField({ label: "Label for this phone" });
out.plain = plain.el.children.map(d);
const sent = [];
const code = createField({ label: "One-time code", mono: true, onEnter: (v) => sent.push(v) });
code.control.value = "K7M2QX";
code.control.listeners.keydown.forEach((fn) => fn({ key: "a", preventDefault() {} }));
code.control.listeners.keydown.forEach((fn) => fn({ key: "Enter", isComposing: true, preventDefault() {} }));
code.control.listeners.keydown.forEach((fn) => fn({ key: "Enter", keyCode: 229, preventDefault() {} }));
code.control.listeners.keydown.forEach((fn) => fn({ key: "Enter", preventDefault() {} }));
out.sent = sent;
out.code = d(code.control);
const area = createField({ label: "Profile text", kind: "textarea", cap: 20, value: "Ada builds pages." });
out.area = area.el.children.map(d);
out.areaFoot = area.el.children[2].children.map(d);
area.control.value = "Ada builds the pages of the site.";
area.control.listeners.input.forEach((fn) => fn({}));
out.areaOver = area.el.children[2].children.map(d);
const select = createField({ label: "Colour mode", kind: "select", options: ["Dark", "Light", "System"], value: "Light", disabled: true });
out.select = d(select.control);
out.options = select.control.children.map((o) => [o.textContent, "selected" in o.attrs]);
const search = createSearch({ placeholder: "Search agents and places", value: "Ada" });
out.search = d(search.el);
out.searchKids = search.el.children.map(d);
out.searchIcon = d(search.el.children[0].children[0]);
const box = createCheck({ label: "Erase these memories too", checked: true });
out.check = [d(box.el), d(box.input), box.input.checked, box.el.children[1].textContent];
const radios = createRadios({ label: "Model", options: [{ value: "auto", label: "auto", sub: "the cheapest model that is reliable for the skill" }, { value: "example-model-a", label: "example-model-a", checked: true }, { value: "example-model-c", label: "example-model-c", disabled: true }] });
out.radios = d(radios.el);
out.rows = radios.el.children.map((row) => row.children.map(d));
out.names = radios.inputs.map((i) => i.attrs.name);
out.counts = [countText(118, 2000), countText(2114, 2000), countText(0, 300), countText(1234567, 2000)];
console.log(JSON.stringify(out));
"""


@needs_node
def test_a_field_has_its_label_above_its_help_under_and_the_error_in_place_of_the_help(tmp_path):
    o = run_node(tmp_path, FIELDS)
    assert o["tokenRoot"]["tag"] == "DIV" and o["tokenRoot"]["cls"] == "pui-field-group wb-blk-field"
    label, control, help_ = o["token"]
    assert label["tag"] == "LABEL" and label["text"] == "Access token" and label["for"] == control["id"]
    assert control["tag"] == "INPUT" and control["type"] == "password" and control["cls"] == "pui-input wb-blk-input wb-blk-edge"
    assert help_["tag"] == "SMALL" and help_["id"] == control["described"] == f"{control['id']}-d" and help_["cls"] == "" and not help_["hidden"]
    assert control["invalid"] is None
    _, control, message = o["tokenError"]
    assert message["text"] == "That does not look like the token." and message["cls"] == "is-error", "the error replaces the help, in the error ink"
    assert control["invalid"] == "true" and control["described"] == message["id"]
    _, control, help_ = o["tokenBack"]
    assert control["invalid"] is None and help_["text"].startswith("It is kept") and help_["cls"] == ""
    # a field with no help: no empty line under it, and nothing to describe it
    assert o["plain"][2]["hidden"] is True and o["plain"][1]["described"] is None


@needs_node
def test_enter_in_a_field_sends_and_the_code_is_monospace(tmp_path):
    o = run_node(tmp_path, FIELDS)
    assert o["sent"] == ["K7M2QX"], "the Enter that commits an input method's composition sends nothing"
    assert o["code"]["cls"] == "pui-input wb-blk-input wb-blk-edge wb-blk-mono" and o["code"]["type"] == "text"


@needs_node
def test_a_capped_text_area_counts_at_the_right_of_its_foot(tmp_path):
    o = run_node(tmp_path, FIELDS)
    label, control, foot = o["area"]
    assert control["tag"] == "TEXTAREA" and control["cls"] == "pui-input wb-blk-textarea wb-blk-edge" and control["described"] == foot["id"]
    assert foot["cls"] == "wb-blk-field-foot"
    message, count = o["areaFoot"]
    assert message["text"] == "" and count["cls"] == "wb-blk-count" and count["text"] == "17 / 20"
    assert o["areaOver"][1]["text"] == "33 / 20" and o["areaOver"][1]["cls"] == "wb-blk-count is-error", "over the cap the count takes the error ink"
    assert o["counts"] == ["118 / 2,000", "2,114 / 2,000", "0 / 300", "1,234,567 / 2,000"]


@needs_node
def test_select_search_check_box_and_radio_rows(tmp_path):
    o = run_node(tmp_path, FIELDS)
    assert o["select"]["tag"] == "SELECT" and o["select"]["cls"] == "pui-input wb-blk-select wb-blk-edge" and o["select"]["disabled"]
    assert o["options"] == [["Dark", False], ["Light", True], ["System", False]]
    assert o["search"]["tag"] == "LABEL" and o["search"]["cls"] == "pui-input-group wb-blk-search wb-blk-edge", "one group, one ring"
    addon, field = o["searchKids"]
    assert addon["cls"] == "pui-addon" and o["searchIcon"]["cls"] == "wb-icon wb-icon-search wb-i16"
    assert field["type"] == "search" and field["label"] == "Search agents and places" and field["cls"] == "pui-input"
    root, box, checked, words = o["check"]
    assert root["tag"] == "LABEL" and root["cls"] == "wb-blk-check" and box["type"] == "checkbox" and box["cls"] == "pui-checkbox" and checked is True
    assert words == "Erase these memories too"
    assert o["radios"]["role"] == "radiogroup" and o["radios"]["label"] == "Model" and o["radios"]["cls"] == "wb-blk-models"
    first = o["rows"][0]
    assert first[0]["type"] == "radio" and first[0]["cls"] == "pui-radio" and first[0]["label"] == "auto"
    assert first[1]["cls"] == "wb-blk-model-line" and first[1]["text"] == "auto"
    assert first[2]["cls"] == "wb-blk-t-small wb-blk-t-muted wb-blk-model-sub" and first[2]["text"] == "the cheapest model that is reliable for the skill"
    assert len(o["rows"][1]) == 2 and o["rows"][2][0]["disabled"] is True
    assert len(set(o["names"])) == 1, "one group: the arrow keys move the choice"


# --- the Copy field ------------------------------------------------------------------------------------------------------------

COPY = r"""
import "@FAKE@";
import { settle } from "@FAKE@";
import { createCopyField, createTokenCommand, tokenSteps, COPIED_MS } from "@JS@/blocks/copy.js";
const timers = [];
const later = (fn, ms) => timers.push([fn, ms]);
const b = (n) => ({ text: n.textContent, label: n.attrs["aria-label"] || null, cls: n.attrs.class, icon: n.children[0] && n.children[0].attrs ? n.children[0].attrs.class : null });
const out = { ms: COPIED_MS };
let answer = true;
const copied = [];
const field = createCopyField({ command: "openhora run-next --project northwind-site", copy: async (t) => { copied.push(t); return answer; }, later });
out.root = field.el.attrs.class;
out.kids = field.el.children.map((n) => [n.tagName, n.attrs.class, n.attrs.role || null]);
out.block = field.el.children[0].children.map((n) => [n.tagName, n.attrs.class, n.textContent]);
out.idle = b(field.button);
field.button.click(); await settle();
out.copied = b(field.button);
out.timer = timers.map((t) => t[1]);
timers.shift()[0]();
out.back = b(field.button);
answer = false;
field.button.click(); await settle();
out.failed = [b(field.button), field.status.textContent, field.status.attrs.class];
out.texts = copied.slice();
const withSentence = createCopyField({ command: "openhora set-mode ada autonomous", sentence: "A wider mode is set in the terminal, not on this page." });
out.sentence = withSentence.el.children.map((n) => [n.tagName, n.attrs.class, n.textContent]);
// a second press inside the 2 seconds: the first timer no longer turns it back
answer = true;
timers.length = 0;
field.button.click(); await settle(); field.button.click(); await settle();
timers[0][0]();
out.stillCopied = b(field.button);
timers[1][0]();
out.finallyBack = b(field.button);
const tok = createTokenCommand({ label: "1 · Run this in a terminal", system: "linux", command: "cat token-path", name: "Copy the command", copy: async () => true, later });
out.tok = tok.el.children.map((n) => [n.tagName, n.attrs.class, n.textContent]);
out.tokHead = tok.el.children[0].children.map((n) => [n.attrs.class, n.textContent]);
out.tokIdle = b(tok.button);
tok.button.click(); await settle();
out.tokCopied = b(tok.button);
const lan = createTokenCommand({ label: "Open on the phone", command: "192.0.2.10:8443/", name: "Copy the address" });
out.lan = lan.el.children.map((n) => [n.tagName, n.attrs.class, n.textContent]);
out.lanButton = b(lan.button);
const two = tokenSteps(true), three = tokenSteps(false), lanSteps = tokenSteps("lan");
out.steps = [two.attrs.class, two.children.map((s) => s.children.map((c) => [c.attrs.class, c.textContent]))];
out.three = [three.tagName, three.attrs.class, three.children.map((s) => s.children.map((c) => c.textContent))];
out.lanSteps = [lanSteps.tagName, lanSteps.attrs.class, lanSteps.children.map((s) => s.children.map((c) => c.textContent))];
console.log(JSON.stringify(out));
"""


@needs_node
def test_copy_reads_copied_with_a_check_for_two_seconds_and_says_so_when_it_fails(tmp_path):
    o = run_node(tmp_path, COPY)
    assert o["ms"] == 2000 and o["timer"] == [2000]
    assert o["root"] == "wb-blk-cmd"
    assert o["kids"] == [["DIV", "wb-blk-command", None], ["P", "wb-blk-copy-status", "status"]]
    assert o["block"] == [["CODE", "wb-blk-t-code wb-blk-command-code", "openhora run-next --project northwind-site"], ["BUTTON", "pui-btn pui-outline pui-surface wb-blk-copy", "Copy"]]
    assert o["idle"] == {"text": "Copy", "label": None, "cls": "pui-btn pui-outline pui-surface wb-blk-copy", "icon": None}
    assert o["copied"]["text"] == "Copied" and o["copied"]["label"] == "Copied" and o["copied"]["icon"] == "wb-icon wb-icon-check wb-i12", "announced as the button's name"
    assert o["back"] == o["idle"]
    button, status, cls = o["failed"]
    assert button["text"] == "Copy" and status == COPY_FAILED and cls == "wb-blk-copy-status is-error"
    assert o["texts"] == ["openhora run-next --project northwind-site"] * 2, "the command is copied verbatim"
    assert o["sentence"][0] == ["SPAN", "wb-blk-t-small wb-blk-t-muted", "A wider mode is set in the terminal, not on this page."]
    assert o["stillCopied"]["text"] == "Copied" and o["finallyBack"]["text"] == "Copy"


@needs_node
def test_the_entry_sheets_command_block_and_its_foot_steps(tmp_path):
    o = run_node(tmp_path, COPY)
    assert [k[1] for k in o["tok"]] == ["wb-blk-tok-cmd-head", "wb-blk-tok-cmd-row", "wb-blk-tok-help", "wb-blk-copy-status"]
    assert o["tokHead"] == [["wb-blk-tok-label", "1 · Run this in a terminal"], ["wb-blk-tok-cap", "Linux"]]
    assert o["tok"][2][2] == "It prints the token in the terminal; the token itself is never shown on this page."
    assert o["tokIdle"] == {"text": "Copy", "label": "Copy the command", "cls": "pui-btn pui-surface pui-outline wb-blk-copy", "icon": "wb-icon wb-icon-copy wb-i16"}
    assert o["tokCopied"] == {"text": "Copied", "label": "Copied", "cls": "pui-btn pui-surface pui-outline wb-blk-copy is-done", "icon": "wb-icon wb-icon-check wb-i16"}
    assert [k[1] for k in o["lan"]] == ["wb-blk-tok-cmd-head", "wb-blk-tok-cmd-row", "wb-blk-copy-status"], "the LAN string has no system and no sentence"
    assert o["lanButton"]["label"] == "Copy the address"
    cls, steps = o["steps"]
    assert cls == "wb-blk-tok-steps"
    assert steps == [[["wb-blk-tok-num", "01"], ["wb-blk-tok-cap", "copy the command, run it in a terminal"]], [["wb-blk-tok-num", "02"], ["wb-blk-tok-cap", "paste the token here"]]]
    assert o["three"] == ["FOOTER", "wb-blk-tok-steps is-three", [["01", "the service prints token_file"], ["02", "open that file"], ["03", "paste its one line"]]]
    assert o["lanSteps"] == ["FOOTER", "wb-blk-tok-steps is-three", [["01", "compare the check code"], ["02", "type the one\u2011time code"], ["03", "open on the phone"]]], \
        "the LAN page's foot, as board s1-p writes it (R1-7)"


# --- the dialog ----------------------------------------------------------------------------------------------------------------

DIALOG = r"""
import "@FAKE@";
import { createDialog, eraseBody, NOT_REACHED_LEAD } from "@JS@/blocks/dialog.js";
const calls = [];
const opener = document.createElement("button");
const d = createDialog({ title: "Erase this memory", safe: "Cancel", act: { word: "Erase", tone: "error", busy: "Erasing..." },
  onSafe: () => calls.push("safe"), onAct: () => calls.push("act"), onClose: () => calls.push("close") });
const body = eraseBody({ lead: "Erase “The pricing page shows three plans.” for real." });
d.set({ body: body.nodes });
const out = { el: [d.el.tagName, d.el.attrs.class, d.el.attrs["aria-labelledby"]], card: [d.card.tagName, d.card.attrs.class] };
out.head = d.card.children[0].children.map((n) => [n.tagName, n.attrs.class, n.attrs.id || null, n.attrs["aria-label"] || null, n.textContent]);
const content = d.card.children[1];
out.content = [content.attrs.class, content.children.map((n) => [n.tagName, n.attrs.class, n.textContent])];
out.actions = content.children[content.children.length - 1].children.map((n) => [n.attrs.class, n.textContent]);
opener.focus();
d.open();
out.opened = [d.el.open, document.activeElement === d.safe];
// Tab from the last stop goes to the first, Shift+Tab from the first to the last
const tab = (shiftKey) => { let prevented = false; d.el.listeners.keydown.forEach((fn) => fn({ key: "Tab", shiftKey, preventDefault() { prevented = true; } })); return prevented; };
d.act.focus(); const p1 = tab(false); out.wrapForward = [p1, document.activeElement === d.close];
d.close.focus(); const p2 = tab(true); out.wrapBack = [p2, document.activeElement === d.act];
d.safe.focus(); out.middle = tab(false);
// in flight: both buttons disabled, the spinner and the line, Escape and Close refused
d.act.click();
d.set({ busy: true });
out.busy = [d.safe.disabled, d.act.disabled, d.act.attrs["aria-busy"], d.act.children.map((n) => n.attrs ? n.attrs.class : n.textContent), d.act.textContent];
let prevented = false;
d.el.listeners.cancel.forEach((fn) => fn({ preventDefault() { prevented = true; } }));
d.close.click(); d.act.click();
out.escapeInFlight = [prevented, d.el.open, calls.slice()];
// the answer: the failure line, the dialog open, Cancel holds the focus again
d.set({ body: eraseBody({ lead: "Erase it.", failure: "The service could not be reached. Is it still running? Nothing was erased." }).nodes, busy: false });
out.after = [d.el.open, d.safe.disabled, d.act.disabled, d.act.textContent, "aria-busy" in d.act.attrs, document.activeElement === d.safe];
// Escape closes it and the focus goes back to its opener
d.el.listeners.cancel.forEach((fn) => fn({ preventDefault() {} }));
out.escaped = [d.el.open, document.activeElement === opener, calls.slice()];
d.open(opener); d.safe.click();
out.cancelled = [d.el.open, document.activeElement === opener, calls.slice()];
d.open(opener); d.close.click();
out.closed = [d.el.open, document.activeElement === opener, calls.slice()];
const plain = createDialog({ title: "Discard the changes to the layout?", safe: "Keep editing", act: { word: "Discard", tone: "theme" } });
out.plain = plain.card.children[1].children.map((n) => n.children.map((b) => [b.attrs.class, b.textContent]));
const pair = createDialog({ title: "Pair a phone", safe: "Close" });
out.pair = [pair.act, pair.card.children[1].children[0].children.map((b) => [b.attrs.class, b.textContent])];
console.log(JSON.stringify(out));
"""


@needs_node
def test_a_dialog_is_the_card_in_the_native_dialog_in_its_order(tmp_path):
    o = run_node(tmp_path, DIALOG)
    tag, cls, labelled = o["el"]
    assert tag == "DIALOG" and cls == "wb-blk pui-modal" and labelled.startswith("wb-blk-dialog-")
    assert o["card"] == ["SECTION", "pui-card wb-blk-dialog"]
    title, gap, close = o["head"]
    assert title[:2] == ["H2", "wb-blk-t-title"] and title[2] == labelled and title[4] == "Erase this memory"
    assert gap[1] == "wb-blk-head-gap" and close[1] == "pui-btn pui-link pui-surface wb-blk-icon-sm" and close[3] == "Close"
    cls, kids = o["content"]
    assert cls == "pui-card-content"
    assert [k[1] for k in kids] == ["wb-blk-lead", "wb-blk-t-small wb-blk-t-muted wb-blk-plain", "wb-blk-list wb-blk-t-small", "wb-blk-actions"]
    assert kids[1][2] == "The erasure does not reach:"
    assert o["actions"] == [["pui-btn pui-outline pui-surface wb-blk-btn", "Cancel"], ["pui-btn pui-solid pui-error wb-blk-btn", "Erase"]], "the safe action first, the solid one last"
    assert o["plain"] == [[["pui-btn pui-outline pui-surface wb-blk-btn", "Keep editing"], ["pui-btn pui-solid pui-theme wb-blk-btn", "Discard"]]]
    assert o["pair"] == [None, [["pui-btn pui-outline pui-surface wb-blk-btn", "Close"]]]


@needs_node
def test_the_focus_opens_on_the_safe_action_stays_inside_and_goes_back(tmp_path):
    o = run_node(tmp_path, DIALOG)
    assert o["opened"] == [True, True], "showModal, and the focus on the safe action"
    assert o["wrapForward"] == [True, True] and o["wrapBack"] == [True, True], "Tab and Shift+Tab stay inside the dialog"
    assert o["middle"] is False, "between the first and the last stop the browser moves the focus"
    assert o["escaped"] == [False, True, ["act", "close"]], "Escape closes it and the focus returns to the opener"
    assert o["cancelled"] == [False, True, ["act", "close", "safe"]]
    assert o["closed"] == [False, True, ["act", "close", "safe", "close"]]


BROWSER_CLOSE = r"""
import "@FAKE@";
import { createDialog } from "@JS@/blocks/dialog.js";
const calls = [];
const opener = document.createElement("button");
const make = () => createDialog({ title: "Erase this memory", safe: "Cancel", act: { word: "Erase", tone: "error", busy: "Erasing..." }, onClose: () => calls.push("close") });
// the browser closes the dialog itself (a repeated Escape whose cancel cannot be refused): the block hears its close event
const browserClose = (d) => { d.el.close(); (d.el.listeners.close || []).forEach((fn) => fn({})); };
const idle = make();
idle.open(opener); document.activeElement = null;
browserClose(idle);
const out = { idle: [idle.el.open, document.activeElement === opener, calls.slice()] };
const busy = make();
busy.open(opener); busy.set({ busy: true });
browserClose(busy);
out.busy = [busy.el.open, calls.slice()];
// a close the block made itself is not told twice
const own = make();
own.open(opener); own.safe.click();
(own.el.listeners.close || []).forEach((fn) => fn({}));
out.own = calls.slice();
console.log(JSON.stringify(out));
"""


@needs_node
def test_a_close_the_browser_makes_gives_the_focus_back_or_reopens_in_flight(tmp_path):
    o = run_node(tmp_path, BROWSER_CLOSE)
    assert o["idle"] == [False, True, ["close"]], "the focus goes back to the opener and onClose is told"
    assert o["busy"] == [True, ["close"]], "in flight the dialog opens again: never closed while its erase is sent"
    assert o["own"] == ["close", "close"], "safe without onSafe calls onClose once; the close event that follows adds nothing"


GIVEN_BACK = r"""
import "@FAKE@";
import { createDialog } from "@JS@/blocks/dialog.js";
const asked = [];
const opener = document.createElement("button");
const plain = opener.focus.bind(opener);
opener.focus = (opts) => { asked.push(opts || null); plain(); };
const d = createDialog({ title: "Erase this memory", safe: "Cancel" });
d.open(opener); d.safe.click();
d.open(opener); d.el.close(); (d.el.listeners.close || []).forEach((fn) => fn({}));
console.log(JSON.stringify(asked));
"""


@needs_node
def test_the_focus_a_dialog_gives_back_scrolls_nothing(tmp_path):
    """The opener can be an element of the world: a plain `focus()` would scroll the world's box under the camera (W2-144)."""
    assert run_node(tmp_path, GIVEN_BACK) == [{"preventScroll": True}, {"preventScroll": True}], "closed by the block and by the browser"


@needs_node
def test_in_flight_both_buttons_are_disabled_and_escape_does_not_close(tmp_path):
    o = run_node(tmp_path, DIALOG)
    safe, act, busy, kids, text = o["busy"]
    assert safe is True and act is True and busy == "true"
    assert kids == ["wb-blk-spin wb-blk-spin-12", "Erasing..."] and text == "Erasing..."
    prevented, still_open, calls = o["escapeInFlight"]
    assert prevented is True and still_open is True and calls == ["act"], "neither Escape, Close nor a second press acts while in flight"
    assert o["after"] == [True, False, False, "Erase", False, True], "the failure keeps the dialog open; Cancel holds the focus again"


ERASE = r"""
import "@FAKE@";
import { eraseBody, NOT_REACHED, NOT_REACHED_ALL } from "@JS@/blocks/dialog.js";
const row = (n) => [n.tagName, n.attrs.class || "", n.attrs.role || null, n.textContent];
const full = eraseBody({ lead: "This erases the whole chat with you up to now for good. 3 memories were made from it.", memoriesToo: true, checked: true,
  failure: "The service could not be reached. Is it still running? Nothing was erased." });
const some = eraseBody({ lead: "Erase it.", notReached: ["agent_records", "run_folders"] });
console.log(JSON.stringify({ full: full.nodes.map(row), checked: full.check.checked, items: full.nodes[4].children.map((li) => li.textContent),
  some: some.nodes[2].children.map((li) => li.textContent), none: some.check, all: NOT_REACHED_ALL.map((w) => NOT_REACHED[w]) }));
"""


@needs_node
def test_the_erase_body_lead_check_box_failure_then_what_is_not_reached(tmp_path):
    o = run_node(tmp_path, ERASE)
    assert [r[1] for r in o["full"]] == ["wb-blk-lead", "wb-blk-check", "wb-blk-note pui-soft pui-error", "wb-blk-t-small wb-blk-t-muted wb-blk-plain", "wb-blk-list wb-blk-t-small"]
    assert o["full"][1][3] == "Erase these memories too" and o["checked"] is True
    assert o["full"][2][2] == "alert" and o["full"][2][3] == "The service could not be reached. Is it still running? Nothing was erased."
    assert o["items"] == NOT_REACHED == o["all"], "a bulleted list, one sentence per word, in the boards' words"
    assert o["some"] == [NOT_REACHED[0], "run_folders"], "a word the page does not know is shown as the word itself"
    assert o["none"] is None


# --- pairing and consent -------------------------------------------------------------------------------------------------------

PAIR = r"""
import "@FAKE@";
import { pairBody, createPairSheet, consentPart, stateLine, qrDrawing } from "@JS@/blocks/pairing.js";
const row = (n) => [n.tagName, n.attrs.class || "", n.textContent];
const qr = ["101", "010", "111"];
const live = pairBody({ code: { state: "live", minutes: 4, code: "K7M2QX", check: "YX4 4K2", address: "192.0.2.10:8443", qr } });
const out = { live: live.map(row) };
out.code = live[0].children.map((line) => line.children.map(row));
out.check = live[1].children.map(row);
out.qrTile = live[3].children.map(row);
const drawing = live[3].children[0].children[0];
out.qr = [drawing.tagName, drawing.attrs.viewBox, drawing.attrs.role, drawing.attrs["aria-label"], drawing.attrs.fill, (drawing.children[0].attrs.d.match(/M/g) || []).length];
out.badges = ["live", "used", "expired", "cancelled"].map((state) => pairBody({ code: { state, minutes: 5, code: "K", check: "C", address: "A", qr } })[0].children[1].children.map((n) => [n.attrs.class, n.textContent]));
out.lines = [stateLine("live", 4), stateLine("expired", 5), stateLine("used"), stateLine("cancelled")];
out.off = pairBody({ refusal: { sentence: "Phone access is off.", command: "openhora serve --project northwind-site --lan" } }).map(row);
out.full = pairBody({ refusal: { sentence: "5 phones are paired; revoke one in the terminal first." } }).map(row);
const pairs = [];
const sheet = createPairSheet({ check: "YX4 4K2", onPair: (c, l) => pairs.push([c, l]) });
out.sheet = [sheet.el.attrs.class, sheet.el.children.map(row)];
sheet.code.control.value = " K7M2QX "; sheet.name.control.value = "Dana's phone";
sheet.code.control.listeners.keydown.forEach((fn) => fn({ key: "Enter", preventDefault() {} }));
sheet.name.control.listeners.keydown.forEach((fn) => fn({ key: "Enter", preventDefault() {} }));
sheet.button.click();
out.pairs = pairs;
const ended = createPairSheet({ check: "YX4 4K2", onPair() {}, codeValue: "K7M2QY", codeError: "Wrong code. 3 tries left.", label: "Dana's phone", sessionEnded: true });
out.ended = ended.el.children.map(row);
out.endedRole = ended.el.children[0].attrs.role;
out.endedCode = [ended.code.control.attrs["aria-invalid"], ended.code.control.attrs.value, ended.name.control.attrs.value];
const said = [];
const offered = consentPart({ state: "offered", warning: "Runs of this agent are released without a review by you.", command: "openhora give-consent ada --model example-model-c", onConsent: () => said.push("yes") });
offered.children[1].click();
out.offered = offered.children.map(row);
out.said = said;
out.refused = consentPart({ state: "refused", warning: "Read it again before you consent.", command: "openhora give-consent ada" }).children.map(row);
out.auto = consentPart({ state: "auto" }).children.map(row);
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_pair_a_phone_body(tmp_path):
    o = run_node(tmp_path, PAIR)
    assert [r[1] for r in o["live"]] == ["wb-blk-pair-code", "wb-blk-pair-line", "wb-blk-list wb-blk-t-small", "wb-blk-pair-qr"]
    code, state = o["code"]
    assert code == [["SPAN", "wb-blk-t-small wb-blk-t-muted", "One-time code"], ["SPAN", "wb-blk-code-big", "K7M2QX"]]
    assert state == [["SPAN", "pui-badge pui-soft pui-success", "live"], ["SPAN", "wb-blk-t-small wb-blk-t-muted", "expires in 4 min"]]
    assert o["check"] == [["SPAN", "wb-blk-t-small wb-blk-t-muted", "Check code"], ["SPAN", "wb-blk-code-mid", "YX4 4K2"]]
    assert o["live"][2][2] == "".join(PAIR_LINES)
    assert o["qrTile"][0][1] == "wb-blk-qr" and o["qrTile"][1] == ["SPAN", "wb-blk-t-code wb-blk-t-small wb-blk-pair-addr", "192.0.2.10:8443"]
    assert o["qr"] == ["SVG", "0 0 3 3", "img", "QR code holding the address under it", "currentColor", 6], "one unit square per dark module"
    assert o["badges"] == [
        [["pui-badge pui-soft pui-success", "live"], ["wb-blk-t-small wb-blk-t-muted", "expires in 5 min"]],
        [["pui-badge pui-soft pui-muted", "used"], ["wb-blk-t-small wb-blk-t-muted", "one phone paired with it"]],
        [["pui-badge pui-soft pui-muted", "expired"], ["wb-blk-t-small wb-blk-t-muted", "5 min passed"]],
        [["pui-badge pui-soft pui-muted", "cancelled"], ["wb-blk-t-small wb-blk-t-muted", "5 wrong tries"]],
    ]
    assert o["lines"] == ["expires in 4 min", "5 min passed", "one phone paired with it", "5 wrong tries"]
    assert [r[1] for r in o["off"]] == ["wb-blk-note pui-soft pui-error", "wb-blk-cmd"] and o["off"][0][2] == "Phone access is off."
    assert o["off"][1][2].startswith("openhora serve --project northwind-site --lan")
    assert o["full"] == [["DIV", "wb-blk-note pui-soft pui-error", "5 phones are paired; revoke one in the terminal first."]], "no code is made"


@needs_node
def test_the_lan_pairing_sheet_is_one_column_and_sends_as_enter_does(tmp_path):
    o = run_node(tmp_path, PAIR)
    cls, kids = o["sheet"]
    assert cls == "wb-blk wb-blk-sheet"
    assert [k[1] for k in kids] == ["wb-blk-t-section wb-blk-plain", "wb-blk-pair-line", "wb-blk-list wb-blk-t-small", "pui-field-group wb-blk-field", "pui-field-group wb-blk-field",
                                     "pui-btn pui-solid pui-theme wb-blk-pair-btn"]
    assert kids[0][2] == "Pair this phone" and kids[2][2] == "".join(SHEET_LINES) and kids[5][2] == "Pair this phone"
    assert kids[3][2].startswith("One-time code") and kids[4][2].startswith("Label for this phone")
    assert o["pairs"] == [["K7M2QX", "Dana's phone"]] * 3, "Enter in either field and the button send the same two values"
    assert o["ended"][0] == ["P", "wb-blk-t-small wb-blk-t-muted wb-blk-plain", "This phone's session ended. Ask a new code on the computer."] and o["endedRole"] == "status"
    assert "Wrong code. 3 tries left." in o["ended"][4][2]
    assert o["endedCode"] == ["true", "K7M2QY", "Dana's phone"], "the typed label is kept"


@needs_node
def test_the_consent_part_is_never_a_dialog(tmp_path):
    o = run_node(tmp_path, PAIR)
    assert [r[1] for r in o["offered"]] == ["wb-blk-note pui-soft pui-warn", "pui-btn pui-solid pui-theme wb-blk-btn wb-blk-wide", "wb-blk-cmd"]
    assert o["offered"][1][2] == "I consent" and o["said"] == ["yes"]
    assert [r[1] for r in o["refused"]] == ["wb-blk-note pui-soft pui-error", "wb-blk-note pui-soft pui-warn", "pui-btn pui-solid pui-theme wb-blk-btn wb-blk-wide", "wb-blk-cmd"]
    assert o["refused"][0][2] == "The consent was refused because the warning changed."
    assert o["auto"] == [["P", "wb-blk-t-small wb-blk-plain", "Consent does not apply to an agent on auto: only proof releases its plans."]], "no button and no command"


# --- the gallery ---------------------------------------------------------------------------------------------------------------

GALLERY = r"""
import "@FAKE@";
import { buildGallery } from "@DEMO@/gallery.js";
const main = document.createElement("main");
buildGallery(main, ["ub-09"]);
const section = main.querySelector("#ub-09");
const out = { title: section.children[0].textContent, cells: {} };
for (const mode of ["wb-gal-dark", "wb-gal-light"]) {
  out.cells[mode] = section.querySelectorAll(`.${mode} .wb-gal-cell`).map((cell) => ({
    state: cell.attrs["data-state"], caption: cell.querySelector("figcaption").textContent, text: cell.children[0].textContent,
    focus: cell.querySelectorAll(".is-focus").map((n) => n.attrs["aria-label"] || n.textContent || n.attrs.type || n.tagName),
    dialogs: cell.querySelectorAll(".wb-blk-dialog").length, native: cell.querySelectorAll("dialog").length, backdrop: cell.querySelectorAll(".wb-gal-backdrop").length,
    disabled: cell.querySelectorAll("button").filter((b) => b.disabled).map((b) => b.textContent),
    invalid: cell.querySelectorAll("[aria-invalid]").length, counts: cell.querySelectorAll(".wb-blk-count").map((c) => [c.textContent, c.cls().includes("is-error")]),
  }));
}
console.log(JSON.stringify(out));
"""

CAPTIONS = {
    "ub-09/token-field": "Text field: Access token. Label above, help under it; the error message replaces the help and takes the error colour; the edge turns red through aria-invalid",
    "ub-09/dialog-open": "In context, open: the dialog over the drawer, which is dimmed behind it (the library's backdrop, half black). The world, the drawer and everything else are inert; Tab stays inside; Escape closes it",
    "ub-09/erase-in-flight": "Destructive, while the erase is sent: the spinner and one line replace the button's word; both buttons are disabled; Escape does not close the dialog until the answer comes",
    "ub-09/consent-auto": "Consent offered to no agent on auto: the sentence alone, no button and no command",
    "ub-09/token-steps": "The sheet's foot steps: two steps while the service gave a command, and under them the three the page had before it gave none (the service prints token_file, open that file, paste its one line)",
}

# words each state draws, in the boards' words
WORDS = {
    "ub-09/token-field": ["Access token", "It is kept in this browser tab until you close it, and sent only to this service.",
                          "That does not look like the token: it is one line of 32 or more characters, with no spaces."],
    "ub-09/check-radio": ["Erase these memories too", "the cheapest model that is reliable for the skill", "default, auto", "example-model-a", "example-model-c"],
    "ub-09/pairing-fields": ["One-time code", "Wrong code. 3 tries left.", "This code has expired. Ask a new one on the computer.", "Label for this phone"],
    "ub-09/date-search": ["Since", "Date refused: use YYYY-MM-DD.", "HH:MM, YYYY-MM-DD HH:MM, or in <n>m, h or d."],
    "ub-09/textarea": ["Profile text", "Not saved: the text is over 2,000 characters.", "2,114 / 2,000", "0 / 300"],
    "ub-09/select": ["Colour mode", "DarkLightSystem", "Recipient", "owner, Telegram", "Only senders that hold the group reminders are listed."],
    "ub-09/entry-gate": ["Paste the openhora service token", "Access token"],
    "ub-09/copy-states": ["openhora run-next --project northwind-site", "Copied"],
    "ub-09/copy-wrap-fail": ["--certificate-folder ~/.local/state/openhora/certificates", COPY_FAILED, "A wider mode is set in the terminal, not on this page.", "openhora set-mode ada autonomous"],
    "ub-09/copy-list": ["Delegations in force: pricing-reviews", "openhora delegations --agent ada", "Peer review of proven runs: on", "openhora peer-review ada --off", "Phone access is off."],
    "ub-09/dialog-open": ["The pricing page shows three plans: Starter, Pro and Team.", "24 Nov · source: chat with Dana · written by Ada", "Erase this memory", *NOT_REACHED],
    "ub-09/dialog-closed": ["The pricing page shows three plans: Starter, Pro and Team."],
    "ub-09/confirm-discard": ["Discard the changes to the layout?", "Keep editing", "Discard"],
    "ub-09/erase-chat": ["Erase the chat with Ada", "This erases the whole chat with you up to now for good. 3 memories were made from it.", "Erase these memories too", "The erasure does not reach:"],
    "ub-09/erase-channel": ["Erase the team channel", "This erases the team channel's 12 messages for good. 3 memories were made from them."],
    "ub-09/erase-memory": ["Erase “The pricing page shows three plans: Starter, Pro and Team.” for real.", *NOT_REACHED, "CancelErase"],
    "ub-09/erase-in-flight": ["Erasing..."],
    "ub-09/erase-all": ["Erase all memories", "This erases all 4 memories of Ada for good."],
    "ub-09/erase-failed": ["The service could not be reached. Is it still running? Nothing was erased."],
    "ub-09/erase-chat-checked": ["Erase the chat with Ada"],
    "ub-09/pair-live": ["Pair a phone", "K7M2QX", "live", "expires in 4 min", "Check code", "YX4 4K2", *PAIR_LINES, "192.0.2.10:8443"],
    "ub-09/pair-off": ["Phone access is off.", "openhora serve --project northwind-site --lan"],
    "ub-09/consent-refused": ["The consent was refused because the warning changed.",
                              "Runs of this agent on example-model-c, of a skill not proven on it, are now released only after a review by you, or by peers. Read it again before you consent.",
                              "I consent", "openhora give-consent ada --model example-model-c"],
    "ub-09/pair-expired": ["expired", "5 min passed"],
    "ub-09/pair-used": ["used", "one phone paired with it"],
    "ub-09/pair-cancelled": ["cancelled", "5 wrong tries"],
    "ub-09/pair-full": ["5 phones are paired; revoke one in the terminal first."],
    "ub-09/consent": ["Runs of this agent on example-model-c, of a skill not proven on it, are released without a review by you. Each is recorded as autonomy by consent, never as proven.", "I consent"],
    "ub-09/consent-auto": ["Consent does not apply to an agent on auto: only proof releases its plans."],
    "ub-09/phone-sheet": ["Pair this phone", "YX4 4K2", *SHEET_LINES, "One-time code", "Label for this phone"],
    "ub-09/phone-sheet-refused": ["This phone's session ended. Ask a new code on the computer.", "Wrong code. 3 tries left."],
    "ub-09/phone-dialog": ["Erase this memory", "Cancel"],
    "ub-09/token-macos": ["1 · Run this in a terminal", "macOS", "/.local/share/openhora/northwind-site/service.token", "It copies the token to the clipboard. The token itself is never shown on this page."],
    "ub-09/token-macos-copied": ["Copied"],
    "ub-09/token-other-systems": ["Linux", "Windows", "Get-Content -LiteralPath 'C:\\Users\\ada\\AppData\\Local\\openhora\\northwind-site\\service.token' | Set-Clipboard",
                                  "It prints the token in the terminal; the token itself is never shown on this page."],
    "ub-09/token-lan": ["Open on the phone", "192.0.2.10:8443/"],
    "ub-09/token-steps": ["01", "copy the command, run it in a terminal", "paste the token here", "03", "paste its one line"],
}


@needs_node
def test_the_gallery_draws_every_state_of_the_two_boards_in_their_words(tmp_path):
    assert len(STATES) == 37 and set(WORDS) == set(STATES)
    o = run_node(tmp_path, GALLERY.replace("@DEMO@", (INTERFACE / "demo").as_uri()))
    assert o["title"] == "UB-09 · Forms and dialogs"
    for mode in ("wb-gal-dark", "wb-gal-light"):
        cells = {c["state"]: c for c in o["cells"][mode]}
        assert list(cells) == STATES
        for state, caption in CAPTIONS.items():
            assert cells[state]["caption"] == caption, state
        for state, words in WORDS.items():
            for word in words:
                assert word in cells[state]["text"], f"{state}: {word!r}"
        assert cells["ub-09/dialog-open"]["backdrop"] == 1 and cells["ub-09/phone-dialog"]["backdrop"] == 1
        assert cells["ub-09/dialog-closed"]["focus"] == ["Erase memory"] and cells["ub-09/dialog-closed"]["native"] == 1, "the closed stage opens a real dialog"
        assert cells["ub-09/erase-memory"]["focus"] == ["Cancel"] and cells["ub-09/confirm-discard"]["focus"] == ["Keep editing"]
        assert cells["ub-09/erase-in-flight"]["focus"] == [] and cells["ub-09/erase-in-flight"]["disabled"] == ["Cancel", "Erasing..."]
        assert cells["ub-09/erase-chat-checked"]["focus"] == ["checkbox"]
        assert cells["ub-09/pair-live"]["focus"] == ["Close"]
        assert cells["ub-09/token-field"]["invalid"] == 1 and cells["ub-09/pairing-fields"]["invalid"] == 2
        assert cells["ub-09/textarea"]["counts"][2] == ["2,114 / 2,000", True] and not any(err for _, err in cells["ub-09/textarea"]["counts"][:2])
        for state in ("ub-09/erase-chat", "ub-09/erase-memory", "ub-09/pair-live", "ub-09/pair-off"):
            assert cells[state]["dialogs"] == 1, state


def test_the_sections_gallery_file_is_fictional_and_reaches_nothing():
    text = (INTERFACE / "demo" / "gallery-forms_dialogs.js").read_text(encoding="utf-8")
    assert "https://" not in text and "http://" not in text and "@" not in text, "no absolute address, no handle and no JSDoc tag in a gallery file"
    assert "/Users/" not in text and "/home/ada" not in text, "no home folder whole"
    for domain in set(re.findall(r"\b(?:[a-z0-9-]+\.)+(?:com|org|net|io|dev|app|ai|co|example|test|local)\b", text)):
        assert domain == "northwind.example", domain
    assert not re.search(r"\bfetch\(|XMLHttpRequest|WebSocket|localStorage|sessionStorage", text)
    gallery = (INTERFACE / "demo" / "gallery.js").read_text(encoding="utf-8")
    assert gallery.count("gallery-forms_dialogs.js") == 1 and gallery.count("FORMS_DIALOGS_BLOCK") == 2, "one import line and one entry"
