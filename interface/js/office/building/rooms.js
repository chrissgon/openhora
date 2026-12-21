// @ts-check
// The two rooms Habblaud's building lacks, the Archive and the control room, drawn in code with the builder, in the style of the ported core rooms.
// Their contents are an assumption (open decision 7 of the plan): the shell is Habblaud's, the furniture is a choice of this repository.
import { COL_W, NORTH_Y, ROOM_H, SOUTH_Y, TILE } from "./constants.js";
import { AreaBuilder } from "./builder.js";
/** @typedef {import("../art/api.js").WallStyle} WallStyle */
/** @typedef {import("./types.js").AreaLayout} AreaLayout */

export const ARCHIVE_ID = "core:archive";
export const CONTROL_ID = "core:control";

/** @type {WallStyle} */
const ARCHIVE_WALL = { base: "#e8e1d3", trim: "#8a7456", pattern: "wood_panel" };
/** @type {WallStyle} */
const CONTROL_WALL = { base: "#dfe3ea", trim: "#7d8796", pattern: "plain" };

/**
 * The Archive: column 0, south (where Habblaud keeps the restroom). Shelves along the north wall, a reading table, filing cabinets.
 * @returns {AreaLayout}
 */
export function layoutArchive() {
  const b = new AreaBuilder(ARCHIVE_ID, "archive", { x: 0, y: SOUTH_Y, w: COL_W, h: ROOM_H });
  const wall = ARCHIVE_WALL;
  b.floor("wood", 0, 0, 16, 12, 201);
  b.face(0.5, 15, wall, [{ lx: 7, w: 2 }]);
  b.wall("door_frame", 8, undefined, { order: 0.05 });
  b.south(0.5, 15, 11, { ...wall, exterior: true });
  b.cap(0, 0, 0.5, 12, wall);
  b.cap(15.5, 0, 0.5, 12, wall);
  b.walk(1, 2, 14, 9);
  b.walk(7, 0, 2, 2);
  b.area.door = { x: 0 + 7, y: SOUTH_Y, w: 2, h: 2 };

  // shelves along the north wall (columns 7 and 8 stay free: the door's tiles and the tile in front of them)
  for (const lx of [1, 3, 5]) b.furn("bookshelf", lx, 2, undefined, { order: 0.25 + lx * 0.01 });
  for (let lx = 9; lx <= 14; lx++) b.furn("binder_shelf", lx, 2, undefined, { order: 0.3 + (lx - 9) * 0.01 });
  for (const lx of [2, 4, 10, 12]) b.spot("shelf", lx, 3, "up", { dy: -2 });

  // a reading table with stools on both long sides
  b.rug(4.5, 5.2, 4, 3.6, "#7a5c3e", 203);
  b.furn("meeting_table", 5, 6, undefined, { order: 0.45 });
  for (const lx of [5, 6, 7]) b.seat("stool", "stool", lx, 5, "down", undefined, { order: 0.65 + (lx - 5) * 0.01 });
  for (const lx of [5, 6, 7]) b.seat("stool", "stool", lx, 8, "up", undefined, { order: 0.68 + (lx - 5) * 0.01 });

  for (const [lx, ly] of [[1, 6], [1, 7], [14, 6], [14, 7]]) b.furn("filing_cabinet", lx, ly, undefined, { order: 0.35 });
  b.furn("plant_tall", 1, 10, "ficus", { order: 0.2 });
  b.furn("plant_tall", 14, 10, "monstera", { order: 0.21 });
  b.wall("clock", 11.5, undefined, { order: 0.7 });
  return b.build();
}

/**
 * The control room: column 1, north (where Habblaud keeps the cafe). A console of three desks, a board for the routines, a screen for the devices.
 * @returns {AreaLayout}
 */
export function layoutControl() {
  const b = new AreaBuilder(CONTROL_ID, "control", { x: COL_W, y: NORTH_Y, w: COL_W, h: ROOM_H });
  const wall = CONTROL_WALL;
  b.floor("concrete", 0, 0, 16, 12, 501);
  b.face(0.5, 15, wall);
  b.south(0.5, 15, 11, wall, [{ lx: 7, w: 2 }]);
  b.cap(0, 0, 0.5, 12, wall);
  b.cap(15.5, 0, 0.5, 12, wall);
  b.walk(1, 2, 14, 9);
  b.walk(7, 11, 2, 1);
  b.area.door = { x: COL_W + 7, y: NORTH_Y + 11, w: 2, h: 1 };

  // the console: three desks, each with a grey chair below it
  for (const [i, lx] of [3, 6, 9].entries()) {
    b.furn("desk", lx, 5, undefined, { order: 0.4 + i * 0.05 });
    b.seat("desk", "office_chair", lx, 6, "up", "gray", { dx: TILE / 2, order: 0.6 + i * 0.03 });
  }
  b.furn("filing_cabinet", 1, 2, undefined, { order: 0.3 });
  b.furn("filing_cabinet", 2, 2, undefined, { order: 0.31 });
  b.furn("printer", 1, 7, undefined, { order: 0.32 });
  b.furn("trash_bin", 12, 6, undefined, { order: 0.7 });
  b.furn("plant_tall", 14, 10, "ficus", { order: 0.2 });

  // the wall: the whiteboard (where the routines calendar hangs), the screen of the devices, the way to the paired devices, the clock
  b.wall("whiteboard", 4.5, undefined, { order: 0.6 });
  b.spot("whiteboard", 4, 2, "up", { dx: 8, dy: 2 });
  b.wall("tv", 9, undefined, { order: 0.5 });
  b.wall("door_frame", 13.5, undefined, { order: 0.05 });
  b.wall("clock", 11.5, undefined, { order: 0.7 });
  return b.build();
}
