// @ts-check
// The world's dress (wireframe canvas UB-22 to UB-31): the shared kit of the holiday, season and outdoor pieces. New procedural code written for the
// interface in the style of Habblaud's art (top-down 3/4, a 1 px outline pulled toward blue-grey, 3 to 4 tones a material, light from the top left);
// nothing in this file is copied from Habblaud. Pure: every piece is drawn into a PixelBuf, with no DOM, no clock and no randomness that a seed does not fix.
//
// The kit holds the plain things the dress is laid over (the wall, a window, the monstera, the elevator door, the trees, hedges, lamps, lawn and pavement
// of the outside) and the grammars every date shares (the rug, a ceiling piece on its cord, a soft floor shadow). A date's pieces live in holidays.js,
// seasons.js and outdoor.js; the figures' costume items in costumes.js; the two composed pictures in scenes.js; the list of every piece in pieces.js.

import { mix, ramp, shade, withAlpha } from '../core/color.js';
import { PixelBuf } from '../core/pixbuf.js';

/** @typedef {import('../core/color.js').Ramp} Ramp */

/** The soft shadow every piece casts on the floor. */
export const SHADOW = '#1c2034';

/**
 * A seeded generator of numbers in [0, 1): the same seed always gives the same pieces (mulberry32).
 * @param {number} seed
 * @returns {() => number}
 */
export function seeded(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/**
 * A stable pseudo-random value in [0, 1) for a pixel (a texture's grain).
 * @param {number} x
 * @param {number} y
 * @param {number} [salt]
 */
export function grain(x, y, salt = 0) {
  let h = Math.imul(x + 374761393, 668265263) ^ Math.imul(y + 2246822519, 374761393) ^ Math.imul(salt + 1, 2654435761);
  h = Math.imul(h ^ (h >>> 13), 1274126177);
  return ((h ^ (h >>> 16)) >>> 0) / 4294967296;
}

/**
 * Smooth value noise in [0, 1): `grain` on a grid of `cell` pixels, blended between the grid's points, for patches larger than a pixel.
 * @param {number} x
 * @param {number} y
 * @param {number} cell
 * @param {number} [salt]
 */
export function blob(x, y, cell, salt = 0) {
  const gx = Math.floor(x / cell);
  const gy = Math.floor(y / cell);
  const fx = (x - gx * cell) / cell;
  const fy = (y - gy * cell) / cell;
  const sx = fx * fx * (3 - 2 * fx);
  const sy = fy * fy * (3 - 2 * fy);
  const top = grain(gx, gy, salt) * (1 - sx) + grain(gx + 1, gy, salt) * sx;
  const bottom = grain(gx, gy + 1, salt) * (1 - sx) + grain(gx + 1, gy + 1, salt) * sx;
  return top * (1 - sy) + bottom * sy;
}

/**
 * A new buffer of `w` by `h` art pixels, painted by `paint`.
 * @param {number} w
 * @param {number} h
 * @param {(b: PixelBuf) => void} paint
 */
export function make(w, h, paint) {
  const b = new PixelBuf(w, h);
  paint(b);
  return b;
}

/**
 * Draws `src` into `b` at (x, y).
 * @param {PixelBuf} b
 * @param {PixelBuf} src
 * @param {number} x
 * @param {number} y
 */
export function place(b, src, x, y) {
  b.draw(src, x, y);
}

/**
 * The pixels of a ring (a disc of radius `r` less one of radius `inner`), each passed to `fn` with its angle.
 * @param {number} cx
 * @param {number} cy
 * @param {number} r
 * @param {number} inner
 * @param {(x: number, y: number, angle: number, dist: number) => void} fn
 */
export function ring(cx, cy, r, inner, fn) {
  for (let y = Math.floor(cy - r); y <= Math.ceil(cy + r); y++) {
    for (let x = Math.floor(cx - r); x <= Math.ceil(cx + r); x++) {
      const dx = x + 0.5 - cx;
      const dy = y + 0.5 - cy;
      const d = Math.sqrt(dx * dx + dy * dy);
      if (d <= r && d >= inner) fn(x, y, Math.atan2(dy, dx), d);
    }
  }
}

/**
 * A sagging line from (x0, y0) to (x1, y1) that hangs `sag` pixels at its middle: the y of each x.
 * @param {number} x0
 * @param {number} y0
 * @param {number} x1
 * @param {number} y1
 * @param {number} sag
 * @returns {(x: number) => number}
 */
export function swag(x0, y0, x1, y1, sag) {
  return (x) => {
    const t = (x - x0) / Math.max(1, x1 - x0);
    return Math.round(y0 + (y1 - y0) * t + sag * 4 * t * (1 - t));
  };
}

/**
 * Draws a sagging cord from x0 to x1 and returns its y for each x.
 * @param {PixelBuf} b
 * @param {number} x0
 * @param {number} y0
 * @param {number} x1
 * @param {number} y1
 * @param {number} sag
 * @param {string} c
 */
export function cord(b, x0, y0, x1, y1, sag, c) {
  const at = swag(x0, y0, x1, y1, sag);
  let last = at(x0);
  for (let x = x0; x <= x1; x++) {
    const y = at(x);
    b.vline(x, Math.min(last, y), Math.max(last, y), c);
    last = y;
  }
  return at;
}

// ---------------------------------------------------------------- the rug grammar

/**
 * A rug's style: every holiday and season rug shares one grammar (a border band with a small repeating motif, corner motifs, a textured field, a central
 * medallion that names the date, and fringe on the short ends).
 * @typedef {object} RugStyle
 * @property {string} field The field's colour.
 * @property {string} grain The texture's second tone.
 * @property {'check' | 'dots' | 'weave' | 'gingham' | 'speckle'} texture
 * @property {string} band The border band.
 * @property {string} edge The two lines that close the band.
 * @property {string} fringe
 * @property {(b: PixelBuf, x: number, y: number, i: number) => void} motif A motif of at most 4 by 4 pixels with its top left at (x, y).
 * @property {(b: PixelBuf, x: number, y: number) => void} corner A corner motif in the 8 by 8 square at (x, y).
 * @property {(b: PixelBuf, cx: number, cy: number) => void} medallion The central medallion, about 26 by 22, centred on (cx, cy).
 */

export const RUG_W = 96;
export const RUG_H = 64;

/**
 * A 96 by 64 rug in the grammar every date shares.
 * @param {RugStyle} s
 */
export function rug(s) {
  return make(RUG_W, RUG_H, (b) => {
    const x0 = 4;
    const y0 = 1;
    const w = 88;
    const h = 62;
    // the field and its texture
    for (let y = y0; y < y0 + h; y++) {
      for (let x = x0; x < x0 + w; x++) {
        let c = s.field;
        if (s.texture === 'check' && ((x >> 1) + (y >> 1)) % 2 === 0) c = s.grain;
        else if (s.texture === 'dots' && x % 4 === 0 && y % 4 === 2) c = s.grain;
        else if (s.texture === 'weave' && (x + y) % 4 === 0) c = s.grain;
        else if (s.texture === 'speckle' && grain(x, y, 7) < 0.14) c = s.grain;
        else if (s.texture === 'gingham') {
          const a = (x >> 2) % 2 === 0;
          const bb = (y >> 2) % 2 === 0;
          c = a && bb ? s.grain : a || bb ? mix(s.grain, s.field, 0.55) : s.field;
        }
        b.set(x, y, c);
      }
    }
    // the band: 8 px all round, closed by a line on each side
    const inX = x0 + 8;
    const inY = y0 + 8;
    const inW = w - 16;
    const inH = h - 16;
    for (let y = y0; y < y0 + h; y++) {
      for (let x = x0; x < x0 + w; x++) {
        const inside = x >= inX && x < inX + inW && y >= inY && y < inY + inH;
        if (inside) continue;
        const outer = x === x0 || x === x0 + w - 1 || y === y0 || y === y0 + h - 1;
        const inner = x === inX - 1 || x === inX + inW || y === inY - 1 || y === inY + inH;
        b.set(x, y, outer || inner ? s.edge : s.band);
      }
    }
    // the motif along the band, centred on each side
    const along = (/** @type {number} */ from, /** @type {number} */ len) => {
      const n = Math.floor(len / 8);
      const start = from + Math.floor((len - n * 8) / 2) + 2;
      return Array.from({ length: n }, (_, i) => start + i * 8);
    };
    let i = 0;
    for (const x of along(inX, inW)) {
      s.motif(b, x, y0 + 2, i++);
      s.motif(b, x, y0 + h - 6, i++);
    }
    for (const y of along(inY, inH)) {
      s.motif(b, x0 + 2, y, i++);
      s.motif(b, x0 + w - 6, y, i++);
    }
    // the corners and the medallion
    s.corner(b, x0, y0);
    s.corner(b, x0 + w - 8, y0);
    s.corner(b, x0, y0 + h - 8);
    s.corner(b, x0 + w - 8, y0 + h - 8);
    s.medallion(b, x0 + w / 2, y0 + h / 2);
    b.outline();
    // the fringe on the short ends: a thread every other row, its tassel a tone darker
    for (let y = y0 + 2; y < y0 + h - 2; y += 2) {
      b.hline(0, x0 - 2, y, s.fringe);
      b.set(0, y, shade(s.fringe, -0.12));
      b.hline(x0 + w + 1, RUG_W - 1, y, s.fringe);
      b.set(RUG_W - 1, y, shade(s.fringe, -0.12));
    }
  });
}

/**
 * A round medallion: a disc with a ring, for a motif to sit on.
 * @param {PixelBuf} b
 * @param {number} cx
 * @param {number} cy
 * @param {string} fill
 * @param {string} rim
 * @param {number} [r]
 */
export function disc(b, cx, cy, fill, rim, r = 12) {
  b.ellipse(cx, cy, r, r - 2, rim);
  b.ellipse(cx, cy, r - 2, r - 4, fill);
}

// ---------------------------------------------------------------- the wall

export const WALL_W = 96;
export const WALL_H = 32;
/** The plain wall: its face, its cap and its baseboard. */
export const WALL = { cap: '#cfc7b6', face: '#ebe6db', seam: '#e1dbcd', base: '#9d927f' };

/**
 * A 96 by 32 stretch of wall, its face in `face` (the plain wall's own by default): a 2 px cap, the face, a 4 px baseboard.
 * @param {string} [face]
 */
export function wall(face = WALL.face) {
  return make(WALL_W, WALL_H, (b) => {
    const seam = face === WALL.face ? WALL.seam : shade(face, -0.035);
    b.rect(0, 0, WALL_W, 2, shade(face, -0.12));
    b.hline(0, WALL_W - 1, 2, shade(face, 0.04));
    b.rect(0, 3, WALL_W, 25, face);
    for (let x = 0; x < WALL_W; x += 24) b.vline(x, 3, 27, seam);
    for (let y = 4; y < 27; y++) for (let x = 0; x < WALL_W; x++) if (grain(x, y, 3) < 0.04) b.set(x, y, seam);
    b.rect(0, 28, WALL_W, 4, WALL.base);
    b.hline(0, WALL_W - 1, 28, shade(WALL.base, 0.1));
    b.hline(0, WALL_W - 1, 31, shade(WALL.base, -0.12));
  });
}

// ---------------------------------------------------------------- a window

/**
 * A window of `w` by `h` with its frame, mullions and sill; `view` paints the glass (its rectangle given), outside the room.
 * @param {number} w
 * @param {number} h
 * @param {(b: PixelBuf, x: number, y: number, w: number, h: number) => void} view
 * @param {{ sill?: (b: PixelBuf, x: number, y: number, w: number) => void, cross?: boolean }} [opts]
 */
export function windowPane(w, h, view, opts = {}) {
  return make(w, h, (b) => {
    const frame = ramp('#f1ede4', 0.06);
    b.rect(0, 0, w, h - 2, frame.base);
    b.hline(0, w - 1, 0, frame.hi);
    b.vline(0, 0, h - 3, frame.lt);
    b.vline(w - 1, 0, h - 3, frame.dk);
    const gx = 2;
    const gy = 2;
    const gw = w - 4;
    const gh = h - 6;
    view(b, gx, gy, gw, gh);
    // a glint on the glass, top left
    b.set(gx + 1, gy + 1, withAlpha('#ffffff', 0.55));
    b.set(gx + 2, gy + 1, withAlpha('#ffffff', 0.35));
    b.set(gx + 1, gy + 2, withAlpha('#ffffff', 0.35));
    if (opts.cross !== false) {
      b.vline(gx + Math.floor(gw / 2), gy, gy + gh - 1, frame.base);
      b.hline(gx, gx + gw - 1, gy + Math.floor(gh / 2), frame.base);
    }
    // the sill: wider and lighter on top, its front in shade
    b.rect(0, h - 4, w, 2, frame.lt);
    b.rect(0, h - 2, w, 2, frame.dk);
    b.hline(0, w - 1, h - 4, frame.hi);
    if (opts.sill) opts.sill(b, 0, h - 4, w);
    b.outline();
  });
}

/**
 * A sky graded from `top` to `bottom` in the glass rectangle.
 * @param {PixelBuf} b
 * @param {number} x
 * @param {number} y
 * @param {number} w
 * @param {number} h
 * @param {string} top
 * @param {string} bottom
 */
export function sky(b, x, y, w, h, top, bottom) {
  for (let yy = 0; yy < h; yy++) b.hline(x, x + w - 1, y + yy, mix(top, bottom, h <= 1 ? 0 : yy / (h - 1)));
}

/**
 * Particles falling outside the glass: `n` of them, seeded, each moved down by `frame * step` and wrapped inside the glass rectangle.
 * @param {PixelBuf} b
 * @param {number} x
 * @param {number} y
 * @param {number} w
 * @param {number} h
 * @param {{ n: number, seed: number, frame: number, step: number, drift?: number, paint: (b: PixelBuf, x: number, y: number, i: number) => void }} p
 */
export function falling(b, x, y, w, h, p) {
  const r = seeded(p.seed);
  for (let i = 0; i < p.n; i++) {
    const px = Math.floor(r() * w);
    const py = Math.floor(r() * h);
    const fy = (py + p.frame * p.step) % h;
    const fx = (px + Math.round(p.frame * (p.drift ?? 0) * (i % 2 ? 1 : -1)) + w * 4) % w;
    p.paint(b, x + fx, y + fy, i);
  }
}

// ---------------------------------------------------------------- the monstera (the plant every date dresses)

export const PLANT_W = 27;
export const PLANT_H = 40;
/** The plant's leaves: the centre and the radii of each, in the plant's own pixels. An overlay lays its pieces on these. */
export const PLANT_LEAVES = Object.freeze([
  { cx: 8, cy: 10, rx: 6, ry: 5 },
  { cx: 18, cy: 8, rx: 6, ry: 5 },
  { cx: 13, cy: 4, rx: 5, ry: 4 },
  { cx: 6, cy: 19, rx: 5, ry: 4 },
  { cx: 21, cy: 17, rx: 5, ry: 4 },
  { cx: 13, cy: 14, rx: 5, ry: 4 },
]);
const LEAF = ramp('#3f9a4f', 0.07);

/**
 * The monstera in its pot, 27 by 40, the base every plant overlay is drawn over; `leaf` recolours the leaves (autumn).
 * @param {{ leaf?: string }} [opts]
 */
export function monstera(opts = {}) {
  const lf = opts.leaf ? ramp(opts.leaf, 0.07) : LEAF;
  return make(PLANT_W, PLANT_H, (b) => {
    // the stems
    for (const leaf of PLANT_LEAVES) b.line(13, 29, leaf.cx, leaf.cy + 1, '#2f6f3a');
    // the leaves, lit from the top left, each split by two notches and a vein
    for (const leaf of PLANT_LEAVES) {
      b.ellipse(leaf.cx, leaf.cy, leaf.rx, leaf.ry, lf.base);
      b.ellipse(leaf.cx - 1, leaf.cy - 1, leaf.rx - 2, leaf.ry - 2, lf.lt);
      b.set(leaf.cx - 2, leaf.cy - 2, lf.hi);
      b.line(leaf.cx - leaf.rx + 2, leaf.cy + 1, leaf.cx + leaf.rx - 2, leaf.cy - 1, lf.dk);
      b.clear(leaf.cx - leaf.rx + 1, leaf.cy - 1);
      b.clear(leaf.cx + leaf.rx - 1, leaf.cy + 1);
      b.set(leaf.cx + 1, leaf.cy + leaf.ry - 1, lf.dk);
    }
    // the pot: terracotta, its rim lighter, its front in shade
    const pot = ramp('#c06c43', 0.07);
    b.rect(7, 28, 13, 2, pot.lt);
    b.hline(7, 19, 28, pot.hi);
    b.rect(8, 30, 11, 8, pot.base);
    b.vline(8, 30, 37, pot.lt);
    b.vline(18, 30, 37, pot.dk);
    b.hline(8, 18, 37, pot.dk);
    b.rect(9, 29, 9, 1, '#4b3526');
    b.outline();
    b.shadow(13.5, 38.5, 8, 1.5, SHADOW, 0.22);
  });
}

// ---------------------------------------------------------------- the elevator door

/**
 * The elevator door, 34 by 49: a steel frame, two leaves and the floor light above.
 */
export function elevatorDoor() {
  return make(34, 49, (b) => {
    const steel = ramp('#aab3bf', 0.06);
    b.rect(0, 0, 34, 49, steel.dk);
    b.rect(1, 1, 32, 47, steel.base);
    b.hline(1, 32, 1, steel.hi);
    // the floor light
    b.rect(13, 2, 8, 3, '#3b4150');
    b.set(15, 3, '#f4c95d');
    b.set(18, 3, '#7ad1a0');
    // the two leaves with their seam
    b.rect(3, 6, 28, 42, steel.lt);
    b.vline(16, 6, 47, steel.dd);
    b.vline(17, 6, 47, steel.dk);
    b.vline(3, 6, 47, steel.hi);
    for (let y = 8; y < 46; y += 3) {
      b.set(6, y, withAlpha(steel.hi, 0.6));
      b.set(27, y + 1, withAlpha(steel.dk, 0.6));
    }
    // the call buttons beside the frame are part of the wall; the sill
    b.rect(2, 47, 30, 2, steel.dd);
    b.outline();
  });
}

// ---------------------------------------------------------------- a ceiling piece

/**
 * Hangs `piece` from the ceiling: a 1 px cord up from (cordX, its top) to the piece's top edge `top`, and a soft shadow on the floor under it at `floorY`.
 * @param {PixelBuf} b
 * @param {number} cordX
 * @param {number} top
 * @param {number} floorY
 * @param {number} rx
 */
export function hang(b, cordX, top, floorY, rx) {
  b.vline(cordX, 0, top, '#4a4a55');
  b.shadow(cordX + 0.5, floorY + 0.5, rx, Math.max(1, rx / 3), SHADOW, 0.18);
}

// ---------------------------------------------------------------- the outside

export const LAWN = ramp('#6dae4f', 0.06);
export const PAVE = ramp('#b9b4aa', 0.05);

/**
 * Grass in a rectangle: a base, tufts and a few dark blades; `tone` gives another base (a tint of the season).
 * @param {PixelBuf} b
 * @param {number} x
 * @param {number} y
 * @param {number} w
 * @param {number} h
 * @param {string} [tone]
 */
export function grass(b, x, y, w, h, tone = LAWN.base) {
  const g = ramp(tone, 0.06);
  for (let yy = y; yy < y + h; yy++) {
    for (let xx = x; xx < x + w; xx++) {
      const n = grain(xx, yy, 11);
      b.set(xx, yy, n < 0.08 ? g.dk : n > 0.93 ? g.lt : g.base);
    }
  }
  for (let yy = y + 1; yy < y + h; yy += 3) {
    for (let xx = x + ((yy * 7) % 5); xx < x + w; xx += 6) {
      if (grain(xx, yy, 12) < 0.5) {
        b.set(xx, yy, g.lt);
        b.set(xx, yy - 1, g.hi);
      }
    }
  }
}

/**
 * Pavement slabs in a rectangle, 8 by 8, with their joints and a darker kerb row at `kerb` (the row next to the road), if given.
 * @param {PixelBuf} b
 * @param {number} x
 * @param {number} y
 * @param {number} w
 * @param {number} h
 * @param {number} [kerb]
 */
export function pavement(b, x, y, w, h, kerb) {
  for (let yy = y; yy < y + h; yy++) {
    for (let xx = x; xx < x + w; xx++) {
      const joint = (xx - x + ((Math.floor((yy - y) / 8) % 2) * 4)) % 8 === 0 || (yy - y) % 8 === 0;
      b.set(xx, yy, joint ? PAVE.dk : grain(xx, yy, 13) < 0.05 ? PAVE.lt : PAVE.base);
    }
  }
  if (kerb !== undefined) {
    b.hline(x, x + w - 1, kerb, PAVE.dd);
    b.hline(x, x + w - 1, kerb - 1, PAVE.hi);
  }
}

/** The crown of a round tree, in its own tones. */
export const CROWN = { green: '#4f9a45', orange: '#d9812e', red: '#b8432f', ochre: '#c99a33', brown: '#8b6a45', blossom: '#4f9a45' };

/**
 * A round tree, 36 by 48: the trunk, the crown lit from the top left, a soft shadow; `crown` recolours the crown and only the crown.
 * @param {string} [crown]
 */
export function roundTree(crown = CROWN.green) {
  const c = ramp(crown, 0.07);
  return make(36, 48, (b) => {
    const bark = ramp('#7a5236', 0.07);
    b.rect(16, 30, 4, 15, bark.base);
    b.vline(16, 30, 44, bark.lt);
    b.vline(19, 30, 44, bark.dk);
    b.ellipse(18, 18, 16, 15, c.dk);
    b.ellipse(17, 17, 15, 14, c.base);
    b.ellipse(14, 13, 9, 8, c.lt);
    b.ellipse(12, 10, 4, 3, c.hi);
    // leaf clumps on the edge
    for (const [x, y] of [[6, 22], [28, 21], [18, 30], [9, 9], [27, 10], [20, 4]]) b.ellipse(x, y, 3, 2.5, x < 18 && y < 18 ? c.lt : c.base);
    for (let y = 3; y < 33; y++) for (let x = 2; x < 34; x++) if (b.alpha(x, y) && grain(x, y, 21) < 0.1) b.set(x, y, c.dk);
    b.outline();
    b.shadow(18.5, 45, 12, 2.5, SHADOW, 0.22);
  });
}

/** The pine's tiers: the top row, the height and the half width at the bottom of each. Snow lies on these. */
export const PINE_TIERS = Object.freeze([[3, 10, 5], [9, 11, 8], [16, 12, 11], [24, 14, 13]]);

/**
 * A pine, 28 by 48: four tiers of needles and a trunk; `tone` recolours the needles.
 * @param {string} [tone]
 */
export function pine(tone = '#2f7a4a') {
  const c = ramp(tone, 0.07);
  return make(28, 48, (b) => {
    const bark = ramp('#6d4a31', 0.07);
    b.rect(12, 38, 4, 7, bark.base);
    b.vline(15, 38, 44, bark.dk);
    // four tiers from the top down: each a triangle (its top, its height, its half width at the bottom), lit on its left
    for (const [top, tall, half] of PINE_TIERS) {
      for (let y = 0; y < tall; y++) {
        const w = Math.max(0, Math.round(((y + 1) / tall) * half));
        const yy = top + y;
        b.hline(14 - w, 13 + w, yy, c.base);
        b.hline(14, 13 + w, yy, y > tall - 3 ? c.dd : c.dk);
        b.hline(14 - w, Math.min(13, 14 - w + 2), yy, c.lt);
      }
    }
    b.outline();
    b.shadow(14, 45, 9, 2, SHADOW, 0.22);
  });
}

/** The hedge's tones: the plain one and the autumn ones. */
export const HEDGE = { green: '#3f8a45', olive: '#7f7a3c', rust: '#9a4f2c', ochre: '#b48a32' };

/**
 * A hedge, 34 by 16: a lit top and a shaded front, leaf texture, a soft shadow; `tone` recolours it, keeping the outline and the shading.
 * @param {string} [tone]
 */
export function hedge(tone = HEDGE.green) {
  const c = ramp(tone, 0.07);
  return make(34, 16, (b) => {
    b.rect(1, 3, 32, 11, c.dk);
    b.rect(1, 2, 32, 6, c.base);
    b.rect(2, 1, 30, 1, c.lt);
    b.hline(2, 31, 2, c.hi);
    for (let y = 2; y < 14; y++) for (let x = 1; x < 33; x++) if (grain(x, y, 31) < 0.12) b.set(x, y, y < 8 ? c.lt : c.dd);
    b.clear(1, 1);
    b.clear(32, 1);
    b.outline();
    b.shadow(17, 14, 16, 1.5, SHADOW, 0.22);
  });
}

/**
 * A street lamp, 10 by 36: a dark post on a base, a lantern head; `head` colours the glass (warm white by day).
 * @param {string} [head]
 */
export function lamp(head = '#fff2c4') {
  return make(10, 36, (b) => {
    const iron = ramp('#3d4250', 0.06);
    b.rect(4, 6, 2, 27, iron.base);
    b.vline(4, 6, 32, iron.lt);
    b.rect(2, 32, 6, 3, iron.dk);
    b.hline(2, 7, 32, iron.lt);
    b.rect(1, 1, 8, 1, iron.dk);
    b.rect(2, 2, 6, 3, head);
    b.set(3, 2, withAlpha('#ffffff', 0.7));
    b.rect(3, 5, 4, 1, iron.dk);
    b.rect(3, 0, 4, 1, iron.lt);
    b.outline();
  });
}

/**
 * The entrance sign, 14 by 34: a dark panel on a post with "Oh" (a white capital O and an orange h), as on every date.
 */
export function entranceSign() {
  return make(14, 34, (b) => {
    const post = ramp('#4a4f5c', 0.06);
    b.rect(6, 16, 2, 16, post.base);
    b.rect(4, 31, 6, 2, post.dk);
    b.rect(1, 2, 12, 14, '#2c3040');
    b.hline(1, 12, 2, '#3c4154');
    // O
    b.rect(3, 6, 4, 1, '#f4f2ee');
    b.rect(3, 12, 4, 1, '#f4f2ee');
    b.vline(2, 7, 11, '#f4f2ee');
    b.vline(7, 7, 11, '#f4f2ee');
    // h
    b.vline(9, 6, 12, '#f08a2b');
    b.rect(10, 9, 1, 1, '#f08a2b');
    b.vline(11, 10, 12, '#f08a2b');
    b.outline();
    b.shadow(7, 33, 5, 1, SHADOW, 0.2);
  });
}

/**
 * A flower bed, 30 by 14: a soil edge and plants; `dry` gives dry brown stems and faded flowers (autumn).
 * @param {boolean} [dry]
 */
export function flowerBed(dry = false) {
  return make(30, 14, (b) => {
    const soil = ramp('#7a5638', 0.06);
    b.rect(1, 4, 28, 9, soil.base);
    b.hline(1, 28, 4, soil.lt);
    b.hline(1, 28, 12, soil.dk);
    const stem = dry ? '#8a6a3e' : '#3f8a45';
    const flowers = dry ? ['#a8763c', '#8f5a34', '#b58f4f'] : ['#e9567b', '#f4c542', '#f4f2ee', '#b06be0'];
    for (let x = 3; x < 28; x += 3) {
      const top = 1 + ((x * 5) % 3);
      b.vline(x, top + 1, 9, stem);
      b.set(x, top, flowers[(x / 3) % flowers.length | 0]);
      if (!dry) b.set(x + 1, top + 1, shade(flowers[(x / 3) % flowers.length | 0], -0.1));
      else b.set(x + 1, top + 2, stem);
    }
    b.outline();
  });
}

/**
 * The patio's umbrella seen in three-quarter view (a striped canopy on a pole with a weighted base).
 * @param {PixelBuf} b
 * @param {number} x The pole's x.
 * @param {number} y The base's y.
 */
export function patioUmbrella(b, x, y) {
  b.shadow(x + 0.5, y + 1, 10, 3, SHADOW, 0.2);
  b.rect(x - 2, y - 1, 5, 2, '#6c707c');
  b.vline(x, y - 26, y - 1, '#d9d4c7');
  const canopy = ['#e4574a', '#f4f0e4'];
  for (let r = 0; r < 7; r++) {
    const half = 3 + r * 2;
    for (let dx = -half; dx <= half; dx++) b.set(x + dx, y - 33 + r, canopy[Math.floor((dx + 20) / 4) % 2]);
  }
  b.hline(x - 15, x + 15, y - 26, '#b13d33');
}
