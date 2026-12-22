// @ts-check
// The mips of the city's pictures (CITY-WORLD, 3.1): `halve` makes a picture half as wide and as high by averaging each 2 by 2 block, premultiplied by the
// alpha and rounding half up, so a flat colour stays the same colour and a checker becomes its mean; `spriteMip` and `mipChain` apply it down the chain of
// mips (1, 1/2, 1/4, 1/8, 1/16). New code, not ported. Pure: no DOM, no clock, no random.
import { PixelBuf } from '../core/pixbuf.js';

/** The mips a city piece is shown at, from the full picture down. */
export const MIPS = Object.freeze([1, 1 / 2, 1 / 4, 1 / 8, 1 / 16]);

/**
 * A picture half as wide and as high: each output pixel is the mean of a 2 by 2 block, weighted by alpha. An odd edge is read as transparent beyond it, so the
 * result is `ceil(w / 2)` by `ceil(h / 2)`.
 * @param {PixelBuf} src
 * @returns {PixelBuf}
 */
export function halve(src) {
  const w = Math.ceil(src.w / 2);
  const h = Math.ceil(src.h / 2);
  const out = new PixelBuf(w, h);
  const s = src.data;
  const d = out.data;
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      let a = 0;
      let r = 0;
      let g = 0;
      let b = 0;
      for (let j = 0; j < 2; j++) {
        const sy = y * 2 + j;
        if (sy >= src.h) continue;
        for (let i = 0; i < 2; i++) {
          const sx = x * 2 + i;
          if (sx >= src.w) continue;
          const k = (sy * src.w + sx) * 4;
          const pa = s[k + 3];
          if (!pa) continue;
          a += pa;
          r += s[k] * pa;
          g += s[k + 1] * pa;
          b += s[k + 2] * pa;
        }
      }
      if (!a) continue;
      const o = (y * w + x) * 4;
      d[o] = Math.floor((r + a / 2) / a);
      d[o + 1] = Math.floor((g + a / 2) / a);
      d[o + 2] = Math.floor((b + a / 2) / a);
      d[o + 3] = Math.floor((a + 2) / 4);
    }
  }
  return out;
}

/**
 * A picture padded with transparent pixels to an even width and height (on the east and south edges).
 * @param {PixelBuf} src
 * @returns {PixelBuf}
 */
export function padEven(src) {
  if (src.w % 2 === 0 && src.h % 2 === 0) return src;
  const out = new PixelBuf(src.w + (src.w % 2), src.h + (src.h % 2));
  for (let y = 0; y < src.h; y++) out.data.set(src.data.subarray(y * src.w * 4, (y + 1) * src.w * 4), y * out.w * 4);
  return out;
}

/**
 * The octaves between 1 and a mip: 0 for 1, 1 for 1/2, up to 4 for 1/16. Throws for another value.
 * @param {number} m
 */
export function octavesOf(m) {
  const k = MIPS.indexOf(m);
  if (k < 0) throw new Error(`mip ${m} is not one of 1, 1/2, 1/4, 1/8, 1/16`);
  return k;
}

/**
 * A sprite at mip `m`: padded to even sizes, then halved once for each octave. The size is `ceil(w * m)` by `ceil(h * m)` for the sizes the chain meets.
 * @param {PixelBuf} src @param {number} m
 * @returns {PixelBuf}
 */
export function spriteMip(src, m) {
  let out = src;
  for (let k = octavesOf(m); k > 0; k--) out = halve(padEven(out));
  return out;
}

/**
 * Every mip of a picture, from 1 down to 1/16, each made from the one before.
 * @param {PixelBuf} src
 * @returns {{ m: number, buf: PixelBuf }[]}
 */
export function mipChain(src) {
  /** @type {{ m: number, buf: PixelBuf }[]} */
  const out = [{ m: 1, buf: src }];
  for (let k = 1; k < MIPS.length; k++) out.push({ m: MIPS[k], buf: halve(padEven(out[k - 1].buf)) });
  return out;
}
