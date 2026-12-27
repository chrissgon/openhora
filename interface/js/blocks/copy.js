// @ts-check
// The Copy field of the forms and dialogs block (UB-09): one command on a sunken block, always wrapped and never scrolled sideways, with its Copy button at
// the right of the first line (28 px, the library's outline button), and the entry sheet's command block (the step label, the system's name, the string
// in its block with its own Copy, the service's sentence under it) with the sheet's numbered foot steps (the token page's, or the LAN page's three). Copy reads "Copied" with a check icon for 2
// seconds, announced as the button's name; when the browser refuses the copy the line under the block says so and the command stays selectable.
// The command is the service's text, verbatim: nothing here builds one, and nothing here sends or reads.

import { h, fill } from "../dom.js";
import { icon } from "../frame/icons.js";

/** How long the Copied state lasts. */
export const COPIED_MS = 2000;
/** The line under a block when the browser refused the copy (approved by the maintainer 2026-12-01). */
export const COPY_FAILED = "Could not copy. Select the command and copy it.";

/** The entry sheet's foot: the two steps while the service gave a command, the three the page had before it gave none (today's token prompt's words). */
export const STEPS_WITH_COMMAND = Object.freeze(["copy the command, run it in a terminal", "paste the token here"]);
export const STEPS_WITHOUT = Object.freeze(["the service prints token_file", "open that file", "paste its one line"]);
/** The LAN page's foot (board s1-p): the three steps of pairing a phone. "one\u2011time" keeps its hyphen from breaking, as the board writes it. */
export const STEPS_LAN = Object.freeze(["compare the check code", "type the one\u2011time code", "open on the phone"]);

/** The system's name and the sentence under its command (today's token prompt's words). */
export const SYSTEMS = Object.freeze({
  macos: Object.freeze({ name: "macOS", sentence: "It copies the token to the clipboard. The token itself is never shown on this page." }),
  linux: Object.freeze({ name: "Linux", sentence: "It prints the token in the terminal; the token itself is never shown on this page." }),
  windows: Object.freeze({ name: "Windows", sentence: "It copies the token to the clipboard. The token itself is never shown on this page." }),
});

/**
 * @typedef {(text: string) => Promise<boolean>} Copier   true when the clipboard took the text
 * @typedef {(fn: () => void, ms: number) => unknown} Later
 * @typedef {"idle" | "copied" | "failed"} CopyState
 */

/** @type {Copier} */
async function clipboardCopy(text) {
  const clipboard = typeof navigator !== "undefined" && navigator.clipboard ? navigator.clipboard : null;
  if (!clipboard || typeof clipboard.writeText !== "function") return false;
  try {
    await clipboard.writeText(text);
    return true;
  } catch {
    return false;
  }
}

/**
 * The button's behaviour, shared by the two blocks: a press copies; "copied" draws the Copied state for COPIED_MS; "failed" writes the line under the block.
 * @param {{ button: HTMLButtonElement, status: HTMLElement, command: string, draw: (copied: boolean) => void, copy: Copier, later: Later }} parts
 */
function wireCopy({ button, status, command, draw, copy, later }) {
  let round = 0;
  /** @param {CopyState} state */
  function setState(state) {
    round += 1;
    const mine = round;
    draw(state === "copied");
    status.textContent = state === "failed" ? COPY_FAILED : "";
    status.classList.toggle("is-error", state === "failed");
    if (state === "copied") later(() => { if (mine === round) setState("idle"); }, COPIED_MS);
  }
  button.addEventListener("click", async () => setState((await copy(command)) ? "copied" : "failed"));
  setState("idle");
  return setState;
}

/**
 * One command and its Copy button; `sentence`, when given, stands above it (the shape the drawer's sections use); `name`, when given, is the Copy
 * button's accessible name until it reads Copied ("Copy: start the service").
 * @param {{ command: string, sentence?: string, name?: string, copy?: Copier, later?: Later }} spec
 * @returns {{ el: HTMLElement, button: HTMLButtonElement, status: HTMLElement, setState: (state: CopyState) => void }}
 */
export function createCopyField({ command, sentence, name, copy = clipboardCopy, later = setTimeout }) {
  const button = /** @type {HTMLButtonElement} */ (h("button", { type: "button", class: "pui-btn pui-outline pui-surface wb-blk-copy", "data-key": `copy ${command}` }));
  const status = h("p", { class: "wb-blk-copy-status", role: "status" });
  /** @param {boolean} copied */
  const draw = (copied) => {
    if (copied) { fill(button, icon("check", 12), "Copied"); button.setAttribute("aria-label", "Copied"); } else {
      fill(button, "Copy");
      if (name) button.setAttribute("aria-label", name); else button.removeAttribute("aria-label");
    }
  };
  const setState = wireCopy({ button, status, command, draw, copy, later });
  const block = h("div", { class: "wb-blk-command" }, h("code", { class: "wb-blk-t-code wb-blk-command-code", text: command }), button);
  const el = h("div", { class: "wb-blk-cmd" }, sentence ? h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: sentence }) : null, block, status);
  return { el, button, status, setState };
}

/**
 * A Copy button with no block around the command (the terminal toast's: the solid theme button, sized by the toast like its other buttons, so it carries no `wb-blk-copy`, whose 28 px and 12 px are the inline field's): `label` is its word, its `title` and accessible description carry the whole
 * command so it can be read before it is pasted; Copied for COPIED_MS, and the line under it (`status`) says when the browser refused the copy.
 * @param {{ command: string, label: string, copy?: Copier, later?: Later }} spec
 * @returns {{ button: HTMLButtonElement, status: HTMLElement, setState: (state: CopyState) => void }}
 */
export function createCopyButton({ command, label, copy = clipboardCopy, later = setTimeout }) {
  const button = /** @type {HTMLButtonElement} */ (h("button", { type: "button", class: "pui-btn pui-solid pui-theme", title: command, "aria-description": command }));
  const status = h("p", { class: "wb-blk-copy-status", role: "status" });
  /** @param {boolean} copied */
  const draw = (copied) => { if (copied) fill(button, icon("check", 12), "Copied"); else fill(button, label); };
  const setState = wireCopy({ button, status, command, draw, copy, later });
  return { button, status, setState };
}

/**
 * The entry sheet's command block: `label` ("1 · Run this in a terminal", "Open on the phone"), `system` (a key of SYSTEMS) names the system at the right of
 * the head and gives the sentence under the block; `name` is the Copy button's accessible name ("Copy the command", "Copy the address").
 * @param {{ label: string, command: string, name: string, system?: "macos" | "linux" | "windows", copy?: Copier, later?: Later }} spec
 * @returns {{ el: HTMLElement, button: HTMLButtonElement, status: HTMLElement, setState: (state: CopyState) => void }}
 */
export function createTokenCommand({ label, command, name, system, copy = clipboardCopy, later = setTimeout }) {
  const button = /** @type {HTMLButtonElement} */ (h("button", { type: "button", class: "pui-btn pui-surface pui-outline wb-blk-copy" }));
  const status = h("p", { class: "wb-blk-copy-status", role: "status" });
  /** @param {boolean} copied */
  const draw = (copied) => {
    fill(button, icon(copied ? "check" : "copy", 16), copied ? "Copied" : "Copy");
    button.setAttribute("aria-label", copied ? "Copied" : name);
    button.classList.toggle("is-done", copied);
  };
  const setState = wireCopy({ button, status, command, draw, copy, later });
  const known = system ? SYSTEMS[system] : null;
  const head = h("div", { class: "wb-blk-tok-cmd-head" }, h("span", { class: "wb-blk-tok-label", text: label }), known ? h("span", { class: "wb-blk-tok-cap", text: known.name }) : null);
  const row = h("div", { class: "wb-blk-tok-cmd-row" }, h("code", { class: "wb-blk-t-code wb-blk-tok-cmd-code", text: command }), button);
  const el = h("div", { class: "wb-blk-tok-cmd" }, head, row, known ? h("small", { class: "wb-blk-tok-help", text: known.sentence }) : null, status);
  return { el, button, status, setState };
}

/**
 * The sheet's foot steps, numbered "01", "02"...: the two of a sheet whose service gave a command (true), the three of one that gave none (false), or the
 * three of the LAN page, which pairs a phone ("lan").
 * @param {boolean | "lan"} which
 * @returns {HTMLElement}
 */
export function tokenSteps(which) {
  const steps = which === "lan" ? STEPS_LAN : which ? STEPS_WITH_COMMAND : STEPS_WITHOUT;
  return h("footer", { class: steps.length === 3 ? "wb-blk-tok-steps is-three" : "wb-blk-tok-steps" }, ...steps.map((words, i) =>
    h("div", { class: "wb-blk-tok-step" }, h("span", { class: "wb-blk-tok-num", text: String(i + 1).padStart(2, "0") }), h("span", { class: "wb-blk-tok-cap", text: words }))));
}
