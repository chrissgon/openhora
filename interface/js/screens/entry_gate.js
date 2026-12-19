// @ts-check
// SCREEN-1, the entry gate (boards s1-c and s1-p): the technical sheet that stands in place of the frame until the person has the service's token. It uses
// no frame and no world. Its bar (the mark, the wordmark, "local service · " and the address the page was opened on, the colour-mode button), the corner
// crosses, the eyebrow, the title and the owl are the screen's own; the parts inside are the blocks of UB-09: on the loopback page (s1-c) the token
// command with its Copy, the token field with Continue beside it and the numbered foot; on the LAN page (s1-p) the pairing sheet and "Open on the phone"
// with its Copy. Every word that came from data is set as text; nothing here sends, reads or stores: Continue and "Pair this phone" hand what was typed to
// the caller's handlers, and the token is never drawn. The mark (the owl) is the caller's image (`options.mark`, the brand module's in the page), so that
// one module names the mark file; without it the mark's places stay empty.

import { h, fill } from "../dom.js";
import { icon } from "../frame/icons.js";
import { createField } from "../blocks/forms.js";
import { createTokenCommand, tokenSteps } from "../blocks/copy.js";
import { createPairSheet } from "../blocks/pairing.js";

/** The boards' words. */
export const WORDS = Object.freeze({
  wordmark: "openhora",
  meta: "local service · ",
  loopback: Object.freeze({ eyebrow: "01 · service token", title: "Paste the openhora service token", run: "1 · Run this in a terminal", copyName: "Copy the command",
    paste: "2 · Paste the token", field: "Access token", help: "It is kept in this browser tab until you close it, and sent only to this service.", go: "Continue" }),
  lan: Object.freeze({ eyebrow: "01 · pair this phone", title: "Pair this phone", open: "Open on the phone", copyName: "Copy the address" }),
});

/** The colour mode's icon and its word in the button's name ("Colour mode: System"). */
const MODES = Object.freeze({ system: { icon: "monitor", word: "System" }, dark: { icon: "moon", word: "Dark" }, light: { icon: "sun", word: "Light" } });

/**
 * @typedef {"desk" | "phone"} Layout
 * @typedef {"system" | "dark" | "light"} Mode
 * @typedef {(text: string) => Promise<boolean>} Copier
 * @typedef {{
 *   page: "loopback", host: string, mode?: Mode, system: "macos" | "linux" | "windows", command: string, value?: string, error?: string | null
 * }} LoopbackModel   the loopback page: `host` the address in the bar, `command` the service's string for the browser's system, `error` the field's refusal
 * @typedef {{
 *   page: "lan", host: string, mode?: Mode, check: string, address: string, codeValue?: string, codeError?: string | null, label?: string, sessionEnded?: boolean
 * }} LanModel   the LAN page: `check` the check code, `address` this page's address to open on the phone, the rest the pairing sheet's refusals
 * @typedef {LoopbackModel | LanModel} EntryModel
 * @typedef {{ continue?: (token: string) => void, pair?: (code: string, label: string) => void, mode?: () => void, copy?: Copier, later?: (fn: () => void, ms: number) => unknown }} EntryHandlers
 * @typedef {{ layout: Layout, backdrop?: import("./frame.js").Backdrop, handlers?: EntryHandlers, agentLook?: unknown, mark?: MarkOf }} EntryOptions
 * @typedef {(size: number) => HTMLElement} MarkOf the mark as a decorative image `size` pixels square (empty alt: the name stands beside it or it is the owl)
 */

/** The mark at `size` pixels with the screen's class `cls`, or an empty place of that class when the caller gave no mark. @param {MarkOf | undefined} markOf @param {number} size @param {string} cls */
function mark(markOf, size, cls) {
  const made = markOf ? markOf(size) : h("span", { "aria-hidden": "true" });
  made.classList.add(cls);
  return made;
}

/**
 * The sheet's bar: the mark and the wordmark, the address the page was opened on, the colour-mode button.
 * @param {EntryModel} model
 * @param {EntryHandlers} handlers
 * @param {MarkOf | undefined} markOf
 */
function bar(model, handlers, markOf) {
  const mode = MODES[model.mode || "system"];
  const button = h("button", { type: "button", class: "pui-btn pui-surface pui-outline wb-scr-01-mode", "aria-label": `Colour mode: ${mode.word}` }, icon(mode.icon, 16));
  button.addEventListener("click", () => { if (handlers.mode) handlers.mode(); });
  return h("header", { class: "wb-scr-01-bar" },
    h("div", { class: "wb-scr-01-brand" }, mark(markOf, 20, "wb-scr-01-mark"), h("span", { class: "wb-scr-01-wordmark", text: WORDS.wordmark })),
    h("span", { class: "wb-scr-01-meta", text: `${WORDS.meta}${model.host}` }),
    button);
}

/**
 * A command block with its Copy, kept across redraws while what it shows is the same, so that its Copy keeps its state and the focus it holds.
 * @typedef {ReturnType<typeof createTokenCommand>} Command
 * @typedef {(spec: Parameters<typeof createTokenCommand>[0]) => Command} KeepCommand
 */

/**
 * The loopback page's body: the token command, the field with Continue, the owl at the right.
 * @param {LoopbackModel} model
 * @param {EntryHandlers} handlers
 * @param {Layout} layout
 * @param {MarkOf | undefined} markOf
 * @param {KeepCommand} keepCommand
 */
function loopbackBody(model, handlers, layout, markOf, keepCommand) {
  const w = WORDS.loopback;
  const send = () => { if (handlers.continue) handlers.continue(String(field.control.value)); };
  const field = createField({ label: w.field, kind: "password", help: w.help, value: model.value, error: model.error, onEnter: send });
  const go = h("button", { type: "button", class: "pui-btn pui-solid pui-theme wb-scr-01-go", text: w.go });
  go.addEventListener("click", send);
  const command = keepCommand({ label: w.run, command: model.command, name: w.copyName, system: model.system, copy: handlers.copy, later: handlers.later });
  const main = h("section", { class: "wb-scr-01-main" },
    h("span", { class: "wb-scr-01-eyebrow", text: w.eyebrow }),
    h("p", { class: "wb-scr-01-title", role: "heading", "aria-level": "1", text: w.title }),
    h("div", { class: "wb-scr-01-cmd" }, command.el),
    h("div", { class: "wb-scr-01-form" }, h("span", { class: "wb-scr-01-label", text: w.paste }), h("div", { class: "wb-scr-01-entry" }, field.el, go)));
  const crosses = layout === "desk" ? ["is-tl", "is-tr", "is-bl", "is-br"].map((at) => h("span", { class: `wb-scr-01-cross ${at}`, "aria-hidden": "true" })) : [];
  const side = layout === "desk" ? h("aside", { class: "wb-scr-01-side" }, mark(markOf, 160, "wb-scr-01-owl")) : null;
  return { body: h("div", { class: "wb-scr-01-body" }, ...crosses, main, side), parts: { field, go, command }, first: field.control };
}

/**
 * The LAN page's body: the eyebrow, the title (the page's heading) with the owl, the pairing sheet, "Open on the phone" with this page's address.
 * @param {LanModel} model
 * @param {EntryHandlers} handlers
 * @param {MarkOf | undefined} markOf
 * @param {KeepCommand} keepCommand
 */
function lanBody(model, handlers, markOf, keepCommand) {
  const w = WORDS.lan;
  const sheet = createPairSheet({ check: model.check, codeValue: model.codeValue, codeError: model.codeError, label: model.label, sessionEnded: model.sessionEnded,
    onPair: (code, label) => { if (handlers.pair) handlers.pair(code, label); } });
  const open = keepCommand({ label: w.open, command: model.address, name: w.copyName, copy: handlers.copy, later: handlers.later });
  const main = h("section", { class: "wb-scr-01-main" },
    h("span", { class: "wb-scr-01-eyebrow", text: w.eyebrow }),
    h("div", { class: "wb-scr-01-titlerow" }, h("p", { class: "wb-scr-01-title", role: "heading", "aria-level": "1", text: w.title }), mark(markOf, 60, "wb-scr-01-owl")),
    h("div", { class: "wb-scr-01-pair" }, sheet.el),
    h("div", { class: "wb-scr-01-cmd" }, open.el));
  return { body: h("div", { class: "wb-scr-01-body" }, main), parts: { sheet, open }, first: sheet.code.control };
}

/**
 * The entry gate. `layout` is the board's width: "desk" draws the sheet 1040 px wide with its corner crosses and the owl at the right, "phone" one column.
 * `set(model)` draws the loopback page or the LAN page; `parts` holds the blocks it drew last (the field, Continue, the commands, the pairing sheet).
 * @param {EntryOptions} options
 */
export function createScreen({ layout, handlers = {}, mark: markOf }) {
  const el = h("div", { class: `wb-scr-01 is-${layout}` });
  /** @type {Record<string, any>} */
  let parts = {};
  /** @type {Map<string, Command>} */
  let commands = new Map();
  /** @type {Map<string, Command>} */
  let kept = new Map();
  /** @type {KeepCommand} */
  const keepCommand = (spec) => {
    const key = JSON.stringify([spec.label, spec.command, spec.name, spec.system || ""]);
    const made = commands.get(key) || createTokenCommand(spec);
    kept.set(key, made);
    return made;
  };
  /** @param {EntryModel} model */
  function set(model) {
    // a redraw makes the field and Continue again: the focus the page held in the sheet goes back to the control it was on if that one is kept (a command's
    // Copy), or else to the field, as it does when a refusal is drawn under the field after the first draw
    const active = /** @type {HTMLElement | null} */ (document.activeElement);
    const focused = Boolean(active && el.contains(active));
    const refusal = el.children.length > 0 && Boolean(model.page === "lan" ? model.codeError : model.error);
    kept = new Map();
    const drawn = model.page === "lan" ? lanBody(model, handlers, markOf, keepCommand) : loopbackBody(model, handlers, layout, markOf, keepCommand);
    commands = kept;
    parts = drawn.parts;
    // the foot: the two steps of a page whose service gave a command; the LAN page's three steps are not a block yet (no foot is drawn there)
    const foot = model.page === "lan" ? null : h("div", { class: "wb-scr-01-foot" }, tokenSteps(true));
    el.setAttribute("data-page", model.page);
    fill(el, h("div", { class: "wb-scr-01-frame" }, bar(model, handlers, markOf), drawn.body, foot));
    if (focused && active && el.contains(active)) active.focus();
    else if (focused || refusal) drawn.first.focus();
  }
  return { el, set, frame: null, get parts() { return parts; } };
}
