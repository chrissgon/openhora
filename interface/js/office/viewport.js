// @ts-check
// Ported from habblaud (the repository marmottajr/habblaud on GitHub), commit faa1a01, client/src/ui/viewport.ts. MIT License, Copyright (c) 2026 Márcio Junior. // validate: allow english-only -- the copyright holder's name
// Changes: TypeScript types moved into JSDoc, comments translated to English; only the pure part is ported (the constants INSET_GAP, DBLCLICK_GUARD_MS, MIN_FREE and CAMERA_SETTLE_MS, shrinkPair, computeInsets and sameInsets), not the FreeArea class (its window listeners, timers, probes and toast placement, whose guard and ensureVisibleSoon are ported into camera-control.js) or sameSelection; CAMERA_SETTLE_MS is exported; the visibility test inline in ensureVisibleSoon is the exported isVisible, measured against the world's size in place of the window's.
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

// The office's free area: the part of the screen that no UI panel covers.
// Habblaud measures the top bar, the side bar, the drawer and the feed and tells the world (setViewInsets), so that the overview and the focus (agent,
// room, follow) frame only what is visible. Here the measures are the pure part only.
//
// Interaction details (the guard and ensureVisibleSoon are in camera-control.js):
// - a drawer opened by a click on the canvas changes the framing only after the double-click window
//   (otherwise the camera moves between the 1st and the 2nd click and the double click misses its target).

/** Gap between a panel's edge and the framed content (CSS px). */
export const INSET_GAP = 8;
/** The double-click window: the drawer opened by the 1st click changes the framing only after it. */
export const DBLCLICK_GUARD_MS = 380;
/** The smallest free area: on tiny screens the panels yield so the world stays usable. */
export const MIN_FREE = 120;
/** The world's camera animation time (+ slack) before checking that the agent stayed visible. */
export const CAMERA_SETTLE_MS = 480;

/** @typedef {{ top: number, right: number, bottom: number, left: number }} ViewInsets */

/**
 * The panels' final geometry (without the open and close transitions), in CSS px relative to the viewport.
 * - `topBottom`: the top bar's bottom edge; `sideRight`: the open side bar's right edge;
 * - `drawerLeft` and `drawerTop`: the open drawer's left and top edges; `drawerSheet`: the drawer is a bottom sheet (phone) instead of a right column;
 * - `feedOpenH` and `feedClosedH`: the open and the collapsed feed's height; `feedMargin`: its distance to the bottom edge.
 * @typedef {{ vw: number, vh: number, topBottom: number, sideRight: number, drawerLeft: number, drawerTop: number, drawerSheet: boolean,
 *   feedOpenH: number, feedClosedH: number, feedMargin: number }} PanelGeometry
 */

/**
 * `narrow`: a narrow screen, where the side bar becomes an overlaid drawer (with a dark backdrop) and does not count as covered area.
 * @typedef {{ sidebar: boolean, feed: boolean, drawer: boolean, narrow: boolean }} PanelFlags
 */

/** @param {number} a @param {number} b @param {number} total @returns {[number, number]} */
function shrinkPair(a, b, total) {
  const free = total - a - b;
  if (free >= MIN_FREE || a + b <= 0) return [a, b];
  const room = Math.max(0, total - MIN_FREE);
  const k = room / (a + b);
  return [Math.floor(a * k), Math.floor(b * k)];
}

/**
 * The margins the UI covers (pure: tested in viewport.test.ts).
 * @param {PanelGeometry} g @param {PanelFlags} f @param {number} [gap]
 * @returns {ViewInsets}
 */
export function computeInsets(g, f, gap = INSET_GAP) {
  const top = Math.max(0, g.topBottom) + gap;
  const left = f.sidebar && !f.narrow ? Math.max(0, g.sideRight) + gap : 0;
  const right = f.drawer && !g.drawerSheet ? Math.max(0, g.vw - g.drawerLeft) + gap : 0;
  const feedH = f.feed ? g.feedOpenH : g.feedClosedH;
  let bottom = feedH > 0 ? feedH + g.feedMargin + gap : 0;
  if (f.drawer && g.drawerSheet) bottom = Math.max(bottom, g.vh - g.drawerTop + gap);
  const [l, r] = shrinkPair(left, right, g.vw);
  const [t, b] = shrinkPair(top, bottom, g.vh);
  return { top: Math.round(t), right: Math.round(r), bottom: Math.round(b), left: Math.round(l) };
}

/** @param {ViewInsets | null} a @param {ViewInsets} b */
export function sameInsets(a, b) {
  return !!a && Math.abs(a.top - b.top) < 1 && Math.abs(a.right - b.right) < 1 && Math.abs(a.bottom - b.bottom) < 1 && Math.abs(a.left - b.left) < 1;
}

/** A screen point inside the free area (ensureVisibleSoon's test). @param {{ x: number, y: number } | null} p @param {ViewInsets} i @param {number} vw @param {number} vh */
export function isVisible(p, i, vw, vh) {
  return !!p && p.x >= i.left && p.x <= vw - i.right && p.y >= i.top && p.y <= vh - i.bottom;
}
