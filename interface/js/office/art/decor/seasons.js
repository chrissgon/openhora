// @ts-check
// The season pieces of the world's dress (wireframe canvas UB-26 spring, UB-27 summer, UB-28 autumn, UB-29 winter). New procedural code written for the
// interface in the style of Habblaud's art (see kit.js). Every season has the same six elements, one of each: a plant overlay, a costume item (costumes.js),
// a rug, a wall tint, a window and a prop of its own. The falling particles are outside, on the window's glass, never inside the room. A strip's frame 0 is
// its still frame.

import { ramp, shade, withAlpha } from '../core/color.js';
import { PixelBuf } from '../core/pixbuf.js';
import { SHADOW, disc, falling, make, monstera, PLANT_LEAVES, ring, rug, sky, wall, windowPane } from './kit.js';
import { flake, frostOverlay, snowPile } from './holidays.js';

/** The four seasons, in the order of the year from March. */
export const SEASONS = /** @type {const} */ (['spring', 'summer', 'autumn', 'winter']);
/** @typedef {typeof SEASONS[number]} Season */

/** Each season's wall tint: the wall style's own face, tinted (UB-26 to UB-29). */
export const WALL_TINT = { spring: '#e2f2e6', summer: '#f7efcf', autumn: '#efd2a8', winter: '#dde8f5' };
/** The winter's cool wash over the whole room: #b9d3f5 at 7 percent alpha (UB-29). */
export const COOL_WASH = withAlpha('#b9d3f5', 0.07);

// ---------------------------------------------------------------- the rugs

export function springRug() {
  return rug({
    field: '#bfe0a6', grain: '#b2d798', texture: 'dots', band: '#f4f2ee', edge: '#6fb36a', fringe: '#f4f2ee',
    motif: (b, x, y, i) => b.stamp(['.p.', 'pyp', '.p.'], x, y, { p: ['#f07ab8', '#f4b6d2', '#c9a0ef'][i % 3], y: '#f2c14e' }),
    corner: (b, x, y) => b.stamp(['..pp....', '.pyyp...', '..pp.g..', '....g...', '...ggg..', '..g.g.g.', '....g...', '........'], x, y, { p: '#f07ab8', y: '#f2c14e', g: '#4f9a45' }),
    medallion: (b, cx, cy) => {
      disc(b, cx, cy, '#f4f2ee', '#6fb36a');
      for (let k = 0; k < 5; k++) {
        const a = (k / 5) * Math.PI * 2 - Math.PI / 2;
        b.ellipse(cx + Math.cos(a) * 4, cy + Math.sin(a) * 3.5, 3, 2.5, k % 2 ? '#f4b6d2' : '#f07ab8');
      }
      b.ellipse(cx, cy, 2, 2, '#f2c14e');
    },
  });
}

export function summerRug() {
  return rug({
    field: '#ead3a0', grain: '#dfc48c', texture: 'speckle', band: '#2fb5b0', edge: '#1f7f8a', fringe: '#f4ecd8',
    motif: (b, x, y) => b.stamp(['.ww.', 'w..w', '...w'], x, y + 1, { w: '#f4f2ee' }),
    corner: (b, x, y) => b.stamp(['..s.....', '.s.s....', 's.ooo...', '.ooooo..', '.ooooo..', '..ooo...', '........', '........'], x + 1, y + 1, { s: '#f2c14e', o: '#f28a2e' }),
    medallion: (b, cx, cy) => {
      disc(b, cx, cy, '#2fb5b0', '#1f7f8a');
      for (let k = 0; k < 8; k++) {
        const a = (k / 8) * Math.PI * 2;
        b.line(cx + Math.cos(a) * 5, cy + Math.sin(a) * 4, cx + Math.cos(a) * 8, cy + Math.sin(a) * 6.5, '#f2c14e');
      }
      b.ellipse(cx, cy, 4, 3.5, '#f6c445');
      b.set(cx - 1, cy - 1, '#fff3b8');
    },
  });
}

/**
 * A maple leaf of about 7 by 7 centred on (cx, cy).
 * @param {PixelBuf} b
 * @param {number} cx
 * @param {number} cy
 * @param {string} c
 */
function maple(b, cx, cy, c) {
  b.stamp(['...x...', '.x.x.x.', '.xxxxx.', 'xxxxxxx', '.xxxxx.', '..xxx..', '...s...'], cx - 3, cy - 3, { x: c, s: shade(c, -0.25) });
}

export function autumnRug() {
  return rug({
    field: '#a4532c', grain: '#944a27', texture: 'weave', band: '#d4a23a', edge: '#6b3a1f', fringe: '#e8d6b0',
    motif: (b, x, y, i) => b.stamp(['.l..', 'lll.', '.lll', '..l.'], x, y, { l: ['#b8432f', '#7a4a2b', '#e07b2e'][i % 3] }),
    corner: (b, x, y) => maple(b, x + 4, y + 4, '#b8432f'),
    medallion: (b, cx, cy) => {
      disc(b, cx, cy, '#e8d6b0', '#6b3a1f');
      b.stamp(['....x....', '.x..x..x.', '.xx.x.xx.', '.xxxxxxx.', 'xxxxxxxxx', '.xxxxxxx.', '..xxxxx..', '...xxx...', '....s....', '....s....'], cx - 4, cy - 5, { x: '#c84a2a', s: '#6b3a1f' });
    },
  });
}

export function winterRug() {
  return rug({
    field: '#cfe3f2', grain: '#c0d8ec', texture: 'check', band: '#f6f9fe', edge: '#7fa7cf', fringe: '#f6f9fe',
    motif: (b, x, y) => flake(b, x + 2, y + 2, '#7fa7cf'),
    corner: (b, x, y) => { flake(b, x + 4, y + 4, '#5f8fc0'); b.set(x + 4, y + 4, '#f6f9fe'); },
    medallion: (b, cx, cy) => {
      disc(b, cx, cy, '#f6f9fe', '#7fa7cf');
      for (let k = 0; k < 6; k++) {
        const a = (k / 6) * Math.PI * 2;
        b.line(cx, cy, cx + Math.round(Math.cos(a) * 7), cy + Math.round(Math.sin(a) * 6), '#5f8fc0');
        b.set(cx + Math.round(Math.cos(a) * 4), cy + Math.round(Math.sin(a) * 3.5) - 1, '#5f8fc0');
      }
      b.set(cx, cy, '#cfe3f2');
    },
  });
}

/** @param {Season} season */
export function wallTint(season) {
  return wall(WALL_TINT[season]);
}

// ---------------------------------------------------------------- the windows (32 by 24, each with its own main colour)

/** @param {number} frame */
export function springWindow(frame) {
  return windowPane(32, 24, (b, x, y, w, h) => {
    sky(b, x, y, w, h, '#a9d6f5', '#e3f3fb');
    b.ellipse(x + 6, y + h - 2, 8, 4, '#8fcf7a');
    b.ellipse(x + w - 7, y + h - 1, 9, 4, '#7cc46a');
    falling(b, x, y, w, h, { n: 9, seed: 26, frame, step: 3, drift: 1, paint: (bb, px, py, i) => { bb.set(px, py, i % 2 ? '#f07ab8' : '#f4b6d2'); if (i % 3 === 0) bb.set(px + 1, py, '#f4b6d2'); } });
  });
}

export function summerWindow() {
  return windowPane(32, 24, (b, x, y, w, h) => {
    sky(b, x, y, w, h, '#3fa4ec', '#9fd8fb');
    ring(x + w - 9.5, y + 5.5, 6.5, 0, (px, py, _a, d) => b.set(px, py, withAlpha('#fff3b8', 0.5 - d * 0.06)));
    b.ellipse(x + w - 9.5, y + 5.5, 3.5, 3.5, '#ffd95a');
    b.ellipse(x + w - 10, y + 5, 2, 2, '#fff3b8');
    b.rect(x, y + h - 3, w, 3, '#7cc46a');
  });
}

/** @param {number} frame */
export function autumnWindow(frame) {
  return windowPane(32, 24, (b, x, y, w, h) => {
    sky(b, x, y, w, h, '#e3a45a', '#c9853f');
    b.ellipse(x + 7, y + h - 2, 9, 5, '#7a4a2b');
    b.ellipse(x + w - 6, y + h - 2, 8, 6, '#8b5a34');
    b.ellipse(x + 16, y + h, 6, 3, '#6b3f24');
    falling(b, x, y, w, h, { n: 8, seed: 28, frame, step: 3, drift: 1, paint: (bb, px, py, i) => { const c = ['#c84a2a', '#e07b2e', '#d4a23a'][i % 3]; bb.set(px, py, c); bb.set(px + 1, py + 1, shade(c, -0.15)); } });
  });
}

/** @param {number} frame */
export function winterWindow(frame) {
  return windowPane(32, 24, (b, x, y, w, h) => {
    sky(b, x, y, w, h, '#16204a', '#34477e');
    b.ellipse(x + 8, y + h, 10, 4, '#dfe9f7');
    b.ellipse(x + w - 6, y + h, 9, 3, '#c9d8ee');
    falling(b, x, y, w, h - 1, { n: 12, seed: 29, frame, step: 2, paint: (bb, px, py, i) => bb.set(px, py, i % 3 ? '#f6f8fc' : '#c9d8ee') });
  }, { sill: (b, x, y, w) => { b.hline(x + 1, x + w - 2, y - 1, '#f6f8fc'); b.hline(x + 4, x + 9, y - 2, '#f6f8fc'); b.hline(x + w - 10, x + w - 6, y - 2, '#f6f8fc'); } });
}

// ---------------------------------------------------------------- the plant overlays (27 by 40, laid over the monstera's own leaves)

/** Spring: blossoms over the leaves. */
export function springOverlay() {
  return make(27, 40, (b) => {
    PLANT_LEAVES.forEach((leaf, i) => {
      for (const [dx, dy] of [[-2, -1], [2, 1], [0, -2]].slice(0, 2 + (i % 2))) {
        const x = leaf.cx + dx;
        const y = leaf.cy + dy;
        const c = ['#f07ab8', '#f4f2ee', '#f4b6d2'][(i + dx + 3) % 3];
        b.stamp(['.p.', 'pyp', '.p.'], x - 1, y - 1, { p: c, y: '#f2c14e' });
      }
    });
  });
}

/** Summer: red hibiscus over the leaves. */
export function summerOverlay() {
  return make(27, 40, (b) => {
    for (const leaf of [PLANT_LEAVES[0], PLANT_LEAVES[1], PLANT_LEAVES[4], PLANT_LEAVES[5]]) {
      b.stamp(['.rr.r', 'rrrrr', 'rryrr', 'rrrr.', '.r.r.'], leaf.cx - 2, leaf.cy - 2, { r: '#d6283a', y: '#f2c14e' });
      b.set(leaf.cx - 1, leaf.cy - 2, '#ef5b63');
      b.set(leaf.cx + 1, leaf.cy + 1, '#9e1f2c');
    }
  });
}

/** Autumn: the leaves turned orange and red, with fallen leaves at the foot of the pot. The overlay is a recolour of the leaves and the fallen leaves. */
export function autumnOverlay() {
  return make(27, 40, (b) => {
    PLANT_LEAVES.forEach((leaf, i) => {
      const c = ramp(i % 2 ? '#c84a2a' : '#e07b2e', 0.07);
      b.ellipse(leaf.cx, leaf.cy, leaf.rx, leaf.ry, c.base);
      b.ellipse(leaf.cx - 1, leaf.cy - 1, leaf.rx - 2, leaf.ry - 2, c.lt);
      b.line(leaf.cx - leaf.rx + 2, leaf.cy + 1, leaf.cx + leaf.rx - 2, leaf.cy - 1, c.dk);
      b.clear(leaf.cx - leaf.rx + 1, leaf.cy - 1);
      b.clear(leaf.cx + leaf.rx - 1, leaf.cy + 1);
    });
    for (const [x, y, c] of [[3, 37, '#c84a2a'], [22, 38, '#e07b2e'], [5, 39, '#d4a23a'], [20, 36, '#c84a2a']]) {
      b.set(Number(x), Number(y), String(c));
      b.set(Number(x) + 1, Number(y), shade(String(c), -0.15));
    }
  });
}

/** Winter: frost and a little snow on the leaves. */
export function winterOverlay() {
  return frostOverlay(1);
}

/**
 * The monstera with a season's overlay over it.
 * @param {PixelBuf} overlay
 */
export function plantWith(overlay) {
  return make(27, 40, (b) => {
    b.draw(monstera(), 0, 0);
    b.draw(overlay, 0, 0);
  });
}

// ---------------------------------------------------------------- the props (decor only, on free floor, with a soft floor shadow)

/** Spring: a watering can beside a small pot of tulips, 31 by 18. */
export function wateringCan() {
  return make(31, 18, (b) => {
    const can = ramp('#5aa7d6', 0.08);
    b.rect(3, 6, 11, 9, can.base);
    b.hline(3, 13, 6, can.hi);
    b.vline(13, 6, 14, can.dk);
    b.rect(5, 4, 7, 2, can.lt);
    b.line(13, 9, 18, 4, can.dk);
    b.set(19, 3, can.lt);
    b.set(19, 4, can.lt);
    b.vline(1, 7, 11, can.dk);
    b.set(2, 7, can.dk);
    b.set(2, 11, can.dk);
    // the tulips in their pot
    const pot = ramp('#c06c43', 0.07);
    b.rect(21, 11, 8, 5, pot.base);
    b.hline(20, 29, 10, pot.lt);
    b.vline(28, 11, 15, pot.dk);
    for (const [x, c] of [[22, '#e5423f'], [25, '#f07ab8'], [27, '#f2c14e']]) {
      b.vline(Number(x), 5, 9, '#4f9a45');
      b.stamp(['c.c', 'ccc', 'ccc'], Number(x) - 1, 2, { c: String(c) });
    }
    b.set(23, 7, '#6fb36a');
    b.outline();
    b.shadow(15.5, 16.5, 14, 1.5, SHADOW, 0.22);
  });
}

/** Summer: a surfboard leaning in a low, lumpy mound of sand, with a starfish, 39 by 33. */
export function surfboard() {
  return make(39, 33, (b) => {
    // the board: a pointed cream board with smooth rails and one turquoise stripe, leaning, its tail in the sand
    const board = ramp('#f3ead2', 0.06);
    for (let t = 0; t <= 26; t++) {
      const cx = 13 + t * 0.55;
      const cy = 2 + t;
      const half = t < 4 ? t * 0.9 : t > 22 ? 3.5 : 3.5;
      for (let dx = -Math.ceil(half); dx <= Math.ceil(half); dx++) {
        const x = Math.round(cx + dx);
        b.set(x, cy, dx <= -2 ? board.hi : dx >= 2 ? board.dk : board.base);
      }
      b.set(Math.round(cx), cy, '#2fb5b0');
    }
    // the mound: low and spread out, its top uneven and lumpy, sand spilled round it
    const sand = ramp('#e3c88f', 0.07);
    b.ellipse(19, 29, 18, 4, sand.dk);
    b.ellipse(18, 28, 16, 4, sand.base);
    for (const [x, y, r] of [[11, 26, 4], [19, 25, 5], [27, 27, 4], [15, 27, 3]]) b.ellipse(x, y, r, 2.5, sand.base);
    for (const [x, y] of [[10, 25], [18, 24], [26, 26], [22, 25]]) b.set(x, y, sand.lt);
    for (const [x, y] of [[2, 31], [35, 31], [5, 32], [37, 30]]) b.set(x, y, sand.lt);
    // the starfish
    b.stamp(['..o..', 'ooooo', '.ooo.', 'o...o'], 29, 27, { o: '#f28a5e' });
    b.outline();
    b.shadow(19, 31, 18, 1.5, SHADOW, 0.2);
  });
}

/** Autumn: fallen leaves raked loosely together, a low drift that thins to single leaves at its edges, 48 by 11. */
export function leafDrift() {
  return make(48, 11, (b) => {
    const tones = ['#c84a2a', '#e07b2e', '#d4a23a', '#8b5a34', '#b8432f'];
    let k = 0;
    for (let y = 2; y < 10; y++) {
      for (let x = 1; x < 47; x++) {
        const d = Math.abs(x - 24) / 23 + Math.abs(y - 6) / 5;
        const n = (Math.imul(x * 31 + y * 17, 2654435761) >>> 0) / 4294967296;
        if (n < 0.85 - d * 0.7) {
          const c = tones[k++ % tones.length];
          b.set(x, y, c);
          if (n < 0.25) b.set(x + 1, y, shade(c, -0.15));
        }
      }
    }
    b.shadow(24, 9, 18, 1.5, SHADOW, 0.14);
  });
}

/** Winter: a snowman in a teal top hat on a patch of snow, 30 by 37: three separate outlined balls, a carrot nose, a knotted scarf, stick arms. */
export function snowman() {
  return make(30, 37, (b) => {
    const snow = ramp('#eef4fc', 0.05);
    b.ellipse(15, 33, 13, 3.5, '#dfe9f7');
    b.ellipse(14, 32, 11, 2.5, '#f6f9fe');
    const balls = new PixelBuf(30, 37);
    for (const [cx, cy, r] of [[15, 27, 7], [15, 17.5, 5], [15, 10, 4]]) {
      const ball = new PixelBuf(30, 37);
      ball.ellipse(cx, cy, r, r - 0.5, snow.base);
      ball.ellipse(cx - 1.5, cy - 1.5, r - 2.5, r - 3, snow.hi);
      ball.ellipse(cx + 2, cy + 2, r - 3, r - 3.5, '#d4e1f2');
      ball.outline();
      balls.draw(ball, 0, 0);
    }
    b.draw(balls, 0, 0);
    // the stick arms from the middle ball
    b.line(10, 17, 4, 13, '#6d452c');
    b.set(4, 12, '#6d452c');
    b.line(20, 17, 26, 14, '#6d452c');
    b.set(27, 13, '#6d452c');
    // the face and buttons
    b.set(13, 9, '#26212f');
    b.set(17, 9, '#26212f');
    b.hline(15, 18, 11, '#f28a2e');
    for (const y of [16, 19, 25, 28]) b.set(15, y, '#26212f');
    // the scarf with its knot
    b.hline(11, 19, 13, '#d6283a');
    b.hline(11, 19, 14, '#b11d30');
    b.vline(18, 14, 18, '#d6283a');
    b.vline(19, 15, 17, '#b11d30');
    // the teal top hat
    b.rect(10, 5, 10, 1, '#1f7f8a');
    b.rect(12, 0, 6, 5, '#2fb5b0');
    b.vline(12, 0, 4, '#5fd0c8');
    b.hline(12, 17, 4, '#1f6b75');
    b.outline();
  });
}

export { snowPile };

/** The season's own prop. @param {Season} season */
export function seasonProp(season) {
  return season === 'spring' ? wateringCan() : season === 'summer' ? surfboard() : season === 'autumn' ? leafDrift() : snowman();
}

/**
 * The summer window's warm light patch on the floor under it: a soft parallelogram, drawn under the furniture.
 * @param {PixelBuf} b
 * @param {number} x
 * @param {number} y
 */
export function lightPatch(b, x, y) {
  for (let r = 0; r < 18; r++) for (let dx = 0; dx < 30; dx++) b.set(x + dx + Math.floor(r / 2), y + r, withAlpha('#fff1b8', r < 2 || r > 15 ? 0.12 : 0.22));
}
