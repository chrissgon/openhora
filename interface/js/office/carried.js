// @ts-check
// The owl as the building draws it, and the envelope it carries. The owl's own pixels are the maintainer's canvas art (`canvas/owl.js`); the envelope and the
// hop are new code that stands in until the art exists: `ART-ENVELOPE` (the envelope) and the owl's walk frames (ROADMAP:75; open decision 2 of 2026-12-21,
// settled by recommendation). The owl at work is of the same kind (W2-2): its head and belly are the canvas's pixels, and its wings on the keys, its eyes, its chair
// and its keyboard stand in below. When that art is drawn and exported, this file's envelope, hop and typing go. Pure: no DOM, no timer; it imports the art buffer and the
// canvas modules only, so the blocks' import guard allows this one office module.

import { PixelBuf } from "./art/core/pixbuf.js";
import { CANVAS_PIECES } from "./canvas/index.js";
import { PALETTE as OWL_PALETTE, ROWS as OWL_ROWS } from "./canvas/owl.js";

/** The envelope, 7 by 5: the owl's outline colour `a` and white `f`. */
export const ENVELOPE_ROWS = Object.freeze(["aaaaaaa", "aafffaa", "afafafa", "affaffa", "aaaaaaa"]);
/** `a` is `PALETTE.a` of `canvas/owl.js`. */
export const ENVELOPE_PALETTE = Object.freeze({ a: "#1b1e29", f: "#ffffff" });

/** @returns {PixelBuf} a new 7 by 5 buffer holding the envelope */
export function paintEnvelope() {
  const buf = new PixelBuf(7, 5);
  buf.stamp(ENVELOPE_ROWS, 0, 0, ENVELOPE_PALETTE);
  return buf;
}

/** The owl's box: the canvas piece's 26 by 24 and one row for the hop, so that its size never changes. */
export const OWL_BOX = Object.freeze({ w: 26, h: 25 });

/**
 * The owl at work, in the coordinates of the canvas piece (26 columns, rows 0 to 23). It sits behind the Reception's counter, so only what shows over the counter is
 * drawn: the rows past `HEAD_ROWS` and `BELLY_ROWS` are the counter's (its back edge is row 18), and the wings and the keyboard lie on the counter's top (rows 19 to 21).
 * Every row the canvas has comes from it; `eyes` gives the rows that differ from it, by their number.
 */
export const OWL_WORK = Object.freeze({
  /** the owl's own colours, the chair's blue (the armchairs' of the Reception) and the keyboard's greys */
  palette: Object.freeze({ ...OWL_PALETTE, l: "#5b80c4", m: "#3f62a3", n: "#2f4a80", o: "#6f7788", p: "#e6eaf0", q: "#4a5160" }),
  /** the backrest, wider than the owl */
  chair: Object.freeze({ x: 1, y: 10, rows: Object.freeze([
    "..aaaaaaaaaaaaaaaaaaaa..",
    ".allllllllllllllllllnna.",
    "allmmmmmmmmmmmmmmmmmmnna",
    "almmmmmmmmmmmmmmmmmmmmna",
    "almmmmmmmmmmmmmmmmmmmmna",
    "almmmmmmmmmmmmmmmmmmmmna",
    "almmmmmmmmmmmmmmmmmmmmna",
    "almmmmmmmmmmmmmmmmmmmmna",
  ]) }),
  keys: Object.freeze({ x: 5, y: 19, rows: Object.freeze([
    "oooooooooooooooo",
    "qpqpqpqpqpqpqpqq",
    "qqqqqqqqqqqqqqqq",
  ]) }),
  /** the left wing on the keys and lifted from them (the right one is its mirror) */
  wing: Object.freeze({ x: 3, y: 14, down: Object.freeze([
    ".abb....",
    "abccb...",
    "abccba..",
    "abcccba.",
    ".abcccba",
    "..abccca",
    "...abcca",
    "....aaa.",
  ]), up: Object.freeze([
    ".abb....",
    "abcccb..",
    "abccccba",
    ".abcccca",
    "..aabcca",
    "....aaa.",
  ]) }),
  eyes: Object.freeze({
    /** on the monitor, at the left of the picture */
    screen: Object.freeze({ 9: "....acefeeffeefeeffeca....", 10: "....acefeeffeefeeffeca...." }),
    /** down on the keys */
    keys: Object.freeze({ 9: "....acefffffeefffffeca....", 11: "....aceefeeeeeeeefeeca...." }),
    /** a blink */
    shut: Object.freeze({ 7: "....aceeiiieeeeiiieeca....", 8: "....aceiiiiieeiiiiieca....", 9: "....aceiiiiieeiiiiieca....", 10: "....aceiiiiieeiiiiieca....", 11: "....aceeeeeeeeeeeeeeca...." }),
  }),
});
/** The rows of the canvas piece that move with a nod (the ears to the beak), and the belly's, which shows between the wings. */
const HEAD_ROWS = Object.freeze([1, 13]);
const BELLY_ROWS = Object.freeze([14, 17]);

/** The beats of the owl's typing before it starts over (one beat is one frame of the pose `type`, 120 ms: 5.8 s). */
export const WORK_BEATS = 48;

/**
 * What the owl shows at a beat: the wings take turns on every beat; it looks at the monitor, nods once, looks down at the keys for a second and blinks twice.
 * @param {number} beat
 * @returns {{ left: boolean, nod: 0 | 1, eyes: "screen" | "keys" | "shut" }}
 */
export function workLook(beat) {
  const b = beat % WORK_BEATS;
  const left = b % 2 === 0;
  if (b >= 28 && b < 36) return { left, nod: 1, eyes: "keys" };
  if (b === 20 || b === 43) return { left, nod: 0, eyes: "shut" };
  return { left, nod: b === 10 || b === 11 ? 1 : 0, eyes: "screen" };
}

/** @param {readonly string[]} rows @returns {string[]} the rows read from the right */
const mirrored = (rows) => rows.map((row) => [...row].reverse().join(""));

/**
 * The owl at its keyboard at a beat, in `OWL_BOX`.
 * @param {number} beat
 * @returns {PixelBuf}
 */
export function paintOwlAtWork(beat) {
  const { left, nod, eyes } = workLook(beat);
  const { palette, chair, keys, wing } = OWL_WORK;
  const look = /** @type {Readonly<Record<number, string>>} */ (OWL_WORK.eyes[eyes]);
  const buf = new PixelBuf(OWL_BOX.w, OWL_BOX.h);
  const idle = OWL_ROWS[0];
  buf.stamp(chair.rows, chair.x, chair.y + 1, palette);
  buf.stamp(idle.slice(BELLY_ROWS[0], BELLY_ROWS[1] + 1), 0, BELLY_ROWS[0] + 1, palette);
  buf.stamp(idle.slice(HEAD_ROWS[0], HEAD_ROWS[1] + 1).map((row, i) => look[i + HEAD_ROWS[0]] || row), 0, HEAD_ROWS[0] + 1 + nod, palette);
  buf.stamp(keys.rows, keys.x, keys.y + 1, palette);
  buf.stamp(left ? wing.down : wing.up, wing.x, wing.y + 1, palette);
  buf.stamp(mirrored(left ? wing.up : wing.down), OWL_BOX.w - wing.x - wing.down[0].length, wing.y + 1, palette);
  return buf;
}

/**
 * The owl's buffer: its frame (idle or raised wing) drawn at y 1, or at y 0 on odd frames of its walk (the hop), mirrored when it walks left, with the
 * envelope over its belly while it carries one.
 * @param {{ raise?: boolean, walking?: boolean, frame?: number, flip?: boolean, carrying?: "envelope" | "box" | null }} state
 * @returns {PixelBuf}
 */
export function paintOwl({ raise = false, walking = false, frame = 0, flip = false, carrying = null }) {
  const buf = new PixelBuf(OWL_BOX.w, OWL_BOX.h);
  const y = walking && frame % 2 === 1 ? 0 : 1;
  buf.draw(CANVAS_PIECES.owl.paint(raise ? 1 : 0), 0, y, flip);
  if (carrying === "envelope") buf.draw(paintEnvelope(), 9, 14 + y);
  return buf;
}
