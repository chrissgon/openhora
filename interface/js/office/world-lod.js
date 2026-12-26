// @ts-check
// The world's level of detail, as pure functions (CITY-WORLD, 3.1, 3.2, 6.1, 6.2, 7.3): the zoom levels, the mip a piece is painted at, the interior's level
// and the crossfade, the label mode, the ground chunks in view, which interiors are mounted, when the camera has settled and what the focus is, the keeping of
// mounted interiors, a flight's path, and where the camera goes. New code, not ported. It reads no device pixel ratio for the interior's level (R15): the ratio only chooses mips.
// It holds no clock, no storage and no page: every input is an argument.

/** The levels the camera rests at (CITY-LOOK 6): the lowest one shows two or three buildings. The view's size may raise the lowest level it can use (`Camera.lowest`). */
const LEVELS = Object.freeze({ desk: Object.freeze([1 / 2, 1, 2, 3, 4, 5, 6]), phone: Object.freeze([1 / 4, 1 / 2, 1, 2, 3, 4, 5, 6]) });
/** The set of levels of a layout. @param {"desk" | "phone"} layout @returns {readonly number[]} */
export const levelsOf = (layout) => LEVELS[layout];
/** The share of its footprint that a building of the overview's run has in the free area (CC). */
export const OVERVIEW_SEEN = 0.5;
/**
 * The rect of the world the overview centres (CC): the box of the longest run of first projects of which each is at least half seen when the box is centred in the free
 * area; at least the first project's footprint, and with no project the plan's home.
 * @param {{ home: { x: number, y: number, w: number, h: number }, buildings: readonly { x: number, y: number, w: number, h: number }[] }} plan
 * @param {{ w: number, h: number }} free the free area's size in world px at the lowest level
 */
export function overviewOf(plan, free) {
  const all = plan.buildings;
  let best = all[0] ? { x: all[0].x, y: all[0].y, w: all[0].w, h: all[0].h } : plan.home;
  for (let n = 2; n <= all.length; n++) {
    const f = all[n - 1];
    const x = Math.min(best.x, f.x), y = Math.min(best.y, f.y);
    const box = { x, y, w: Math.max(best.x + best.w, f.x + f.w) - x, h: Math.max(best.y + best.h, f.y + f.h) - y };
    const cx = box.x + box.w / 2, cy = box.y + box.h / 2;
    /** the share of a building inside the free area centred on the box */
    const seen = (/** @type {{ x: number, y: number, w: number, h: number }} */ g) => Math.max(0, Math.min(g.x + g.w, cx + free.w / 2) - Math.max(g.x, cx - free.w / 2))
      * Math.max(0, Math.min(g.y + g.h, cy + free.h / 2) - Math.max(g.y, cy - free.h / 2)) / (g.w * g.h);
    if (!all.slice(0, n).every((g) => seen(g) >= OVERVIEW_SEEN)) break;
    best = box;
  }
  return best;
}

/** How far past half a view the camera goes beyond the centres of the outermost buildings, in world px: half a row of blocks, which covers the desk's panels. */
export const REACH_MARGIN = 368;
/**
 * The camera's bounds (CC): the box of the buildings' centres (with no building, the centre of `home`), half a view at the lowest level and `REACH_MARGIN` around it, and
 * nothing further. Never past the plan's extent; a box cut by the extent's edge to less than one view is one view wide against that edge. The lowest level is the first
 * whose view fits the extent, so it is the same on these bounds; none fits: the extent. On the usual window sizes every building can be brought to the middle of the free
 * area. In a very tall or very wide window the extent or the margin ends the camera first, so an outermost building stands off the middle (on a very wide one by tens of px,
 * on a tall phone layout by hundreds), still in view.
 * @param {{ extent: { x: number, y: number, w: number, h: number }, home: { x: number, y: number, w: number, h: number }, buildings: readonly { x: number, y: number, w: number, h: number }[] }} plan
 * @param {{ w: number, h: number }} view the view's size in CSS px
 * @param {readonly number[]} levels the layout's levels, lowest first
 */
export function reachOf(plan, view, levels) {
  const e = plan.extent;
  const lo = levels.find((l) => view.w / l <= e.w + 1e-6 && view.h / l <= e.h + 1e-6);
  if (lo === undefined) return { ...e };
  const mid = (plan.buildings.length ? plan.buildings : [plan.home]).map((f) => ({ x: f.x + f.w / 2, y: f.y + f.h / 2 }));
  /** one axis: `half` a view, inside `a` to `b` @param {number[]} list @param {number} half @param {number} a @param {number} b */
  const along = (list, half, a, b) => {
    const from = Math.max(a, Math.min(...list) - half - REACH_MARGIN), to = Math.min(b, Math.max(...list) + half + REACH_MARGIN);
    if (to - from >= 2 * half) return [from, to];
    return from === a ? [a, a + 2 * half] : [b - 2 * half, b];
  };
  const [x0, x1] = along(mid.map((p) => p.x), view.w / lo / 2, e.x, e.x + e.w);
  const [y0, y1] = along(mid.map((p) => p.y), view.h / lo / 2, e.y, e.y + e.h);
  return { x: x0, y: y0, w: x1 - x0, h: y1 - y0 };
}

/** The camera has settled after it has rested this long, in ms (6.2). */
export const SETTLE_MS = 400;
/** The caps of mounted interiors (7.3): on the desk and on the phone. */
export const MOUNT_CAP = Object.freeze({ desk: 6, phone: 3 });
/** Interiors kept asleep after they leave the view (7.3). */
export const ASLEEP_MAX = 3;
/** A ground tile's side, in device pixels at its mip (8.3). */
export const TILE_PX = 512;
/** The lot, in world px (the 1-lot margin of `nearOf`): 72 by 37 tiles. */
export const LOT_PX = Object.freeze({ w: 1152, h: 592 });
/** The label mode switches on at this fade and off under the lower one (3.2). */
export const LABEL_ON = 0.5;
export const LABEL_OFF = 0.25;
/** Flight durations in ms (6.1). */
export const FLY_MS = Object.freeze({ min: 420, max: 900 });

const EPS = 1e-6;

/** @param {number} v @param {number} lo @param {number} hi */
const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));

/**
 * The mip a city piece is painted at, and how it is shown (3.1, CITY-LOOK Z1). `p` is the **placed** level, never a live zoom (a pinch picks its mip from the level the pieces
 * stand at, so a free zoom asks for no mip of its own): `m = min(1, 2^floor(log2(p * max(1, dpr)) + EPS), 2^floor(log2(2p) + EPS))`, which is always a power of two. `max(1, dpr)`
 * keeps a browser zoom under 100 % from dropping an octave. The mip is never more than twice the level (the `2p` term, itself rounded down to a power of two), so the piece is
 * shown at half a pixel per pixel at the least (the existing classes `is-xhalf`, `is-x1` to `is-x6`). Any positive `p` is accepted.
 * @param {number} p @param {number} dpr
 * @returns {{ m: number, rest: number, cls: string }}
 */
export function mipOf(p, dpr) {
  const level = Math.max(p, EPS);
  const device = level * Math.max(1, Number.isFinite(dpr) ? dpr : 1);
  // the epsilon keeps an exact power of two (p = 1/2 at dpr 2) from falling to the octave below through the logarithm's rounding
  const m = Math.min(1, Math.pow(2, Math.floor(Math.log2(device) + EPS)), Math.pow(2, Math.floor(Math.log2(2 * level) + EPS)));
  const rest = level / m;
  const cls = Math.abs(rest - 0.5) < EPS ? "is-xhalf" : `is-x${Math.round(rest)}`;
  return { m, rest, cls };
}

/**
 * The interior level: where the interiors become the picture (3.2). The desk's is 1 and the phone's 1/2, at any dpr (R15, R3-M1).
 * @param {"desk" | "phone"} layout
 */
export const zInt = (layout) => (layout === "phone" ? 0.5 : 1);

/**
 * The crossfade's share `a` at the zoom `z`, in log2: 0 at half the interior level and below, 1 at the interior level and above (3.2).
 * @param {number} z @param {"desk" | "phone"} layout
 */
export function fadeOf(z, layout) {
  const half = zInt(layout) / 2;
  return clamp(Math.log2(Math.max(z, EPS) / half), 0, 1);
}

/**
 * The label mode with its hysteresis (3.2): interior labels on at a fade of 0.5 or more, off under 0.25, kept in between.
 * @param {number} a @param {"city" | "interior"} [prev]
 * @returns {"city" | "interior"}
 */
export function labelMode(a, prev = "city") {
  if (a >= LABEL_ON) return "interior";
  if (a < LABEL_OFF) return "city";
  return prev;
}

/**
 * The ground tiles that meet a view (8.3). `view` is in world px, `zoom` the live zoom (a pinch included), `dpr` the device pixel ratio. A tile is 512 device
 * pixels at the mip `m`, so it covers `512 / m` world px. `ring` grows the set by that many tiles (the margin of the caches).
 * @param {{ x0: number, y0: number, x1: number, y1: number }} view @param {number} zoom @param {number} dpr @param {number} [ring]
 * @returns {{ m: number, side: number, tx0: number, ty0: number, tx1: number, ty1: number, tiles: { tx: number, ty: number, key: string }[] }}
 */
export function chunksOf(view, zoom, dpr, ring = 0) {
  const { m } = mipOf(zoom, dpr);
  const side = TILE_PX / m;
  const tx0 = Math.floor(view.x0 / side) - ring;
  const ty0 = Math.floor(view.y0 / side) - ring;
  const tx1 = Math.ceil(view.x1 / side) - 1 + ring;
  const ty1 = Math.ceil(view.y1 / side) - 1 + ring;
  /** @type {{ tx: number, ty: number, key: string }[]} */
  const tiles = [];
  for (let ty = ty0; ty <= ty1; ty++) for (let tx = tx0; tx <= tx1; tx++) tiles.push({ tx, ty, key: `${tx},${ty},${m}` });
  return { m, side, tx0, ty0, tx1, ty1, tiles };
}

/** @typedef {{ id: string, x: number, y: number, w: number, h: number, wide?: boolean }} Footprint */
/** @typedef {{ x0: number, y0: number, x1: number, y1: number }} View */

/** @param {Footprint} f @param {View} v */
const meets = (f, v) => f.x < v.x1 && f.x + f.w > v.x0 && f.y < v.y1 && f.y + f.h > v.y0;

/** the distance from a footprint to a point (0 inside it) @param {Footprint} f @param {number} cx @param {number} cy */
const distanceTo = (f, cx, cy) => Math.hypot(Math.max(f.x - cx, 0, cx - (f.x + f.w)), Math.max(f.y - cy, 0, cy - (f.y + f.h)));

/**
 * The footprints that meet a view, nearest the view's centre first; ties keep the plan's order.
 * @param {Footprint[]} buildings @param {View} view
 */
function inView(buildings, view) {
  const cx = (view.x0 + view.x1) / 2;
  const cy = (view.y0 + view.y1) / 2;
  return buildings
    .map((f, i) => ({ f, i, d: distanceTo(f, cx, cy) }))
    .filter((e) => meets(e.f, view))
    .sort((p, q) => p.d - q.d || p.i - q.i)
    .map((e) => e.f);
}

/**
 * The interiors wanted for mounting (3.2, 7.3, R2-M6): none while the fade is 0; else the footprints that meet the free view itself, nearest its centre first,
 * at most 6 on the desk and 3 on the phone (the rest stay facades). A wide project's interior is never mounted. The margin plays no part here.
 * @param {Footprint[]} buildings @param {View} view @param {number} a the fade @param {"desk" | "phone"} layout
 * @returns {string[]}
 */
export function wantedOf(buildings, view, a, layout) {
  if (!(a > 0)) return [];
  return inView(buildings.filter((f) => !f.wide), view).slice(0, MOUNT_CAP[layout]).map((f) => f.id);
}

/**
 * The buildings near the view: those that meet the view grown by one lot (7.3). They feed prefetch and paint-ahead only and are never mounted. Nearest first.
 * @param {Footprint[]} buildings @param {View} view
 * @returns {string[]}
 */
export function nearOf(buildings, view) {
  const grown = { x0: view.x0 - LOT_PX.w, y0: view.y0 - LOT_PX.h, x1: view.x1 + LOT_PX.w, y1: view.y1 + LOT_PX.h };
  return inView(buildings, grown).map((f) => f.id);
}

/**
 * Whether the camera has settled and what the focus is (6.2). Pure: the caller passes how long the camera has rested.
 * - Settled after 400 ms with no animation, no pointer down, no unsettled pinch and no guard (the caller folds those into `restMs`: 0 while any holds).
 * - Only a settle after input or a fly reads the focus (`moved`); then the caller clears the flag.
 * - Pinned (an overlay of the focused project is open): nothing changes.
 * - While following an agent (`following`, the id of that agent's building), the focus is that building.
 * - Below the interior level the focus is null; at it or above, a centre inside a footprint makes that building the focus, and a centre over a street, a yard
 *   or a garden keeps it.
 * @param {{ restMs: number, moved: boolean, z: number, layout: "desk" | "phone", centre: { x: number, y: number }, buildings: Footprint[],
 *   focus: string | null, pinned?: boolean, following?: string | null }} input
 * @returns {{ settled: boolean, read: boolean, focus: string | null }}
 */
export function settledOf({ restMs, moved, z, layout, centre, buildings, focus, pinned = false, following = null }) {
  const settled = restMs >= SETTLE_MS;
  if (!settled || !moved) return { settled, read: false, focus };
  if (pinned) return { settled, read: true, focus };
  if (following) return { settled, read: true, focus: following };
  if (z < zInt(layout) - EPS) return { settled, read: true, focus: null };
  const inside = buildings.find((f) => centre.x >= f.x && centre.x < f.x + f.w && centre.y >= f.y && centre.y < f.y + f.h);
  return { settled, read: true, focus: inside ? inside.id : focus };
}

/**
 * The keeping of mounted interiors, least recently wanted out (7.3). `recent` is the ids kept so far, most recently wanted first. The wanted ones come first in
 * the new order; up to `asleepMax` of the others stay asleep (their reads released); the rest are to be disposed.
 * @param {string[]} recent @param {string[]} wanted @param {number} [asleepMax]
 * @returns {{ recent: string[], awake: string[], asleep: string[], dispose: string[] }}
 */
export function keep(recent, wanted, asleepMax = ASLEEP_MAX) {
  const awake = [...new Set(wanted)];
  const others = recent.filter((id) => !awake.includes(id));
  const asleep = others.slice(0, asleepMax);
  const dispose = others.slice(asleepMax);
  return { recent: [...awake, ...asleep], awake, asleep, dispose };
}

/**
 * A flight from one camera point to another (6.1, M14, R8): the zoom is interpolated in log2, and when both ends (their centres) fit in the free area, with a
 * fifth of it as margin, only at a common level `zm` below the lower of their zooms (the far end is out of sight from the near one), the flight goes out to `zm`,
 * across and in (three segments); else it is one. The duration is
 * `clamp(420 + 160 * |dlog2 z| + 120 * (d * zm / viewW), 420, 900)` ms. `points` are waypoints `{ x, y, zoom, u }` whose `u` share the eased time by each
 * segment's cost, for `Camera.animateTo`.
 * @param {{ x: number, y: number, zoom: number }} from @param {{ x: number, y: number, zoom: number }} to @param {{ w: number, h: number }} view the free area, in CSS px
 * @param {readonly number[]} levels the levels the camera may use now, lowest first (never one below its lowest)
 * @returns {{ segments: number, zm: number, dur: number, points: { x: number, y: number, zoom: number, u: number }[] }}
 */
export function flyPath(from, to, view, levels) {
  const dist = Math.hypot(to.x - from.x, to.y - from.y);
  const low = Math.min(from.zoom, to.zoom);
  // the common level: the highest rest level at which both ends (their centres) fit in the free area, with a margin of a fifth of it
  const fit = Math.min((0.8 * view.w) / Math.max(Math.abs(to.x - from.x), 1), (0.8 * view.h) / Math.max(Math.abs(to.y - from.y), 1));
  let zm = levels[0];
  for (const l of levels) if (l <= fit + EPS) zm = l;
  const three = zm < low - EPS && dist > 0;
  const common = three ? zm : low;
  const dlog = Math.abs(Math.log2(to.zoom / from.zoom));
  const dur = clamp(FLY_MS.min + 160 * dlog + 120 * ((dist * common) / Math.max(1, view.w)), FLY_MS.min, FLY_MS.max);
  if (!three) {
    return { segments: 1, zm: common, dur, points: [{ ...from, u: 0 }, { ...to, u: 1 }] };
  }
  // the cost of each segment: the zoom changes in octaves and the pan in screens at the common level
  const out = Math.abs(Math.log2(from.zoom / zm));
  const across = (dist * zm) / Math.max(1, view.w);
  const back = Math.abs(Math.log2(to.zoom / zm));
  const total = out + across + back || 1;
  const u1 = out / total;
  const u2 = (out + across) / total;
  return {
    segments: 3,
    zm,
    dur,
    points: [{ ...from, u: 0 }, { x: from.x, y: from.y, zoom: zm, u: u1 }, { x: to.x, y: to.y, zoom: zm, u: u2 }, { ...to, u: 1 }],
  };
}
