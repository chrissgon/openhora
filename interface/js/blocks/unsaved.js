// @ts-check
// A saved text that was changed (KEEP-TYPED), drawn by the profile, a memory in edit and the instructions: in the row that holds Save, "Not saved yet."
// and, where the form has no Cancel, "Discard changes"; and, when the saved text changed after the person started writing, a note, the newer text and
// "Save mine instead". They are in the page only while they say something, so a form at rest is as it was. It draws and calls its handlers.

import { h } from "../dom.js";
import { syncChildren } from "./children.js";
import { note } from "./dialog.js";

export const NOT_SAVED = "Not saved yet.";
export const DISCARD_CHANGES = "Discard changes";
export const CHANGED_MEANWHILE = "This text changed after you started writing. Yours is not saved.";
export const NEW_VERSION = "The new version";
export const SAVE_MINE = "Save mine instead";

// what the service's `_clean` calls blank is Python's `str.strip`, whose spaces are not quite the browser's
const BLANK = /^[\t-\r\x1c- \x85\xa0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]*$/;

/**
 * The text as the service keeps it in its file (`runtime/ops_profiles.py` `_clean`, and the instructions' the same): line ends as one, no new line at
 * the end, and nothing at all for a blank one. Nothing else is trimmed: it decides which hash a save carries.
 * @param {string} text
 */
export function cleanedText(text) {
  const lines = String(text).replace(/\r\n?/g, "\n");
  return BLANK.test(lines) ? "" : lines.replace(/\n+$/, "");
}

/** Whether saving `a` would leave the file as saving `b`. @param {string} a @param {string} b */
export const sameText = (a, b) => cleanedText(a) === cleanedText(b);

let made = 0;

/**
 * The parts around one field and its row of buttons. Call `sync()` after what is typed or what is saved changed.
 * @param {{
 *   area: HTMLTextAreaElement, row: HTMLElement, written: () => boolean, discard?: (() => void) | null,
 *   changed: () => boolean, newer: () => string, label: string, saveMine: () => void,
 * }} spec `written`: the field differs from the saved text by what the person typed; `changed`: the saved text is another than the one the person began
 *   from; `newer`: that saved text, and `label` its accessible name
 * @returns {{ after: HTMLElement, sync: () => void }} `after` goes under the row
 */
export function createUnsaved({ area, row, written, discard = null, changed, newer, label, saveMine }) {
  made += 1;
  const id = `wb-blk-unsaved-${made}`;
  const mark = h("span", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-unsaved-mark", id, text: NOT_SAVED });
  const drop = discard ? h("button", { class: "pui-btn pui-outline pui-surface", type: "button", text: DISCARD_CHANGES, "data-key": `discard ${label}` }) : null;
  if (drop && discard) drop.addEventListener("click", () => discard());
  const said = note("warn", CHANGED_MEANWHILE);
  said.setAttribute("role", "status");
  const head = h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: NEW_VERSION });
  const block = h("div", { class: "wb-blk-block", tabindex: "0", "data-key": label, "aria-label": label });
  const mine = h("button", { class: "pui-btn pui-outline pui-surface", type: "button", text: SAVE_MINE, "data-key": `mine ${label}` });
  mine.addEventListener("click", () => { area.focus(); saveMine(); });     // the button goes once the text is saved
  const more = h("div", { class: "wb-blk-actions wb-blk-unsaved-mine" }, mine);
  const after = h("div", { class: "wb-blk-unsaved" });
  // a kept field still names the note of an earlier redraw, which is gone
  const described = (area.getAttribute("aria-describedby") || "").split(" ").filter((x) => x && !x.startsWith("wb-blk-unsaved-")).join(" ") || null;
  const own = [...row.children];     // the form's buttons
  own.forEach((b) => b.setAttribute("data-key", `own ${b.textContent}`));     // a redraw finds the focused one again

  function sync() {
    const on = written();
    syncChildren(row, /** @type {HTMLElement[]} */ (on ? [mark, ...(drop ? [drop] : []), ...own] : own));
    if (on) area.setAttribute("aria-describedby", [described, id].filter(Boolean).join(" "));
    else if (described) area.setAttribute("aria-describedby", described);
    else area.removeAttribute("aria-describedby");
    const older = on && changed();
    if (older) block.textContent = newer();
    syncChildren(after, older ? [said, head, block, more] : []);
  }
  sync();
  return { after, sync };
}
