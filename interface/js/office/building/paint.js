// @ts-check
// The painter of the building's interior (WP-1d): `paintInterior(plan, roomArt)` turns a plan (office/building/plan.js) into one picture of `plan.w` by
// `plan.h`, in Habblaud's order (floors, the floor's tint, rugs, walls, wall items, furniture), then the dress of the area rooms (the rug, the wall, the
// props, the wash) and the dark of a room whose lights are off. New code for the interface, over the ported art; pure: no document, no storage.
import { PixelBuf } from "../art/core/pixbuf.js";
import { hash32 } from "../art/core/rng.js";
import { renderFurniture } from "../art/furniture/index.js";
import { drawFloor, drawRug, drawSouthWall, drawWallFace, drawWallTop } from "../art/surfaces/draw.js";
import { FURNITURE as FURNITURE_TABLE } from "../art/api.js";
import { TILE } from "./constants.js";

/** @typedef {import("./plan.js").Plan} Plan */
/** @typedef {import("./plan.js").PlanRoom} PlanRoom */
/** @typedef {import("../art/decor/scenes.js").RoomArt} RoomArt */

/** The colour laid over a room whose lights are off (world-layout REQ-5's static state). */
const DARK = "#0f12208c";
/** The height of the wall face above the floor, in px: where an area room's floor begins. */
const FACE = 2 * TILE;

/**
 * Habblaud's `tintFloor`: a tenth of the tint's colour, mixed with white, multiplied over the rectangle (veins and grout stay).
 * @param {PixelBuf} dst
 * @param {{ x: number, y: number, w: number, h: number }} px
 * @param {string} color
 */
function tintFloor(dst, px, color) {
  const m = /^#?([0-9a-f]{6})$/i.exec(color.trim());
  if (!m) return;
  const n = parseInt(m[1], 16);
  const k = 0.1;
  const ch = (/** @type {number} */ v) => Math.round(255 + (v - 255) * k);
  const mul = [ch((n >> 16) & 255), ch((n >> 8) & 255), ch(n & 255)];
  const x1 = Math.min(dst.w, px.x + px.w);
  const y1 = Math.min(dst.h, px.y + px.h);
  for (let y = Math.max(0, px.y); y < y1; y++) {
    for (let x = Math.max(0, px.x); x < x1; x++) {
      const i = (y * dst.w + x) * 4;
      if (!dst.data[i + 3]) continue;
      for (let c = 0; c < 3; c++) dst.data[i + c] = Math.round((dst.data[i + c] * mul[c]) / 255);
    }
  }
}

/**
 * Habblaud's `wallItemOrigin`: where a wall item's sprite is drawn (its top left corner), on the face or on the low wall of a south wall.
 * @param {{ cx: number, baseY: number, on: "face" | "south" }} w
 * @param {{ buf: PixelBuf, ax: number, ay: number }} s
 * @returns {{ x: number, y: number }}
 */
function wallItemOrigin(w, s) {
  if (w.on === "south") {
    const b = s.buf.bounds() || { x: 0, y: 0, w: s.buf.w, h: s.buf.h };
    const top = w.baseY - TILE;
    return { x: Math.round(w.cx - (b.x + b.w / 2)), y: Math.round(top + 9 - (b.y + b.h / 2)) };
  }
  return { x: Math.round(w.cx - s.ax), y: Math.round(w.baseY - s.ay) };
}

/** @type {Record<string, number>} */
const WALL_ORDER = { face: 0, south: 1, cap: 2 };

/**
 * The building's interior, painted.
 * @param {Plan} plan
 * @param {RoomArt | null} roomArt the dress's art for the area rooms (DRESS-1's `roomArtOf`), or null for none
 * @returns {PixelBuf} `plan.w` by `plan.h`
 */
export function paintInterior(plan, roomArt) {
  const dst = new PixelBuf(plan.w, plan.h);
  const dressed = (/** @type {PlanRoom} */ room) => (room.role === "area" ? roomArt : null);
  const rooms = plan.rooms;

  // 1 to 4: the floors, their tint, the rugs, and the dress's rug
  for (const room of rooms) {
    const { layout, px } = room;
    for (const f of layout.floors) drawFloor(dst, f.kind, f.x, f.y, f.w, f.h, { seed: f.seed, tint: f.tint, tint2: f.tint2 });
    if (layout.floorTint) tintFloor(dst, px, layout.floorTint);
    for (const r of layout.rugs) drawRug(dst, r.x, r.y, r.w, r.h, r.color, r.seed);
    const art = dressed(room);
    if (art && art.rug) {
      const rug = art.rug();
      dst.draw(rug, px.x + Math.floor((px.w - rug.w) / 2), px.y + FACE + Math.floor((px.h - FACE - rug.h) / 2));
    }
  }

  // 5 and 6: the walls (face, south, cap) and the dress's wall along the face
  for (const room of rooms) {
    const { layout, px } = room;
    for (const w of [...layout.walls].sort((a, b) => WALL_ORDER[a.kind] - WALL_ORDER[b.kind])) {
      const opts = w.kind !== "cap" && w.doorways ? { doorways: w.doorways } : undefined;
      if (w.kind === "face") drawWallFace(dst, w.x, w.y, w.w, w.style, opts);
      else if (w.kind === "south") drawSouthWall(dst, w.x, w.y, w.w, w.style, opts);
      else drawWallTop(dst, w.x, w.y, w.w, w.h, w.style);
    }
    const art = dressed(room);
    if (art && art.wall) {
      const tile = art.wall();
      const from = px.x + 8;
      const to = px.x + px.w - 8;
      const face = layout.walls.find((w) => w.kind === "face");
      /** @type {[number, number][]} */
      let solid = [[from, to]];
      for (const d of face && face.doorways ? face.doorways : []) {
        solid = solid.flatMap(([a, b]) => (d.x + d.w <= a || d.x >= b ? [[a, b]] : [[a, Math.max(a, d.x)], [Math.min(b, d.x + d.w), b]]));
      }
      // tiled along the face from the first column, cropped at the end of each stretch; the doorway's span is skipped
      for (let x = from; x < to; x += tile.w) {
        for (const [a, b] of solid) {
          const x0 = Math.max(a, x);
          const x1 = Math.min(b, x + tile.w);
          if (x1 > x0) dst.draw(tile.crop(x0 - x, 0, x1 - x0, tile.h), x0, px.y);
        }
      }
    }
  }

  // 7: the wall items
  for (const room of rooms) {
    for (const it of room.layout.wallItems) {
      const s = renderFurniture(it.kind, it.variant === "wide" ? undefined : it.variant, 0, hash32(it.id)).base;
      const o = wallItemOrigin(it, s);
      dst.draw(s.buf, o.x, o.y);
    }
  }

  // 8: the furniture, from the north to the south, the build order breaking a tie
  /** @type {{ ay: number, order: number, id: string, kind: import("../art/api.js").FurnitureKind, variant: string | undefined, ax: number }[]} */
  const pieces = [];
  for (const room of rooms) {
    for (const f of room.layout.furniture) {
      const fp = footprintOf(f.kind);
      pieces.push({ ay: (f.ty + fp.h) * TILE + (f.dy ?? 0), order: f.order, id: f.id, kind: f.kind, variant: f.variant, ax: (f.tx + fp.w / 2) * TILE + (f.dx ?? 0) });
    }
  }
  pieces.sort((a, b) => a.ay - b.ay || a.order - b.order);
  for (const p of pieces) {
    const s = renderFurniture(p.kind, p.variant, 0, hash32(p.id));
    dst.draw(s.base.buf, p.ax - s.base.ax, p.ay - s.base.ay);
    if (s.front) dst.draw(s.front.buf, p.ax - s.front.ax, p.ay - s.front.ay);
  }

  // 9 to 11: the dress's props and wash, and the dark of a room with its lights off
  for (const room of rooms) {
    const { px } = room;
    const art = dressed(room);
    if (art && art.props) {
      const props = art.props();
      for (const p of [...props.filter((q) => q.kind === "prop"), ...props.filter((q) => q.kind !== "prop")]) dst.draw(p.buf, px.x + 32 + p.x, px.y + p.y);
    }
    if (art && art.wash) dst.rect(px.x, px.y, px.w, px.h, art.wash);
    if (!room.lit) dst.rect(px.x, px.y, px.w, px.h, DARK);
  }
  return dst;
}

/** @type {Map<string, { w: number, h: number }>} */
const footprints = new Map();

/**
 * The footprint of a kind of furniture, in tiles (read once from the art's table).
 * @param {import("../art/api.js").FurnitureKind} kind
 * @returns {{ w: number, h: number }}
 */
function footprintOf(kind) {
  let fp = footprints.get(kind);
  if (!fp) {
    fp = FURNITURE_TABLE[kind].footprint;
    footprints.set(kind, fp);
  }
  return fp;
}
