// @ts-check
// The plan of the building: planBuilding(areas) returns the whole interior (the rooms, the desks, the walk cells and the points figures are placed at). Pure.
import { fnv1a32 } from "../hash.js";
import { hash32 } from "../art/core/rng.js";
import { roomTheme } from "../art/theme.js";
import { renderFurniture } from "../art/furniture/index.js";
import { BUILDING_H, COL_W, CORE_COLS, FOOT_DY, TILE } from "./constants.js";
import { layoutCorridor } from "./corridor.js";
import { layoutLounge, layoutReception } from "./core.js";
import { rectPx } from "./geometry.js";
import { layoutProjectRoom } from "./room.js";
import { layoutArchive, layoutControl } from "./rooms.js";
import { SEATED_SORT_BIAS } from "./builder.js";
import { cellsOf } from "./cells.js";
import { homesOf } from "../idle-spots.js";
/** @typedef {import("./types.js").AreaLayout} AreaLayout */
/** @typedef {import("./types.js").SpotDef} SpotDef */
/** @typedef {import("./cells.js").Cells} Cells */

/**
 * An area, in the configuration's order. `desks` is 0 (no agent: the room is drawn dark, with no desk) to 4.
 * @typedef {object} PlanArea
 * @property {string} key
 * @property {number} desks
 */

/** @typedef {"reception" | "archive" | "control" | "break" | "area" | "corridor"} PlanRole */

/**
 * @typedef {object} PlanRoom
 * @property {PlanRole} role
 * @property {string | null} key
 * @property {AreaLayout} layout
 * @property {{ x: number, y: number, w: number, h: number }} px The room's rectangle in building pixels.
 * @property {SpotDef[]} desks The desk spots kept, from left to right before mirroring (an area room only).
 * @property {SpotDef | null} board The whiteboard spot, or null.
 * @property {boolean} lit False for an area room with no desk.
 * @property {{ x: number, y: number } | null} marker For the empty building's rooms: the point of the room's first desk.
 */

/**
 * @typedef {object} Plan
 * @property {string} key A stable key of the areas and their desks.
 * @property {number} cols
 * @property {number} w The building's width in px.
 * @property {number} h The building's height in px.
 * @property {PlanRoom[]} rooms
 * @property {SpotDef[]} idle The homes of the idle figures: the break room's free floor tiles that no spot is approached from, on a chequer (`homesOf`).
 * @property {{ x: number, y: number }} receptionDesk The middle of the top of the Reception desk, in building pixels (WP-6 perches the owl there).
 * @property {{ x: number, y: number }} receptionSeat The foot point, in building pixels, of the owl seated at work behind the Reception desk, at the right of its monitor.
 * @property {number} receptionLine The sort line, in building pixels, of the owl on the Reception desk or at work behind it: the desk's foot line, and just after it (depth.js).
 * @property {{ x: number, y: number }} receptionFront The feet point, in building pixels, of a figure standing in front of the Reception desk, on the row under it, at its middle column (WP-4: where an agent hands the Reception something).
 * @property {Cells} cells
 */

/** The most desks an area room holds (REQ-12: one per parallel slot, up to 4, in one row). */
export const MAX_DESKS = 4;

/**
 * @param {PlanRole} role
 * @param {string | null} key
 * @param {AreaLayout} layout
 * @param {{ desks?: SpotDef[], lit?: boolean, marker?: { x: number, y: number } | null }} [extra]
 * @returns {PlanRoom}
 */
function room(role, key, layout, extra = {}) {
  return {
    role,
    key,
    layout,
    px: rectPx(layout.rect),
    desks: extra.desks ?? [],
    board: layout.spots.find((s) => s.kind === "whiteboard") ?? null,
    lit: extra.lit ?? true,
    marker: extra.marker ?? null,
  };
}

/**
 * An area room with `count` desks: the spots of kind desk, ranked, up to `count`; the others go, with their chair and their desk.
 * @param {string} id
 * @param {number} slot
 * @param {string} seedKey
 * @param {number} count
 * @returns {{ layout: AreaLayout, desks: SpotDef[], first: SpotDef | undefined }}
 */
function areaRoom(id, slot, seedKey, count) {
  const seed = fnv1a32(seedKey);
  const layout = layoutProjectRoom({ id, slot, seed }, roomTheme(seed));
  const all = layout.spots.filter((s) => s.kind === "desk").sort((a, b) => (a.rank ?? 0) - (b.rank ?? 0));
  const keep = all.slice(0, Math.max(0, Math.min(count, MAX_DESKS)));
  const gone = all.slice(keep.length);
  const goneFurniture = new Set();
  for (const s of gone) {
    if (s.furnitureId) goneFurniture.add(s.furnitureId);
    if (s.deskId) goneFurniture.add(s.deskId);
  }
  const goneSpots = new Set(gone.map((s) => s.id));
  layout.spots = layout.spots.filter((s) => !goneSpots.has(s.id));
  layout.furniture = layout.furniture.filter((f) => !goneFurniture.has(f.id));
  return { layout, desks: keep, first: all[0] };
}

/**
 * The whole interior for the areas of the configuration, in its order.
 * @param {PlanArea[]} areas
 * @returns {Plan}
 */
export function planBuilding(areas) {
  const cols = CORE_COLS + Math.max(1, Math.ceil(areas.length / 2));
  const reception = layoutReception();
  /** @type {PlanRoom[]} */
  const rooms = [
    room("reception", "reception", reception),
    room("archive", null, layoutArchive()),
    room("control", null, layoutControl()),
    room("break", null, layoutLounge()),
    room("corridor", null, layoutCorridor(cols)),
  ];
  if (areas.length === 0) {
    for (let slot = 0; slot < 2; slot++) {
      const a = areaRoom(`area:empty-${slot}`, slot, `empty-${slot}`, 0);
      rooms.push(room("area", null, a.layout, { desks: [], lit: false, marker: a.first ? { x: a.first.x, y: a.first.y } : null }));
    }
  } else {
    areas.forEach((area, slot) => {
      const a = areaRoom(`area:${area.key}`, slot, area.key, area.desks);
      rooms.push(room("area", area.key, a.layout, { desks: a.desks, lit: area.desks > 0 }));
    });
    // an odd count leaves one slot of the two rows with no area: an unlit empty room (no desk, furniture, wall item or marker), never the outside's stand-in
    if (areas.length % 2 === 1) {
      const slot = areas.length;
      const a = areaRoom(`area:empty-${slot}`, slot, `empty-${slot}`, 0);
      a.layout.furniture = [];
      a.layout.wallItems = [];
      rooms.push(room("area", null, a.layout, { desks: [], lit: false }));
    }
  }

  const cells = cellsOf(
    rooms.map((r) => r.layout),
    cols,
  );
  const idle = homesOf({ rooms, cells });

  const f = reception.furniture.find((p) => p.kind === "reception_desk");
  if (!f) throw new Error("the Reception has no desk");
  const s = renderFurniture("reception_desk", undefined, 0, hash32(f.id)).base;
  const ax = (f.tx + 1.5) * TILE;
  const ay = (f.ty + 1) * TILE;
  const receptionDesk = { x: ax, y: ay - s.ay + (s.buf.bounds() || { y: 0 }).y };

  // the owl's picture at work (office/carried.js) ends at the desk's back edge: its row 18 is that edge, 11 px over the tile the desk stands on
  const receptionSeat = { x: ax + 6, y: ay - 22 };
  const receptionFront = { x: ax, y: ay + FOOT_DY };

  return {
    key: JSON.stringify(areas.map((a) => [a.key, a.desks])),
    cols,
    w: cols * COL_W * TILE,
    h: BUILDING_H * TILE,
    rooms,
    idle,
    receptionDesk,
    receptionSeat,
    receptionLine: ay + SEATED_SORT_BIAS,
    receptionFront,
    cells,
  };
}
