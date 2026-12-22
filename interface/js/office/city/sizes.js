// @ts-check
// The one size table of the city's decor (CITY-WORLD, 3.5, R16): every kind of decor piece, and every dressed variant of a kind, as `{ w, h, ax, ay }`: the
// sprite's box in world px and the foot (the anchor) inside the box. New code, not ported. `cityDecor` (plan.js) places by it and its invariant test uses it;
// the art (CW2a) draws every piece to it, so the gallery's look at the sizes edits only this table. The natural sizes are against the figure (24 by 37): the
// street lamp 2.2 times, the round tree 3 times, the pine 3.2 times, the hedge at waist height (decision A2 of 2026-12-21). The pieces not named there keep
// the kit's sizes. Each row names the line that gives its size today:
//   - "kit.js" is `js/office/art/decor/kit.js`, "outdoor.js", "seasons.js" and "holidays.js" are in the same folder;
//   - "props.ts" is Habblaud's `client/src/world/render/props.ts` and "ground.ts" its `client/src/world/city/ground.ts`, at the commit named in the README's
//     "Ported code" table, read for the pieces the interface's kit does not draw.
// The foot is `ax = floor(w / 2)` and `ay = h - 1` unless a row says otherwise.

/** @typedef {{ w: number, h: number, ax: number, ay: number }} SizeRow */

/**
 * A row: the box and, by default, the foot at the middle of the bottom line.
 * @param {number} w @param {number} h @param {number} [ax] @param {number} [ay]
 * @returns {SizeRow}
 */
const row = (w, h, ax = Math.floor(w / 2), ay = h - 1) => Object.freeze({ w, h, ax, ay });

/**
 * The size table. A dressed variant is a row of its own, keyed `kind:dress`.
 * @type {Readonly<Record<string, SizeRow>>}
 */
export const SIZES = Object.freeze({
  // street pieces, drawn new at the natural sizes (A2)
  lamp: row(12, 80),                  // kit.js lamp() is 10 by 36 (0.97 of a figure); 80 is 2.2 figures
  tree: row(64, 112),                 // kit.js roundTree() is 36 by 48 (1.3); 112 is 3.0
  pine: row(44, 120),                 // kit.js pine() is 28 by 48 (1.3); 120 is 3.2
  hedge: row(34, 24),                 // kit.js hedge() is 34 by 16 (0.43); 24 is the waist (0.65)
  bench: row(48, 22, 24, 20),         // props.ts benchSprite() is 26 by 14 (0.38 of a figure high); 48 by 22 is 1.3 figures wide (decision of 2026-12-22)
  parasol: row(32, 52, 16, 51),       // props.ts parasolSprite() is 32 by 34 (under a head); 52 puts the canopy above a person (decision of 2026-12-22)
  // pieces that keep the kit's size
  flowers: row(30, 14),               // kit.js flowerBed(): 30 by 14
  sign: row(14, 34),                  // kit.js entranceSign(): 14 by 34
  bush: row(22, 16, 11, 11),          // ground.js bush() and props.ts bushSprite(): 22 by 16
  rock: row(16, 12, 8, 11),           // ground.js rock(): 16 by 12
  tuft: row(7, 4),                    // ground.js tuft(): 7 by 4
  planter: row(24, 16, 12, 14),       // ground.ts planterCanvas(): foot (12, 14)
  fountain: row(96, 80, 48, 78),      // ground.ts fountainCanvas(): 6 by 5 tiles, foot (48, 78)
  snowman: row(30, 37),               // seasons.js snowman(): 30 by 37
  pumpkin: row(28, 24),                // holidays.js pumpkin(): 28 by 24 (Halloween, the lawn pumpkins that stand where the dress's pines do)
  // the entrance path's pavement: the door's 36 px, from the building's south edge to the sidewalk
  path: row(36, 88, 18, 87),
  // the patio east of the building (outside geometry PATIO: 260 by 170)
  patio: row(260, 170, 130, 169),
  // dress variants
  "lamp:christmas": row(12, 80),      // outdoor.js christmasLamp() is 10 by 36: drawn new at the lamp's height
  "lamp:halloween": row(20, 80, 10),  // outdoor.js halloweenLamp() is 20 by 34: drawn new at the lamp's height; the post stands at 10
  "sign:christmas": row(14, 34),      // outdoor.js signWithWreath(): 14 by 34, the box of the sign
  lantern: row(23, 17, 11, 16),       // outdoor.js pathLantern(): 23 by 17 (Halloween's path lanterns)
  sunflower: row(9, 15, 4, 14),       // outdoor.js sunflower(): 9 by 15 (summer, along the front hedge)
  bonfire: row(26, 24, 13, 23),       // holidays.js bonfire(): 26 by 24 (June, an east hook)
  towel: row(46, 26, 23, 25),         // outdoor.js beachTowel(): 46 by 26 (summer, an east hook)
  patioLine: row(252, 37, 126, 36),   // outdoor.js patioLine(w): w by 37, w = the patio's 260 less 8 (June, an east hook)
});

/**
 * The size row of a kind, or of its dressed variant; null when there is none.
 * @param {string} kind @param {string | null} [variant]
 * @returns {SizeRow | null}
 */
export function sizeOf(kind, variant = null) {
  const key = variant ? `${kind}:${variant}` : kind;
  return Object.prototype.hasOwnProperty.call(SIZES, key) ? SIZES[key] : null;
}

/**
 * The dress items `cityDecor` places for a dress id (a row of the calendar), and where each stands (3.5, 2.3).
 *   - `anchor` "door": relative to the centre of the building's entrance, on its south edge; "front": relative to the building's west edge and south edge, only
 *     where the building is wide enough (`dx` from the west edge, dropped when it is not inside the building's width); "east": relative to the building's east
 *     edge, only with a patio (the east hooks of `office/art/decor/dresses.js`); "patio": relative to the patio's west edge, only with a patio.
 *   - `dx`, `dy`: the foot's offset from the anchor, in world px; `dy` is from the building's south edge.
 *   - `variant` is the row of `SIZES` the item takes ("kind:variant"), or null for the kind's own row.
 * The items of a dress that stand on the lawn across the road (its tombstones, its far snowmen) have no place inside a lot and are not placed.
 * @typedef {{ kind: string, variant: string | null, anchor: "door" | "front" | "east" | "patio", dx: number, dy: number }} DressItem
 */

/** @param {string} kind @param {"door" | "front" | "east" | "patio"} anchor @param {number} dx @param {number} dy @returns {DressItem} */
const item = (kind, anchor, dx, dy) => ({ kind, variant: null, anchor, dx, dy });

/** @type {Readonly<Record<string, readonly DressItem[]>>} */
export const DRESS_ITEMS = Object.freeze({
  // outside.afterLamps: snowmen at (300, 336) and (700, 340) of the picture (top left 260 and 660 px from the building's edge, 44 and 48 below its south
  // edge); a snowman is 30 by 37, so its foot is 15 in and 36 down
  christmas: Object.freeze([
    item("snowman", "front", 275, 80),
    item("snowman", "front", 675, 84),
  ]),
  carnival: Object.freeze([]),
  // outside.last: the path lanterns on both sides of the door, at three heights of the picture (300, 330, 360), 24 to 84 px under the south edge
  halloween: Object.freeze([
    item("lantern", "door", -31, 24),
    item("lantern", "door", 30, 24),
    item("lantern", "door", -31, 54),
    item("lantern", "door", 30, 54),
    item("lantern", "door", -31, 84),
    item("lantern", "door", 30, 84),
    // outside.pineSwap: a pumpkin in place of each lawn pine, along the front of the lot (within the lot, clear of the footprint)
    item("pumpkin", "front", 120, 64),
    item("pumpkin", "front", 360, 70),
    item("pumpkin", "front", 600, 64),
    item("pumpkin", "front", 840, 70),
  ]),
  // outside.ground: the bonfire at (1145, 170) of the picture, 145 px east of the east edge and 122 above the south edge (its top left; its foot is 13 and 23 in);
  // outside.patio: the patio line, 4 px in from the patio's west edge and 30 above its top
  june: Object.freeze([
    item("bonfire", "east", 158, -99),
    item("patioLine", "patio", 130, -166),
  ]),
  spring: Object.freeze([]),
  // outside.ground: the towel at (1110, 238), 110 px east of the east edge and 54 above the south edge (its top left); outside.afterHedges: sunflowers along the front
  summer: Object.freeze([
    item("towel", "east", 133, -29),
    item("sunflower", "front", 64, 34),
    item("sunflower", "front", 224, 34),
    item("sunflower", "front", 384, 34),
    item("sunflower", "front", 584, 34),
    item("sunflower", "front", 824, 34),
  ]),
  autumn: Object.freeze([]),
  winter: Object.freeze([]),
});

/**
 * The variants a dress gives to the street pieces and the sign (kinds whose box changes with the dress): the keys of `SIZES` under `kind:dress`.
 * @type {Readonly<Record<string, Readonly<Record<string, string>>>>}
 */
export const DRESS_VARIANTS = Object.freeze({
  christmas: Object.freeze({ lamp: "christmas", sign: "christmas" }),
  halloween: Object.freeze({ lamp: "halloween" }),
});

/** The kinds the art leaves out at the farthest zoom (1/16), where they are a speck: tufts, rocks and flower beds (the source's `small` flag has one home here). */
export const SMALL = Object.freeze(new Set(["tuft", "rock", "flowers"]));

// ---- the facade's top (CITY-LOOK, CL3; A4: the maintainer chose A2 for OPEN-L1, 8.2) ----------------------------------------------------------------------

// Above its cornice a building has a thin 40-row roof band, and above that the rows of its own back yard, painted inside the opaque picture, so the building shows its true
// height and the footprint stays the outside's box.

// The facade's rows, as `BUILDING` of art/city/facade.js has them (its test holds the two equal): the picture is 464 high, the ground storey 112, a storey 84, the
// cornice 16; the roof band of A2 is 40 rows (coping 3, membrane 26, parapet shadow 3, parapet face 8).
const PICTURE_H = 464;
const ROWS_BELOW_STOREYS = 112 + 16;
const STOREY_H = 84;
const ROOF_BAND = 40;

/**
 * The rows of back yard above a building's roof band: 212, 128, 44 and 0 for 1 to 4 floors. Pure.
 * @param {number} floors
 * @returns {number}
 */
export function yardRows(floors) {
  const n = Math.max(1, Math.min(4, Number.isFinite(floors) ? Math.floor(floors) : 1));
  return Math.max(0, PICTURE_H - (ROWS_BELOW_STOREYS + ROOF_BAND + STOREY_H * n));
}

/**
 * The box a building is pointed at, labelled and marked by: its footprint without the yard rows, in world px. Pure.
 * @param {{ x: number, y: number, w: number }} f the footprint's origin and width @param {number} floors
 * @returns {{ x: number, y: number, w: number, h: number }}
 */
export function buildingBox(f, floors) {
  const yard = yardRows(floors);
  return { x: f.x, y: f.y + yard, w: f.w, h: PICTURE_H - yard };
}
