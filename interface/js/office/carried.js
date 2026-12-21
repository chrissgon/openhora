// @ts-check
// The owl as the building draws it, and the envelope it carries. The owl's own pixels are the maintainer's canvas art (`canvas/owl.js`); the envelope and the
// hop are new code that stands in until the art exists: `ART-ENVELOPE` (the envelope) and the owl's walk frames (ROADMAP:75; open decision 2 of 2026-12-21,
// settled by recommendation). When that art is drawn and exported, this file's envelope and hop go. Pure: no DOM, no timer; it imports the art buffer and the
// canvas modules only, so the blocks' import guard allows this one office module.

import { PixelBuf } from "./art/core/pixbuf.js";
import { CANVAS_PIECES } from "./canvas/index.js";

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
