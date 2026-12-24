// @ts-check
// Ported from habblaud (the repository marmottajr/habblaud on GitHub), commit faa1a01, client/src/world/render/overlay.ts. MIT License, Copyright (c) 2026 Márcio Junior. // validate: allow english-only -- the copyright holder's name
// Changes: TypeScript types moved into JSDoc, comments translated to English; only the placement is ported, as pure functions over boxes in CSS pixels (no canvas, no drawing, no fonts, no camera); room signs, pills, banners, floaters, shell bubbles, the ration and the zoom rules are not ported; labels are placed before every bubble and never dropped (above the head, else under the feet, else above anyway); a bubble tries its last lift while its line is the same, then lifts 0 to 2 of its measured height plus 4 px, then, for an idle line, its emoji chip, and else is shown when its priority is 90 or more or hidden (only the alert lifted, one step, in the source); the chat emoji is placed beside the head on its facing side, then the other side, and hidden when both are taken.
//
// MIT License
//
// Copyright (c) 2026 Márcio Junior // validate: allow english-only -- the copyright holder's name
//
// Permission is hereby granted, free of charge, to any person obtaining a copy
// of this software and associated documentation files (the "Software"), to deal
// in the Software without restriction, including without limitation the rights
// to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
// copies of the Software, and to permit persons to whom the Software is
// furnished to do so, subject to the following conditions:
//
// The above copyright notice and this permission notice shall be included in all
// copies or substantial portions of the Software.
//
// THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
// IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
// FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
// AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
// LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
// OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
// SOFTWARE.

// The placement of the heads of the building's figures: each head is a name label, a bubble and an emote, and no two of them may cover each other. The
// layout is a pure function over boxes in the camera layer's CSS pixels: it reads sizes and writes classes through the figure's own `arrange`, so this file
// has no DOM, no timer and no clock of its own.

/** @typedef {{ x: number, y: number, w: number, h: number }} Box */
/**
 * One figure's head, in the camera layer's CSS pixels (the figure's placed point plus its own offsets). `bubble.h` is the bubble's measured height
 * (one line or two); `chipW` and `chipH` are the chip's.
 * @typedef {{ id: string, cx: number, hairY: number, footY: number, side: 1 | -1, emoteDx: number,
 *   label: { w: number, h: number, prio: number } | null,
 *   bubble: { w: number, h: number, prio: number, at: number, say: boolean, chipW: number, chipH: number } | null,
 *   emote: { w: number, h: number } | null }} HeadItem
 */
/** @typedef {{ label: "above" | "below" | null, bubble: { lift: 0 | 1 | 2, chip: boolean, at: number } | null, emote: 1 | -1 | null }} HeadPlace */
/**
 * What a figure tells the layout of its head: its offsets from the figure's top left corner, its sizes and the kind of its bubble (the screen adds the priorities).
 * @typedef {{ cx: number, hairY: number, footY: number, side: 1 | -1, emoteDx: number, important: boolean, label: { w: number, h: number } | null,
 *   bubble: { w: number, h: number, kind: "say" | "step" | "held" | "handing", chipW: number, chipH: number } | null, emote: { w: number, h: number } | null }} HeadSlots
 */

/** Between a head's parts, and what a lift adds to the bubble's own height. */
export const GAP = 4;
/** The most steps a bubble rises. */
export const MAX_LIFT = 2;

/**
 * Whether a box meets any placed box.
 * @param {number[]} placed x, y, w and h of each placed box, one after the other
 * @param {Box} box
 */
export function overlaps(placed, box) {
  for (let i = 0; i < placed.length; i += 4) {
    if (box.x < placed[i] + placed[i + 2] && box.x + box.w > placed[i] && box.y < placed[i + 1] + placed[i + 3] && box.y + box.h > placed[i + 1]) return true;
  }
  return false;
}

/**
 * The icon a line shrinks to: its first emoji, else a speech balloon.
 * @param {string} text
 */
export function sayIcon(text) {
  const m = /\p{Extended_Pictographic}/u.exec(text);
  return m ? m[0] : "\u{1F4AC}";
}

/** @param {number[]} placed @param {Box} b */
const place = (placed, b) => { placed.push(b.x, b.y, b.w, b.h); };

/** @param {string} a @param {string} b */
const byId = (a, b) => (a < b ? -1 : a > b ? 1 : 0);

/**
 * The place of every head's label, bubble and emote. Deterministic: the labels first, then the bubbles by priority (the newer line first within one), then
 * the emotes; ties are broken by id. `prev` is the last result: a bubble tries its last lift first while its line (its `at`) is the same.
 * @param {HeadItem[]} items
 * @param {Map<string, HeadPlace>} [prev]
 * @returns {Map<string, HeadPlace>}
 */
export function layoutHeads(items, prev = new Map()) {
  /** @type {number[]} */
  const placed = [];
  /** @type {Map<string, HeadPlace>} */
  const out = new Map();
  for (const it of items) out.set(it.id, { label: null, bubble: null, emote: null });
  /** @param {string} id @returns {HeadPlace} */
  const slot = (id) => /** @type {HeadPlace} */ (out.get(id));

  // 1. the labels: above the head, else under the feet, else above anyway
  const labeled = items.filter((it) => it.label).sort((a, b) => /** @type {{ prio: number }} */ (b.label).prio - /** @type {{ prio: number }} */ (a.label).prio || a.footY - b.footY || byId(a.id, b.id));
  for (const it of labeled) {
    const l = /** @type {{ w: number, h: number }} */ (it.label);
    /** @type {Box} */
    const above = { x: it.cx - l.w / 2, y: it.hairY - GAP - l.h, w: l.w, h: l.h };
    /** @type {Box} */
    const below = { x: it.cx - l.w / 2, y: it.footY + GAP, w: l.w, h: l.h };
    const first = prev.get(it.id)?.label === "below" ? "below" : "above";
    const order = first === "below" ? ["below", "above"] : ["above", "below"];
    /** @type {"above" | "below"} */
    let chosen = "above";
    let found = false;
    for (const side of order) {
      if (!overlaps(placed, side === "above" ? above : below)) {
        chosen = /** @type {"above" | "below"} */ (side);
        found = true;
        break;
      }
    }
    if (!found) chosen = "above";
    place(placed, chosen === "above" ? above : below);
    slot(it.id).label = chosen;
  }

  // 2. the bubbles, by priority, the newer line first
  const bubbled = items.filter((it) => it.bubble).sort((a, b) => /** @type {{ prio: number }} */ (b.bubble).prio - /** @type {{ prio: number }} */ (a.bubble).prio
    || /** @type {{ at: number }} */ (b.bubble).at - /** @type {{ at: number }} */ (a.bubble).at || byId(a.id, b.id));
  /** @type {Box[]} */
  const labelBoxes = [];
  for (const it of labeled) {
    const l = /** @type {{ w: number, h: number }} */ (it.label);
    const side = slot(it.id).label;
    labelBoxes.push(side === "below" ? { x: it.cx - l.w / 2, y: it.footY + GAP, w: l.w, h: l.h } : { x: it.cx - l.w / 2, y: it.hairY - GAP - l.h, w: l.w, h: l.h });
  }
  for (const it of bubbled) {
    const b = /** @type {NonNullable<HeadItem["bubble"]>} */ (it.bubble);
    const labelAbove = it.label && slot(it.id).label === "above";
    const bottom = it.hairY - GAP - (labelAbove ? /** @type {{ h: number }} */ (it.label).h + GAP : 0);
    /** @param {number} k @returns {Box} */
    const liftBox = (k) => ({ x: it.cx - b.w / 2, y: bottom - b.h - k * (b.h + GAP), w: b.w, h: b.h });
    /** @type {number[]} */
    const tries = [];
    const last = prev.get(it.id)?.bubble;
    if (last && !last.chip && last.at === b.at) tries.push(last.lift);
    for (let k = 0; k <= MAX_LIFT; k++) if (!tries.includes(k)) tries.push(k);
    /** @type {HeadPlace["bubble"]} */
    let result = null;
    for (const k of tries) {
      const box = liftBox(k);
      if (!overlaps(placed, box)) {
        place(placed, box);
        result = { lift: /** @type {0 | 1 | 2} */ (k), chip: false, at: b.at };
        break;
      }
    }
    if (!result && b.say) {
      /** @type {Box} */
      const chip = { x: it.cx - b.chipW / 2, y: bottom - b.chipH, w: b.chipW, h: b.chipH };
      if (!overlaps(placed, chip)) {
        place(placed, chip);
        result = { lift: 0, chip: true, at: b.at };
      }
    }
    if (!result && b.prio >= 90) {
      // never hidden: the first lift that meets no label, else the natural place, over whatever is there
      let k = 0;
      for (let i = 0; i <= MAX_LIFT; i++) {
        const box = liftBox(i);
        if (!labelBoxes.some((l) => box.x < l.x + l.w && box.x + box.w > l.x && box.y < l.y + l.h && box.y + box.h > l.y)) {
          k = i;
          break;
        }
      }
      place(placed, liftBox(k));
      result = { lift: /** @type {0 | 1 | 2} */ (k), chip: false, at: b.at };
    }
    slot(it.id).bubble = result;
  }

  // 3. the emotes, beside the head on its facing side, then the other side
  const emoted = items.filter((it) => it.emote).sort((a, b) => a.footY - b.footY || byId(a.id, b.id));
  for (const it of emoted) {
    const e = /** @type {{ w: number, h: number }} */ (it.emote);
    /** @param {1 | -1} s @returns {Box} */
    const box = (s) => ({ x: s === 1 ? it.cx + it.emoteDx : it.cx - it.emoteDx - e.w, y: it.hairY - 2, w: e.w, h: e.h });
    for (const s of /** @type {(1 | -1)[]} */ ([it.side, it.side === 1 ? -1 : 1])) {
      if (!overlaps(placed, box(s))) {
        place(placed, box(s));
        slot(it.id).emote = s;
        break;
      }
    }
  }
  return out;
}
