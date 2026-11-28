// @ts-check
// Ported from habblaud (the repository marmottajr/habblaud on GitHub), commit faa1a01, client/src/art/core/color.ts. MIT License, Copyright (c) 2026 Márcio Junior. // validate: allow english-only -- the copyright holder's name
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

// Colour utilities (pure): parsing, mixing and shading ramps with a hue shift.
// Shadows pull toward blue (cool) and highlights toward yellow (warm), as in traditional pixel art.

/** @typedef {readonly [number, number, number, number]} RGBA */

/** @type {Map<string, RGBA>} */
const parseCache = new Map();
/** @type {RGBA} */
const MAGENTA = [255, 0, 255, 255];

/**
 * Converts '#rgb', '#rrggbb', '#rrggbbaa', 'rgb()/rgba()' and 'hsl()/hsla()' to RGBA (0–255).
 * @returns {RGBA}
 */
export function parseColor(/** @type {string} */ c) {
  let v = parseCache.get(c);
  if (!v) {
    v = parseUncached(c);
    parseCache.set(c, v);
  }
  return v;
}

/** @returns {RGBA} */
function parseUncached(/** @type {string} */ c) {
  const s = c.trim().toLowerCase();
  if (s === 'transparent') return [0, 0, 0, 0];
  if (s.startsWith('#')) {
    const hex = s.slice(1);
    if (hex.length === 3 || hex.length === 4) {
      const n = [...hex].map((ch) => parseInt(ch + ch, 16));
      return [n[0], n[1], n[2], hex.length === 4 ? n[3] : 255];
    }
    if (hex.length === 6 || hex.length === 8) {
      const n = (/** @type {number} */ i) => parseInt(hex.slice(i, i + 2), 16);
      return [n(0), n(2), n(4), hex.length === 8 ? n(6) : 255];
    }
    return MAGENTA;
  }
  const fn = /^(rgba?|hsla?)\(([^)]*)\)$/.exec(s);
  if (!fn) return MAGENTA;
  const parts = fn[2].split(/[\s,/]+/).filter(Boolean);
  const num = (/** @type {string | undefined} */ p, /** @type {number} */ scale) => {
    if (p === undefined) return 1;
    return p.endsWith('%') ? (parseFloat(p) / 100) * scale : parseFloat(p);
  };
  const alphaOf = (/** @type {string | undefined} */ p) => {
    if (p === undefined) return 255;
    const a = p.endsWith('%') ? parseFloat(p) / 100 : parseFloat(p);
    return Math.round(clamp01(a) * 255);
  };
  if (fn[1].startsWith('rgb')) {
    return [
      Math.round(num(parts[0], 255)),
      Math.round(num(parts[1], 255)),
      Math.round(num(parts[2], 255)),
      alphaOf(parts[3]),
    ];
  }
  const h = parseFloat(parts[0] ?? '0');
  const sat = num(parts[1], 1);
  const lig = num(parts[2], 1);
  const [r, g, b] = hslToRgb(h, sat, lig);
  return [r, g, b, alphaOf(parts[3])];
}

/** @returns {number} */
export function clamp01(/** @type {number} */ v) {
  return v < 0 ? 0 : v > 1 ? 1 : v;
}

const hex2 = (/** @type {number} */ n) => Math.round(Math.max(0, Math.min(255, n))).toString(16).padStart(2, '0');

/** @returns {string} */
export function toHex(/** @type {number} */ r, /** @type {number} */ g, /** @type {number} */ b, a = 255) {
  return a >= 255 ? `#${hex2(r)}${hex2(g)}${hex2(b)}` : `#${hex2(r)}${hex2(g)}${hex2(b)}${hex2(a)}`;
}

/** @returns {[number, number, number]} */
export function rgbToHsl(/** @type {number} */ r, /** @type {number} */ g, /** @type {number} */ b) {
  const rn = r / 255;
  const gn = g / 255;
  const bn = b / 255;
  const max = Math.max(rn, gn, bn);
  const min = Math.min(rn, gn, bn);
  const l = (max + min) / 2;
  if (max === min) return [0, 0, l];
  const d = max - min;
  const s = l > 0.5 ? d / (2 - max - min) : d / (max + min);
  /** @type {number} */
  let h;
  if (max === rn) h = (gn - bn) / d + (gn < bn ? 6 : 0);
  else if (max === gn) h = (bn - rn) / d + 2;
  else h = (rn - gn) / d + 4;
  return [h * 60, s, l];
}

/** @returns {[number, number, number]} */
export function hslToRgb(/** @type {number} */ h, /** @type {number} */ s, /** @type {number} */ l) {
  const hh = (((h % 360) + 360) % 360) / 360;
  if (s === 0) {
    const v = Math.round(l * 255);
    return [v, v, v];
  }
  const q = l < 0.5 ? l * (1 + s) : l + s - l * s;
  const p = 2 * l - q;
  const ch = (/** @type {number} */ t) => {
    let x = t;
    if (x < 0) x += 1;
    if (x > 1) x -= 1;
    if (x < 1 / 6) return p + (q - p) * 6 * x;
    if (x < 1 / 2) return q;
    if (x < 2 / 3) return p + (q - p) * (2 / 3 - x) * 6;
    return p;
  };
  return [Math.round(ch(hh + 1 / 3) * 255), Math.round(ch(hh) * 255), Math.round(ch(hh - 1 / 3) * 255)];
}

/**
 * Moves hue `h` toward `target` by up to `deg` degrees (the shortest way round).
 * @returns {number}
 */
function towardHue(/** @type {number} */ h, /** @type {number} */ target, /** @type {number} */ deg) {
  let d = ((target - h + 540) % 360) - 180;
  if (Math.abs(d) < deg) return target;
  d = Math.sign(d) * deg;
  return (h + d + 360) % 360;
}

/** @type {Map<string, string>} */
const shadeCache = new Map();

/**
 * Lightens (k > 0) or darkens (k < 0) a colour by `k` of HSL lightness, with a hue shift:
 * shadows go toward blue-violet and lights toward yellow. Keeps the alpha.
  * @returns {string}
 */
export function shade(/** @type {string} */ c, /** @type {number} */ k) {
  if (k === 0) return c;
  const key = `${c}|${k}`;
  const hit = shadeCache.get(key);
  if (hit) return hit;
  const [r, g, b, a] = parseColor(c);
  let [h, s, l] = rgbToHsl(r, g, b);
  const amt = Math.abs(k);
  if (k < 0) {
    h = towardHue(h, 235, amt * 55 * Math.min(1, s * 2 + 0.2));
    s = clamp01(s + amt * 0.12);
  } else {
    h = towardHue(h, 48, amt * 35 * Math.min(1, s * 2 + 0.2));
    s = clamp01(s - amt * 0.05);
  }
  l = clamp01(l + k);
  const [nr, ng, nb] = hslToRgb(h, s, l);
  const out = toHex(nr, ng, nb, a);
  shadeCache.set(key, out);
  return out;
}

/**
 * Linear mix of two colours (t = 0 gives a, t = 1 gives b).
 * @returns {string}
 */
export function mix(/** @type {string} */ a, /** @type {string} */ b, /** @type {number} */ t) {
  const ca = parseColor(a);
  const cb = parseColor(b);
  const u = clamp01(t);
  return toHex(
    ca[0] + (cb[0] - ca[0]) * u,
    ca[1] + (cb[1] - ca[1]) * u,
    ca[2] + (cb[2] - ca[2]) * u,
    ca[3] + (cb[3] - ca[3]) * u,
  );
}

/**
 * The same colour with another alpha (0–1).
 * @returns {string}
 */
export function withAlpha(/** @type {string} */ c, /** @type {number} */ a) {
  const [r, g, b] = parseColor(c);
  return toHex(r, g, b, Math.round(clamp01(a) * 255));
}

/**
 * Approximate relative luminance (0–1).
 * @returns {number}
 */
export function luminance(/** @type {string} */ c) {
  const [r, g, b] = parseColor(c);
  return (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255;
}

/**
 * Saturation and lightness adjusted directly (no hue shift).
 * @returns {string}
 */
export function tone(/** @type {string} */ c, /** @type {{ s?: number; l?: number; h?: number }} */ opts) {
  const [r, g, b, a] = parseColor(c);
  const [h, s, l] = rgbToHsl(r, g, b);
  const [nr, ng, nb] = hslToRgb(h + (opts.h ?? 0), clamp01(s + (opts.s ?? 0)), clamp01(l + (opts.l ?? 0)));
  return toHex(nr, ng, nb, a);
}

/**
 * A ramp of 5 tones of a material: highlight, light, base, shadow, deep shadow.
 * @typedef {object} Ramp
 * @property {string} hi
 * @property {string} lt
 * @property {string} base
 * @property {string} dk
 * @property {string} dd
 */

/** @type {Map<string, Ramp>} */
const rampCache = new Map();

/** @returns {Ramp} */
export function ramp(/** @type {string} */ base, step = 0.08) {
  const key = `${base}|${step}`;
  let r = rampCache.get(key);
  if (!r) {
    r = {
      hi: shade(base, step * 2),
      lt: shade(base, step),
      base,
      dk: shade(base, -step),
      dd: shade(base, -step * 2),
    };
    rampCache.set(key, r);
  }
  return r;
}

/** Outline colour: a very dark version of the neighbouring colour, pulled toward the standard blue-grey. */
export const OUTLINE = '#272b3b';
/** @type {Map<number, string>} */
const outlineCache = new Map();

/** @returns {string} */
export function outlineFor(/** @type {number} */ r, /** @type {number} */ g, /** @type {number} */ b) {
  const key = (r << 16) | (g << 8) | b;
  let v = outlineCache.get(key);
  if (!v) {
    v = mix(shade(toHex(r, g, b), -0.45), OUTLINE, 0.7);
    outlineCache.set(key, v);
  }
  return v;
}
