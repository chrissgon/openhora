// @ts-check
// The figures' costume items of the world's dress (wireframe canvas UB-22 to UB-29). The Christmas and Halloween costumes (santa, witch, pumpkin hat,
// vampire), the sunglasses and the beanie are the ported renderer's own (character/render.js); the mask and necklace, the frevo umbrella, the straw hat,
// the flower crown and the scarf are new procedural code in the same style, laid over the renderer's figure: standing, facing down, frame 0, the figure's
// pixels kept as they are. A costume item is the only thing a date changes on a figure.

import { renderCharacter, CHAR_W, CHAR_H } from '../character/render.js';
import { shade } from '../core/color.js';
import { PixelBuf } from '../core/pixbuf.js';
import { make } from './kit.js';

/** @typedef {import('../api.js').Appearance} Appearance */

/** The costume items, by name. */
export const COSTUMES = /** @type {const} */ (['santa', 'witch', 'pumpkin', 'vampire', 'mask', 'frevo', 'straw', 'crown', 'sunglasses', 'beanie', 'scarf']);
/** @typedef {typeof COSTUMES[number]} Costume */

const RENDERED = new Set(['santa', 'witch', 'pumpkin', 'vampire']);

/**
 * The figure of a look, standing, facing down, frame 0, with its renderer's costume when it has one.
 * @param {Appearance} look
 * @param {Costume} [costume]
 */
function base(look, costume) {
  /** @type {Appearance} */
  let a = look;
  if (costume === 'sunglasses') a = { ...look, accessory: 'sunglasses', accessoryColor: '#15161c' };
  if (costume === 'beanie') a = { ...look, accessory: 'beanie', accessoryColor: '#e07b2e' };
  const cos = costume && RENDERED.has(costume) ? /** @type {'santa' | 'witch' | 'pumpkin' | 'vampire'} */ (costume) : undefined;
  return renderCharacter({ appearance: a, dir: 'down', pose: 'stand', frame: 0, costume: cos }).buf;
}

/**
 * An item drawn over the figure in its own buffer, outlined on its own, then laid on.
 * @param {PixelBuf} fig
 * @param {(b: PixelBuf) => void} paint
 */
function over(fig, paint) {
  const item = new PixelBuf(fig.w, fig.h);
  paint(item);
  item.outline();
  fig.draw(item, 0, 0);
  return fig;
}

/** The eye mask (on the eyes' row, a strap round the head) and the bead necklace. @param {PixelBuf} b */
function mask(b) {
  b.hline(4, 19, 12, '#7b3fb0');
  b.stamp(['.ppppp..ppppp.', 'ppkkppggppkkpp', 'pppppp..pppppp'], 5, 12, { p: '#9b5be0', k: '#1f1a2b', g: '#f2c14e' });
  b.set(5, 12, '#f2c14e');
  b.set(18, 12, '#f2c14e');
  // the necklace: beads in colours round the neck and down the chest
  const beads = ['#e5423f', '#f2c14e', '#3fb6a8', '#7b5be0', '#4cc36a'];
  const path = [[7, 18], [8, 19], [9, 20], [10, 21], [11, 21], [12, 21], [13, 21], [14, 20], [15, 19], [16, 18]];
  path.forEach(([x, y], i) => b.set(x, y, beads[i % beads.length]));
}

/** The straw hat with a frayed brim. @param {PixelBuf} b */
function straw(b) {
  const s = '#e3c26a';
  b.rect(8, 2, 8, 4, s);
  b.hline(8, 15, 2, shade(s, 0.12));
  b.hline(8, 15, 5, '#b2402f');
  b.rect(2, 6, 20, 2, s);
  b.hline(2, 21, 6, shade(s, 0.1));
  b.hline(2, 21, 7, shade(s, -0.12));
  for (let x = 2; x < 22; x += 2) b.set(x, 8, shade(s, -0.18));
  for (let x = 9; x < 15; x += 2) b.set(x, 3, shade(s, -0.1));
}

/** The flower crown: blossoms in pink, white and yellow on a green band. @param {PixelBuf} b */
function crown(b) {
  b.hline(5, 18, 7, '#4f9a45');
  const flowers = ['#f07ab8', '#f4f2ee', '#f2c14e'];
  for (let i = 0, x = 5; x <= 17; x += 3, i++) {
    const c = flowers[i % 3];
    b.set(x, 6, c);
    b.set(x + 1, 6, c);
    b.set(x, 5, shade(c, 0.1));
    b.set(x + 1, 7, i % 3 === 2 ? '#e07b2e' : '#f2c14e');
  }
}

/** The knitted scarf round the neck, one end hanging. @param {PixelBuf} b */
function scarf(b) {
  const c = '#d6283a';
  b.rect(6, 17, 12, 2, c);
  for (let x = 6; x < 18; x += 2) b.set(x, 18, shade(c, -0.15));
  b.rect(14, 19, 3, 6, c);
  b.hline(14, 16, 21, '#f4f2ee');
  b.hline(14, 16, 24, shade(c, -0.15));
  b.set(14, 25, c);
  b.set(16, 25, c);
}

/**
 * A figure in a costume item, as a pixel buffer: 24 by 37, or 30 by 40 with the frevo umbrella.
 * @param {Appearance} look
 * @param {Costume} costume
 * @returns {PixelBuf}
 */
export function figureIn(look, costume) {
  const fig = base(look, costume);
  if (costume === 'mask') return over(fig, mask);
  if (costume === 'straw') return over(fig, straw);
  if (costume === 'crown') return over(fig, crown);
  if (costume === 'scarf') return over(fig, scarf);
  if (costume === 'frevo') return frevo(fig);
  return fig;
}

/**
 * The small frevo umbrella held up beside the figure: a 30 by 40 picture, the figure at (2, 6).
 * @param {PixelBuf} fig
 */
function frevo(fig) {
  return make(30, 40, (b) => {
    b.draw(fig, 2, 6);
    const item = new PixelBuf(30, 40);
    const bands = ['#e5423f', '#f2c14e', '#4cc36a', '#3d7be0', '#f07ab8'];
    for (let r = 0; r < 6; r++) {
      const half = 2 + r;
      for (let dx = -half; dx <= half; dx++) item.set(22 + dx, 1 + r, bands[Math.floor(((dx + half) / (2 * half + 1)) * bands.length)]);
    }
    for (let dx = -7; dx <= 7; dx += 2) item.set(22 + dx, 7, '#2a2a33');
    item.vline(22, 7, 26, '#6d6a72');
    item.set(21, 26, '#6d452c');
    item.outline();
    b.draw(item, 0, 0);
  });
}

/** The size a costume item gives its figure. @param {Costume} costume */
export function figureSize(costume) {
  return costume === 'frevo' ? { w: 30, h: 40 } : { w: CHAR_W, h: CHAR_H };
}
