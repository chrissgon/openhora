// @ts-check
// Ported from habblaud (the repository marmottajr/habblaud on GitHub), commit faa1a01, client/src/world/layout/builder.ts. MIT License, Copyright (c) 2026 Márcio Junior. // validate: allow english-only -- the copyright holder's name
// Changes: TypeScript types moved into JSDoc, comments translated to English; the class's private members are plain members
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

// The area builder, in LOCAL coordinates (tiles relative to the area's corner). It turns everything into absolute coordinates and records the spots consistently.
import { FURNITURE } from "../art/api.js";
import { FOOT_DX, FOOT_DY, TILE } from "./constants.js";
/** @typedef {import("../art/api.js").Dir} Dir */
/** @typedef {import("../art/api.js").FloorKind} FloorKind */
/** @typedef {import("../art/api.js").FurnitureKind} FurnitureKind */
/** @typedef {import("../art/api.js").WallStyle} WallStyle */
/** @typedef {import("./types.js").AreaKind} AreaKind */
/** @typedef {import("./types.js").AreaLayout} AreaLayout */
/** @typedef {import("./types.js").Doorway} Doorway */
/** @typedef {import("./types.js").FurniturePlacement} FurniturePlacement */
/** @typedef {import("./types.js").SpotDef} SpotDef */
/** @typedef {import("./types.js").SpotKind} SpotKind */
/** @typedef {import("./types.js").TileRect} TileRect */

/** Feet of whoever sits: px above the seat's base. */
export const SEAT_FOOT_DY = 3;
/** Extra depth of whoever sits (just after the seat, before the backrest). */
export const SEATED_SORT_BIAS = 0.25;

/**
 * @typedef {object} SpotOpts
 * @property {number} [dx] Offset of the final position (px).
 * @property {number} [dy]
 * @property {boolean} [seated]
 * @property {string} [furnitureId]
 * @property {number} [sortY]
 * @property {string} [group]
 * @property {string} [deskId]
 * @property {number} [rank]
 * @property {"S" | "N"} [side]
 * @property {number} [x] Absolute final position in px (replaces the calculation from the tile).
 * @property {number} [y]
 */

/** @typedef {{ dx?: number, dy?: number, order?: number, seat?: string }} FurnOpts */
/** @typedef {{ ly?: number, on?: "face" | "south", order?: number }} WallOpts */
/** @typedef {{ lx: number, w: number }} LocalDoorway */

export class AreaBuilder {
  /**
   * @param {string} id
   * @param {AreaKind} kind
   * @param {TileRect} rect
   */
  constructor(id, kind, rect) {
    /** @type {AreaLayout} */
    this.area = { id, kind, rect, floors: [], rugs: [], walls: [], wallItems: [], furniture: [], spots: [], walkable: [] };
    /** @type {number} */
    this.seq = 0;
  }

  get x0() {
    return this.area.rect.x;
  }

  get y0() {
    return this.area.rect.y;
  }

  /** The absolute px of a local coordinate in tiles (fractions allowed). @param {number} lx */
  px(lx) {
    return (this.x0 + lx) * TILE;
  }

  /** @param {number} ly */
  py(ly) {
    return (this.y0 + ly) * TILE;
  }

  /**
   * @param {FloorKind} kind
   * @param {number} lx
   * @param {number} ly
   * @param {number} w
   * @param {number} h
   * @param {number} seed
   * @param {string} [tint]
   * @param {string} [tint2]
   */
  floor(kind, lx, ly, w, h, seed, tint, tint2) {
    this.area.floors.push({ kind, x: this.px(lx), y: this.py(ly), w: w * TILE, h: h * TILE, seed, tint, tint2 });
    return this;
  }

  /** @param {number} lx @param {number} ly @param {number} w @param {number} h @param {string} color @param {number} seed */
  rug(lx, ly, w, h, color, seed) {
    this.area.rugs.push({ x: Math.round(this.px(lx)), y: Math.round(this.py(ly)), w: Math.round(w * TILE), h: Math.round(h * TILE), color, seed });
    return this;
  }

  /**
   * The north wall's face (2 tiles) between lx and lx+w (local tiles, fractions allowed).
   * @param {number} lx
   * @param {number} w
   * @param {WallStyle} style
   * @param {LocalDoorway[]} [doorways]
   * @param {number} [ly]
   */
  face(lx, w, style, doorways = [], ly = 0) {
    this.area.walls.push({ kind: "face", x: this.px(lx), y: this.py(ly), w: w * TILE, style, doorways: this.doors(doorways) });
    return this;
  }

  /** @param {number} lx @param {number} w @param {number} ly @param {WallStyle} style @param {LocalDoorway[]} [doorways] */
  south(lx, w, ly, style, doorways = []) {
    this.area.walls.push({ kind: "south", x: this.px(lx), y: this.py(ly), w: w * TILE, style, doorways: this.doors(doorways) });
    return this;
  }

  /** @param {number} lx @param {number} ly @param {number} w @param {number} h @param {WallStyle} style */
  cap(lx, ly, w, h, style) {
    this.area.walls.push({ kind: "cap", x: this.px(lx), y: this.py(ly), w: w * TILE, h: h * TILE, style });
    return this;
  }

  /** @param {LocalDoorway[]} list @returns {Doorway[] | undefined} */
  doors(list) {
    return list.length ? list.map((d) => ({ x: this.px(d.lx), w: d.w * TILE })) : undefined;
  }

  /**
   * A wall item centred on `lcx` (local tiles). `ly` = the local row of the baseboard (default 2 = the base of the north face).
   * @param {FurnitureKind} kind
   * @param {number} lcx
   * @param {string} [variant]
   * @param {WallOpts} [opts]
   * @returns {string}
   */
  wall(kind, lcx, variant, opts = {}) {
    const id = `${this.area.id}#w${this.seq++}:${kind}`;
    this.area.wallItems.push({
      id,
      kind,
      variant,
      cx: Math.round(this.px(lcx)),
      baseY: this.py(opts.ly ?? 2),
      on: opts.on ?? "face",
      order: opts.order ?? 0.5,
    });
    return id;
  }

  /**
   * A piece of floor furniture with the footprint's top left corner at (lx, ly).
   * @param {FurnitureKind} kind
   * @param {number} lx
   * @param {number} ly
   * @param {string} [variant]
   * @param {FurnOpts} [opts]
   * @returns {string}
   */
  furn(kind, lx, ly, variant, opts = {}) {
    const id = `${this.area.id}#f${this.seq++}:${kind}`;
    /** @type {FurniturePlacement} */
    const f = {
      id,
      kind,
      variant,
      tx: this.x0 + lx,
      ty: this.y0 + ly,
      dx: opts.dx,
      dy: opts.dy,
      order: opts.order ?? 0.5,
      seat: opts.seat,
    };
    this.area.furniture.push(f);
    return id;
  }

  /**
   * A spot approached from the local tile (lx, ly). The default final position = the feet on the tile.
   * @param {SpotKind} kind
   * @param {number} lx
   * @param {number} ly
   * @param {Dir} dir
   * @param {SpotOpts} [opts]
   * @returns {SpotDef}
   */
  spot(kind, lx, ly, dir, opts = {}) {
    const tx = this.x0 + lx;
    const ty = this.y0 + ly;
    /** @type {SpotDef} */
    const s = {
      id: `${this.area.id}#s${this.seq++}:${kind}`,
      kind,
      areaId: this.area.id,
      tx,
      ty,
      x: opts.x ?? tx * TILE + FOOT_DX + (opts.dx ?? 0),
      y: opts.y ?? ty * TILE + FOOT_DY + (opts.dy ?? 0),
      dir,
      seated: opts.seated,
      furnitureId: opts.furnitureId,
      sortY: opts.sortY,
      group: opts.group,
      deskId: opts.deskId,
      rank: opts.rank,
      side: opts.side,
    };
    this.area.spots.push(s);
    return s;
  }

  /**
   * A seat (chair, stool, armchair...) on the local tile (lx, ly). The figure approaches by the seat's own tile and snaps to the seat's position (with an optional `dx` in px).
   * @param {SpotKind} kind
   * @param {FurnitureKind} furnitureKind
   * @param {number} lx
   * @param {number} ly
   * @param {Dir} dir
   * @param {string} [variant]
   * @param {SpotOpts & { order?: number, noFurniture?: boolean }} [opts]
   * @returns {SpotDef}
   */
  seat(kind, furnitureKind, lx, ly, dir, variant, opts = {}) {
    const furnitureId = opts.noFurniture ? opts.furnitureId : this.furn(furnitureKind, lx, ly, variant, { dx: opts.dx, order: opts.order });
    const base = this.py(ly + 1);
    return this.spot(kind, lx, ly, dir, {
      ...opts,
      furnitureId,
      seated: true,
      x: this.px(lx) + TILE / 2 + (opts.dx ?? 0),
      y: base - SEAT_FOOT_DY + (opts.dy ?? 0),
      sortY: base + SEATED_SORT_BIAS,
    });
  }

  /** @param {number} lx @param {number} ly @param {number} w @param {number} h */
  walk(lx, ly, w, h) {
    this.area.walkable.push({ x: this.x0 + lx, y: this.y0 + ly, w, h });
    return this;
  }

  /** @param {number} lx @param {number} ly @param {number} w @param {number} h */
  block(lx, ly, w, h) {
    (this.area.blocked ??= []).push({ x: this.x0 + lx, y: this.y0 + ly, w, h });
    return this;
  }

  /** @returns {AreaLayout} */
  build() {
    return this.area;
  }
}

/**
 * The tiles blocked by a piece of floor furniture.
 * @param {FurnitureKind} kind
 * @returns {boolean}
 */
export function furnitureBlocks(kind) {
  const def = FURNITURE[kind];
  return def.mount === "floor" && def.blocks;
}

/**
 * The seat tiles (walkable, but avoided by the path search).
 * @param {FurnitureKind} kind
 * @returns {boolean}
 */
export function furnitureIsSeat(kind) {
  const def = FURNITURE[kind];
  return def.mount === "floor" && !!def.seat;
}
