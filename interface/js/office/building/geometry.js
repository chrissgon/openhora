// @ts-check
// Ported from habblaud (the repository marmottajr/habblaud on GitHub), commit faa1a01, client/src/world/layout/geometry.ts. MIT License, Copyright (c) 2026 Márcio Junior. // validate: allow english-only -- the copyright holder's name
// Changes: TypeScript types moved into JSDoc, comments translated to English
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

// The building's geometry: the mapping of slots, columns and rectangles. Pure and testable.
import { BUILDING_H, COL_W, CORE_COLS, CORRIDOR_H, CORRIDOR_Y, NORTH_Y, ROOM_H, SOUTH_Y, TILE } from "./constants.js";
/** @typedef {import("./types.js").TileRect} TileRect */

/** @typedef {"north" | "south"} Side */

/**
 * The building's column (0 = the first core column) taken by the slot of a project room.
 * @param {number} slot
 * @returns {number}
 */
export function slotColumn(slot) {
  return CORE_COLS + Math.floor(Math.max(0, slot) / 2);
}

/**
 * An even slot is north of the corridor; an odd one is south.
 * @param {number} slot
 * @returns {Side}
 */
export function slotSide(slot) {
  return Math.max(0, slot) % 2 === 0 ? "north" : "south";
}

/**
 * The rectangle (tiles) of a room in a column and on a side.
 * @param {number} col
 * @param {Side} side
 * @returns {TileRect}
 */
export function cellRect(col, side) {
  return { x: col * COL_W, y: side === "north" ? NORTH_Y : SOUTH_Y, w: COL_W, h: ROOM_H };
}

/** @param {number} slot @returns {TileRect} */
export function slotRect(slot) {
  return cellRect(slotColumn(slot), slotSide(slot));
}

/**
 * The slot of a project column and side (the inverse of slotColumn and slotSide).
 * @param {number} col
 * @param {Side} side
 * @returns {number}
 */
export function slotAt(col, side) {
  return (col - CORE_COLS) * 2 + (side === "north" ? 0 : 1);
}

/**
 * The building's total columns for a set of slots in use (at least 1 project column).
 * @param {Iterable<number>} slots
 * @returns {number}
 */
export function columnsFor(slots) {
  let maxCol = 0;
  for (const s of slots) maxCol = Math.max(maxCol, Math.floor(Math.max(0, s) / 2));
  return CORE_COLS + maxCol + 1;
}

/** @param {number} cols @returns {TileRect} */
export function corridorRect(cols) {
  return { x: 0, y: CORRIDOR_Y, w: cols * COL_W, h: CORRIDOR_H };
}

/** @param {number} cols @returns {TileRect} */
export function buildingRect(cols) {
  return { x: 0, y: 0, w: cols * COL_W, h: BUILDING_H };
}

/** @param {TileRect} r @returns {{ x: number, y: number, w: number, h: number }} */
export function rectPx(r) {
  return { x: r.x * TILE, y: r.y * TILE, w: r.w * TILE, h: r.h * TILE };
}

/** @param {TileRect} r @param {number} tx @param {number} ty @returns {boolean} */
export function inRect(r, tx, ty) {
  return tx >= r.x && ty >= r.y && tx < r.x + r.w && ty < r.y + r.h;
}
