// @ts-check
// The one size table of the city's decor (CITY-WORLD 3.5, CITY-LOOK 4): every kind of decor piece, and every dressed variant of a kind, as
// `{ w, h, ax, ay, bw, on?, rim? }`: the sprite's box in world px, the foot (the anchor) inside the box, the width of the base rect (the 6 px high strip under
// the foot that the placer reads, `compose.js`), the keep-out classes the kind may stand on (`on`) and whether it may touch a pond's margin (`rim`). New code,
// not ported. `cityDecor` (compose.js) places by it and its invariant test uses it; the art (`decorPiece`) draws every piece to it. The street pieces are the
// kit's own pictures at the kit's own sizes, Habblaud's proportion (the maintainer's request of 2026-12-22): the tree is 1.3 figures tall and the lamp 0.97
// against the figure (24 by 37). Each row names the kit function whose picture gives its box and its foot:
//   - "kit.js" is `js/office/art/decor/kit.js`, "outdoor.js", "seasons.js" and "holidays.js" are in the same folder, "props.js" is `js/office/art/city/props.js`;
//   - "props.ts" is Habblaud's `client/src/world/render/props.ts` and "ground.ts" its `client/src/world/city/ground.ts`, at the commit named in the README's
//     "Ported code" table, read for the pieces the interface's kit does not draw.
// The foot is `ax = floor(w / 2)` and `ay = h - 1` unless a row says otherwise; `bw` is `w` unless a row says otherwise.

/** @typedef {{ w: number, h: number, ax: number, ay: number, bw: number, on?: readonly string[], rim?: boolean }} SizeRow */

/**
 * A row: the box, by default the foot at the middle of the bottom line and a base as wide as the box.
 * @param {number} w @param {number} h @param {number} [ax] @param {number} [ay] @param {number} [bw] @param {{ on?: readonly string[], rim?: boolean }} [extra]
 * @returns {SizeRow}
 */
const row = (w, h, ax = Math.floor(w / 2), ay = h - 1, bw = w, extra = {}) =>
  Object.freeze({ w, h, ax, ay, bw, ...(extra.on ? { on: Object.freeze([...extra.on]) } : {}), ...(extra.rim ? { rim: true } : {}) });

/**
 * The size table. A dressed variant is a row of its own, keyed `kind:dress`.
 * @type {Readonly<Record<string, SizeRow>>}
 */
export const SIZES = Object.freeze({
  // the kit's street pieces, at the kit's sizes (M1)
  lamp: row(10, 36, 5, 34, 6, { on: ["patio"] }),                    // kit.js lamp(): 10 by 36
  tree: row(36, 48, 18, 45, 12, { on: ["treebed"] }), // outdoor.js treeIn(word) over kit.js roundTree(): 36 by 48
  pine: row(28, 48, 14, 45, 10),                  // outdoor.js pineIn(word) over kit.js pine(): 28 by 48
  hedge: row(34, 16, 17, 14, 34),                 // outdoor.js hedgeIn(word) over kit.js hedge(): 34 by 16
  bench: row(26, 14, 13, 12, 26, { on: ["patio"] }), // props.js bench() <- props.ts benchSprite() (not in the wireframes): 26 by 14
  parasol: row(32, 38, 16, 33, 20, { on: ["patio"] }),         // street.js umbrella() <- kit.js patioUmbrella() (the wireframes' patio umbrella): 32 by 38, the base at y 33
  table: row(32, 34, 16, 29, 28, { on: ["deck", "patio"] }),   // props.js cafeTable(seed) <- props.ts parasolSprite() (not in the wireframes): 32 by 34
  tombstone: row(14, 16, 7, 15, 12),              // outdoor.js tombstone(kind): 14 by 16
  snowBank: row(96, 20, 48, 19, 96),              // outdoor.js snowBank(): 96 by 20
  // pieces that keep the kit's size
  flowers: row(30, 14),                           // kit.js flowerBed(): 30 by 14
  sign: row(14, 34, 7, 33, 12),                   // kit.js entranceSign(): 14 by 34
  bush: row(22, 16, 11, 14, 22, { rim: true }),   // props.js bush(seed) <- props.ts bushSprite() (not in the wireframes): 22 by 16
  rock: row(16, 12, 8, 11, 16, { rim: true }),    // props.js rock(seed) <- props.ts rockSprite() (not in the wireframes): 16 by 12
  tuft: row(7, 4),                                // ground.js tuft(): 7 by 4
  planter: row(24, 16, 12, 14, 24, { on: ["patio"] }), // ground.ts planterCanvas(): foot (12, 14)
  fountain: row(96, 80, 48, 78),                  // ground.ts fountainCanvas(): 6 by 5 tiles, foot (48, 78)
  snowman: row(30, 37),                           // seasons.js snowman(): 30 by 37
  pumpkin: row(28, 24),                           // holidays.js pumpkin(): 28 by 24
  // the entrance path's pavement: the door's 36 px, from the building's south edge to the sidewalk
  path: row(36, 88, 18, 87),
  // the patio east of the building (outside geometry PATIO: 260 by 170)
  patio: row(260, 170, 130, 169),
  // dress variants
  "lamp:christmas": row(10, 36, 5, 34, 6, { on: ["patio"] }),        // outdoor.js christmasLamp(): 10 by 36
  "lamp:halloween": row(20, 34, 10, 33, 6, { on: ["patio"] }),       // outdoor.js halloweenLamp(): 20 by 34; the post stands at 10
  "sign:christmas": row(14, 34, 7, 33, 12),       // outdoor.js signWithWreath(): 14 by 34, the box of the sign
  lantern: row(23, 17, 11, 16, 12),               // outdoor.js pathLantern(): 23 by 17 (Halloween's path lanterns)
  sunflower: row(9, 15, 4, 14),                   // outdoor.js sunflower(): 9 by 15 (summer, in the yard slots under the front hedge row)
  bonfire: row(26, 24, 13, 23, 26, { on: ["patio"] }),       // holidays.js bonfire(): 26 by 24 (June, a patio hook)
  towel: row(46, 26, 23, 25, 46, { on: ["patio"] }),         // outdoor.js beachTowel(): 46 by 26 (summer, a patio hook)
  patioLine: row(252, 37, 126, 36, 252, { on: ["patio"] }),  // outdoor.js patioLine(w): w by 37, w = the patio's 260 less 8 (June, a patio hook)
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
 * The dress items `cityDecor` (compose.js) places for a dress id (a row of the calendar), by kind of place (CITY-LOOK 3.6). A dress has up to four places:
 *   - `door`: pairs standing by the entrance path, each `{ kind, variant, dx, dy }` at `door + dx` (the Halloween lanterns, at `door ± 35`) and `dy` under the
 *     building's south edge; each entry is one item, so a pair is two entries. The east lantern's grown rect spans `door + 22 … door + 49`: it clears the door
 *     approach (`… door + 20`) and the sign's grown rect (`door + 51 …`), so every lantern fits by construction.
 *   - `yard`: `k` items of one kind in the yard slots (every `YARD_STEP` px from `f.x + 32` to `f.x + f.w - 32`, leaving out `[door - 64, door + 96)`), taken
 *     from the door outwards, west then east, each with its foot `dy` under the south edge. A slot the placer refuses is skipped, the next one is taken.
 *   - `lawn`: what stands on each lawn spot of a park, a garden or a wing (the composer places them on the templates' spots). `dx`, `dy` are from the spot's anchor,
 *     `pick` names a kind drawn from the item's seed ("tombstone": `rounded` or `cross`).
 *   - `patio`: the hooks of a patio, at `dx` from the patio's west edge and `dy` from the building's south edge, with alternatives of ± 40 and ± 80 in x; they
 *     stand only when the building has a patio.
 * `variant` is the row of `SIZES` the item takes ("kind:variant"), or null for the kind's own row.
 * @typedef {{ kind: string, variant: string | null, dx: number, dy: number }} DressItem
 * @typedef {{ kind: string, variant: string | null, k: number, dy: number }} YardItems
 * @typedef {{ kind: string, variant: string | null, dx: number, dy: number, pick?: "tombstone" }} LawnItem
 * @typedef {{ door: readonly DressItem[], yard: YardItems | null, lawn: readonly LawnItem[], patio: readonly DressItem[] }} DressPlaces
 */

/** The distance between two yard slots, in px. */
export const YARD_STEP = 64;

/** @param {string} kind @param {number} dx @param {number} dy @returns {DressItem} */
const at = (kind, dx, dy) => Object.freeze({ kind, variant: null, dx, dy });
/** @param {Partial<DressPlaces>} places @returns {DressPlaces} */
const places = (places) => Object.freeze({ door: Object.freeze([...(places.door || [])]), yard: places.yard || null, lawn: Object.freeze([...(places.lawn || [])]), patio: Object.freeze([...(places.patio || [])]) });

/** @type {Readonly<Record<string, DressPlaces>>} */
export const DRESS_ITEMS = Object.freeze({
  // two snowmen in the yard; a snowman on each lawn spot
  christmas: places({ yard: { kind: "snowman", variant: null, k: 2, dy: 84 }, lawn: [at("snowman", 0, 0)] }),
  carnival: places({}),
  // the path lanterns on both sides of the door, at three heights, 24 to 84 px under the south edge; pumpkins in the yard (where the dress's pines were); on a
  // lawn spot three tombstones and a pumpkin (the pumpkin stands 44 px east of the spot's centre, clear of the three tombstones)
  halloween: places({
    door: [-35, 35].flatMap((dx) => [24, 54, 84].map((dy) => at("lantern", dx, dy))),
    yard: { kind: "pumpkin", variant: null, k: 4, dy: 84 },
    lawn: [{ kind: "tombstone", variant: null, dx: 0, dy: 0, pick: "tombstone" }, { kind: "tombstone", variant: null, dx: -18, dy: 6, pick: "tombstone" },
      { kind: "tombstone", variant: null, dx: 16, dy: 8, pick: "tombstone" }, at("pumpkin", 44, 4)],
  }),
  // the bonfire and the patio line, on the patio (outside.ground at (1145, 170); outside.patio, 4 px in from its west edge and 30 above its top)
  june: places({ patio: [at("bonfire", 128, -99), at("patioLine", 130, -166)] }),
  spring: places({}),
  // outside.ground: the towel on the patio; outside.afterHedges: sunflowers in the yard slots, 52 px under the south edge (below the front hedge row, which stays whole)
  summer: places({ yard: { kind: "sunflower", variant: null, k: 5, dy: 52 }, patio: [at("towel", 103, -29)] }),
  autumn: places({}),
  // a snow bank on the north edge of each lawn spot
  winter: places({ lawn: [at("snowBank", 0, 0)] }),
});

/**
 * The variants a dress gives to the street pieces and the sign (kinds whose box changes with the dress): the keys of `SIZES` under `kind:dress`.
 * @type {Readonly<Record<string, Readonly<Record<string, string>>>>}
 */
export const DRESS_VARIANTS = Object.freeze({
  christmas: Object.freeze({ lamp: "christmas", sign: "christmas" }),
  halloween: Object.freeze({ lamp: "halloween" }),
});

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
