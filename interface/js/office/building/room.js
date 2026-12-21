// @ts-check
// Ported from habblaud (the repository marmottajr/habblaud on GitHub), commit faa1a01, client/src/world/layout/room.ts. MIT License, Copyright (c) 2026 Márcio Junior. // validate: allow english-only -- the copyright holder's name
// Changes: TypeScript types moved into JSDoc, comments translated to English; mulberry32 comes from the art's rng.js; the 2 by 3 desk island is one row of up to four desks (decision 8)
//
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

// The layout of a project room (16x12 tiles with its own walls).
//
//   rows 0-1   the north wall's face (south rooms: with the door's opening)
//   rows 2-10  floor (inside 14x9: columns 1-14)
//   row 11     the south wall (north rooms: with the door to the corridor)
//
// A row of up to four desks (their chairs below, facing up), a kanban board, the name sign and decoration. So that the rooms are not identical,
// the room's seed chooses: the side of the row (a mirrored layout), the kind of meeting corner (a rectangular table, small round tables or a
// nook with armchairs), the "corners" of the lower part (rest, print, green, standing desk) and the support column by the wall.
import { FURNITURE } from "../art/api.js";
import { mulberry32 } from "../art/core/rng.js";
import { DOOR_W, DOOR_X, TILE } from "./constants.js";
import { AreaBuilder } from "./builder.js";
import { slotRect, slotSide } from "./geometry.js";
/** @typedef {import("../art/api.js").Dir} Dir */
/** @typedef {import("../art/api.js").FurnitureKind} FurnitureKind */
/** @typedef {import("../art/api.js").RoomTheme} RoomTheme */
/** @typedef {import("../art/api.js").WallStyle} WallStyle */
/** @typedef {import("./builder.js").SpotOpts} SpotOpts */
/** @typedef {import("./types.js").AreaLayout} AreaLayout */
/** @typedef {import("./types.js").SpotDef} SpotDef */
/** @typedef {import("./types.js").SpotKind} SpotKind */

/**
 * @typedef {object} RoomInput
 * @property {string} id
 * @property {number} slot
 * @property {number} seed
 */

const PLANTS_TALL = Object.freeze(["palm", "ficus", "monstera", "bonsai"]);
const PLANTS_SMALL = Object.freeze(["fern", "succulent", "flower"]);
const POSTERS = Object.freeze(["code", "coffee", "rocket", "cat", "bug", "ship_it"]);
const BEANBAGS = Object.freeze(["red", "blue", "yellow", "green"]);

/** The meeting corner (extra seats for sub-agents). @typedef {"table" | "round" | "lounge"} MeetingStyle */
/** The corner of the lower part of the room (rows 9-10). @typedef {"rest" | "print" | "green" | "standdesk" | "stands"} CornerStyle */

/**
 * The variations drawn by the seed (exported for tests).
 * @typedef {object} RoomVariant
 * @property {boolean} mirror
 * @property {MeetingStyle} meeting
 * @property {CornerStyle} left
 * @property {CornerStyle} right
 */

/**
 * A variation of a hex colour (lighter or darker), used for rugs and details.
 * @param {string} hex
 * @param {number} amount
 * @returns {string}
 */
function shade(hex, amount) {
  const m = /^#?([0-9a-f]{6})$/i.exec(hex.trim());
  if (!m) return hex;
  const n = parseInt(m[1], 16);
  const ch = (/** @type {number} */ v) => Math.max(0, Math.min(255, Math.round(v + (amount > 0 ? (255 - v) * amount : v * amount))));
  const r = ch((n >> 16) & 255);
  const g = ch((n >> 8) & 255);
  const b = ch(n & 255);
  return `#${((r << 16) | (g << 8) | b).toString(16).padStart(6, "0")}`;
}

/**
 * The draw of the room's variations (deterministic from the seed).
 * @param {number} seed
 * @returns {RoomVariant}
 */
export function roomVariant(seed) {
  const rng = mulberry32((seed ^ 0x7a11) >>> 0);
  const mirror = rng() < 0.5;
  const m = rng();
  /** @type {MeetingStyle} */
  const meeting = m < 0.45 ? "table" : m < 0.78 ? "round" : "lounge";
  /** @type {CornerStyle[]} */
  const lefts = ["rest", "print", "green"];
  /** @type {CornerStyle[]} */
  const rights = ["standdesk", "stands", "green"];
  const left = lefts[Math.floor(rng() * lefts.length) % lefts.length];
  let right = rights[Math.floor(rng() * rights.length) % rights.length];
  if (right === left) right = "stands";
  return { mirror, meeting, left, right };
}

/**
 * @param {RoomInput} room
 * @param {RoomTheme} theme
 * @returns {AreaLayout}
 */
export function layoutProjectRoom(room, theme) {
  const rect = slotRect(room.slot);
  const side = slotSide(room.slot);
  const rng = mulberry32(room.seed ^ 0x5eed);
  /** @template T @param {readonly T[]} arr @returns {T} */
  const pick = (arr) => arr[Math.floor(rng() * arr.length) % arr.length];
  const v = roomVariant(room.seed);
  const b = new AreaBuilder(room.id, "room", rect);
  const area = b.area;
  area.side = side;
  const wall = theme.wall;
  const north = side === "north";
  const door = { lx: DOOR_X, w: DOOR_W };

  // ---- mirroring (local coordinates are thought of with the row of desks on the left)
  const mir = v.mirror;
  const fx = (/** @type {number} */ lx, w = 1) => (mir ? 16 - lx - w : lx);
  const fdir = (/** @type {Dir} */ d) => /** @type {Dir} */ (mir && (d === "left" || d === "right") ? (d === "left" ? "right" : "left") : d);
  const fdx = (/** @type {number | undefined} */ dx) => (dx === undefined ? undefined : mir ? -dx : dx);
  const furn = (/** @type {FurnitureKind} */ kind, /** @type {number} */ lx, /** @type {number} */ ly, /** @type {string | undefined} */ variant = undefined, /** @type {{ dx?: number, dy?: number, order?: number, seat?: string }} */ o = {}) =>
    b.furn(kind, fx(lx, FURNITURE[kind].footprint.w), ly, variant, { ...o, dx: fdx(o.dx) });
  const spot = (/** @type {SpotKind} */ kind, /** @type {number} */ lx, /** @type {number} */ ly, /** @type {Dir} */ dir, /** @type {SpotOpts} */ o = {}) =>
    b.spot(kind, fx(lx), ly, fdir(dir), { ...o, dx: fdx(o.dx) });
  /** A seat; `dirVariant` = the furniture's variant is the direction itself (armchair, cafe chair). */
  const seat = (
    /** @type {SpotKind} */ kind,
    /** @type {FurnitureKind} */ fk,
    /** @type {number} */ lx,
    /** @type {number} */ ly,
    /** @type {Dir} */ dir,
    /** @type {string | undefined} */ variant = undefined,
    /** @type {SpotOpts & { order?: number }} */ o = {},
    dirVariant = false,
  ) => b.seat(kind, fk, fx(lx), ly, fdir(dir), dirVariant ? fdir(dir) : variant, { ...o, dx: fdx(o.dx) });
  const wallItem = (/** @type {FurnitureKind} */ kind, /** @type {number} */ cx, /** @type {string | undefined} */ variant = undefined, /** @type {{ ly?: number, on?: "face" | "south", order?: number }} */ o = {}) =>
    b.wall(kind, mir ? 16 - cx : cx, variant, o);
  const rug = (/** @type {number} */ lx, /** @type {number} */ ly, /** @type {number} */ w, /** @type {number} */ h, /** @type {string} */ color, /** @type {number} */ seed) =>
    b.rug(fx(lx, w), ly, w, h, color, seed);

  // ---- floor: light porcelain (the restroom is the one that uses tile); a slight tone of the theme gives it identity
  b.floor("marble", 0, 0, 16, 12, room.seed);
  area.floorTint = theme.carpet;
  // a rug in the theme's colour under the row of desks (the room's identity)
  rug(1.5, 3.25, 7, 5.5, theme.carpet, room.seed);
  // a small rug at the entrance
  rug(DOOR_X - 0.25, north ? 9.5 : 2, DOOR_W + 0.5, 1.25, shade(theme.carpet2, -0.1), room.seed + 1);

  // ---- walls
  if (north) {
    b.face(0.5, 15, wall);
    b.south(0.5, 15, 11, wall, [door]);
  } else {
    b.face(0.5, 15, wall, [door]);
    b.south(0.5, 15, 11, { ...wall, exterior: true });
    // a door frame at the door's opening (the north wall's face shows the gap)
    b.wall("door_frame", DOOR_X + DOOR_W / 2, undefined, { order: 0.05 });
  }
  b.cap(0, 0, 0.5, 12, wall);
  b.cap(15.5, 0, 0.5, 12, wall);

  // ---- walkability
  b.walk(1, 2, 14, 9);
  area.door = north ? { x: rect.x + DOOR_X, y: rect.y + 11, w: DOOR_W, h: 1 } : { x: rect.x + DOOR_X, y: rect.y, w: DOOR_W, h: 2 };
  b.walk(area.door.x - rect.x, area.door.y - rect.y, area.door.w, area.door.h);

  // ---- wall items
  const signCx = north ? 8 : 10.5;
  area.signId = wallItem("sign", signCx, undefined, { order: 0.95 });
  if (north) {
    wallItem("whiteboard", 4.5, undefined, { order: 0.6 });
    wallItem("clock", 10, undefined, { order: 0.7 });
    wallItem("poster", 11.1, pick(POSTERS), { order: 0.5 });
    wallItem("window", 12.75, undefined, { order: 0.4 });
    // a switch beside the door, on the low wall (on the inside)
    wallItem("light_switch", DOOR_X - 0.5, "on", { ly: 12, on: "south", order: 0.8 });
    spot("switch", DOOR_X - 1, 10, "down", { dy: -1 });
  } else {
    wallItem("whiteboard", 2.5, undefined, { order: 0.6 });
    wallItem("light_switch", DOOR_X - 0.5, "on", { order: 0.8 });
    wallItem("clock", 12.3, undefined, { order: 0.7 });
    wallItem("poster", 13.35, pick(POSTERS), { order: 0.5 });
    spot("switch", DOOR_X - 1, 2, "up", { dy: -3 });
  }
  spot("whiteboard", north ? 4 : 2, 2, "up", { dx: 8, dy: 2 });

  // ---- one row of up to four desks (decision 8 of 2026-12-21, backlog T-wl-31): desks at lx 1, 3, 5 and 7 of row 5, their chairs below facing up
  const deskV = theme.deskVariant;
  const chairV = theme.chairVariant;
  for (let i = 0; i < 4; i++) {
    const lx = 1 + i * 2;
    const front = furn("desk", lx, 5, deskV, { order: 0.4 + i * 0.05, seat: `S${i}` });
    seat("desk", "office_chair", lx, 6, "up", chairV, { dx: TILE / 2, deskId: front, rank: i, side: "S", order: 0.6 + i * 0.03 });
  }
  furn("trash_bin", 9, 6, undefined, { order: 0.7 });

  // ---- the meeting corner (extra seats for sub-agents: stools or armchairs)
  if (v.meeting === "table") {
    furn("meeting_table", 10, 5, undefined, { order: 0.45 });
    seat("stool", "stool", 10, 4, "down", undefined, { order: 0.65 });
    seat("stool", "stool", 12, 4, "down", undefined, { order: 0.66 });
    seat("stool", "stool", 10, 7, "up", undefined, { order: 0.67 });
    seat("stool", "stool", 12, 7, "up", undefined, { order: 0.68 });
  } else if (v.meeting === "round") {
    // two small round tables with two stools each (diagonal, so that one can move between them)
    furn("cafe_table", 11, 4, undefined, { order: 0.45 });
    seat("stool", "stool", 10, 4, "right", undefined, { order: 0.65 });
    seat("stool", "stool", 12, 4, "left", undefined, { order: 0.66 });
    furn("cafe_table", 11, 7, undefined, { order: 0.46 });
    seat("stool", "stool", 10, 7, "right", undefined, { order: 0.67 });
    seat("stool", "stool", 12, 7, "left", undefined, { order: 0.68 });
    furn("plant_small", 12, 5, pick(PLANTS_SMALL), { order: 0.47 });
  } else {
    // a nook with armchairs and beanbags around a coffee table (no meeting table)
    rug(9.6, 3.7, 4.8, 4.6, shade(theme.carpet2, 0.25), room.seed + 2);
    furn("coffee_table", 10, 5, undefined, { order: 0.45 });
    seat("nook", "armchair", 9, 5, "right", undefined, { order: 0.65 }, true);
    seat("nook", "armchair", 12, 5, "left", undefined, { order: 0.66 }, true);
    seat("nook", "beanbag", 10, 7, "up", pick(BEANBAGS), { order: 0.67 });
    seat("nook", "beanbag", 11, 7, "up", pick(BEANBAGS), { order: 0.68 });
    seat("nook", "beanbag", 11, 3, "down", pick(BEANBAGS), { order: 0.69 });
  }

  // ---- support: a shelf on the north wall (not covering the board, the sign or the window) and a column by the wall
  const tall = pick(PLANTS_TALL);
  const shelfX = north ? 1 : 4;
  furn("bookshelf", shelfX, 2, undefined, { order: 0.25 });
  spot("shelf", shelfX, 3, "up", { dx: 8, dy: -2 });
  furn("plant_tall", 14, 2, tall, { order: 0.2 });
  if (north) spot("window", 12, 2, "up", { dx: 12, dy: 1 });
  else furn("plant_small", 1, 2, pick(PLANTS_SMALL), { order: 0.22 });
  const column = Math.floor(rng() * 3);
  if (column === 0) {
    furn("binder_shelf", 14, 4, undefined, { order: 0.3 });
    furn("printer", 14, 6, undefined, { order: 0.32 });
    furn("floor_lamp", 14, 8, undefined, { order: 0.34 });
  } else if (column === 1) {
    furn("binder_shelf", 14, 4, undefined, { order: 0.3 });
    furn("binder_shelf", 14, 5, undefined, { order: 0.31 });
    furn("floor_lamp", 14, 8, undefined, { order: 0.34 });
  } else {
    furn("floor_lamp", 14, 4, undefined, { order: 0.3 });
    furn("filing_cabinet", 14, 6, undefined, { order: 0.32 });
    furn("plant_tall", 14, 8, pick(PLANTS_TALL), { order: 0.34 });
  }

  // ---- the corners of the lower part (rows 9-10; the door's passage, columns 6-9, stays free)
  corner(v.left, "left");
  corner(v.right, "right");

  /**
   * @param {CornerStyle} style
   * @param {"left" | "right"} where
   * @returns {void}
   */
  function corner(style, where) {
    // the left zone takes columns 1-5; the right one, 10-14
    const x0 = where === "left" ? 1 : 10;
    const o = 0.2 + (where === "left" ? 0 : 0.05);
    switch (style) {
      case "rest": {
        // a rest corner: a rug, two beanbags (also extra seats) and plants
        rug(x0 + 0.5, 8.85, 4, 2, shade(theme.carpet, 0.35), room.seed + 3);
        seat("nook", "beanbag", x0 + 1, 10, "up", pick(BEANBAGS), { order: o + 0.4 });
        seat("nook", "beanbag", x0 + 3, 10, "up", pick(BEANBAGS), { order: o + 0.41 });
        furn("plant_small", x0 + 2, 10, pick(PLANTS_SMALL), { order: o });
        furn("plant_tall", where === "left" ? x0 : x0 + 4, 10, pick(PLANTS_TALL), { order: o + 0.01 });
        return;
      }
      case "print": {
        // a print station with a binder shelf and a filing cabinet
        furn("printer", x0, 10, undefined, { order: o });
        furn("binder_shelf", x0 + 1, 10, undefined, { order: o + 0.01 });
        furn("binder_shelf", x0 + 2, 10, undefined, { order: o + 0.02 });
        furn("filing_cabinet", x0 + 3, 10, undefined, { order: o + 0.03 });
        furn("trash_bin", x0 + 4, 10, undefined, { order: o + 0.04 });
        return;
      }
      case "green": {
        // a green corner with a lamp and a reading armchair
        furn("plant_tall", x0, 10, pick(PLANTS_TALL), { order: o });
        furn("floor_lamp", x0 + 1, 10, undefined, { order: o + 0.01 });
        seat("nook", "armchair", x0 + 2, 10, "up", undefined, { order: o + 0.4 }, true);
        furn("plant_small", x0 + 3, 10, pick(PLANTS_SMALL), { order: o + 0.02 });
        furn("plant_tall", x0 + 4, 10, pick(PLANTS_TALL), { order: o + 0.03 });
        return;
      }
      case "standdesk": {
        // a standing desk with a laptop (a standing work place, facing the camera)
        furn("cafe_table", x0 + 2, 10, undefined, { order: o });
        spot("stand", x0 + 2, 9, "down", { dy: -1 });
        furn("plant_small", x0 + 4, 10, pick(PLANTS_SMALL), { order: o + 0.01 });
        furn("trash_bin", x0, 10, undefined, { order: o + 0.02 });
        return;
      }
      case "stands": {
        // standing points by the mobile board or the low shelf
        furn("filing_cabinet", x0 + 4, 10, undefined, { order: o });
        furn("plant_small", x0, 10, pick(PLANTS_SMALL), { order: o + 0.01 });
        spot("stand", x0 + 1, 9, "up", { dy: -2 });
        spot("stand", x0 + 2, 9, "up", { dy: -2 });
        return;
      }
    }
  }

  // standing points (sub-agents with no seat work here; they also serve for talking)
  spot("stand", 9, 3, "left");
  spot("stand", 1, 7, "right");
  spot("stand", 13, 9, "up", { dy: -2 });

  // ---- shading when the light is off (north rooms: the low south wall stays light)
  const p = { x: rect.x * TILE, y: rect.y * TILE, w: rect.w * TILE, h: rect.h * TILE };
  area.shade = north ? { x: p.x, y: p.y, w: p.w, h: p.h - TILE } : { x: p.x, y: p.y, w: p.w, h: p.h };
  return b.build();
}
