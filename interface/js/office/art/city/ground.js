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
import { cellOps, fountainPicture, pavingOps, planterPicture, plazaOps, RING } from './plaza.js';
import { boxOf, floorMean, paintOps } from './surface.js';
import * as S from './street.js';
import { bench, bush, cafeTable, rock } from './props.js';
import { sizeOf } from '../../city/sizes.js';
import { blocksIn, partsOf } from '../../city/plan.js';
import { blockDecor } from '../../city/compose.js';

/** @typedef {import('../decor/scenes.js').OutsideArt} OutsideArt */
/** @typedef {{ x: number, y: number, w: number, h: number }} Box */
/** @typedef {import('./dresses.js').CityDress} CityDress */
/** @typedef {import('../../city/compose.js').Feature} Feature */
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
      if (p.kind === 'bush') b.draw(bush(k % 4), p.x, p.y);
      else if (p.kind === 'rock') b.draw(rock(k % 4), p.x, p.y);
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
/** @typedef {import('../../city/plan.js').PlanSlice} PlanSlice */
/** @typedef {import('../../city/plan.js').DecorItem} DecorItem */
/** @typedef {import('./surface.js').Op} Op */
/** The painters of the world's ground are given the dress as a calendar id (a string or null, which a Worker job can carry) and resolve its art and its city dress here. */

/** A ground tile is this many world px on a side (tile (tx, ty) covers `[tx * 512, (tx + 1) * 512)` and the same in y). */
export const TILE_PX = 512;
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
    case 'bush': key += `|${seed % 4}`; make1 = () => bush(seed % 4); break;
    case 'rock': key += `|${seed % 4}`; make1 = () => rock(seed % 4); break;
    case 'tuft': key += `|${seed % 4}`; make1 = () => tuft(TUFT_COLOURS[seed % 4]); break;
    case 'parasol': make1 = () => S.umbrella(); break;
    case 'table': key += `|${seed % 3}`; make1 = () => cafeTable(seed % 3); break;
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
 * The operations of the blocks of a slice that meet a window of the world: each block's cell (its streets, sidewalk ring and, for a project block, its lawn inside a
 * low stone wall that is open at the door's path; a park block and the square have no wall) and the plaza lot.
 * @param {PlanSlice | CityPlan} slice @param {WRect} win @param {CityDress | null} city the dress's city decor, for its confetti on the sidewalks
 * @returns {Op[]}
 */
function groundOf(slice, win, city) {
  /** @type {Op[]} */
  const ops = [];
  for (const blk of blocksIn(slice, win)) {
    const { lots, buildings } = partsOf(slice, blk.b);
    /** @type {{ n: [number, number][], s: [number, number][] }} */
    const mouths = { n: [], s: [] };
    for (const f of buildings) mouths.s.push([f.x + BUILDING.doorX, f.x + BUILDING.doorX + BUILDING.doorW]);
    const project = blk.kind === 'project';
    ops.push(...cellOps({ x: blk.x, y: blk.y, w: blk.w, h: blk.h }, { lots: project ? lots.map((l) => ({ x: l.x, y: l.y, w: l.w, h: l.h })) : [], mouths, wall: project, seed: 77 + blk.b.x * 7 + blk.b.y * 13 }));
    for (const lot of lots) if (lot.kind === 'plaza') ops.push(...plazaOps({ x: lot.x, y: lot.y, w: lot.w, h: lot.h }));
    if (city && city.confetti) ops.push(...confettiOps(city.confetti, blk, win));
  }
  return ops;
}

/** The stone edge of a gravel path, and the tint that turns the sidewalk's floor into gravel. */
const PATH_EDGE = '#9a968c';
const GRAVEL = 'rgba(196,150,96,0.14)';
/** A stone curb and its light top (beds, lawns, tree beds). */
const CURB = '#8d8a82';
const CURB_TOP = '#d8d4ca';
const SOIL = '#5b3f2c';
const BED_LEAVES = '#3f7a3c';
/** A lake from its bank inwards: the damp grass, the sand, the shallows and three depths of water. */
const WATER = Object.freeze({ damp: 'rgba(52,92,44,0.45)', sand: '#b9a878', shallow: '#8d8a6a', edge: '#4f93b8', mid: '#3f7fa8', deep: '#34709a', glint: 'rgba(255,255,255,0.5)', ripple: 'rgba(255,255,255,0.28)' });
/** A lily pad, its light side and its flower. */
const LILY = Object.freeze({ pad: '#3d7a40', light: '#5a9c50', flower: '#f28fb0' });
const DECK_EDGE = '#6e4a2b';
const DECK_LIGHT = 'rgba(255,255,255,0.25)';
const MOWN = 'rgba(255,255,255,0.07)';
const MEADOW = 'rgba(206,196,96,0.20)';
/** The colours of a flower bed, by its seed, and of a meadow. */
const BEDS = Object.freeze([['#e8574a', '#f6d04d', '#e8574a'], ['#f08bb0', '#ffffff', '#c65f9a'], ['#9b7be0', '#f2c94c', '#ffffff'], ['#f2a33a', '#e8574a', '#f6e27a']]);
const WILD = Object.freeze([['#ffffff', '#f6d04d', '#ffffff', '#e8574a'], ['#c9a0ef', '#ffffff', '#f6d04d'], ['#f28fb0', '#ffffff', '#f6d04d', '#9b7be0']]);

/** @typedef {import('./surface.js').Ellipse} Ellipse */

/**
 * Ellipses with `n` px added to their radii.
 * @param {readonly Ellipse[]} parts @param {number} n
 * @returns {Ellipse[]}
 */
const grown = (parts, n) => parts.map(([x, y, a, b]) => [x, y, a + n, b + n]);

/**
 * A rect operation.
 * @param {number} x @param {number} y @param {number} w @param {number} h @param {string} c
 * @returns {Op}
 */
const R = (x, y, w, h, c) => ({ t: 'rect', x, y, w, h, c });

/**
 * A lake: its banks and depths, an island, and on the water the glints and lily pads its seed draws.
 * @param {Extract<Feature, { f: 'pond' }>} f
 * @returns {Op[]}
 */
function pondOps(f) {
  /** @type {Op[]} */
  const ops = [
    { t: 'blob', parts: grown(f.parts, 6), c: WATER.damp }, { t: 'blob', parts: grown(f.parts, 3), c: WATER.sand }, { t: 'blob', parts: f.parts, c: WATER.shallow },
    { t: 'blob', parts: grown(f.parts, -2), c: WATER.edge }, { t: 'blob', parts: grown(f.parts, -9), c: WATER.mid }, { t: 'blob', parts: grown(f.parts, -24), c: WATER.deep },
  ];
  if (f.island.length) ops.push({ t: 'blob', parts: grown(f.island, 4), c: WATER.edge }, { t: 'blob', parts: grown(f.island, 1), c: WATER.sand }, { t: 'blob', parts: f.island, kind: 'grass', seed: 11, desat: 0.16 });
  const rng = mulberry32(f.seed);
  /** A point of open water, `m` px inside a part and outside the island. @param {number} x @param {number} y @param {number} m */
  const inWater = (x, y, m) => f.parts.some(([cx, cy, a, b]) => a > m && b > m && ((x - cx) / (a - m)) ** 2 + ((y - cy) / (b - m)) ** 2 < 1) && !f.island.some(([cx, cy, a, b]) => ((x - cx) / (a + m)) ** 2 + ((y - cy) / (b + m)) ** 2 < 1);
  /** @param {number} m @returns {[number, number] | null} */
  const pick = (m) => {
    for (let i = 0; i < 12; i++) {
      const p = f.parts[Math.floor(rng() * f.parts.length)];
      const x = Math.round(p[0] + (rng() * 2 - 1) * p[2]);
      const y = Math.round(p[1] + (rng() * 2 - 1) * p[3]);
      if (inWater(x, y, m)) return [x, y];
    }
    return null;
  };
  const area = f.parts.reduce((s, p) => s + p[2] * p[3], 0);
  for (let i = 0; i < Math.min(26, 6 + area / 5000); i++) {
    const p = pick(16);
    if (!p) continue;
    const w = 5 + Math.floor(rng() * 10);
    ops.push(R(p[0], p[1], w, 1, WATER.glint), R(p[0] + 3, p[1] + 2, Math.max(3, w - 5), 1, WATER.ripple));
  }
  for (let i = 0; i < Math.min(9, 3 + area / 12000); i++) {
    const p = pick(12);
    if (!p) continue;
    for (let k = 0; k < 2 + Math.floor(rng() * 3); k++) {
      const x = p[0] + Math.floor(rng() * 18) - 9;
      const y = p[1] + Math.floor(rng() * 8) - 4;
      if (!inWater(x, y, 8)) continue;
      ops.push({ t: 'blob', parts: [[x, y, 4.5, 2.6]], c: LILY.pad }, { t: 'blob', parts: [[x - 0.5, y - 0.6, 3.6, 1.9]], c: LILY.light });
      if (k === 0) ops.push(R(x - 1, y - 2, 2, 2, LILY.flower));
    }
  }
  return ops;
}

/**
 * The operations of one ground feature of a block (CITY-LOOK 5.3), plain data: a building's shadow, the gravel paths with their round plazas, a lake's walk and
 * water, decks, flower beds, the square's paving, lawns and tree beds, mown stripes and meadows. A feature this function does not know draws nothing.
 * @param {Feature} f
 * @returns {Op[]}
 */
export function featureOps(f) {
  switch (f.f) {
    case 'shadow':
      return [R(f.x, f.y, f.w, f.h, `rgba(28,36,52,${f.a ?? 0.22})`)];
    case 'paths': {
      // one feature for all the paths of a lot: every rim first, then every floor, so a crossing shows no line
      /** @type {Op[]} */
      const ops = [];
      for (const [x, y, w, h] of f.rects) ops.push(R(x - 1, y - 1, w + 2, h + 2, PATH_EDGE));
      if (f.rounds.length) ops.push({ t: 'blob', parts: grown(f.rounds, 1.5), c: PATH_EDGE });
      for (const [x, y, w, h] of f.rects) ops.push({ t: 'floor', kind: 'sidewalk', x, y, w, h, seed: 12 + (f.seed % 3) }, R(x, y, w, h, GRAVEL));
      if (f.rounds.length) ops.push({ t: 'blob', parts: f.rounds, kind: 'sidewalk', seed: 23 }, { t: 'blob', parts: f.rounds, c: GRAVEL });
      return ops;
    }
    case 'walk':
      // it paints its own verge over the paths, so a path that runs to the lake ends at the walk
      return [
        { t: 'blob', parts: grown(f.outer, 1.5), cut: grown(f.inner, -1.5), c: PATH_EDGE },
        { t: 'blob', parts: f.outer, cut: f.inner, kind: 'sidewalk', seed: 12 + (f.seed % 3) }, { t: 'blob', parts: f.outer, cut: f.inner, c: GRAVEL },
        { t: 'blob', parts: f.inner, kind: 'grass', seed: 11, desat: 0.16 },
      ];
    case 'pond':
      return pondOps(f);
    case 'bed':
      return [
        R(f.x - 2, f.y - 2, f.w + 4, f.h + 4, CURB), R(f.x - 2, f.y - 2, f.w + 4, 1, CURB_TOP), R(f.x, f.y, f.w, f.h, SOIL), R(f.x + 1, f.y + 1, f.w - 2, f.h - 2, BED_LEAVES),
        { t: 'dots', x: f.x + 2, y: f.y + 1, w: f.w - 4, h: f.h - 2, step: 5, p: 88, rows: 1, seed: f.seed, palette: BEDS[f.seed % BEDS.length] },
      ];
    case 'deck':
      return [R(f.x - 2, f.y - 2, f.w + 4, f.h + 5, DECK_EDGE), { t: 'floor', kind: 'wood', x: f.x, y: f.y, w: f.w, h: f.h, seed: 8 + (f.seed % 3) }, R(f.x, f.y, f.w, 1, DECK_LIGHT)];
    case 'paving':
      return pavingOps(f);
    case 'lawn':
      return [R(f.x - 2, f.y - 2, f.w + 4, f.h + 4, CURB), R(f.x - 2, f.y - 2, f.w + 4, 1, CURB_TOP), { t: 'floor', kind: 'grass', x: f.x, y: f.y, w: f.w, h: f.h, seed: 31, desat: 0.16 }];
    case 'treebed':
      return [R(f.x, f.y, f.w, f.h, CURB), R(f.x, f.y, f.w, 1, CURB_TOP), { t: 'floor', kind: 'grass', x: f.x + 2, y: f.y + 2, w: f.w - 4, h: f.h - 4, seed: 31, desat: 0.16 }];
    case 'stripes': {
      /** @type {Op[]} */
      const ops = [];
      for (let x = 0; x < f.w; x += 64) ops.push(R(f.x + x, f.y, Math.min(32, f.w - x), f.h, MOWN));
      return ops;
    }
    case 'meadow': {
      const [x0, y0, x1, y1] = boxOf(f.parts);
      return [{ t: 'blob', parts: f.parts, c: MEADOW }, { t: 'dots', parts: grown(f.parts, -3), x: x0, y: y0, w: x1 - x0, h: y1 - y0, step: 8, p: 60, seed: f.seed, palette: WILD[f.seed % WILD.length] }];
    }
    default:
      return [];
  }
}

/**
 * The features and the items of the blocks of a slice that meet a window, for a dress: each block's `blockDecor` (memoised by the composer), the features as operations
 * and the items in one list.
 * @param {PlanSlice | CityPlan} slice @param {WRect} win @param {string | null} dress
 * @returns {{ ops: Op[], items: DecorItem[] }}
 */
function decorOfWindow(slice, win, dress) {
  /** @type {Op[]} */
  const ops = [];
  /** @type {DecorItem[]} */
  const items = [];
  for (const blk of blocksIn(slice, win)) {
    const made = blockDecor(slice, blk.b, dress);
    for (const f of made.features) ops.push(...featureOps(f));
    for (const it of made.items) items.push(it);
  }
  return { ops, items };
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
 * A ground tile at 1:1: the lawn, the cell of every block that meets the tile (streets, sidewalk ring, and a project block's walled lawn), the plaza, the features of
 * those blocks and every decor item whose picture meets the tile, by foot y over all the blocks met. It never paints a facade. Pure: no clock, no random.
 * @param {{ tx: number, ty: number, slice: PlanSlice | CityPlan, dress?: string | null }} spec
 * @returns {PixelBuf} 512 by 512
 */
export function paintGroundTile({ tx, ty, slice, dress = null }) {
  const art = artOfId(dress);
  const city = dressOfId(dress).city;
  const win = { x: tx * TILE_PX, y: ty * TILE_PX, w: TILE_PX, h: TILE_PX };
  const b = new PixelBuf(TILE_PX, TILE_PX);
  b.ox = -win.x;
  b.oy = -win.y;
  O.paintLawn(b, win.x, win.y, win.w, win.h, lawnOf(art));
  b.ox = 0;
  b.oy = 0;
  const { ops: features, items } = decorOfWindow(slice, win, dress);
  paintOps(b, [...groundOf(slice, win, city), ...features], { x: win.x, y: win.y, s: 1 });
  /** @type {Map<string, PixelBuf>} */
  const cache = new Map();
  for (const { it, row } of decorIn(items, win)) {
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
 * A low tile: the ground of the world window `rect` (world px) at mip `m` (1/4 in the world; any mip for a board), `ceil(w * m)` by `ceil(h * m)`, painted straight from the
 * slice (never from 1:1 tiles). The lawn, the roads, the sidewalks and the walls are their flat colours (thin lines weighed by the part of a pixel they cover); the plaza's
 * paving and the fountain are their 1:1 picture halved down to `m`; every decor sprite is its own mip, its foot rounded to the mip's pixel. It never paints a facade.
 * @param {PlanSlice | CityPlan} slice @param {string | null} dress a calendar id @param {number} m @param {WRect} rect
 * @returns {PixelBuf}
 */
export function paintCityLow(slice, dress, m, rect) {
  const art = artOfId(dress);
  const city = dressOfId(dress).city;
  const w = Math.ceil(rect.w * m);
  const h = Math.ceil(rect.h * m);
  const b = new PixelBuf(w, h);
  const view = { x: rect.x, y: rect.y, s: m };
  paintOps(b, [{ t: 'rect', x: rect.x, y: rect.y, w: rect.w, h: rect.h, c: lawnMean(art) }], view);
  const { ops: features, items } = decorOfWindow(slice, rect, dress);
  paintOps(b, [...groundOf(slice, rect, city), ...features], view);
  /** @type {Map<string, PixelBuf>} */
  const cache = new Map();
  /** @type {Map<PixelBuf, PixelBuf>} */
  const mips = new Map();
  for (const { it, row } of decorIn(items, rect)) {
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
