// @ts-check
// Pairing and consent, the forms and dialogs block's continuation (UB-09b): the body of the computer's "Pair a phone" dialog (the one-time code in a large
// monospace face with its state badge and line, the check code, the two statements as a bulleted list, the QR on a tile that stays black on white in both
// modes and the address under it; or, when no code is made, the service's sentence in a soft error block, with the start line to copy when there is one);
// the LAN page's pairing sheet at 390 px (one column: the prompt line, the check code, the list, the code field, the label field, "Pair this phone"); and
// the consent part of the Model section (never a dialog). Every word that came from data is set as text; nothing here sends or reads.

import { h, svg } from "../dom.js";
import { createField } from "./forms.js";
import { createCopyField } from "./copy.js";
import { bulletList, note } from "./dialog.js";
import { loadingLine } from "./spinner.js";

export const PAIR_TITLE = "Pair a phone";
export const PAIR_LINES = Object.freeze(["Type this code on the phone only if the phone shows the same check code.", "Pair a phone only on a network you trust."]);
export const SHEET_PROMPT = "Pair this phone";
export const SHEET_LINES = Object.freeze(["Type the code only if this check code matches the one on the computer.", "Pair a phone only on a network you trust."]);
export const SESSION_ENDED = "This phone's session ended. Ask a new code on the computer.";
export const QR_NAME = "QR code holding the address under it";
export const CONSENT_WORD = "I consent";
export const CONSENT_REFUSED = "The consent was refused because the warning changed.";
export const CONSENT_ON_AUTO = "Consent does not apply to an agent on auto: only proof releases its plans.";

/**
 * @typedef {"live" | "used" | "expired" | "cancelled"} CodeState
 * `qr` is the QR's rows; null while the page has no QR of the address, and then the address stands alone.
 * @typedef {{ state: CodeState, code: string, check: string, address: string, qr: string[] | null, minutes?: number }} PairCode
 * @typedef {{ sentence: string, command?: string }} PairRefusal
 */

/**
 * The line beside the state badge: while live, "expires in <n> min"; once expired, "<n> min passed"; used, "one phone paired with it"; cancelled after the
 * five wrong tries, "5 wrong tries".
 * @param {CodeState} state
 * @param {number} [minutes]
 * @returns {string}
 */
export function stateLine(state, minutes) {
  if (state === "live") return `expires in ${minutes} min`;
  if (state === "expired") return `${minutes} min passed`;
  if (state === "used") return "one phone paired with it";
  return "5 wrong tries";
}

/**
 * The QR as one path of unit squares, from its rows ("1" a dark module), in the text colour of its black-on-white tile.
 * @param {string[]} rows
 * @returns {SVGElement}
 */
export function qrDrawing(rows) {
  const size = rows.length;
  const d = rows.flatMap((row, y) => [...row].map((bit, x) => (bit === "1" ? `M${x} ${y}h1v1h-1z` : ""))).join("");
  return /** @type {SVGElement} */ (/** @type {unknown} */ (svg("svg", { viewBox: `0 0 ${size} ${size}`, role: "img", "aria-label": QR_NAME, "shape-rendering": "crispEdges", fill: "currentColor" },
    svg("path", { d }))));
}

/** The line of the dialog while the service makes the code. */
export const PAIR_LOADING = "Making a one-time code...";

/**
 * The body of the "Pair a phone" dialog: the code with its state, the refusal when no code is made, or the loading line while neither is known.
 * @param {{ code?: PairCode, refusal?: PairRefusal, copy?: (text: string) => Promise<boolean>, later?: (fn: () => void, ms: number) => unknown }} model
 * @returns {Node[]}
 */
export function pairBody({ code, refusal, copy, later }) {
  if (!refusal && !code) return [loadingLine(PAIR_LOADING)];
  if (refusal || !code) {
    const sentence = refusal ? refusal.sentence : "";
    return [note("error", sentence), refusal && refusal.command ? createCopyField({ command: refusal.command, copy, later }).el : null].filter((n) => n !== null);
  }
  const tone = code.state === "live" ? "pui-success" : "pui-muted";
  return [
    h("div", { class: "wb-blk-pair-code" },
      h("div", { class: "wb-blk-pair-line" }, h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: "One-time code" }), h("span", { class: "wb-blk-code-big", text: code.code })),
      h("div", { class: "wb-blk-pair-line wb-blk-pair-state" }, h("span", { class: `pui-badge pui-soft ${tone}`, text: code.state }), h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: stateLine(code.state, code.minutes) }))),
    h("div", { class: "wb-blk-pair-line" }, h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: "Check code" }), h("span", { class: "wb-blk-code-mid", text: code.check })),
    bulletList([...PAIR_LINES]),
    h("div", { class: "wb-blk-pair-qr" }, code.qr ? h("div", { class: "wb-blk-qr" }, qrDrawing(code.qr)) : null,
      h("span", { class: "wb-blk-t-code wb-blk-t-small wb-blk-pair-addr", text: code.address })),
  ];
}

/**
 * The LAN page's pairing sheet: `check` is the check code; `codeError` the refusal of the code under its field; `label` the typed label, kept; `sessionEnded`
 * puts the status line on top. "Pair this phone" sends the two fields, as Enter in either does.
 * @param {{ check: string, onPair: (code: string, label: string) => void, codeValue?: string, codeError?: string | null, label?: string, sessionEnded?: boolean }} spec
 */
export function createPairSheet({ check, onPair, codeValue, codeError, label, sessionEnded }) {
  const send = () => onPair(String(code.control.value).trim(), String(name.control.value).trim());
  const code = createField({ label: "One-time code", mono: true, value: codeValue, error: codeError, onEnter: send });
  const name = createField({ label: "Label for this phone", value: label, onEnter: send });
  const button = h("button", { class: "pui-btn pui-solid pui-theme wb-blk-pair-btn", type: "button", text: SHEET_PROMPT });
  button.addEventListener("click", send);
  const el = h("div", { class: "wb-blk wb-blk-sheet" },
    sessionEnded ? h("p", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-plain", role: "status", text: SESSION_ENDED }) : null,
    h("p", { class: "wb-blk-t-section wb-blk-plain", text: SHEET_PROMPT }),
    h("div", { class: "wb-blk-pair-line" }, h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: "Check code" }), h("span", { class: "wb-blk-code-mid", text: check })),
    bulletList([...SHEET_LINES]),
    code.el, name.el, button);
  return { el, code, name, button };
}

/**
 * The consent part of the Model section: `offered` draws the runtime's warning in a note, "I consent" and the terminal command with Copy; `refused` puts the
 * refusal in a soft error block above the new warning; `auto` is the sentence alone (no button, no command).
 * @param {{ state: "offered" | "refused" | "auto", warning?: string, command?: string, onConsent?: () => void, copy?: (text: string) => Promise<boolean>, later?: (fn: () => void, ms: number) => unknown }} spec
 * @returns {HTMLElement}
 */
export function consentPart({ state, warning, command, onConsent, copy, later }) {
  if (state === "auto") return h("div", { class: "wb-blk wb-blk-consent" }, h("p", { class: "wb-blk-t-small wb-blk-plain", text: CONSENT_ON_AUTO }));
  const button = h("button", { class: "pui-btn pui-solid pui-theme wb-blk-btn wb-blk-wide", type: "button", text: CONSENT_WORD });
  if (onConsent) button.addEventListener("click", () => onConsent());
  return h("div", { class: "wb-blk wb-blk-consent" },
    state === "refused" ? note("error", CONSENT_REFUSED) : null,
    note("warn", warning || ""),
    button,
    command ? createCopyField({ command, copy, later }).el : null);
}
