// @ts-check
// The city's lots and ground: where each project's building stands (one street west to east, lots alternating north and south of it), and the ground
// the buildings stand on (the lawn, the street with its pavements and dashes, the trees, hedges, lamps, pines and beds), painted once into a PixelBuf with
// the office's own outdoor kit, following the recipe of the building's outside (decor/scenes.js `outsideWith`). New procedural code written for the interface.
import * as O from '../decor/outdoor.js';
import { HEDGE, SHADOW, entranceSign, flowerBed, grain, hedge, lamp, make, pavement, pine, roundTree } from '../decor/kit.js';
import { ramp } from '../core/color.js';
import { hash32, mulberry32 } from '../core/rng.js';
import { PixelBuf } from '../core/pixbuf.js';
import { BUILDING, facadeHeight } from './facade.js';
import { dressOfId } from './dresses.js';
import { spriteMip } from './mip.js';
import { cellOps, fountainPicture, gardenPicture, planterPicture, plazaOps, RING, STREET_W } from './plaza.js';
import { floorMean, paintOps } from './surface.js';
import * as S from './street.js';
import { bench, parasol } from './props.js';
import { sizeOf } from '../../city/sizes.js';
import { CELL, LOT, cellGate, cellKind, cellSeed } from '../../city/plan.js';

/** @typedef {import('../decor/scenes.js').OutsideArt} OutsideArt */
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

// ------------------------------------------------------------------ the world's ground (CITY-WORLD, 3.7)

/** @typedef {import('../../city/plan.js').CityPlan} CityPlan */
/** @typedef {import('../../city/plan.js').DecorItem} DecorItem */
/** @typedef {import('./surface.js').Op} Op */
/** The painters of the world's ground are given the dress as a calendar id (a string or null, which a Worker job can carry) and resolve its art and its city dress here. */

/** A ground tile is this many world px on a side (tile (tx, ty) covers `[tx * 512, (tx + 1) * 512)` and the same in y). */
export const TILE_PX = 512;
/** A garden cell's gate, in the cell: the opening is the cell's door tiles 6 and 7. */
const GATE = Object.freeze({ dx: 96, w: 32 });
/** The cell of a sidewalk's world grid the dress's confetti is seeded by, in px. */
const CONFETTI_CELL = 16;

/** The outside art of a dress id, or null. @param {string | null | undefined} id @returns {OutsideArt | null} */
const artOfId = (id) => {
  const art = dressOfId(id).art;
  return (art && art.outside) || null;
};

/**
 * The word of the dress that the ground's pieces take (their crown, needles and hedge colours), from the outside art.
 * @param {OutsideArt | null} art
 * @returns {'plain' | 'snow' | 'autumn' | 'halloween' | 'spring'}
 */
function wordOf(art) {
  if (!art) return 'plain';
  if (art.snowBanks) return 'snow';
  if (art.leavesUnderTrees) return 'autumn';
  if (art.last) return 'halloween';
  if (art.lawn === 'flowers') return 'spring';
  return 'plain';
}

/** The lawn's dress word for `O.paintLawn`. @param {OutsideArt | null} art @returns {'plain' | 'snow' | 'flowers' | 'summer' | 'leaves'} */
const lawnOf = (art) => /** @type {any} */ ((art && art.lawn) || 'plain');

const CROWNS = /** @type {const} */ (['orange', 'red', 'ochre', 'brown']);
const AUTUMN_HEDGES = /** @type {const} */ (['olive', 'rust', 'ochre', 'olive']);

/**
 * The picture of one decor item at mip 1, drawn to its row of `sizes.js` (an item whose kind or variant has no row has no picture: null). A kit piece the table keeps
 * (the bed, the sign, the bush, the rock, the tuft, the dress's items) is the kit's own, and so are the street pieces (the lamp, the tree, the pine, the hedge, with
 * their dressed variants, at the kit's sizes); the bench and the parasol are `props.js`'s, the entrance path and the patio `street.js`'s. The same piece is made
 * once for a `cache` that the caller owns for one painting.
 * @param {string} kind @param {string | null} variant @param {OutsideArt | null} art @param {number} seed @param {Map<string, PixelBuf>} [cache]
 * @returns {PixelBuf | null}
 */
export function decorPiece(kind, variant, art, seed, cache) {
  if (!sizeOf(kind, variant)) return null;
  const word = wordOf(art);
  /** @type {string} */
  let key = `${kind}|${variant}`;
  /** @type {() => PixelBuf} */
  let make1;
  switch (kind) {
    case 'lamp': make1 = () => (variant === 'christmas' ? O.christmasLamp() : variant === 'halloween' ? O.halloweenLamp() : lamp()); break;
    case 'tree': {
      const tw = word === 'snow' ? (seed % 3 === 0 ? 'lights' : 'snow') : word === 'autumn' ? CROWNS[seed % 4] : word === 'halloween' ? (seed % 5 === 2 ? 'cobweb' : 'plain') : word === 'spring' ? 'blossoms' : 'plain';
      key += `|${tw}`;
      make1 = () => O.treeIn(tw);
      break;
    }
    case 'pine': {
      const pw = word === 'snow' ? 'snow' : word === 'autumn' ? 'olive' : 'plain';
      key += `|${pw}`;
      make1 = () => (pw === 'plain' ? pine() : O.pineIn(pw));
      break;
    }
    case 'hedge': {
      const hw = word === 'snow' ? 'snow' : word === 'autumn' ? AUTUMN_HEDGES[seed % 4] : word === 'halloween' && seed % 3 === 0 ? 'cobweb' : 'plain';
      key += `|${hw}`;
      make1 = () => (hw === 'plain' ? hedge() : O.hedgeIn(hw));
      break;
    }
    case 'bench': make1 = () => bench(); break;
    case 'flowers': make1 = () => flowerBed(Boolean(art && art.autumnBeds)); break;
    case 'sign': make1 = () => (variant === 'christmas' ? O.signWithWreath() : entranceSign()); break;
    case 'bush': make1 = () => bush(); break;
    case 'rock': make1 = () => rock(); break;
    case 'tuft': key += `|${seed % 4}`; make1 = () => tuft(TUFT_COLOURS[seed % 4]); break;
    case 'parasol': key += `|${seed % 3}`; make1 = () => parasol(seed % 3); break;
    case 'planter': key += `|${seed % 5}`; make1 = () => planterPicture(seed % 5); break;
    case 'fountain': make1 = () => fountainPicture(); break;
    case 'snowman': make1 = () => O.snowman(); break;
    case 'pumpkin': make1 = () => O.pumpkin(); break;
    case 'tombstone': key += `|${seed % 2}`; make1 = () => O.tombstone(seed % 2 ? 'cross' : 'rounded'); break;
    case 'snowBank': make1 = () => O.snowBank(); break;
    case 'path': make1 = () => S.path(); break;
    case 'patio': make1 = () => S.patio(); break;
    case 'lantern': make1 = () => O.pathLantern(); break;
    case 'sunflower': make1 = () => O.sunflower(); break;
    case 'bonfire': make1 = () => O.bonfire(0); break;
    case 'towel': make1 = () => O.beachTowel(); break;
    case 'patioLine': make1 = () => O.patioLine(252); break;
    default: return null;
  }
  const kept = cache && cache.get(key);
  if (kept) return kept;
  const made = make1();
  if (cache) cache.set(key, made);
  return made;
}

/** @typedef {{ x: number, y: number, w: number, h: number }} WRect */
/** @param {WRect} a @param {WRect} b */
const meets = (a, b) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;

/**
 * The confetti of a dress on the sidewalk ring of a block: one op for each 16 px world cell of the ring that holds a piece, chosen by the dress's own function of the
 * cell (so the tiles and the mips agree across their seams), and only the cells that meet the window.
 * @param {NonNullable<CityDress['confetti']>} pick @param {{ x: number, y: number, w: number, h: number }} blk @param {WRect} win
 * @returns {Op[]}
 */
function confettiOps(pick, blk, win) {
  /** @type {Op[]} */
  const ops = [];
  const C = CONFETTI_CELL;
  const x0 = Math.max(blk.x - RING, win.x);
  const y0 = Math.max(blk.y - RING, win.y);
  const x1 = Math.min(blk.x + blk.w + RING, win.x + win.w);
  const y1 = Math.min(blk.y + blk.h + RING, win.y + win.h);
  for (let cy = Math.floor(y0 / C); cy * C < y1; cy++) {
    for (let cx = Math.floor(x0 / C); cx * C < x1; cx++) {
      const inside = cx * C >= blk.x && (cx + 1) * C <= blk.x + blk.w && cy * C >= blk.y && (cy + 1) * C <= blk.y + blk.h;
      if (inside || cx * C < blk.x - RING || (cx + 1) * C > blk.x + blk.w + RING || cy * C < blk.y - RING || (cy + 1) * C > blk.y + blk.h + RING) continue;
      const p = pick(cx, cy);
      if (p) ops.push({ t: 'rect', x: cx * C + p.dx, y: cy * C + p.dy, w: 2, h: 2, c: p.c });
    }
  }
  return ops;
}

/**
 * The operations and the garden cells of the plan that meet a window of the world: each block's cell (its streets, sidewalk ring and walled lawn with the gates), the
 * plaza lot, and the garden cells' positions, kinds, gates and seeds.
 * @param {CityPlan} plan @param {WRect} win @param {CityDress | null} city the dress's city decor, for its confetti on the sidewalks
 * @returns {{ ops: Op[], gardens: { x: number, y: number, kind: import('./plaza.js').GardenKind, gate: import('./plaza.js').Gate, seed: number }[] }}
 */
function groundOf(plan, win, city) {
  /** @type {Op[]} */
  const ops = [];
  /** @type {{ x: number, y: number, kind: import('./plaza.js').GardenKind, gate: import('./plaza.js').Gate, seed: number }[]} */
  const gardens = [];
  for (const blk of plan.blocks) {
    const cell = { x: blk.x - RING, y: blk.y - RING, w: blk.w + 2 * RING + STREET_W, h: blk.h + 2 * RING + STREET_W };
    if (!meets(cell, win)) continue;
    const lots = plan.lots.filter((l) => l.b.x === blk.b.x && l.b.y === blk.b.y);
    /** @type {{ n: [number, number][], s: [number, number][] }} */
    const gaps = { n: [], s: [] };
    for (const f of plan.buildings) if (f.b.x === blk.b.x && f.b.y === blk.b.y) gaps.s.push([f.x + BUILDING.doorX, f.x + BUILDING.doorX + BUILDING.doorW]);
    for (const lot of lots) {
      if (!lot.garden) continue;
      for (let c = 0; c < CELL.cols * CELL.rows; c++) {
        const gate = cellGate(c);
        const x = lot.x + (c % CELL.cols) * CELL.w;
        const y = lot.y + Math.floor(c / CELL.cols) * CELL.h;
        if (gate) (gate === 'n' ? gaps.n : gaps.s).push([x + GATE.dx, x + GATE.dx + GATE.w]);
        gardens.push({ x, y, kind: /** @type {import('./plaza.js').GardenKind} */ (cellKind(lot.seed, c)), gate: gate === 'n' ? 'north' : gate === 's' ? 'south' : false, seed: cellSeed(lot.seed, c) });
      }
    }
    ops.push(...cellOps({ x: blk.x, y: blk.y, w: blk.w, h: blk.h }, { lots: lots.map((l) => ({ x: l.x, y: l.y, w: LOT.w, h: LOT.h })), gaps, seed: 77 + blk.b.x * 7 + blk.b.y * 13 }));
    for (const lot of lots) if (lot.plaza) ops.push(...plazaOps({ x: lot.x, y: lot.y, w: LOT.w, h: LOT.h }));
    if (city && city.confetti) ops.push(...confettiOps(city.confetti, blk, win));
  }
  return { ops, gardens: gardens.filter((g) => meets({ x: g.x, y: g.y, w: CELL.w, h: CELL.h }, win)) };
}

/**
 * The decor items whose picture meets a window, by foot y (then x, then their order in the list); the ground pieces (the entrance path and the patio) come first, so
 * what stands on them is drawn over them.
 * @param {readonly DecorItem[]} decor @param {WRect} win @param {(kind: string, variant: string | null) => boolean} [keep]
 */
function decorIn(decor, win, keep) {
  const hits = [];
  for (let i = 0; i < decor.length; i++) {
    const it = decor[i];
    const row = sizeOf(it.kind, it.variant);
    if (!row || (keep && !keep(it.kind, it.variant))) continue;
    if (meets({ x: it.x - row.ax, y: it.y - row.ay, w: row.w, h: row.h }, win)) hits.push({ it, row, i });
  }
  const flat = (/** @type {string} */ kind) => (kind === 'path' || kind === 'patio' ? 0 : 1);
  return hits.sort((a, b) => flat(a.it.kind) - flat(b.it.kind) || a.it.y - b.it.y || a.it.x - b.it.x || a.i - b.i);
}

/** The mean colour of each lawn word, kept (a deterministic string, no buffer). @type {Map<string, string>} */
const lawnMeans = new Map();

/**
 * The mean colour of the lawn in a dress, for the low mips.
 * @param {OutsideArt | null} art
 * @returns {string}
 */
function lawnMean(art) {
  const word = lawnOf(art);
  const kept = lawnMeans.get(word);
  if (kept) return kept;
  const probe = new PixelBuf(512, 512);
  O.paintLawn(probe, 0, 0, 512, 512, word);
  let r = 0;
  let g = 0;
  let b = 0;
  for (let i = 0; i < probe.data.length; i += 4) {
    r += probe.data[i];
    g += probe.data[i + 1];
    b += probe.data[i + 2];
  }
  const n = probe.data.length / 4;
  const mean = `rgba(${Math.round(r / n)},${Math.round(g / n)},${Math.round(b / n)},1)`;
  lawnMeans.set(word, mean);
  return mean;
}

/**
 * A ground tile at 1:1: the lawn, the cells of every block that meets the tile (streets, sidewalk ring, walled lawn), the plaza, the garden cells (each with its own
 * kind, seed and gate), and every decor item whose picture meets the tile, by foot y. It never paints a facade. Pure: no clock, no random.
 * @param {{ tx: number, ty: number, plan: CityPlan, decor: readonly DecorItem[], dress?: string | null }} spec
 * @returns {PixelBuf} 512 by 512
 */
export function paintGroundTile({ tx, ty, plan, decor, dress = null }) {
  const art = artOfId(dress);
  const city = dressOfId(dress).city;
  const win = { x: tx * TILE_PX, y: ty * TILE_PX, w: TILE_PX, h: TILE_PX };
  const b = new PixelBuf(TILE_PX, TILE_PX);
  b.ox = -win.x;
  b.oy = -win.y;
  O.paintLawn(b, win.x, win.y, win.w, win.h, lawnOf(art));
  b.ox = 0;
  b.oy = 0;
  const { ops, gardens } = groundOf(plan, win, city);
  paintOps(b, ops, { x: win.x, y: win.y, s: 1 });
  for (const g of gardens) b.draw(gardenPicture(g.kind, g.gate, g.seed), g.x - win.x, g.y - win.y);
  /** @type {Map<string, PixelBuf>} */
  const cache = new Map();
  for (const { it, row } of decorIn(decor, win)) {
    const piece = decorPiece(it.kind, it.variant, art, it.seed, cache);
    if (piece) b.draw(piece, it.x - row.ax - win.x, it.y - row.ay - win.y);
  }
  return b;
}

/**
 * The flat lawn colour of a dress, as a CSS colour: what a screen shows under a ground tile that is not painted yet (CITY-WORLD, 8.3).
 * @param {string | null} dress a calendar id
 * @returns {string}
 */
export function lawnColourOf(dress) {
  return lawnMean(artOfId(dress));
}

/**
 * A low tile: the ground of the world window `rect` (world px) at mip `m` (1/2, 1/4, 1/8 or 1/16), `ceil(w · m)` by `ceil(h · m)`, painted straight from the plan
 * (never from 1:1 tiles). The lawn, the roads, the sidewalks and the walls are their flat colours (thin lines weighed by the part of a pixel they cover); each garden
 * cell, the plaza's paving and the fountain are their 1:1 picture halved down to `m`; every decor sprite is its own mip, its foot rounded to the mip's pixel. The
 * It never paints a facade.
 * @param {CityPlan} plan @param {readonly DecorItem[]} decor @param {string | null} dress a calendar id @param {number} m @param {WRect} rect
 * @returns {PixelBuf}
 */
export function paintCityLow(plan, decor, dress, m, rect) {
  const art = artOfId(dress);
  const city = dressOfId(dress).city;
  const w = Math.ceil(rect.w * m);
  const h = Math.ceil(rect.h * m);
  const b = new PixelBuf(w, h);
  const view = { x: rect.x, y: rect.y, s: m };
  paintOps(b, [{ t: 'rect', x: rect.x, y: rect.y, w: rect.w, h: rect.h, c: lawnMean(art) }], view);
  const { ops, gardens } = groundOf(plan, rect, city);
  paintOps(b, ops, view);
  for (const g of gardens) b.draw(spriteMip(gardenPicture(g.kind, g.gate, g.seed), m), Math.round((g.x - rect.x) * m), Math.round((g.y - rect.y) * m));
  /** @type {Map<string, PixelBuf>} */
  const cache = new Map();
  /** @type {Map<PixelBuf, PixelBuf>} */
  const mips = new Map();
  for (const { it, row } of decorIn(decor, rect)) {
    const full = decorPiece(it.kind, it.variant, art, it.seed, cache);
    if (!full) continue;
    let piece = mips.get(full);
    if (!piece) {
      piece = spriteMip(full, m);
      mips.set(full, piece);
    }
    b.draw(piece, Math.round((it.x - row.ax - rect.x) * m), Math.round((it.y - row.ay - rect.y) * m));
  }
  return b;
}
