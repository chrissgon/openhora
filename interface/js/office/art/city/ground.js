// @ts-check
// The city's lots and ground: where each project's building stands (one street west to east, lots alternating north and south of it), and the ground
// the buildings stand on (the lawn, the street with its pavements and dashes, the trees, hedges, lamps, pines and beds), painted once into a PixelBuf with
// the office's own outdoor kit, following the recipe of the building's outside (decor/scenes.js `outsideWith`). New procedural code written for the interface.
import * as O from '../decor/outdoor.js';
import { HEDGE, SHADOW, flowerBed, grain, hedge, lamp, make, pavement, pine, roundTree } from '../decor/kit.js';
import { ramp } from '../core/color.js';
import { hash32, mulberry32 } from '../core/rng.js';
import { facadeHeight } from './facade.js';

/** @typedef {import('../decor/scenes.js').OutsideArt} OutsideArt */
/** @typedef {import('../core/pixbuf.js').PixelBuf} PixelBuf */
/** @typedef {{ x: number, y: number, w: number, h: number }} Box */
/** @typedef {import('./dresses.js').CityDress} CityDress */
/**
 * @typedef {{ layout: 'desk' | 'phone', W: number, H: number, T: number, north: Box[], south: Box[], trees: { x: number, y: number, nearest: boolean, kind: 'round' | 'pine' }[],
 *   hedges: { x: number, y: number }[], lamps: { x: number, y: number }[], pines: { x: number, y: number }[], beds: { x: number, y: number }[],
 *   pieces: { x: number, y: number, kind: 'bush' | 'tuft' | 'rock' }[] }} CityGeo
 */

/**
 * The two layouts, in art px: the scale the art is drawn at, the street's top row, the first lot's centre, the pitch between lots, the ground's least width and
 * its height; `labelHalf` and `labelH` are the building label's half width and height in art px (200 CSS px is 100 art px at scale 2, less than the box's 112, so 58;
 * the phone's 176 CSS px is 88).
 */
export const CITY = Object.freeze({
  desk: Object.freeze({ scale: 2, streetTop: 160, x0: 290, pitch: 120, minW: 1296, h: 540, labelHalf: 58, labelH: 16 }),
  phone: Object.freeze({ scale: 1, streetTop: 320, x0: 92, pitch: 102, minW: 400, h: 920, labelHalf: 88, labelH: 32 }),
});
/** The street: pavement rows T..T+15 (kerb T+15), road T+16..T+95, pavement T+96..T+111 (kerb T+96). */
export const STREET = Object.freeze({ h: 112, pave: 16, road: 80 });
/** A building's width with its shadow in the alley (FACADE.w + FACADE.shadow). */
export const BUILDING_W = 112;
/** The ground covers this many lots at most; a building past the last stands on the plain ground colour. */
export const GROUND_LOTS_MAX = 16;
/** The far lawn is cut in cells of this size; a cell holds a piece with this chance. */
export const LAWN_CELL = 48;
export const LAWN_DENSITY = 0.2;
/** The colours of the far lawn's flower tufts, in turn. */
export const TUFT_COLOURS = Object.freeze(['#f4f2ee', '#f2c14e', '#f07ab8', '#c9a0ef']);

/**
 * Lot `i` of the city: even lots north of the street (a front), odd lots south (a back); its box in art px.
 * @param {'desk' | 'phone'} layout @param {number} i @param {number} floors
 */
export function lotOf(layout, i, floors) {
  const c = CITY[layout];
  const side = i % 2 === 0 ? 'front' : 'back';
  const h = facadeHeight(floors);
  const cx = c.x0 + i * c.pitch;
  return { i, side, x: cx - 54, y: side === 'front' ? c.streetTop - h : c.streetTop + STREET.h, w: BUILDING_W, h };
}

/** The ground's size in art px for `count` lots (at most GROUND_LOTS_MAX are covered). @param {'desk' | 'phone'} layout @param {number} count */
export function groundSize(layout, count) {
  const c = CITY[layout];
  const n = Math.min(count, GROUND_LOTS_MAX);
  const end = n ? c.x0 + (n - 1) * c.pitch + 58 + c.pitch : 0;
  return { w: Math.max(c.minW, end), h: c.h };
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
  const geo = { layout, W, H, T, north, south, trees: [], hedges: [], lamps: [], pines: [], beds: [], pieces: [] };
  // a tree on each side of every front building, the kinds alternating round, pine; one lamp in each gap that has room
  north.forEach((B, j) => {
    for (const x of [B.x - 38, B.x + 114]) {
      geo.trees.push({ x, y: T - 52, nearest: true, kind: geo.trees.length % 2 === 0 ? 'round' : 'pine' });
      geo.hedges.push({ x: x + 1, y: T - 16 });
    }
    const next = north[j + 1];
    if (next) {
      const a = B.x + 150;
      const b = next.x - 38;
      if (b - a >= 14) geo.lamps.push({ x: Math.floor((a + b) / 2) - 5, y: T - 22 });
    }
  });
  // a pine on each side of every back building, with a bed below
  for (const B of south) {
    for (const x of [B.x - 30, B.x + 114]) {
      geo.pines.push({ x, y: T + 114 });
      geo.beds.push({ x: x - 1, y: T + 164 });
    }
  }
  geo.pieces = lawnPieces(geo);
  return geo;
}

/** @typedef {{ x: number, y: number, w: number, h: number }} Rect */
/** @param {Rect} a @param {Rect} b */
const overlaps = (a, b) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;

/**
 * The far lawn's few low pieces (bushes, rocks, flower tufts), seeded by the layout: one draw of four numbers per cell, a piece kept only when it fits the
 * ground and clears the labels, the street and every piece of decor.
 * @param {CityGeo} geo
 * @returns {CityGeo['pieces']}
 */
function lawnPieces(geo) {
  const { layout, W, H, T } = geo;
  const c = CITY[layout];
  /** @type {Rect[]} */
  const keep = [];
  const lots = geo.north.length + geo.south.length;
  for (let i = 0; i < lots; i++) {
    const cx = c.x0 + i * c.pitch;
    keep.push(i % 2 === 0 ? { x: cx - c.labelHalf, y: T - 95 - c.labelH, w: 2 * c.labelHalf + 4, h: 95 + c.labelH } : { x: cx - c.labelHalf, y: T + 112 - c.labelH, w: 2 * c.labelHalf + 4, h: 95 + c.labelH });
  }
  keep.push({ x: 0, y: T - 24, w: W, h: 160 });
  for (const t of geo.trees) keep.push({ x: t.x, y: t.y, w: 36, h: 48 });
  for (const e of geo.hedges) keep.push({ x: e.x, y: e.y, w: 34, h: 16 });
  for (const l of geo.lamps) keep.push({ x: l.x, y: l.y, w: 10, h: 36 });
  for (const p of geo.pines) keep.push({ x: p.x - 2, y: p.y, w: 32, h: 52 });
  for (const e of geo.beds) keep.push({ x: e.x, y: e.y, w: 30, h: 14 });
  const rng = mulberry32(hash32('lawn|' + layout));
  /** @type {CityGeo['pieces']} */
  const out = [];
  for (let cy = 0; cy < H; cy += LAWN_CELL) {
    for (let cx = 0; cx < W; cx += LAWN_CELL) {
      const u = rng();
      const kr = rng();
      const dx = rng();
      const dy = rng();
      if (u >= LAWN_DENSITY) continue;
      const kind = kr < 0.45 ? 'bush' : kr < 0.75 ? 'tuft' : 'rock';
      const [w, h] = kind === 'bush' ? [22, 16] : kind === 'tuft' ? [7, 4] : [16, 12];
      const x = cx + Math.floor(dx * 24);
      const y = cy + Math.floor(dy * 32);
      if (x + w > W || y + h > H) continue;
      const box = { x: x - 4, y: y - 4, w: w + 8, h: h + 8 };
      if (keep.some((k) => overlaps(box, k))) continue;
      out.push({ x, y, kind });
    }
  }
  return out;
}

/** A low bush, 22 by 16. */
export function bush() {
  const c = ramp(HEDGE.green, 0.07);
  return make(22, 16, (b) => {
    b.ellipse(11, 8, 9, 6, c.dk);
    b.ellipse(10, 7, 8, 5, c.base);
    b.ellipse(8, 5, 4, 3, c.lt);
    b.set(7, 4, c.hi);
    for (let y = 2; y < 15; y++) for (let x = 2; x < 21; x++) if (b.alpha(x, y) && grain(x, y, 31) < 0.1) b.set(x, y, c.dk);
    b.outline();
    b.shadow(11.5, 14.5, 9, 1.5, SHADOW, 0.2);
  });
}

/** A grey rock, 16 by 12. */
export function rock() {
  const c = ramp('#959da8', 0.07);
  return make(16, 12, (b) => {
    b.ellipse(8, 6, 6, 4, c.dk);
    b.ellipse(7, 5, 5, 3, c.base);
    b.ellipse(6, 4, 2, 1, c.lt);
    b.outline();
    b.shadow(8.5, 10.5, 6, 1.2, SHADOW, 0.2);
  });
}

const TUFT = ['.a...a.', 'gag.gag', '.g.g.g.', '..ggg..'];
/** A tuft of flowers, 7 by 4. @param {string} colour */
export function tuft(colour) {
  return make(7, 4, (b) => b.stamp(TUFT, 0, 0, { g: '#3f8a45', a: colour }));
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
    geo.pieces.forEach((p, k) => {
      if (p.kind === 'bush') b.draw(bush(), p.x, p.y);
      else if (p.kind === 'rock') b.draw(rock(), p.x, p.y);
      else if (art.lawn !== 'snow' && art.lawn !== 'leaves') b.draw(tuft(TUFT_COLOURS[k % 4]), p.x, p.y);
    });
    if (cityDress && cityDress.ground) cityDress.ground(b, geo);
    for (const bed of geo.beds) b.draw(flowerBed(Boolean(art.autumnBeds)), bed.x, bed.y);
    let round = 0;
    for (const t of geo.trees) {
      if (t.kind === 'pine') {
        b.draw((art.pine && art.pine()) || pine(), t.x + 4, t.y);
      } else {
        const word = art.tree ? art.tree(round, t, t.nearest) : 'plain';
        round++;
        b.draw(word === 'plain' ? roundTree() : O.treeIn(/** @type {any} */ (word)), t.x, t.y);
      }
    }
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
