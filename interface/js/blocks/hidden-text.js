// @ts-check
// Characters nobody can see in a text a person is asked to approve (B6c): which of them are marked, and the text drawn with each run of them in its own mark.
// The text is never changed: the raw characters stay in the document, inside the mark, so `textContent`, a copy and the card's check at the press hold the
// text as it came. Every node filled here says `translate="no"`: a translated text would not be the text of the decision. The mark's words are drawn by the stylesheet (`data-mark`) and said by `aria-label`; neither is text of the document.
//
// Marked: the format, control, private use, lone surrogate and default ignorable characters, the line and paragraph separators, the object replacement
// character, the null notehead, the blank braille pattern and the hair space (under a pixel wide: two words read as one). Quiet, and only these: tab, a newline (also as CR LF); the Arabic number signs, which are
// drawn although Unicode calls them format characters; the Syriac abbreviation mark before a Syriac letter; and the places where the service lets a hidden
// character through (`runtime/hidden_text.py`, its tables EMOJI, JOINING, UNSPACED and MONGOLIAN): one U+FE0E or U+FE0F after an emoji or a symbol of two
// looks, or U+FE0F in a keycap; U+200D between two emoji; the flags of England, Scotland and Wales, exactly; one U+200C or U+200D beside a letter or mark
// of a script that shapes with it; one U+200B beside a character of a script written without spaces; a Mongolian selector after a Mongolian letter. Two
// hidden characters in a row are never quiet but in the emoji sequences. The marks of direction (U+200E, U+200F, U+061C) change the order and are marked
// everywhere.
//
// The known limit: the quiet places carry up to about two and a half unseen bits each. Between two letters of Khmer and its like, nothing, U+200B, U+200C
// and U+200D look the same; between two emoji, no selector, U+FE0E or U+FE0F, each with or without U+200D; a joiner after a letter that does not join
// changes no pixel. It changes no order and no visible word; closing it would alarm on ordinary text.
//
// The text is read once, and a neighbour is looked at only at a character that could be quiet.

import { h } from "../dom.js";

const UNSEEN = "[\\p{Cc}\\p{Cf}\\p{Co}\\p{Cs}\\p{Zl}\\p{Zp}\\p{Default_Ignorable_Code_Point}\\u2800\\u200A\\uFFFC\\u{1D159}]";
const CANDIDATE = new RegExp(UNSEEN, "gu");
const HIDDEN = new RegExp(UNSEEN, "u");
/** The Arabic number signs and their like: format characters that are drawn. */
const DRAWN = /[\u0600-\u0605\u06DD\u0890\u0891\u08E2\u{110BD}\u{110CD}]/u;
// The service's tables (`runtime/hidden_text.py`), as ranges.
const EMOJI = /[\u00A9\u00AE\u203C\u2049\u2122\u2139\u2190-\u21FF\u2300-\u23FF\u2460-\u24FF\u25A0-\u27BF\u2900-\u297F\u2B00-\u2BFF\u3030\u303D\u3297\u3299\u{1F000}-\u{1FAFF}]/u;
const JOINING = /[\u0600-\u0DFF\u1000-\u109F\u1780-\u18AF\u1B00-\u1BFF\uA840-\uA87F\uA8E0-\uA8FF\uA980-\uA9DF\uAAE0-\uAAFF\uABC0-\uABFF\uFB50-\uFDFF\uFE70-\uFEFE\u{10D00}-\u{10D3F}\u{11000}-\u{11FFF}\u{1E900}-\u{1E95F}]/u;
const UNSPACED = /[\u0E00-\u0FFF\u1000-\u109F\u1780-\u17FF\u1950-\u19FF\u1A20-\u1AAF\uA9E0-\uA9FF\uAA00-\uAA7F]/u;
const MONGOLIAN = /[\u1820-\u18AA]/u;
const LETTER_OR_MARK = /[\p{L}\p{M}\p{Cn}]/u;
const SYRIAC = /\p{Script=Syriac}/u;
const LETTER = /\p{L}/u;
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

/** @param {string} ch @returns {boolean} whether it is a character that draws nothing (a drawn number sign is not, nor a tab or a newline) */
const unseen = (ch) => ch !== "\t" && ch !== "\n" && HIDDEN.test(ch) && !DRAWN.test(ch);

/** @param {string} ch @param {RegExp} script @returns {boolean} whether it is seen and of the script's table */
const seen = (ch, script) => script.test(ch) && !unseen(ch);

/** @param {string} ch @param {RegExp} script */
const letter = (ch, script) => seen(ch, script) && LETTER_OR_MARK.test(ch);

/** @param {string} text @param {number} i @param {string} ch @returns {boolean} whether this candidate is part of ordinary text */
function quiet(text, i, ch) {
  if (ch === "\t" || ch === "\n" || (ch === "\r" && text[i + 1] === "\n") || DRAWN.test(ch)) return true;
  if (ch === "\u070F") {
    const next = at(text, i + 1);
    return SYRIAC.test(next) && LETTER.test(next);
  }
  if (ch === "\uFE0E" || ch === "\uFE0F") {
    const base = before(text, i).ch;
    if (ch === "\uFE0F" && /^[0-9#*]$/.test(base)) return text[i + 1] === "\u20E3";
    return EMOJI.test(base);
  }
  if (ch === "\u200B" || ch === "\u200C" || ch === "\u200D") {
    let prev = before(text, i);
    const next = at(text, i + 1);
    if (ch === "\u200D" && EMOJI.test(next)) {
      if (prev.ch === "\uFE0E" || prev.ch === "\uFE0F") prev = before(text, prev.start);
      return EMOJI.test(prev.ch);
    }
    if (unseen(prev.ch) || unseen(next)) return false;   // one: a hidden neighbour makes a run
    if (ch === "\u200B") return seen(prev.ch, UNSPACED) || seen(next, UNSPACED);
    return letter(prev.ch, JOINING) || letter(next, JOINING);
  }
  return ch >= "\u180B" && ch <= "\u180F" && letter(before(text, i).ch, MONGOLIAN);
}

/** @param {unknown} value */
const asText = (value) => (value === undefined || value === null ? "" : String(value));

/** @param {number} code */
const name = (code) => `U+${code.toString(16).toUpperCase().padStart(4, "0")}`;

/**
 * The marked characters of a text: how many, which codes, and the runs of neighbours, each with the short words its mark draws and the sentence it says.
 * @param {unknown} value a missing one is the empty text: the card draws it and does not fail
 * @returns {Hidden}
 */
export function findHidden(value) {
  const text = asText(value);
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
 * @param {HTMLElement} node @param {unknown} value
 * @returns {HTMLElement} the node
 */
export function withMarks(node, value) {
  const text = asText(value);
  node.setAttribute("translate", "no");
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
