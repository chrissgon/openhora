// @ts-check
// The walk cells of a building: the logic of Habblaud's paintArea on a plain array (the walk grid and the path search are WP-3's).
import { BUILDING_H, COL_W } from "./constants.js";
import { furnitureBlocks, furnitureIsSeat } from "./builder.js";
import { FURNITURE } from "../art/api.js";
/** @typedef {import("./types.js").AreaLayout} AreaLayout */

export const BLOCKED = 0;
export const FREE = 1;
export const SEAT = 2;

/**
 * @typedef {object} Cells
 * @property {number} w Width in tiles.
 * @property {number} h Height in tiles.
 * @property {Uint8Array} cells 0 blocked, 1 free, 2 seat (free but avoided); row by row.
 */

/**
 * Marks the walkable cells of every area, then the blocked ones and the seats, area by area in the order given.
 * @param {readonly AreaLayout[]} areas
 * @param {number} cols
 * @returns {Cells}
 */
export function cellsOf(areas, cols) {
  const w = cols * COL_W;
  const h = BUILDING_H;
  const cells = new Uint8Array(w * h);
  /** @param {number} x @param {number} y @param {number} v */
  const set = (x, y, v) => {
    if (x >= 0 && y >= 0 && x < w && y < h) cells[y * w + x] = v;
  };
  /** @param {number} x @param {number} y */
  const get = (x, y) => (x >= 0 && y >= 0 && x < w && y < h ? cells[y * w + x] : BLOCKED);
  /** @param {number} x @param {number} y @param {number} rw @param {number} rh @param {number} v */
  const fill = (x, y, rw, rh, v) => {
    for (let yy = y; yy < y + rh; yy++) for (let xx = x; xx < x + rw; xx++) set(xx, yy, v);
  };
  for (const area of areas) {
    for (const r of area.walkable) fill(r.x, r.y, r.w, r.h, FREE);
    for (const r of area.blocked ?? []) fill(r.x, r.y, r.w, r.h, BLOCKED);
    for (const f of area.furniture) {
      const def = FURNITURE[f.kind];
      if (def.mount !== "floor") continue;
      const { w: fw, h: fh } = def.footprint;
      if (furnitureBlocks(f.kind)) fill(f.tx, f.ty, fw, fh, BLOCKED);
      else if (furnitureIsSeat(f.kind)) {
        for (let y = f.ty; y < f.ty + fh; y++) for (let x = f.tx; x < f.tx + fw; x++) if (get(x, y) === FREE) set(x, y, SEAT);
      }
    }
  }
  return { w, h, cells };
}
