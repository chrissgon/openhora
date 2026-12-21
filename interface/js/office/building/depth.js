// @ts-check
// The depth of the building's world pieces: one rule for everything that stands on the floor (furniture, the dress's props, figures, the owl). A piece is
// sorted by its foot line (the bottom y of its footprint, in building pixels), the tie by x and then by a stable id, so that what stands lower on the picture
// covers what stands higher. Walls and wall items stay behind the floor's pieces and the rugs under all of them (the painter's earlier passes). New code for
// the interface in Habblaud's convention (`world/render/scene.ts`: a piece's `ay` is its footprint's bottom). Pure: no document, no storage.
import { FURNITURE } from "../art/api.js";
import { TILE } from "./constants.js";

/** @typedef {{ x: number, y: number, w: number, h: number }} Box */
/** @typedef {{ ay: number, ax: number, id: string, order?: number }} Footed a piece with its foot line (`ay`), the x of its middle (`ax`), a stable id and, for furniture, the build order (the layout's own tie-break, kept so that the plain building keeps its pixels) */

/**
 * The order of two floor pieces: foot line, then the build order where both have one (furniture; the dress's props have none), then x, then id.
 * @param {Footed} a
 * @param {Footed} b
 * @returns {number}
 */
export function compareDepth(a, b) {
  return a.ay - b.ay || (a.order !== undefined && b.order !== undefined ? a.order - b.order : 0) || a.ax - b.ax || (a.id < b.id ? -1 : a.id > b.id ? 1 : 0);
}

/**
 * The pieces from the back (north) to the front (south).
 * @template {Footed} T
 * @param {readonly T[]} pieces
 * @returns {T[]}
 */
export function sortByFoot(pieces) {
  return [...pieces].sort(compareDepth);
}

/**
 * Whether a figure standing at foot line `footY` is drawn over a piece whose foot line is `ay`: it covers it when it stands as low as the piece or lower.
 * @param {number} footY
 * @param {number} ay
 * @returns {boolean}
 */
export function figureCovers(footY, ay) {
  return footY >= ay;
}

/**
 * The tiles a floor prop stands on: the columns of its drawn box, and the rows of its lowest 16 px (the base of a tree or a snowman, the whole of a box on the floor).
 * @param {Box} drawn the prop's drawn box in building pixels
 * @returns {{ x0: number, x1: number, y0: number, y1: number }} the first and last tile column and row, in absolute tiles
 */
export function footTiles(drawn) {
  const bottom = drawn.y + drawn.h;
  return {
    x0: Math.floor(drawn.x / TILE),
    x1: Math.floor((drawn.x + drawn.w - 1) / TILE),
    y0: Math.floor((bottom - Math.min(drawn.h, TILE)) / TILE),
    y1: Math.floor((bottom - 1) / TILE),
  };
}

/**
 * The tiles every floor piece of a room covers, as "x,y" keys.
 * @param {import("./types.js").AreaLayout} layout
 * @returns {Set<string>}
 */
export function occupiedTiles(layout) {
  /** @type {Set<string>} */
  const taken = new Set();
  for (const f of layout.furniture) {
    const def = FURNITURE[f.kind];
    if (def.mount !== "floor") continue;
    for (let y = f.ty; y < f.ty + def.footprint.h; y++) for (let x = f.tx; x < f.tx + def.footprint.w; x++) taken.add(`${x},${y}`);
  }
  for (const s of layout.spots) taken.add(`${s.tx},${s.ty}`);
  return taken;
}

/**
 * Where the dress's floor props go in one room so that none stands on another piece's tiles: each prop keeps its place when its tiles are free, and otherwise
 * moves by whole tiles to the nearest place whose tiles are free (inside the room's floor, clear of the pieces and of the props already placed); with no such
 * place it keeps its own. The floor is the room's 14 by 9 tiles under the wall face.
 * @param {{ x: number, y: number, w: number, h: number }} roomTiles the room's rectangle in absolute tiles
 * @param {Set<string>} taken the tiles of the room's pieces (`occupiedTiles`); the props placed are added to it
 * @param {{ box: Box }[]} props each prop's drawn box in building pixels
 * @returns {{ dx: number, dy: number }[]} the shift of each prop, in px (a multiple of the tile)
 */
export function placeProps(roomTiles, taken, props) {
  const left = roomTiles.x + 1;
  const right = roomTiles.x + roomTiles.w - 2;
  const top = roomTiles.y + 2;
  const bottom = roomTiles.y + roomTiles.h - 2;
  return props.map((p) => {
    /** @param {number} sx @param {number} sy */
    const tilesAt = (sx, sy) =>
      footTiles({ x: p.box.x + sx * TILE, y: p.box.y + sy * TILE, w: p.box.w, h: p.box.h });
    /** @param {number} sx @param {number} sy */
    const free = (sx, sy) => {
      const t = tilesAt(sx, sy);
      if (t.x0 < left || t.x1 > right || t.y0 < top || t.y1 > bottom) return false;
      for (let y = t.y0; y <= t.y1; y++) for (let x = t.x0; x <= t.x1; x++) if (taken.has(`${x},${y}`)) return false;
      return true;
    };
    /** @param {number} sx @param {number} sy */
    const claim = (sx, sy) => {
      const t = tilesAt(sx, sy);
      for (let y = t.y0; y <= t.y1; y++) for (let x = t.x0; x <= t.x1; x++) taken.add(`${x},${y}`);
    };
    // the prop's own place first, then rings of growing distance (within a ring: north to south, then west to east, so the result never depends on the engine)
    for (let d = 0; d <= 12; d++) {
      for (let sy = -d; sy <= d; sy++) {
        for (let sx = -d; sx <= d; sx++) {
          if (Math.max(Math.abs(sx), Math.abs(sy)) !== d) continue;
          if (!free(sx, sy)) continue;
          claim(sx, sy);
          return { dx: sx * TILE, dy: sy * TILE };
        }
      }
    }
    return { dx: 0, dy: 0 };
  });
}
