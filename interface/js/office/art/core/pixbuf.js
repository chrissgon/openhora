// @ts-check
// Ported from habblaud (the repository marmottajr/habblaud on GitHub), commit faa1a01, client/src/art/core/pixbuf.ts. MIT License, Copyright (c) 2026 Márcio Junior. // validate: allow english-only -- the copyright holder's name
// Changes: TypeScript types moved into JSDoc, comments translated to English.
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

// A pure RGBA pixel buffer (no DOM): all the art is composed here and becomes a canvas only at the end.
// This lets sprites be generated (and tested) in Node, without getImageData, and keeps the
// drawing deterministic.
import { outlineFor, parseColor } from './color.js';

/** @typedef {import('./color.js').RGBA} RGBA */

/** The palette of an ASCII template: character -> colour (absent or undefined = not drawn). */
/** @typedef {Readonly<Record<string, string | undefined>>} Palette */

export class PixelBuf {
  /** @type {Uint8ClampedArray<ArrayBuffer>} */
  data;
  /**
   * Drawing origin: every painting operation (set, rect, stamp, draw, shadow...) adds
   * (ox, oy). Global operations (outline, bounds, crop) use absolute coordinates.
   */
  ox = 0;
  oy = 0;

  /**
   * @param {number} w
   * @param {number} h
   */
  constructor(w, h) {
    this.w = w;
    this.h = h;
    this.data = new Uint8ClampedArray(w * h * 4);
  }

  /** @returns {boolean} */
  inside(/** @type {number} */ x, /** @type {number} */ y) {
    return x >= 0 && y >= 0 && x < this.w && y < this.h;
  }

  /** @returns {number} */
  alpha(/** @type {number} */ x, /** @type {number} */ y) {
    const xi = x + this.ox;
    const yi = y + this.oy;
    if (!this.inside(xi, yi)) return 0;
    return this.data[(yi * this.w + xi) * 4 + 3];
  }

  /** Paints one pixel; colours with alpha < 1 are composed on top (source-over). */
  set(/** @type {number} */ x, /** @type {number} */ y, /** @type {string | undefined} */ c) {
    if (!c) return;
    const xi = Math.floor(x) + this.ox;
    const yi = Math.floor(y) + this.oy;
    if (!this.inside(xi, yi)) return;
    const [r, g, b, a] = parseColor(c);
    this.blend(xi, yi, r, g, b, a);
  }

  /** Fast write of an already converted opaque colour (no parsing or blending); respects the origin. */
  put(/** @type {number} */ x, /** @type {number} */ y, /** @type {RGBA} */ c) {
    const xi = x + this.ox;
    const yi = y + this.oy;
    if (xi < 0 || yi < 0 || xi >= this.w || yi >= this.h) return;
    const i = (yi * this.w + xi) * 4;
    this.data[i] = c[0];
    this.data[i + 1] = c[1];
    this.data[i + 2] = c[2];
    this.data[i + 3] = c[3];
  }

  blend(/** @type {number} */ x, /** @type {number} */ y, /** @type {number} */ r, /** @type {number} */ g, /** @type {number} */ b, /** @type {number} */ a) {
    const i = (y * this.w + x) * 4;
    const d = this.data;
    if (a >= 255) {
      d[i] = r;
      d[i + 1] = g;
      d[i + 2] = b;
      d[i + 3] = 255;
      return;
    }
    if (a <= 0) return;
    const sa = a / 255;
    const da = d[i + 3] / 255;
    const oa = sa + da * (1 - sa);
    d[i] = (r * sa + d[i] * da * (1 - sa)) / oa;
    d[i + 1] = (g * sa + d[i + 1] * da * (1 - sa)) / oa;
    d[i + 2] = (b * sa + d[i + 2] * da * (1 - sa)) / oa;
    d[i + 3] = oa * 255;
  }

  /** Paints UNDER what already exists (destination-over), used for contact shadows. */
  under(/** @type {number} */ x, /** @type {number} */ y, /** @type {string} */ c) {
    const xi = Math.floor(x) + this.ox;
    const yi = Math.floor(y) + this.oy;
    if (!this.inside(xi, yi)) return;
    const i = (yi * this.w + xi) * 4;
    const d = this.data;
    const [r, g, b, a] = parseColor(c);
    const da = d[i + 3] / 255;
    if (da >= 1) return;
    const sa = (a / 255) * (1 - da);
    const oa = da + sa;
    if (oa <= 0) return;
    d[i] = (d[i] * da + r * sa) / oa;
    d[i + 1] = (d[i + 1] * da + g * sa) / oa;
    d[i + 2] = (d[i + 2] * da + b * sa) / oa;
    d[i + 3] = oa * 255;
  }

  clear(/** @type {number} */ x, /** @type {number} */ y) {
    const xi = x + this.ox;
    const yi = y + this.oy;
    if (!this.inside(xi, yi)) return;
    this.data.fill(0, (yi * this.w + xi) * 4, (yi * this.w + xi) * 4 + 4);
  }

  clearRect(/** @type {number} */ x, /** @type {number} */ y, /** @type {number} */ w, /** @type {number} */ h) {
    for (let yy = y; yy < y + h; yy++) for (let xx = x; xx < x + w; xx++) this.clear(xx, yy);
  }

  rect(/** @type {number} */ x, /** @type {number} */ y, /** @type {number} */ w, /** @type {number} */ h, /** @type {string | undefined} */ c) {
    if (!c || w <= 0 || h <= 0) return;
    for (let yy = y; yy < y + h; yy++) for (let xx = x; xx < x + w; xx++) this.set(xx, yy, c);
  }

  /** Horizontal line from x0 to x1, both inclusive. */
  hline(/** @type {number} */ x0, /** @type {number} */ x1, /** @type {number} */ y, /** @type {string | undefined} */ c) {
    const a = Math.min(x0, x1);
    const b = Math.max(x0, x1);
    for (let x = a; x <= b; x++) this.set(x, y, c);
  }

  /** Vertical line from y0 to y1, both inclusive. */
  vline(/** @type {number} */ x, /** @type {number} */ y0, /** @type {number} */ y1, /** @type {string | undefined} */ c) {
    const a = Math.min(y0, y1);
    const b = Math.max(y0, y1);
    for (let y = a; y <= b; y++) this.set(x, y, c);
  }

  /** Bresenham line (with an optional square brush of `size` px). */
  line(/** @type {number} */ x0, /** @type {number} */ y0, /** @type {number} */ x1, /** @type {number} */ y1, /** @type {string | undefined} */ c, size = 1) {
    let x = Math.round(x0);
    let y = Math.round(y0);
    const xe = Math.round(x1);
    const ye = Math.round(y1);
    const dx = Math.abs(xe - x);
    const dy = -Math.abs(ye - y);
    const sx = x < xe ? 1 : -1;
    const sy = y < ye ? 1 : -1;
    let err = dx + dy;
    for (;;) {
      if (size <= 1) this.set(x, y, c);
      else this.rect(x, y, size, size, c);
      if (x === xe && y === ye) break;
      const e2 = 2 * err;
      if (e2 >= dy) {
        err += dy;
        x += sx;
      }
      if (e2 <= dx) {
        err += dx;
        y += sy;
      }
    }
  }

  /** Filled ellipse with centre (cx, cy) and radii rx, ry (half pixels allowed). */
  ellipse(/** @type {number} */ cx, /** @type {number} */ cy, /** @type {number} */ rx, /** @type {number} */ ry, /** @type {string | undefined} */ c) {
    if (!c) return;
    for (let y = Math.floor(cy - ry); y <= Math.ceil(cy + ry); y++) {
      for (let x = Math.floor(cx - rx); x <= Math.ceil(cx + rx); x++) {
        const nx = (x + 0.5 - cx) / rx;
        const ny = (y + 0.5 - cy) / ry;
        if (nx * nx + ny * ny <= 1) this.set(x, y, c);
      }
    }
  }

  /** Contact shadow (an ellipse) composed under the sprite. */
  shadow(/** @type {number} */ cx, /** @type {number} */ cy, /** @type {number} */ rx, /** @type {number} */ ry, c = '#1c2034', alpha = 0.22) {
    const [r, g, b] = parseColor(c);
    const col = `rgba(${r},${g},${b},${alpha})`;
    const inner = `rgba(${r},${g},${b},${Math.min(1, alpha * 1.35)})`;
    for (let y = Math.floor(cy - ry); y <= Math.ceil(cy + ry); y++) {
      for (let x = Math.floor(cx - rx); x <= Math.ceil(cx + rx); x++) {
        const nx = (x + 0.5 - cx) / rx;
        const ny = (y + 0.5 - cy) / ry;
        const d = nx * nx + ny * ny;
        if (d <= 1) this.under(x, y, d < 0.45 ? inner : col);
      }
    }
  }

  /**
   * Stamps an ASCII template: each character is looked up in the palette; '.' and ' ' (or absent ones) are
   * ignored. `flip` mirrors horizontally within the template's width.
   */
  stamp(/** @type {readonly string[]} */ rows, /** @type {number} */ x, /** @type {number} */ y, /** @type {Palette} */ pal, flip = false) {
    for (let r = 0; r < rows.length; r++) {
      const row = rows[r];
      for (let i = 0; i < row.length; i++) {
        const ch = row[i];
        if (ch === '.' || ch === ' ') continue;
        const col = pal[ch];
        if (!col) continue;
        const cx = flip ? row.length - 1 - i : i;
        this.set(x + cx, y + r, col);
      }
    }
  }

  /** Copies another buffer over this one (with alpha), optionally mirrored. */
  draw(/** @type {PixelBuf} */ src, /** @type {number} */ dx, /** @type {number} */ dy, flip = false) {
    for (let y = 0; y < src.h; y++) {
      for (let x = 0; x < src.w; x++) {
        const i = (y * src.w + x) * 4;
        const a = src.data[i + 3];
        if (!a) continue;
        const tx = dx + this.ox + (flip ? src.w - 1 - x : x);
        const ty = dy + this.oy + y;
        if (!this.inside(tx, ty)) continue;
        this.blend(tx, ty, src.data[i], src.data[i + 1], src.data[i + 2], a);
      }
    }
  }

  /** @returns {PixelBuf} */
  flipped() {
    const out = new PixelBuf(this.w, this.h);
    out.draw(this, 0, 0, true);
    return out;
  }

  /**
   * Crops a region into a new buffer.
   * @returns {PixelBuf}
   */
  crop(/** @type {number} */ x, /** @type {number} */ y, /** @type {number} */ w, /** @type {number} */ h) {
    const out = new PixelBuf(w, h);
    for (let yy = 0; yy < h; yy++) {
      for (let xx = 0; xx < w; xx++) {
        if (!this.inside(x + xx, y + yy)) continue;
        const si = ((y + yy) * this.w + (x + xx)) * 4;
        const di = (yy * w + xx) * 4;
        out.data[di] = this.data[si];
        out.data[di + 1] = this.data[si + 1];
        out.data[di + 2] = this.data[si + 2];
        out.data[di + 3] = this.data[si + 3];
      }
    }
    return out;
  }

  /**
   * Automatic 1px outline (4-neighbourhood) around the opaque pixels: it uses a dark version of the
   * darkest neighbouring colour, pulled toward the standard blue-grey (never pure black).
   * `only` limits it to a region (x, y, w, h).
   * @param {{ x: number; y: number; w: number; h: number }} [only]
   */
  outline(only) {
    const { w, h } = this;
    const src = this.data.slice();
    const x0 = only ? Math.max(0, only.x) : 0;
    const y0 = only ? Math.max(0, only.y) : 0;
    const x1 = only ? Math.min(w, only.x + only.w) : w;
    const y1 = only ? Math.min(h, only.y + only.h) : h;
    const opaque = (/** @type {number} */ x, /** @type {number} */ y) => x >= 0 && y >= 0 && x < w && y < h && src[(y * w + x) * 4 + 3] >= 160;
    for (let y = y0; y < y1; y++) {
      for (let x = x0; x < x1; x++) {
        const i = (y * w + x) * 4;
        if (src[i + 3] >= 160) continue;
        let best = -1;
        let bestLum = 1e9;
        const tryN = (/** @type {number} */ nx, /** @type {number} */ ny) => {
          if (!opaque(nx, ny)) return;
          const j = (ny * w + nx) * 4;
          const lum = src[j] * 0.3 + src[j + 1] * 0.59 + src[j + 2] * 0.11;
          if (lum < bestLum) {
            bestLum = lum;
            best = j;
          }
        };
        tryN(x, y - 1);
        tryN(x - 1, y);
        tryN(x + 1, y);
        tryN(x, y + 1);
        if (best < 0) continue;
        const [r, g, b] = parseColor(outlineFor(src[best], src[best + 1], src[best + 2]));
        this.data[i] = r;
        this.data[i + 1] = g;
        this.data[i + 2] = b;
        this.data[i + 3] = 255;
      }
    }
  }

  /**
   * Bounding box of the visible pixels, or null when empty.
   * @returns {{ x: number; y: number; w: number; h: number } | null}
   */
  bounds() {
    let minX = this.w;
    let minY = this.h;
    let maxX = -1;
    let maxY = -1;
    for (let y = 0; y < this.h; y++) {
      for (let x = 0; x < this.w; x++) {
        if (this.data[(y * this.w + x) * 4 + 3] === 0) continue;
        if (x < minX) minX = x;
        if (x > maxX) maxX = x;
        if (y < minY) minY = y;
        if (y > maxY) maxY = y;
      }
    }
    return maxX < 0 ? null : { x: minX, y: minY, w: maxX - minX + 1, h: maxY - minY + 1 };
  }

  /**
   * Number of visible pixels (alpha > 0).
   * @returns {number}
   */
  countOpaque() {
    let n = 0;
    for (let i = 3; i < this.data.length; i += 4) if (this.data[i]) n++;
    return n;
  }
}
