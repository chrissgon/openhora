// @ts-check
// Ported from habblaud (the repository marmottajr/habblaud on GitHub), commit faa1a01, client/src/world/art/dynamic.ts and client/src/world/render/seasonal.ts. MIT License, Copyright (c) 2026 Márcio Junior. // validate: allow english-only -- the copyright holder's name
// Changes: TypeScript types moved into JSDoc, comments translated to English; drawWindowView and drawSeasonalWindow paint a PixelBuf the size of the glass, not a canvas; the view is drawn as at time 0 (clouds, stars, the city's windows and the snow stand still). Also: the city's lit windows hash the pane's own pixel coordinates, not the canvas's, so the pattern differs from the source but is deterministic.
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

// The view through a window's glass: the sky of the hour, the stars and the moon at night, the sun by day, two clouds,
// the city's silhouette with its lit windows, and, on a Christmas dress, the snow on the ledge. Pure: it paints a PixelBuf
// the size of the glass, every pixel opaque, and the same arguments give the same pixels. It stands still: the view is drawn
// as at time 0.

import { mix } from './core/color.js';
import { PixelBuf } from './core/pixbuf.js';

/** Sky colour keys along the day: [hour, top, horizon]. */
export const SKY = /** @type {readonly (readonly [number, string, string])[]} */ ([
  [0, '#0b1230', '#1f2b57'],
  [4.6, '#0e1838', '#28335f'],
  [5.6, '#38397a', '#e48a6c'],
  [6.6, '#6ea6df', '#f5c99c'],
  [8, '#79b8eb', '#d2ebfa'],
  [16, '#70b0e8', '#d8edf8'],
  [17.4, '#5f86c8', '#f5b37c'],
  [18.4, '#4a4f96', '#ef8a68'],
  [19.4, '#26295f', '#7a4e86'],
  [20.4, '#111b42', '#2b3565'],
  [24, '#0b1230', '#1f2b57'],
]);

/**
 * The sky's colours for a fractional hour.
 * @param {number} hour
 * @returns {{ top: string, bottom: string, night: number, day: number }}
 */
export function skyAt(hour) {
  const hr = ((hour % 24) + 24) % 24;
  let i = 0;
  while (i < SKY.length - 2 && SKY[i + 1][0] <= hr) i++;
  const [h0, t0, b0] = SKY[i];
  const [h1, t1, b1] = SKY[i + 1];
  const u = (hr - h0) / Math.max(0.001, h1 - h0);
  const night = hr < 5 || hr > 20 ? 1 : hr < 6.2 ? Math.max(0, (6.2 - hr) / 1.2) : hr > 19 ? Math.min(1, (hr - 19) / 1.2) : 0;
  const day = hr > 7 && hr < 17 ? 1 : hr >= 6 && hr <= 7 ? hr - 6 : hr >= 17 && hr <= 18.5 ? (18.5 - hr) / 1.5 : 0;
  return { top: mix(t0, t1, u), bottom: mix(b0, b1, u), night, day };
}

/**
 * A fast, deterministic integer hash.
 * @param {number} a
 * @param {number} [b]
 * @returns {number}
 */
export function h32(a, b = 0) {
  let x = (Math.imul(a | 0, 0x27d4eb2d) ^ Math.imul(b | 0, 0x165667b1)) >>> 0;
  x ^= x >>> 15;
  x = Math.imul(x, 0x85ebca6b) >>> 0;
  x ^= x >>> 13;
  return x >>> 0;
}

/**
 * @param {number} n
 * @returns {number}
 */
export function frac(n) {
  return n - Math.floor(n);
}

/**
 * The view through a window, as drawn at time 0.
 * @param {number} w  the glass's width in pixels
 * @param {number} h  the glass's height in pixels
 * @param {number} hour  the fractional local hour
 * @param {number} seed  the window's seed
 * @param {string | null} [dress]  the dress, "christmas" adds the snow
 * @returns {PixelBuf}
 */
export function windowView(w, h, hour, seed, dress = null) {
  const buf = new PixelBuf(Math.max(1, Math.round(w)), Math.max(1, Math.round(h)));
  const W = buf.w;
  const H = buf.h;
  const t = 0;
  const s = seed >>> 0;
  const sky = skyAt(hour);
  for (let i = 0; i < H; i++) buf.rect(0, i, W, 1, mix(sky.top, sky.bottom, i / Math.max(1, H - 1)));
  // Stars and moon.
  if (sky.night > 0.3) {
    for (let k = 0; k < 7; k++) {
      const hh = h32(s, k + 101);
      const sx = hh % W;
      const sy = (hh >>> 8) % Math.max(1, Math.floor(H * 0.55));
      const tw = Math.floor(t / 600 + k) % 5 === 0;
      buf.set(sx, sy, tw ? '#8090c0' : '#f2f4ff');
    }
    const mx = Math.floor(W * 0.72);
    buf.rect(mx, 2, 3, 3, '#f4efd2');
    buf.set(mx + 2, 2, sky.top);
    buf.set(mx, 4, '#d9d2ad');
  }
  // The sun (an arc along the day).
  const hr = ((hour % 24) + 24) % 24;
  if (hr > 5.6 && hr < 19) {
    const p = (hr - 5.6) / 13.4;
    const sx = Math.floor(p * (W - 3));
    const sy = Math.floor((1 - Math.sin(p * Math.PI)) * (H * 0.55)) + 1;
    const warm = sky.day < 0.7;
    buf.rect(sx - 1, sy, 5, 3, warm ? 'rgba(255,190,120,0.35)' : 'rgba(255,250,210,0.35)');
    buf.rect(sx, sy, 3, 3, warm ? '#ffcf86' : '#fff6c8');
  }
  // Clouds (at their seeded places).
  if (sky.night < 0.8) {
    const cloud = sky.day > 0.5 ? 'rgba(255,255,255,0.9)' : 'rgba(255,214,190,0.75)';
    for (let k = 0; k < 2; k++) {
      const hh = h32(s, k + 7);
      const span = W + 12;
      const cx = -6 + Math.floor(frac(((t / 1000) * (0.35 + k * 0.2)) / span + (hh % 100) / 100) * span);
      const cy = 2 + k * 3 + ((hh >>> 4) % 2);
      const cw = 5 + (hh % 3);
      for (let i = 0; i < cw; i++) {
        const xx = cx + i;
        if (xx < 0 || xx >= W) continue;
        buf.set(xx, cy + 1, cloud);
        if (i > 0 && i < cw - 1) buf.set(xx, cy, cloud);
      }
    }
  }
  // The city's silhouette (lit windows at night).
  const city = mix('#8ea8c6', '#1a2138', Math.max(sky.night, 1 - sky.day) * 0.9);
  const cityFar = mix('#b3c6dc', '#262f4d', Math.max(sky.night, 1 - sky.day) * 0.9);
  let bx = 0;
  let k = 0;
  while (bx < W) {
    const hh = h32(s, k + 300);
    const bw = 3 + (hh % 4);
    const bh = 3 + ((hh >>> 4) % Math.max(2, Math.floor(H * 0.42)));
    const far = (hh >>> 9) % 3 === 0;
    const ww = Math.min(bw, W - bx);
    buf.rect(bx, H - bh - (far ? 2 : 0), ww, bh + (far ? 2 : 0), far ? cityFar : city);
    if (sky.night > 0.2) {
      for (let wy = H - bh + 1; wy < H - 1; wy += 2) {
        for (let wx = bx + 1; wx < bx + ww - 1; wx += 2) {
          const on = h32(s + wx * 31, wy) % 3 === 0;
          if (on) buf.set(wx, wy, Math.floor(t / 3000 + wx + wy) % 17 === 0 ? '#c99a40' : '#f7d77a');
        }
      }
    } else if (!far && bw > 3) {
      for (let wy = H - bh + 1; wy < H - 1; wy += 2) buf.rect(bx + 1, wy, ww - 2, 1, mix(city, '#e6f0fa', 0.35));
    }
    bx += bw;
    k++;
  }
  if (dress === 'christmas') seasonalWindow(buf, s);
  return buf;
}

/**
 * The Christmas dress's snow on the glass: a ledge of two rows and twelve flakes, as at time 0.
 * @param {PixelBuf} buf
 * @param {number} seed
 */
function seasonalWindow(buf, seed) {
  const snow = 'rgba(237,243,243,0.7)';
  buf.rect(0, buf.h - 2, buf.w, 2, snow);
  for (let i = 0; i < 12; i++) {
    const x = (seed + i * 17) % Math.max(1, buf.w);
    const y = (i * 11) % Math.max(1, buf.h);
    buf.set(x, y, snow);
  }
}
