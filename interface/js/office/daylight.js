// @ts-check
// Ported from habblaud (the repository marmottajr/habblaud on GitHub), commit faa1a01, client/src/world/render/daylight.ts. MIT License, Copyright (c) 2026 Márcio Junior. // validate: allow english-only -- the copyright holder's name
// Changes: TypeScript types moved into JSDoc, comments and phase names translated to English; effectiveHour takes the local hour as a number, not a Date; parseHourParam (the hour parameter of the address) and daylightModeOf are not ported; localHourOf is added: the local hour of an instant in a zone given by its offset in minutes; approachAmbient lerps the colours as floats, not rounded, so that a slow fade reaches its target (rgbCss rounds).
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

// The day and night cycle (pure): the phase of the day, the light level and the multiply colours of the outside and of the
// interiors by the local hour, and the effective hour (the setting or the clock). The drawing (the light map, the halos)
// is in lighting.js.

/** @typedef {'auto' | 'day' | 'night'} DaylightMode */
/** @typedef {'late-night' | 'dawn' | 'day' | 'dusk' | 'night'} DayPhase */
/** @typedef {readonly [number, number, number]} Rgb */

/**
 * @typedef {object} Ambient
 * @property {number} hour
 * @property {DayPhase} phase
 * @property {number} night  0 = full day, 1 = closed night
 * @property {number} warm  0..1: the strength of the warm tint of dawn and dusk
 * @property {Rgb} outside  multiplied over the outside (lawn, street, gardens)
 * @property {Rgb} inside  multiplied over the lit interiors (rooms with people, the corridor, the Reception)
 * @property {Rgb} dim  multiplied over the empty common rooms at night (the night watch's light)
 */

/** The hour used when the cycle is fixed on "always day" and "always night". */
export const FIXED_DAY_HOUR = 13.5;
export const FIXED_NIGHT_HOUR = 22.5;

/** @type {Rgb} */
export const WHITE = [255, 255, 255];
/** Lamp light (interiors at night). @type {Rgb} */
const LAMP = [244, 220, 184];
/** Low sun coming through the windows (dawn and dusk). @type {Rgb} */
const SUN = [255, 222, 184];
/** An empty common room at night: a bluish half light. @type {Rgb} */
const VIGIL = [138, 144, 180];

/**
 * The sky's keys along the day: [hour, night, warm, the outside's colour]. Linear interpolation, with the wrap at midnight
 * continuous (0 h and 24 h equal). The late night is a little darker than the start of the night; dawn passes through
 * violet and pink, dusk through gold and orange to the purple of twilight.
 * @type {readonly (readonly [number, number, number, Rgb])[]}
 */
export const KEYS = [
  [0, 1, 0, [70, 84, 140]],
  [4.5, 1, 0, [72, 86, 142]],
  [5.25, 0.86, 0.25, [104, 100, 156]],
  [5.9, 0.56, 0.8, [190, 146, 168]],
  [6.5, 0.2, 1, [255, 208, 174]],
  [7.25, 0, 0.35, [255, 238, 220]],
  [8, 0, 0, WHITE],
  [16.25, 0, 0, WHITE],
  [17.25, 0.04, 0.45, [255, 236, 206]],
  [18, 0.24, 1, [255, 202, 162]],
  [18.6, 0.55, 0.75, [194, 148, 164]],
  [19.25, 0.85, 0.3, [110, 108, 162]],
  [20, 1, 0, [80, 96, 150]],
  [24, 1, 0, [70, 84, 140]],
];

const clamp = (/** @type {number} */ v, /** @type {number} */ a, /** @type {number} */ b) => (v < a ? a : v > b ? b : v);

/**
 * An hour normalised to [0, 24).
 * @param {number} hour
 * @returns {number}
 */
export function wrapHour(hour) {
  if (!Number.isFinite(hour)) return 0;
  return ((hour % 24) + 24) % 24;
}

/**
 * The local hour (fractional) of an instant in a zone given by its offset from UTC in minutes.
 * @param {number} wallMs  ms since the epoch
 * @param {number} offsetMinutes
 * @returns {number}
 */
export function localHourOf(wallMs, offsetMinutes) {
  return wrapHour((wallMs + offsetMinutes * 60000) / 3600000);
}

/**
 * @param {Rgb} a
 * @param {Rgb} b
 * @param {number} t
 * @returns {Rgb}
 */
export function mixRgb(a, b, t) {
  const k = clamp(t, 0, 1);
  return [Math.round(a[0] + (b[0] - a[0]) * k), Math.round(a[1] + (b[1] - a[1]) * k), Math.round(a[2] + (b[2] - a[2]) * k)];
}

/**
 * @param {number} hour
 * @returns {DayPhase}
 */
export function phaseOf(hour) {
  const h = wrapHour(hour);
  if (h < 5) return 'late-night';
  if (h < 7) return 'dawn';
  if (h < 17) return 'day';
  if (h < 19) return 'dusk';
  return 'night';
}

/**
 * The light level and the colours for a fractional local hour (0-24).
 * @param {number} hour
 * @returns {Ambient}
 */
export function ambientAt(hour) {
  const h = wrapHour(hour);
  let i = 0;
  while (i < KEYS.length - 2 && KEYS[i + 1][0] <= h) i++;
  const [h0, n0, w0, c0] = KEYS[i];
  const [h1, n1, w1, c1] = KEYS[i + 1];
  const u = (h - h0) / Math.max(1e-6, h1 - h0);
  const night = n0 + (n1 - n0) * u;
  const warm = w0 + (w1 - w0) * u;
  const outside = mixRgb(c0, c1, u);
  // lit interiors: a warm lamp at night; by day, a breath of the low sun through the windows
  const inside = mixRgb(mixRgb(WHITE, LAMP, night), SUN, warm * (1 - night) * 0.55);
  const dim = mixRgb(WHITE, VIGIL, night);
  return { hour: h, phase: phaseOf(h), night, warm, outside, inside, dim };
}

/**
 * The neutral ambient (full day): multiplying by it changes nothing.
 * @param {Ambient} a
 * @returns {boolean}
 */
export function isNeutral(a) {
  return a.night < 0.005 && a.outside[0] >= 254 && a.outside[1] >= 254 && a.outside[2] >= 254 && a.inside[2] >= 254;
}

/**
 * Moves `cur` toward `target` (the smooth change when the setting or the hour changes). The colours are lerped as floats,
 * not rounded: a rounded step smaller than half a unit never moves and the fade would stall short of its target.
 * @param {Ambient} cur
 * @param {Ambient} target
 * @param {number} k
 * @returns {Ambient}
 */
export function approachAmbient(cur, target, k) {
  const t = clamp(k, 0, 1);
  if (t >= 1) return target;
  const lerp = (/** @type {number} */ a, /** @type {number} */ b) => a + (b - a) * t;
  const lerp3 = (/** @type {Rgb} */ a, /** @type {Rgb} */ b) => /** @type {Rgb} */ ([lerp(a[0], b[0]), lerp(a[1], b[1]), lerp(a[2], b[2])]);
  return {
    hour: target.hour,
    phase: target.phase,
    night: lerp(cur.night, target.night),
    warm: lerp(cur.warm, target.warm),
    outside: lerp3(cur.outside, target.outside),
    inside: lerp3(cur.inside, target.inside),
    dim: lerp3(cur.dim, target.dim),
  };
}

/**
 * The distance between two ambients (to know whether the change is over).
 * @param {Ambient} a
 * @param {Ambient} b
 * @returns {number}
 */
export function ambientDistance(a, b) {
  let d = Math.abs(a.night - b.night) * 255 + Math.abs(a.warm - b.warm) * 255;
  for (let i = 0; i < 3; i++) d += Math.abs(a.outside[i] - b.outside[i]) + Math.abs(a.inside[i] - b.inside[i]) + Math.abs(a.dim[i] - b.dim[i]);
  return d;
}

/**
 * Sun beams through the north wall's windows: the length on the floor (world px), the horizontal slant per px down (negative
 * in the morning: the sun comes from the east and the light falls to the west) and the opacity. null outside the hours of sun.
 * The beams grow with a low sun and are strongest early in the morning and late in the afternoon. Kept for a later package.
 * @param {number} hour
 * @returns {{ len: number, skew: number, alpha: number } | null}
 */
export function sunbeamAt(hour) {
  const h = wrapHour(hour);
  if (h <= 6.1 || h >= 18.4) return null;
  // the sun's arc: 0 at sunrise (6 h) and sunset (18 h), 1 at noon
  const p = clamp((h - 6) / 12, 0, 1);
  const elevation = Math.sin(p * Math.PI);
  const len = clamp(18 + (1 - elevation) * 70, 18, 88);
  const skew = clamp(-Math.cos(p * Math.PI) * 0.9, -0.9, 0.9);
  // it fades in and out near sunrise and sunset; it peaks early in the morning and late in the afternoon
  const edge = Math.min(clamp((h - 6.1) / 0.6, 0, 1), clamp((18.4 - h) / 0.6, 0, 1));
  const golden = Math.max(0, 1 - Math.abs(h - 7.2) / 1.6, 1 - Math.abs(h - 17.2) / 1.6);
  return { len: Math.round(len), skew, alpha: edge * (0.12 + 0.2 * golden) };
}

/**
 * The cycle's effective hour: a forced one (a test) wins over the setting; else the local hour.
 * @param {DaylightMode} mode
 * @param {number | null} override
 * @param {number} localHour  the local hour, fractional
 * @returns {number}
 */
export function effectiveHour(mode, override, localHour) {
  if (override !== null && Number.isFinite(override)) return wrapHour(override);
  if (mode === 'day') return FIXED_DAY_HOUR;
  if (mode === 'night') return FIXED_NIGHT_HOUR;
  return wrapHour(localHour);
}

/**
 * @param {Rgb} c
 * @returns {string}
 */
export function rgbCss(c) {
  return `rgb(${Math.round(c[0])},${Math.round(c[1])},${Math.round(c[2])})`;
}
