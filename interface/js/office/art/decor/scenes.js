// @ts-check
// The two composed pictures of the world's dress (wireframe canvas UB-22 to UB-31): the sample room (192 by 160), plain and dressed for each date, and the
// outside of the building (1344 by 584: the lower row of rooms, the patio, the hedges, the street and the lawn below), dressed for each date. New procedural
// code written for the interface in the style of Habblaud's art (see kit.js). The furniture, the seats, the plant and the walk path are one fixed list;
// a date only adds overlays, props on free floor and costume-free decor, so every dressed picture keeps them where they are (REQ-62). The building's
// inside is a plain stand-in drawn the same for every date: the real building is the world's, not this block's.

import { ramp, shade } from '../core/color.js';
import { PixelBuf } from '../core/pixbuf.js';
import { SHADOW, entranceSign, flowerBed, grain, hedge, lamp, make, monstera, patioUmbrella, pavement, pine, roundTree, wall } from './kit.js';
import * as S from './seasons.js';
import * as O from './outdoor.js';
import { DRESSES } from './dresses.js';

/** The dates a world is dressed for: the four holidays and the four seasons. */
export const DATES = /** @type {const} */ (['christmas', 'halloween', 'carnival', 'june', 'spring', 'summer', 'autumn', 'winter']);
/** @typedef {typeof DATES[number]} DressDate */
/** @typedef {{x: number, y: number, w: number, h: number}} Box */

/**
 * The art of one dress: every hook is optional; a missing hook draws the plain picture's layer. The dress's own module (decor/dresses.js, or one of the
 * calendar's festivity modules in js/office/dress/) holds them; `outsideWith` and `sampleRoomWith` call them in the drawing order below.
 * @typedef {{
 *   lawn?: 'snow' | 'flowers' | 'summer' | 'leaves' | 'plain',
 *   leavesUnderTrees?: boolean,
 *   ground?: (b: PixelBuf, geo: OutsideGeo) => void,
 *   autumnBeds?: boolean,
 *   hedge?: (b: PixelBuf, i: number, at: {x: number, y: number}) => PixelBuf | null,
 *   afterHedges?: (b: PixelBuf, geo: OutsideGeo) => void,
 *   tree?: (i: number, t: {x: number, y: number}, nearest: boolean) => string,
 *   pine?: () => PixelBuf | null,
 *   snowBanks?: boolean,
 *   sign?: () => PixelBuf | null,
 *   patio?: (b: PixelBuf, geo: OutsideGeo) => void,
 *   lamp?: () => PixelBuf | null,
 *   afterLamps?: (b: PixelBuf, geo: OutsideGeo) => void,
 *   last?: (b: PixelBuf, geo: OutsideGeo) => void,
 * }} OutsideArt
 *   lawn: O.paintLawn's kind; ground: after the building, before the beds (confetti, leaves, towel, bonfire); hedge: draws what goes before a hedge and returns
 *   the hedge (null: plain); tree: O.treeIn's word, or 'plain'; patio: after the umbrellas; afterLamps: lamp pairs, snowmen; last: over everything.
 * @typedef {{ W: number, H: number, BUILDING: Box, ENTRANCE: { x: number, w: number }, PATIO: Box, UPPER_PAVE: { y: number, h: number },
 *   LOWER_PAVE: { y: number, h: number }, OUTSIDE: typeof OUTSIDE }} OutsideGeo   the outside's geometry, which this module owns and passes to every hook that places a piece
 * @typedef {{ kind: 'prop' | 'ceiling' | 'air', x: number, y: number, buf: PixelBuf }} RoomProp
 * @typedef {{ wall?: () => PixelBuf, window?: () => PixelBuf, lightPatch?: boolean, rug?: () => PixelBuf, plantOverlay?: () => PixelBuf | null,
 *   props?: () => RoomProp[], wash?: string | null }} RoomArt
 * @typedef {'santa' | 'witch' | 'pumpkin' | 'vampire' | 'mask' | 'frevo' | 'straw' | 'crown' | 'sunglasses' | 'beanie' | 'scarf'} CostumeWord
 * @typedef {{ id: string, outside?: OutsideArt, room?: RoomArt, costumes?: CostumeWord[] }} DressArt
 */

// ---------------------------------------------------------------- the sample room

export const ROOM_W = 192;
export const ROOM_H = 160;
/** The fixed furniture of the sample room: two desks with their screens, two seats and the plant. */
export const FURNITURE = Object.freeze([
  { name: 'desk', x: 24, y: 32, w: 32, h: 16 },
  { name: 'seat', x: 32, y: 48, w: 16, h: 16 },
  { name: 'desk', x: 88, y: 32, w: 32, h: 16 },
  { name: 'seat', x: 96, y: 48, w: 16, h: 16 },
  { name: 'plant', x: 162, y: 34, w: 27, h: 40 },
]);
/** The walk path along the seats. */
export const PATHS = Object.freeze([{ x: 0, y: 64, w: 160, h: 16 }]);
/** Where the window and the rug lie. */
const WINDOW_AT = { x: 128, y: 4 };
const RUG_AT = { x: 64, y: 88 };

/**
 * What a date puts in the sample room besides the rug, the wall, the window and the plant's overlay: each with its kind and its box.
 * `prop` stands on free floor; `ceiling` hangs over the floor on a cord; `air` floats over the floor (the ghost, the bat). None may cross a piece of
 * furniture or the walk path (the tests check it).
 * @param {DressDate} date
 * @returns {RoomProp[]}
 */
export function roomProps(date) {
  const room = DRESSES[date].room;
  return room && room.props ? room.props() : [];
}

/** The plain window (no date): a day sky and a lawn. */
function plainWindow() {
  return S.summerWindow();
}

/**
 * A desk with its screen and keyboard, 32 by 16, at (x, y).
 * @param {PixelBuf} b
 * @param {number} x
 * @param {number} y
 */
function desk(b, x, y) {
  const wood = ramp('#c49a6c', 0.07);
  const d = new PixelBuf(32, 16);
  d.rect(0, 4, 32, 7, wood.lt);
  d.hline(0, 31, 4, wood.hi);
  d.rect(0, 11, 32, 4, wood.dk);
  d.rect(1, 15, 2, 1, wood.dd);
  d.rect(29, 15, 2, 1, wood.dd);
  d.rect(10, 0, 12, 7, '#3b4150');
  d.rect(11, 1, 10, 5, '#5aa7e8');
  d.set(12, 2, '#a9d6f5');
  d.rect(15, 7, 2, 1, '#3b4150');
  d.rect(11, 8, 10, 2, '#d9dce3');
  d.rect(24, 6, 3, 3, '#f4f2ee');
  d.outline();
  b.draw(d, x, y);
}

/**
 * A seat seen from behind, 16 by 16, at (x, y).
 * @param {PixelBuf} b
 * @param {number} x
 * @param {number} y
 */
function seat(b, x, y) {
  const g = ramp('#4a5060', 0.07);
  const s = new PixelBuf(16, 16);
  s.rect(3, 1, 10, 7, g.base);
  s.hline(3, 12, 1, g.lt);
  s.rect(2, 8, 12, 4, g.lt);
  s.vline(7, 12, 14, g.dk);
  s.hline(4, 11, 14, g.dk);
  s.outline();
  s.shadow(8, 14, 6, 1.5, SHADOW, 0.2);
  b.draw(s, x, y);
}

/**
 * The sample room, 192 by 160: plain (`date` null) or dressed for a date. Nothing moves: the desks, the seats, the plant and the path stay where they are.
 * @param {DressDate | null} date
 */
export function sampleRoom(date) {
  return sampleRoomWith(date ? DRESSES[date] : null);
}

/**
 * The sample room dressed with the art of a dress (null: plain). Each layer is the art's hook, or the plain picture's layer when the art has none.
 * @param {DressArt | null} art
 */
export function sampleRoomWith(art) {
  const room = art ? art.room || {} : null;
  return make(ROOM_W, ROOM_H, (b) => {
    // the floor: light porcelain tiles with a subtle grout
    for (let y = 32; y < ROOM_H; y++) for (let x = 0; x < ROOM_W; x++) b.set(x, y, (x % 16 === 0 || y % 16 === 0) ? '#cfcbc2' : grain(x, y, 5) < 0.05 ? '#e3e0d9' : '#dcd8d0');
    // the wall, plain or the dress's
    const w = room && room.wall ? room.wall() : wall();
    for (const x of [0, 96]) b.draw(w, x, 0);
    // the window on the wall
    const win = room && room.window ? room.window() : plainWindow();
    b.draw(win, WINDOW_AT.x + (win.w === 24 ? 4 : 0), WINDOW_AT.y + (win.h === 15 ? 4 : 0));
    // the window's light patch lies on the floor, under the furniture
    if (room && room.lightPatch) S.lightPatch(b, WINDOW_AT.x - 4, 34);
    // the rug of the dress (the plain room has none)
    if (room && room.rug) b.draw(room.rug(), RUG_AT.x, RUG_AT.y);
    // the furniture, the same for every dress
    desk(b, 24, 32);
    seat(b, 32, 48);
    desk(b, 88, 32);
    seat(b, 96, 48);
    b.draw(monstera(), 162, 34);
    const overlay = room && room.plantOverlay ? room.plantOverlay() : null;
    if (overlay) b.draw(overlay, 162, 34);
    // the props on free floor, then what hangs or floats above
    if (room && room.props) {
      const props = room.props();
      for (const p of props.filter((q) => q.kind === 'prop')) b.draw(p.buf, p.x, p.y);
      for (const p of props.filter((q) => q.kind !== 'prop')) b.draw(p.buf, p.x, p.y);
    }
    // the side and front caps of the walls
    b.rect(0, 32, 2, ROOM_H - 32, '#b9b1a1');
    b.rect(ROOM_W - 2, 32, 2, ROOM_H - 32, '#b9b1a1');
    b.rect(0, ROOM_H - 2, ROOM_W, 2, '#b9b1a1');
    // a very light wash over the whole room, when the dress has one (winter's cool one)
    if (room && room.wash) b.rect(0, 0, ROOM_W, ROOM_H, room.wash);
  });
}

// ---------------------------------------------------------------- the outside of the building

export const OUT_W = 1344;
export const OUT_H = 584;
/** The building's lower row (its inside is left as it is on every date). */
export const BUILDING = Object.freeze({ x: 40, y: 0, w: 960, h: 292 });
const PATIO = { x: 1030, y: 120, w: 260, h: 170 };
const ENTRANCE = { x: 498, w: 36 };
const UPPER_PAVE = { y: 384, h: 24 };
const ROAD = { y: 408, h: 48 };
const LOWER_PAVE = { y: 456, h: 24 };
/** The fixed things of the outside: no date moves, removes or replaces any of them (REQ-62). */
export const OUTSIDE = Object.freeze({
  frontTrees: [80, 220, 360, 620, 760, 900].map((x) => ({ x, y: 330 })),
  lowerTrees: [60, 340, 640, 1010, 1270].map((x) => ({ x, y: 500 })),
  pines: [190, 470, 820, 1140].map((x) => ({ x, y: 506 })),
  hedges: [44, 82, 120, 158, 196, 234, 272, 310, 348, 386, 424, 462, 540, 578, 616, 654, 692, 730, 768, 806, 844, 882, 920, 958].map((x) => ({ x, y: 296 })),
  upperLamps: [120, 360, 600, 840, 1080].map((x) => ({ x, y: 372 })),
  lowerLamps: [240, 480, 720, 960, 1200].map((x) => ({ x, y: 444 })),
  beds: [{ x: 160, y: 356 }, { x: 860, y: 356 }, { x: 1180, y: 540 }],
  umbrellas: [{ x: 1090, y: 250 }, { x: 1220, y: 250 }],
  sign: { x: 546, y: 298 },
});

/**
 * The building's lower row, the same on every date: toilets, the break room and Marketing, as a plain stand-in.
 * @param {PixelBuf} b
 */
function building(b) {
  const { x, y, w, h } = BUILDING;
  const wallTop = '#8c8578';
  for (let yy = y; yy < y + h; yy++) for (let xx = x; xx < x + w; xx++) b.set(xx, yy, (xx % 16 === 0 || yy % 16 === 0) ? '#cfcbc2' : '#dcd8d0');
  // the rooms: toilets, break room (wood), Marketing
  for (let yy = y + 8; yy < y + h - 12; yy++) for (let xx = 310; xx < 660; xx++) b.set(xx, yy, (yy % 8 === 0) ? '#a8784c' : '#b9875a');
  for (const wx of [300, 660]) b.rect(wx, y, 10, h - 12, wallTop);
  b.rect(x, y, 8, h, wallTop);
  b.rect(x + w - 8, y, 8, h, wallTop);
  b.rect(x, y + h - 12, ENTRANCE.x - x, 12, wallTop);
  b.rect(ENTRANCE.x + ENTRANCE.w, y + h - 12, x + w - ENTRANCE.x - ENTRANCE.w, 12, wallTop);
  b.hline(x, x + w - 1, y + h - 12, shade(wallTop, 0.15));
  b.rect(x, y + h - 4, w, 4, shade(wallTop, -0.15));
  b.clearRect(ENTRANCE.x, y + h - 4, ENTRANCE.w, 4);
  b.rect(ENTRANCE.x, y + h - 12, ENTRANCE.w, 12, '#9fc4dc');
  // the toilets' stalls, the break room's counter and table, Marketing's desks
  for (let sx = 60; sx < 290; sx += 40) {
    b.rect(sx, 20, 32, 40, '#c7ccd6');
    b.rect(sx + 10, 30, 12, 14, '#f4f6f9');
  }
  b.rect(330, 20, 300, 18, '#e9e4da');
  b.rect(330, 38, 300, 6, '#b8b1a3');
  b.ellipse(480, 170, 40, 22, '#8a5a3a');
  b.ellipse(480, 166, 38, 19, '#a86f47');
  for (let dx = 700; dx < 980; dx += 70) for (const dy of [60, 160]) desk(b, dx, dy);
  b.outline({ x: x - 1, y, w: w + 2, h: h + 1 });
}

/**
 * The outside of the building, 1344 by 584, plain (`date` null) or dressed for a date.
 * @param {DressDate | null} date
 */
export function outside(date) {
  return outsideWith(date ? DRESSES[date] : null);
}

/**
 * The outside of the building dressed with the art of a dress (null: plain). Each layer is the art's hook, or the plain picture's layer when the art has none.
 * @param {DressArt | null} art
 */
export function outsideWith(art) {
  const dress = art && art.outside ? art.outside : {};
  const GEO = Object.freeze({ W: OUT_W, H: OUT_H, BUILDING, ENTRANCE, PATIO, UPPER_PAVE, LOWER_PAVE, OUTSIDE });
  return make(OUT_W, OUT_H, (b) => {
    const lawn = dress.lawn || 'plain';
    // the lawn everywhere outside, then the pavements and the road
    O.paintLawn(b, 0, 0, OUT_W, OUT_H, /** @type {any} */ (lawn));
    if (dress.leavesUnderTrees) for (const t of [...OUTSIDE.frontTrees, ...OUTSIDE.lowerTrees]) O.scatter(b, t.x - 6, t.y + 30, 48, 22, 'leaves', 3);
    pavement(b, 0, UPPER_PAVE.y, OUT_W, UPPER_PAVE.h, UPPER_PAVE.y + UPPER_PAVE.h - 1);
    for (let yy = ROAD.y; yy < ROAD.y + ROAD.h; yy++) for (let xx = 0; xx < OUT_W; xx++) b.set(xx, yy, grain(xx, yy, 9) < 0.06 ? '#5a5e68' : '#4a4e58');
    for (let xx = 8; xx < OUT_W; xx += 32) b.rect(xx, ROAD.y + 23, 16, 2, '#e9e4d6');
    pavement(b, 0, LOWER_PAVE.y, OUT_W, LOWER_PAVE.h, LOWER_PAVE.y);
    // the entrance path
    pavement(b, ENTRANCE.x, BUILDING.y + BUILDING.h, ENTRANCE.w, UPPER_PAVE.y - BUILDING.h);
    // the patio: wooden boards
    const deck = ramp('#b88a5a', 0.06);
    for (let yy = PATIO.y; yy < PATIO.y + PATIO.h; yy++) for (let xx = PATIO.x; xx < PATIO.x + PATIO.w; xx++) b.set(xx, yy, (yy - PATIO.y) % 6 === 0 ? deck.dk : grain(xx, yy, 15) < 0.04 ? deck.lt : deck.base);
    b.rect(PATIO.x, PATIO.y + PATIO.h, PATIO.w, 3, deck.dd);
    building(b);
    // what lies on the ground, before the trees and lamps
    if (dress.ground) dress.ground(b, GEO);
    // the flower beds and the hedges
    for (const bed of OUTSIDE.beds) b.draw(flowerBed(Boolean(dress.autumnBeds)), bed.x, bed.y);
    OUTSIDE.hedges.forEach((hh, i) => {
      const dressed = dress.hedge ? dress.hedge(b, i, hh) : null;
      b.draw(dressed || hedge(), hh.x, hh.y);
    });
    if (dress.afterHedges) dress.afterHedges(b, GEO);
    // the trees
    const nearest = [...OUTSIDE.frontTrees].sort((p, q) => Math.abs(p.x - ENTRANCE.x) - Math.abs(q.x - ENTRANCE.x)).slice(0, 5);
    [...OUTSIDE.frontTrees, ...OUTSIDE.lowerTrees].forEach((t, i) => {
      const word = dress.tree ? dress.tree(i, t, nearest.includes(t)) : 'plain';
      b.draw(word === 'plain' ? roundTree() : O.treeIn(/** @type {any} */ (word)), t.x, t.y);
    });
    for (const p of OUTSIDE.pines) b.draw((dress.pine && dress.pine()) || pine(), p.x, p.y);
    // snow banks along the pavements' outer edges
    if (dress.snowBanks) {
      for (let x = 0; x < OUT_W; x += 96) {
        b.draw(O.snowBank(), x, UPPER_PAVE.y - 16);
        b.draw(O.snowBank(), x, LOWER_PAVE.y + LOWER_PAVE.h - 4);
      }
    }
    // the sign by the entrance
    const sign = OUTSIDE.sign;
    b.draw((dress.sign && dress.sign()) || entranceSign(), sign.x, sign.y);
    // the umbrellas of the patio (they never move)
    for (const u of OUTSIDE.umbrellas) patioUmbrella(b, u.x, u.y);
    if (dress.patio) dress.patio(b, GEO);
    // the street lamps
    for (const l of [...OUTSIDE.upperLamps, ...OUTSIDE.lowerLamps]) b.draw((dress.lamp && dress.lamp()) || lamp(), l.x, l.y);
    if (dress.afterLamps) dress.afterLamps(b, GEO);
    if (dress.last) dress.last(b, GEO);
  });
}

/** The box of a buffer placed at (x, y). @param {{x: number, y: number, buf: PixelBuf}} p @returns {Box} */
export function boxOf(p) {
  return { x: p.x, y: p.y, w: p.buf.w, h: p.buf.h };
}
