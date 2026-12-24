// @ts-check
// The painter of the building's interior (WP-1d): `paintInterior(plan, roomArt)` turns a plan (office/building/plan.js) into one picture of `plan.w` by
// `plan.h`, in Habblaud's order (floors, the floor's tint, rugs, walls, wall items, furniture), then the dress of the area rooms (the rug, the wall, the
// props, the wash) and the dark of a room whose lights are off. A window's glass is left clear (alpha 0): the view lays the sky of the hour under it
// (`glassOf` says where each pane is). New code for the interface, over the ported art; pure: no document, no storage.
import { PixelBuf } from "../art/core/pixbuf.js";
import { hash32 } from "../art/core/rng.js";
import { renderFurniture } from "../art/furniture/index.js";
import { drawFloor, drawRug, drawSouthWall, drawWallFace, drawWallTop } from "../art/surfaces/draw.js";
import { FURNITURE as FURNITURE_TABLE } from "../art/api.js";
import { FOOT_DX, FOOT_DY, TILE } from "./constants.js";
import { occupiedTiles, placeProps, sortByFoot } from "./depth.js";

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
export function wallItemOrigin(w, s) {
  if (w.on === "south") {
    const b = s.buf.bounds() || { x: 0, y: 0, w: s.buf.w, h: s.buf.h };
    const top = w.baseY - TILE;
    return { x: Math.round(w.cx - (b.x + b.w / 2)), y: Math.round(top + 9 - (b.y + b.h / 2)) };
  }
  return { x: Math.round(w.cx - s.ax), y: Math.round(w.baseY - s.ay) };
}

/**
 * The glass of a window sprite drawn at `o`: the sprite's own `rects.glass`, else Habblaud's guess (the opaque bounds inset by 2).
 * @param {{ buf: PixelBuf, rects?: { glass?: { x: number, y: number, w: number, h: number } } }} s
 * @param {{ x: number, y: number }} o
 * @returns {{ x: number, y: number, w: number, h: number }}
 */
function glassRect(s, o) {
  let r = s.rects && s.rects.glass;
  if (!r) {
    const b = s.buf.bounds() || { x: 0, y: 0, w: s.buf.w, h: s.buf.h };
    r = { x: b.x + 2, y: b.y + 2, w: b.w - 4, h: b.h - 4 };
  }
  return { x: o.x + r.x, y: o.y + r.y, w: r.w, h: r.h };
}

/**
 * A window's glass, in building pixels: where the view lays the sky of the hour.
 * @typedef {object} Glass
 * @property {string} id the window's id
 * @property {string} room the room's key, or its role
 * @property {number} x
 * @property {number} y
 * @property {number} w
 * @property {number} h
 * @property {number} seed the window's seed (`hash32` of its id)
 */

/**
 * Every window's glass of a plan, in building pixels.
 * @param {Plan} plan
 * @returns {Glass[]}
 */
export function glassOf(plan) {
  /** @type {Glass[]} */
  const out = [];
  for (const room of plan.rooms) {
    for (const it of room.layout.wallItems) {
      if (it.kind !== "window") continue;
      const seed = hash32(it.id);
      const s = renderFurniture(it.kind, it.variant === "wide" ? undefined : it.variant, 0, seed).base;
      const g = glassRect(s, wallItemOrigin(it, s));
      out.push({ id: it.id, room: room.key || room.role, x: g.x, y: g.y, w: g.w, h: g.h, seed });
    }
  }
  return out;
}

/**
 * Copies each glass rectangle's raw pixels from the interior onto the whole picture, so that the clear glass stays clear: `draw` blends, and would show the
 * outside's stand-in through the hole.
 * @param {PixelBuf} out the whole picture (the outside with the interior drawn over it)
 * @param {PixelBuf} interior
 * @param {Glass[]} glass
 * @param {number} ox where the interior's corner falls on the picture
 * @param {number} oy
 */
export function keepGlass(out, interior, glass, ox, oy) {
  for (const g of glass) {
    for (let y = g.y; y < g.y + g.h; y++) {
      for (let x = g.x; x < g.x + g.w; x++) {
        if (x < 0 || y < 0 || x >= interior.w || y >= interior.h) continue;
        const tx = x + ox;
        const ty = y + oy;
        if (tx < 0 || ty < 0 || tx >= out.w || ty >= out.h) continue;
        const i = (y * interior.w + x) * 4;
        const j = (ty * out.w + tx) * 4;
        for (let c = 0; c < 4; c++) out.data[j + c] = interior.data[i + c];
      }
    }
  }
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
      // a window's glass is cleared first, so that the sky of the hour (laid under the picture by the view) shows through it, not the wall behind
      if (it.kind === "window") {
        const g = glassRect(s, o);
        dst.clearRect(g.x, g.y, g.w, g.h);
      }
      dst.draw(s.buf, o.x, o.y);
    }
  }

  // 8 and 9: the pieces on the floor, in ONE pass from the north to the south: the furniture and the dress's props together, sorted by their foot line
  // (`depth.js`), so that what stands lower covers what stands higher; then what hangs or floats (the dress's ceiling and air pieces) over them
  const standing = floorPieces(plan, roomArt);
  for (const p of standing) {
    dst.draw(p.base.buf, p.x - p.base.ax, p.y - p.base.ay);
    if (p.front) dst.draw(p.front.buf, p.x - p.front.ax, p.y - p.front.ay);
  }
  for (const room of rooms) {
    const art = dressed(room);
    if (art && art.props) for (const p of art.props().filter((q) => q.kind !== "prop")) dst.draw(p.buf, room.px.x + 32 + p.x, room.px.y + p.y);
  }

  // 10 and 11: the dress's wash, and the dark of a room with its lights off
  for (const room of rooms) {
    const { px } = room;
    const art = dressed(room);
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

/**
 * @typedef {object} FloorPiece
 * @property {string} id
 * @property {number} ay the foot line, in building pixels
 * @property {number} ax the middle of the piece, in building pixels
 * @property {number} x where the sprite's anchor stands, in building pixels
 * @property {number} y
 * @property {{ buf: PixelBuf, ax: number, ay: number }} base
 * @property {{ buf: PixelBuf, ax: number, ay: number } | null} front
 * @property {"furniture" | "prop"} kind
 * @property {PlanRoom} room the room the piece stands in
 * @property {number} [order] the furniture's build order, the tie-break of two pieces on one foot line
 */

/**
 * Everything that stands on the floor of the building, the furniture and the dress's props, from the north to the south (the foot line, then x, then the id).
 * A prop of the dress that would stand on a piece's tiles is moved to the nearest free ones (`placeProps`), so decor never shares a footprint tile with
 * furniture. The wall items, the rugs and what hangs or floats are not here.
 * @param {Plan} plan
 * @param {RoomArt | null} roomArt the dress's art for the area rooms, or null for none
 * @returns {FloorPiece[]}
 */
export function floorPieces(plan, roomArt) {
  /** @type {FloorPiece[]} */
  const pieces = [];
  plan.rooms.forEach((room, ri) => {
    for (const f of room.layout.furniture) {
      const fp = footprintOf(f.kind);
      const s = renderFurniture(f.kind, f.variant, 0, hash32(f.id));
      const ay = (f.ty + fp.h) * TILE + (f.dy ?? 0);
      const ax = (f.tx + fp.w / 2) * TILE + (f.dx ?? 0);
      pieces.push({ id: f.id, room, kind: "furniture", order: f.order, ay, ax, x: ax, y: ay, base: s.base, front: s.front ?? null });
    }
    if (room.role !== "area" || !roomArt || !roomArt.props) return;
    const props = roomArt.props().filter((q) => q.kind === "prop");
    const boxes = props.map((p) => {
      const b = p.buf.bounds() || { x: 0, y: 0, w: p.buf.w, h: p.buf.h };
      return { box: { x: room.px.x + 32 + p.x + b.x, y: room.px.y + p.y + b.y, w: b.w, h: b.h } };
    });
    const shifts = placeProps(rectTiles(room.px), occupiedTiles(room.layout), boxes);
    props.forEach((p, i) => {
      const x = room.px.x + 32 + p.x + shifts[i].dx;
      const y = room.px.y + p.y + shifts[i].dy;
      const box = boxes[i].box;
      pieces.push({ id: `prop:${ri}:${i}`, room, kind: "prop", ay: box.y + box.h + shifts[i].dy, ax: box.x + box.w / 2 + shifts[i].dx, x, y, base: { buf: p.buf, ax: 0, ay: 0 }, front: null });
    });
  });
  return sortByFoot(pieces);
}

/** A rectangle in building pixels, as tiles. @param {{ x: number, y: number, w: number, h: number }} px */
function rectTiles(px) {
  return { x: px.x / TILE, y: px.y / TILE, w: px.w / TILE, h: px.h / TILE };
}

/**
 * @typedef {object} Occluder
 * @property {string} id the piece's id
 * @property {number} ay the piece's foot line, in building pixels: a figure whose foot line is above it is drawn behind it, one on it or below it in front
 * @property {number} x the top left corner, in building pixels
 * @property {number} y
 * @property {PixelBuf} buf the piece's own opaque pixels, as `paintInterior` shows them (the dress's wash and the dark of an unlit room over them)
 */

/**
 * What a figure can stand behind: every piece of `floorPieces` as a picture of its own, placed where the interior has it. The view lays these over the
 * figures that stand higher than the piece, so that the piece covers them, and under the ones that stand lower (the interior itself lies under every figure).
 * Only a piece's opaque pixels are kept (its soft shadow is in the interior already), and the dress's wash and the dark of an unlit room are laid over them
 * as they are laid over the interior, so the copy never shows against it.
 * @param {Plan} plan
 * @param {RoomArt | null} roomArt
 * @returns {Occluder[]}
 */
export function paintOccluders(plan, roomArt) {
  /** @type {Occluder[]} */
  const out = [];
  for (const p of floorPieces(plan, roomArt)) {
    const left = Math.min(p.x - p.base.ax, p.front ? p.x - p.front.ax : Infinity);
    const top = Math.min(p.y - p.base.ay, p.front ? p.y - p.front.ay : Infinity);
    const right = Math.max(p.x - p.base.ax + p.base.buf.w, p.front ? p.x - p.front.ax + p.front.buf.w : -Infinity);
    const bottom = Math.max(p.y - p.base.ay + p.base.buf.h, p.front ? p.y - p.front.ay + p.front.buf.h : -Infinity);
    const sheet = new PixelBuf(right - left, bottom - top);
    sheet.draw(p.base.buf, p.x - p.base.ax - left, p.y - p.base.ay - top);
    if (p.front) sheet.draw(p.front.buf, p.x - p.front.ax - left, p.y - p.front.ay - top);
    const b = sheet.bounds() || { x: 0, y: 0, w: 1, h: 1 };
    const box = { x: left + b.x, y: top + b.y, w: b.w, h: b.h };
    if (!figureCanStandBehind(plan, box, p.ay)) continue;
    const buf = sheet.crop(b.x, b.y, b.w, b.h);
    for (let i = 3; i < buf.data.length; i += 4) if (buf.data[i] < 255) buf.data[i] = 0;
    // what hangs or floats over the piece in the interior (the dress's ceiling and air pieces) is over its copy too, or a figure behind it would cut them
    if (roomArt && roomArt.props) {
      const hanging = roomArt.props().filter((q) => q.kind !== "prop");
      for (const r of plan.rooms) if (r.role === "area") for (const h of hanging) layOverOpaque(buf, h.buf, r.px.x + 32 + h.x - box.x, r.px.y + h.y - box.y);
    }
    // the wash and the dark lie over each room's rectangle, whichever room owns the piece: a piece at a room's edge takes the tint of every room it reaches into
    for (const r of plan.rooms) {
      const area = { x: r.px.x - box.x, y: r.px.y - box.y, w: r.px.w, h: r.px.h };
      const wash = r.role === "area" && roomArt ? roomArt.wash : null;
      if (wash) tintOpaque(buf, wash, area);
      if (!r.lit) tintOpaque(buf, DARK, area);
    }
    out.push({ id: p.id, ay: p.ay, x: box.x, y: box.y, buf });
  }
  return out;
}

/**
 * Whether some figure could stand behind a piece: a tile a figure can be on (walkable or a seat) whose feet are above the piece's foot line, with the figure's
 * picture (24 by 31 px over its feet) reaching the piece's box. A piece that none can be behind (against a wall, with only blocked tiles above it) needs no copy.
 * @param {Plan} plan
 * @param {{ x: number, y: number, w: number, h: number }} box the piece's drawn box in building pixels
 * @param {number} ay the piece's foot line
 * @returns {boolean}
 */
function figureCanStandBehind(plan, box, ay) {
  const { w, h, cells } = plan.cells;
  for (let ty = 0; ty < h; ty++) {
    const foot = ty * TILE + FOOT_DY;
    if (foot >= ay || foot < box.y) continue;
    if (foot - FIGURE_H >= box.y + box.h) continue;
    for (let tx = 0; tx < w; tx++) {
      if (cells[ty * w + tx] === 0) continue;
      const fx = tx * TILE + FOOT_DX;
      if (fx + FIGURE_HALF > box.x && fx - FIGURE_HALF < box.x + box.w) return true;
    }
  }
  return false;
}

/** A figure's picture: 31 px above its feet, and 12 px either side (`office/art/character/render.js`). */
const FIGURE_H = 31;
const FIGURE_HALF = 12;

/**
 * Lays a picture over the opaque pixels of a buffer only (the copy of a piece never grows).
 * @param {PixelBuf} buf
 * @param {PixelBuf} over
 * @param {number} dx where the picture's corner falls on the buffer
 * @param {number} dy
 */
function layOverOpaque(buf, over, dx, dy) {
  for (let y = 0; y < over.h; y++) {
    for (let x = 0; x < over.w; x++) {
      const bx = dx + x;
      const by = dy + y;
      if (bx < 0 || by < 0 || bx >= buf.w || by >= buf.h) continue;
      if (buf.data[(by * buf.w + bx) * 4 + 3] !== 255) continue;
      const i = (y * over.w + x) * 4;
      if (over.data[i + 3]) buf.blend(bx, by, over.data[i], over.data[i + 1], over.data[i + 2], over.data[i + 3]);
    }
  }
}

/** Lays a colour over the opaque pixels of a buffer inside a rectangle of it, as `rect` lays it over the interior. @param {PixelBuf} buf @param {string} color @param {{ x: number, y: number, w: number, h: number }} area */
function tintOpaque(buf, color, area) {
  const mask = new PixelBuf(buf.w, buf.h);
  mask.rect(0, 0, buf.w, buf.h, color);
  for (let y = Math.max(0, area.y); y < Math.min(buf.h, area.y + area.h); y++) {
    for (let x = Math.max(0, area.x); x < Math.min(buf.w, area.x + area.w); x++) {
      const i = (y * buf.w + x) * 4;
      if (buf.data[i + 3] !== 255) continue;
      const a = mask.data[i + 3] / 255;
      for (let c = 0; c < 3; c++) buf.data[i + c] = Math.round(buf.data[i + c] * (1 - a) + mask.data[i + c] * a);
    }
  }
}
