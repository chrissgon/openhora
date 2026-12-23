// @ts-check
// Characters nobody can see in a text a person is asked to approve (B6c): which of them are marked, and the text drawn with each run of them in its own mark.
// The text is never changed: the raw characters stay in the document, inside the mark, so `textContent`, a copy and the card's check at the press hold the
// text as it came. The mark's words are drawn by the stylesheet (`data-mark`) and said by `aria-label`; neither is text of the document.
//
// Marked: the format, control, private use, lone surrogate and default ignorable characters, and the blank braille pattern. Quiet, and only these: tab, a
// newline (also as CR LF); the Arabic and Syriac signs that are drawn although Unicode calls them format characters; one U+FE0F after an emoji base or in a
// keycap; U+200D between two emoji; the flags of England, Scotland and Wales, exactly; U+200C and U+200D between letters or marks of Arabic and Indic
// scripts, or after a virama. It reads the text once and looks at a neighbour only at a character that could be quiet.

import { h } from "../dom.js";

const CANDIDATE = /[\p{Cc}\p{Cf}\p{Co}\p{Cs}\p{Default_Ignorable_Code_Point}\u2800]/gu;
const DRAWN = /[\u0600-\u0605\u06DD\u070F\u0890\u0891\u08E2\u{110BD}\u{110CD}]/u;
const PICTURE = /\p{Extended_Pictographic}/u;
const MODIFIER = /\p{Emoji_Modifier}/u;
const LETTER_OR_MARK = /[\p{L}\p{M}]/u;
const JOINING_SCRIPT = /[\p{Script_Extensions=Arabic}\p{Script_Extensions=Devanagari}\p{Script_Extensions=Bengali}\p{Script_Extensions=Gurmukhi}\p{Script_Extensions=Gujarati}\p{Script_Extensions=Oriya}\p{Script_Extensions=Tamil}\p{Script_Extensions=Telugu}\p{Script_Extensions=Kannada}\p{Script_Extensions=Malayalam}\p{Script_Extensions=Sinhala}]/u;
const VIRAMA = /[\u094D\u09CD\u0A4D\u0ACD\u0B4D\u0BCD\u0C4D\u0CCD\u0D4D\u0DCA]/u;
/** England, Scotland, Wales: the black flag, the tag letters of the region, the cancel tag. */
const FLAGS = /\u{1F3F4}\u{E0067}\u{E0062}(?:\u{E0065}\u{E006E}\u{E0067}|\u{E0073}\u{E0063}\u{E0074}|\u{E0077}\u{E006C}\u{E0073})\u{E007F}/gu;

/** @typedef {{ start: number, end: number, count: number, mark: string, label: string }} HiddenRun */
/** @typedef {{ count: number, codes: string[], runs: HiddenRun[] }} Hidden `codes`: each code marked, once, in the order of the text */

/** @param {string} text @param {number} i @returns {string} the character that starts at `i`, or "" past the end */
function at(text, i) {
  const code = text.codePointAt(i);
  return code === undefined ? "" : String.fromCodePoint(code);
}

/** @param {string} text @param {number} i @returns {{ ch: string, start: number }} the character that ends before `i` */
function before(text, i) {
  if (i <= 0) return { ch: "", start: 0 };
  const last = text.charCodeAt(i - 1);
  const pair = last >= 0xdc00 && last <= 0xdfff && i >= 2 && text.charCodeAt(i - 2) >= 0xd800 && text.charCodeAt(i - 2) <= 0xdbff;
  const start = pair ? i - 2 : i - 1;
  return { ch: at(text, start), start };
}

/** @param {string} ch */
const joining = (ch) => LETTER_OR_MARK.test(ch) && JOINING_SCRIPT.test(ch);

/** @param {string} text @param {number} i @param {string} ch @returns {boolean} whether this candidate is part of ordinary text */
function quiet(text, i, ch) {
  if (ch === "\t" || ch === "\n" || (ch === "\r" && text[i + 1] === "\n") || DRAWN.test(ch)) return true;
  if (ch === "\uFE0F") {
    const base = before(text, i).ch;
    return PICTURE.test(base) || (/^[0-9#*]$/.test(base) && text[i + 1] === "\u20E3");
  }
  if (ch !== "\u200C" && ch !== "\u200D") return false;
  let prev = before(text, i);
  if (VIRAMA.test(prev.ch)) return true;
  const next = at(text, i + 1);
  if (joining(prev.ch) && joining(next)) return true;
  if (ch !== "\u200D" || !PICTURE.test(next)) return false;
  if (prev.ch === "\uFE0F" || MODIFIER.test(prev.ch)) prev = before(text, prev.start);
  return PICTURE.test(prev.ch);
}

/** @param {number} code */
const name = (code) => `U+${code.toString(16).toUpperCase().padStart(4, "0")}`;

/**
 * The marked characters of a text: how many, which codes, and the runs of neighbours, each with the short words its mark draws and the sentence it says.
 * @param {string} text
 * @returns {Hidden}
 */
export function findHidden(text) {
  /** @type {Set<number>} the positions of the flags' tags */
  const flags = new Set();
  for (const found of text.matchAll(FLAGS)) for (let i = 2; i < found[0].length; i += 2) flags.add(Number(found.index) + i);
  /** @type {{ start: number, end: number, count: number, first: number, same: boolean }[]} */
  const runs = [];
  /** @type {Set<number>} */
  const codes = new Set();
  let count = 0;
  for (const found of text.matchAll(CANDIDATE)) {
    const i = Number(found.index);
    const ch = found[0];
    if (flags.has(i) || quiet(text, i, ch)) continue;
    const code = /** @type {number} */ (ch.codePointAt(0));
    codes.add(code);
    count += 1;
    const run = runs[runs.length - 1];
    if (run && run.end === i) {
      run.end = i + ch.length;
      run.count += 1;
      run.same = run.same && code === run.first;
    } else runs.push({ start: i, end: i + ch.length, count: 1, first: code, same: true });
  }
  return {
    count,
    codes: [...codes].map(name),
    runs: runs.map(({ start, end, count: many, first, same }) => {
      const code = name(first);
      if (many === 1) return { start, end, count: many, mark: code, label: `hidden character ${code}` };
      return same ? { start, end, count: many, mark: `${code} ×${many}`, label: `${many} hidden characters ${code}` }
        : { start, end, count: many, mark: `${code} +${many - 1}`, label: `${many} hidden characters, the first ${code}` };
    }),
  };
}

/**
 * Put a text into a node, each run of hidden characters in its mark (one by one: a text of many marks is too long to pass as arguments). A text with none
 * is one text node, as before.
 * @param {HTMLElement} node @param {string} text
 * @returns {HTMLElement} the node
 */
export function withMarks(node, text) {
  let from = 0;
  for (const run of findHidden(text).runs) {
    if (run.start > from) node.append(text.slice(from, run.start));
    node.append(h("span", { class: "wb-blk-dcd-hid", role: "img", "aria-label": run.label, "data-mark": run.mark },
      h("span", { "aria-hidden": "true", text: text.slice(run.start, run.end) })));
    from = run.end;
  }
  if (from < text.length) node.append(text.slice(from));
  return node;
}
