// @ts-check
// The city's lots and ground: where each project's building stands (one street west to east, lots alternating north and south of it), and the ground
// the buildings stand on (the lawn, the street with its pavements and dashes, the trees, hedges, lamps, pines and beds), painted once into a PixelBuf with
// the office's own outdoor kit, following the recipe of the building's outside (decor/scenes.js `outsideWith`). New procedural code written for the interface.
import * as O from '../decor/outdoor.js';
import { flowerBed, grain, hedge, lamp, make, pavement, pine, roundTree } from '../decor/kit.js';
import { facadeHeight } from './facade.js';

/** @typedef {import('../decor/scenes.js').OutsideArt} OutsideArt */
/** @typedef {import('../core/pixbuf.js').PixelBuf} PixelBuf */
/** @typedef {{ x: number, y: number, w: number, h: number }} Box */
/** @typedef {import('./dresses.js').CityDress} CityDress */
/**
 * @typedef {{ layout: 'desk' | 'phone', W: number, H: number, T: number, north: Box[], south: Box[], trees: { x: number, y: number, nearest: boolean }[],
 *   hedges: { x: number, y: number }[], lamps: { x: number, y: number }[], pines: { x: number, y: number }[], beds: { x: number, y: number }[] }} CityGeo
 */

/** The two layouts, in art px: the scale the art is drawn at, the street's top row, the first lot's centre, the pitch between lots, the ground's least width and its height. */
export const CITY = Object.freeze({
  desk: Object.freeze({ scale: 3, streetTop: 100, x0: 206, pitch: 100, minW: 864, h: 360 }),
  phone: Object.freeze({ scale: 2, streetTop: 160, x0: 50, pitch: 48, minW: 200, h: 460 }),
});
/** The street: pavement rows T..T+15 (kerb T+15), road T+16..T+95, pavement T+96..T+111 (kerb T+96). */
export const STREET = Object.freeze({ h: 112, pave: 16, road: 80 });
/** A building's width with its shadow in the alley (FACADE.w + FACADE.shadow). */
export const BUILDING_W = 75;
/** The ground covers this many lots at most; a building past the last stands on the plain ground colour. */
export const GROUND_LOTS_MAX = 16;

/**
 * Lot `i` of the city: even lots north of the street (a front), odd lots south (a back); its box in art px.
 * @param {'desk' | 'phone'} layout @param {number} i @param {number} floors
 */
export function lotOf(layout, i, floors) {
  const c = CITY[layout];
  const side = i % 2 === 0 ? 'front' : 'back';
  const h = facadeHeight(floors);
  const cx = c.x0 + i * c.pitch;
  return { i, side, x: cx - 36, y: side === 'front' ? c.streetTop - h : c.streetTop + STREET.h, w: BUILDING_W, h };
}

/** The ground's size in art px for `count` lots (at most GROUND_LOTS_MAX are covered). @param {'desk' | 'phone'} layout @param {number} count */
export function groundSize(layout, count) {
  const c = CITY[layout];
  const n = Math.min(count, GROUND_LOTS_MAX);
  return { w: Math.max(c.minW, n ? c.x0 + (n - 1) * c.pitch + 39 + 64 : 0), h: c.h };
}

/**
 * The free spans of a row: what is left of [0, W) when each box widened by 2 px on each side is taken out, west to east.
 * @param {Box[]} boxes @param {number} W
 * @returns {[number, number][]}
 */
function freeSpans(boxes, W) {
  /** @type {[number, number][]} */
  const out = [];
  let at = 0;
  for (const box of [...boxes].sort((p, q) => p.x - q.x)) {
    const a = box.x - 2;
    if (a > at) out.push([at, a]);
    at = Math.max(at, box.x + box.w + 2);
  }
  if (at < W) out.push([at, W]);
  return out;
}

/**
 * The geometry of the city's ground for `count` lots: the lot boxes of each row and the decor placed by rule in each row's free spans.
 * @param {'desk' | 'phone'} layout @param {number} count
 * @returns {CityGeo}
 */
export function cityGeo(layout, count) {
  const n = Math.min(count, GROUND_LOTS_MAX);
  const { w: W, h: H } = groundSize(layout, count);
  const T = CITY[layout].streetTop;
  /** @type {Box[]} */
  const north = [];
  /** @type {Box[]} */
  const south = [];
  for (let i = 0; i < n; i++) {
    const lot = lotOf(layout, i, 1);
    (i % 2 === 0 ? north : south).push({ x: lot.x, y: lot.y, w: lot.w, h: lot.h });
  }
  /** @type {CityGeo} */
  const geo = { layout, W, H, T, north, south, trees: [], hedges: [], lamps: [], pines: [], beds: [] };
  for (const [a, b] of freeSpans(north, W)) {
    /** @type {number[]} */
    const slots = [];
    for (let s = a + 4; s + 36 <= b - 4; s += 48) slots.push(s);
    /** @type {number | null} */
    let lampSlot = null;
    if (slots.length >= 2) {
      const mid = (a + b) / 2;
      lampSlot = slots.reduce((best, s) => (Math.abs(s + 18 - mid) < Math.abs(best + 18 - mid) ? s : best), slots[0]);
      geo.lamps.push({ x: lampSlot + 13, y: T - 22 });
    } else if (slots.length === 1) {
      if (slots[0] + 48 <= b - 2) geo.lamps.push({ x: slots[0] + 38, y: T - 22 });
    } else if (b - a >= 14) {
      geo.lamps.push({ x: Math.floor((a + b) / 2) - 5, y: T - 22 });
    }
    const treeSlots = slots.filter((s) => s !== lampSlot);
    treeSlots.forEach((s, k) => {
      const first = k === 0 && a > 0;
      const last = k === treeSlots.length - 1 && b < W;
      geo.trees.push({ x: s, y: T - 52, nearest: first || last });
      geo.hedges.push({ x: s + 1, y: T - 16 });
    });
  }
  for (const [a, b] of freeSpans(south, W)) {
    for (let s = a + 4; s + 28 <= b - 4; s += 48) {
      geo.pines.push({ x: s, y: T + 114 });
      geo.beds.push({ x: s - 1, y: T + 164 });
    }
  }
  return geo;
}

/**
 * The city's ground: lawn, street and what stands on them, dressed by the calendar row's outside art (only the hooks that need no building geometry) and by
 * the city dress. The hooks `ground`, `afterHedges`, `patio`, `sign`, `afterLamps` and `last` of the art take the building outside's geometry, and are never called.
 * @param {'desk' | 'phone'} layout @param {number} count
 * @param {OutsideArt} art @param {CityDress | null} cityDress
 * @returns {PixelBuf}
 */
export function paintGround(layout, count, art, cityDress) {
  const { w: W, h: H } = groundSize(layout, count);
  const geo = cityGeo(layout, count);
  const T = geo.T;
  return make(W, H, (b) => {
    O.paintLawn(b, 0, 0, W, H, /** @type {any} */ (art.lawn || 'plain'));
    if (art.leavesUnderTrees) for (const t of geo.trees) O.scatter(b, t.x - 6, t.y + 30, 48, 22, 'leaves', 3);
    pavement(b, 0, T, W, STREET.pave, T + 15);
    for (let yy = T + 16; yy < T + 96; yy++) for (let xx = 0; xx < W; xx++) b.set(xx, yy, grain(xx, yy, 9) < 0.06 ? '#5a5e68' : '#4a4e58');
    for (let xx = 8; xx < W; xx += 32) b.rect(xx, T + 55, 16, 2, '#e9e4d6');
    pavement(b, 0, T + 96, W, STREET.pave, T + 96);
    if (art.snowBanks) {
      for (let x = 0; x < W; x += 96) {
        b.draw(O.snowBank(), x, T - 16);
        b.draw(O.snowBank(), x, T + 108);
      }
    }
    if (cityDress && cityDress.ground) cityDress.ground(b, geo);
    for (const bed of geo.beds) b.draw(flowerBed(Boolean(art.autumnBeds)), bed.x, bed.y);
    geo.trees.forEach((t, i) => {
      const word = art.tree ? art.tree(i, t, t.nearest) : 'plain';
      b.draw(word === 'plain' ? roundTree() : O.treeIn(/** @type {any} */ (word)), t.x, t.y);
    });
    geo.hedges.forEach((at, i) => {
      b.draw((art.hedge && art.hedge(b, i, at)) || hedge(), at.x, at.y);
    });
    geo.pines.forEach((p, k) => {
      if (k % 2 === 1 && cityDress && cityDress.pineSwap) {
        const piece = cityDress.pineSwap();
        b.draw(piece, p.x + 14 - Math.floor(piece.w / 2), T + 162 - piece.h);
      } else {
        b.draw((art.pine && art.pine()) || pine(), p.x, p.y);
      }
    });
    for (const l of geo.lamps) b.draw((art.lamp && art.lamp()) || lamp(), l.x, l.y);
  });
}
