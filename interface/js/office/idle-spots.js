// @ts-check
// The places of the idle life, from the building's plan: the homes where an idle figure rests (the break room's floor), and the spots the idle director may
// use, a whitelist of the break room's, the Reception's, the Archive's and each area room's objects, plus one spot by the date's decor in each area room.
// New code for the interface (the spots themselves are the plan's, ported from Habblaud). Pure: no document, no timer, no clock.
import { CHAR_AX, CHAR_AY } from "./art/character/render.js";
import { FREE } from "./building/cells.js";
import { FOOT_DX, FOOT_DY, TILE } from "./building/constants.js";

/** @typedef {import("./art/api.js").Dir} Dir */
/** @typedef {import("./building/types.js").SpotDef} SpotDef */
/** @typedef {{ rooms: import("./building/plan.js").PlanRoom[], cells: import("./building/cells.js").Cells }} PlanLike */
/**
 * A spot of the idle life: the plan's spot with what the director needs. `tx`, `ty` are the spot's absolute tiles and `x`, `y` its foot point in building
 * pixels; `areaId` is "break", "reception", "archive" or an area room's key; `depth` is the sort line (the spot's own, else its foot line) in building pixels.
 * @typedef {{ id: string, kind: string, group?: string, areaId: string, tx: number, ty: number, dir: Dir, seated: boolean, x: number, y: number, depth: number }} IdleSpot
 */

/** The break room's id, as the plan's spots carry it. */
const BREAK_AREA = "core:break-room";

/** The spot kinds the director may use, by the plan's room role (every other spot of the plan is left out). */
const WHITELIST = Object.freeze({
  break: ["coffee", "fridge", "sofa", "armchair", "beanbag", "pingpong", "watch", "talk"],
  reception: ["water", "talk"],
  archive: ["shelf"],
  area: ["shelf", "window"],
});

/**
 * The tiles every spot of the plan is approached from, as "x,y" keys.
 * @param {PlanLike} plan
 * @returns {Set<string>}
 */
function approachTiles(plan) {
  /** @type {Set<string>} */
  const taken = new Set();
  for (const room of plan.rooms) for (const s of room.layout.spots) taken.add(`${s.tx},${s.ty}`);
  return taken;
}

/** @param {number} a @param {number} b @returns {number} */
function gcd(a, b) {
  return b === 0 ? a : gcd(b, a % b);
}

/**
 * Where an idle figure rests: every tile of the break room's floor (from local row 2) that is walkable, is no spot's approach tile and falls on the
 * chequer (x + y even), each as a standing spot, listed in a spread order (a stride through the row-major list).
 * @param {PlanLike} plan
 * @returns {SpotDef[]}
 */
export function homesOf(plan) {
  const room = plan.rooms.find((r) => r.role === "break");
  if (!room) return [];
  const taken = approachTiles(plan);
  const { x, y, w, h } = room.layout.rect;
  const { w: cw, cells } = plan.cells;
  /** @type {SpotDef[]} */
  const rows = [];
  for (let ty = y + 2; ty < y + h; ty++) {
    for (let tx = x; tx < x + w; tx++) {
      if (cells[ty * cw + tx] !== FREE || taken.has(`${tx},${ty}`) || (tx + ty) % 2 !== 0) continue;
      rows.push({ id: `home:${tx},${ty}`, kind: "stand", areaId: BREAK_AREA, tx, ty, x: tx * TILE + FOOT_DX, y: ty * TILE + FOOT_DY, dir: "down" });
    }
  }
  // the agents take the homes in this order: a stride through the row-major list, so the first few are spread over the room and not in a row along its wall
  let stride = Math.max(1, Math.round(rows.length * 0.39));
  while (stride < rows.length && gcd(stride, rows.length) !== 1) stride += 1;
  /** @type {SpotDef[]} */
  const out = [];
  for (let i = 0; i < rows.length; i++) out.push(rows[(i * stride) % rows.length]);
  return out;
}

/**
 * The tile nearest to a point where a figure may stand (a walkable cell that is no spot's approach tile): by rings of growing Manhattan distance, row-major
 * inside a ring.
 * @param {PlanLike} plan @param {Set<string>} taken @param {number} tx @param {number} ty @param {{ x: number, y: number, w: number, h: number }} rect the room's tiles: no tile outside them
 * @returns {{ tx: number, ty: number } | null}
 */
function nearestFree(plan, taken, tx, ty, rect) {
  const { w, h, cells } = plan.cells;
  const limit = w + h;
  for (let d = 0; d <= limit; d++) {
    for (let dy = -d; dy <= d; dy++) {
      const rest = d - Math.abs(dy);
      const dxs = rest === 0 ? [0] : [-rest, rest];
      for (const dx of dxs) {
        const x = tx + dx;
        const y = ty + dy;
        if (x < rect.x || y < rect.y || x >= rect.x + rect.w || y >= rect.y + rect.h) continue;
        if (cells[y * w + x] !== FREE || taken.has(`${x},${y}`)) continue;
        return { tx: x, ty: y };
      }
    }
  }
  return null;
}

/**
 * The spots the idle director may use, in the plan's room order. `decor` maps an area room's key to the box of its dress's first floor prop (building
 * pixels); each box gives its room one `decor` spot on the nearest free tile under it, facing up.
 * @param {PlanLike} plan
 * @param {Map<string, { x: number, y: number, w: number, h: number, foot: number }>} [decor]
 * @returns {IdleSpot[]}
 */
export function idleSpotsOf(plan, decor = new Map()) {
  /** @type {IdleSpot[]} */
  const out = [];
  const taken = approachTiles(plan);
  for (const room of plan.rooms) {
    const kinds = /** @type {Record<string, string[] | undefined>} */ (WHITELIST)[room.role];
    if (!kinds) continue;
    if (room.role === "area" && room.key === null) continue;
    const areaId = room.role === "break" ? "break" : room.role === "reception" ? "reception" : room.role === "archive" ? "archive" : /** @type {string} */ (room.key);
    for (const s of room.layout.spots) {
      if (!kinds.includes(s.kind)) continue;
      out.push({ id: s.id, kind: s.kind, ...(s.group ? { group: s.group } : {}), areaId, tx: s.tx, ty: s.ty, dir: s.dir, seated: Boolean(s.seated), x: s.x, y: s.y,
        depth: s.sortY ?? s.y });
    }
    if (room.role === "area" && room.key !== null) {
      const box = decor.get(room.key);
      if (!box) continue;
      const at = nearestFree(plan, taken, Math.floor((box.x + box.w / 2) / TILE), Math.floor((box.foot + 8) / TILE), room.layout.rect);
      if (!at) continue;
      const y = at.ty * TILE + FOOT_DY;
      out.push({ id: `decor:${room.key}`, kind: "decor", areaId: room.key, tx: at.tx, ty: at.ty, dir: "up", seated: false, x: at.tx * TILE + FOOT_DX, y, depth: y });
    }
  }
  return out;
}

/**
 * Where the dress's decor stands in each area room, from the pieces a figure can stand behind (`paintOccluders`, wherever they were painted): the box of the room's first floor prop,
 * by the room's key, in building pixels, with its foot line. Empty for pieces with no dress prop.
 * @param {{ rooms: { role: string, key: string | null }[] }} plan
 * @param {{ id: string, x: number, y: number, ay: number, buf: { w: number, h: number } }[]} pieces
 * @returns {Map<string, { x: number, y: number, w: number, h: number, foot: number }>}
 */
export function decorIn(plan, pieces) {
  /** @type {Map<string, { x: number, y: number, w: number, h: number, foot: number }>} */
  const out = new Map();
  plan.rooms.forEach((room, ri) => {
    if (room.role !== "area" || room.key === null) return;
    const piece = pieces.find((o) => o.id === `prop:${ri}:0`);
    if (piece) out.set(room.key, { x: piece.x, y: piece.y, w: piece.buf.w, h: piece.buf.h, foot: piece.ay });
  });
  return out;
}

/**
 * The idle spots as figure points of a building whose corner is `origin`: the figure's anchor is taken off, so a spot is where the figure's picture is placed.
 * @param {PlanLike} plan @param {Map<string, { x: number, y: number, w: number, h: number, foot: number }>} decor @param {{ x: number, y: number }} origin
 * @returns {IdleSpot[]}
 */
export const figureSpots = (plan, decor, origin) => idleSpotsOf(plan, decor).map((s) => ({ ...s, x: origin.x + s.x - CHAR_AX, y: origin.y + s.y - CHAR_AY, depth: origin.y + s.depth }));
