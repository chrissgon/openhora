// @ts-check
// The street pieces of the city, drawn new at the natural sizes of `office/city/sizes.js` (CITY-WORLD, 3.5, decision A2): the street lamp (2.2 figures high), the
// round tree (3.0), the pine (3.2) and the hedge (at the waist, 0.65), with their dressed variants, and the few pieces the kit does not draw at the size the
// table gives (the bench, the parasol table, the entrance path and the patio). New code, not ported: it uses the kit's palette and its one pixel outline, and
// no piece is a stretched kit sprite. Pure: no DOM, no clock, no random but the seeded `grain`.
import { CROWN, HEDGE, SHADOW, grain, make, pavement } from '../decor/kit.js';
import { ramp, shade, withAlpha } from '../core/color.js';
import { drawFloor } from '../surfaces/draw.js';

/** @typedef {import('../core/pixbuf.js').PixelBuf} PixelBuf */
/** @typedef {'plain' | 'snow' | 'lights' | 'blossoms' | 'cobweb' | 'orange' | 'red' | 'ochre' | 'brown'} TreeWord */

const SNOW = Object.freeze({ hi: '#ffffff', base: '#f4f8fb', shade: '#dbe6ee', blue: '#cfdcea' });

/** The tones a street lamp's iron is painted in. */
const IRON = ramp('#3d4250', 0.06);

/**
 * The post, base and collar every lamp shares, from the head's bottom (row `neck`) to the foot.
 * @param {PixelBuf} b @param {number} cx the post's x @param {number} neck @param {number} foot the last row of the base
 */
function post(b, cx, neck, foot) {
  b.rect(cx - 3, foot - 4, 8, 5, IRON.dk);
  b.hline(cx - 3, cx + 4, foot - 4, IRON.lt);
  b.rect(cx - 2, foot - 8, 6, 4, IRON.base);
  b.rect(cx, neck, 2, foot - 8 - neck, IRON.base);
  b.vline(cx, neck, foot - 9, IRON.lt);
  b.rect(cx - 1, neck, 4, 2, IRON.dk);
}

/**
 * A street lamp, 12 by 80 (2.2 figures): a base, a long post, a collar and a lantern head with a cap; `head` is the glass's colour.
 * @param {string} [head]
 * @returns {PixelBuf}
 */
export function lamp(head = '#fff2c4') {
  return make(12, 80, (b) => {
    post(b, 5, 11, 78);
    b.rect(1, 3, 10, 8, IRON.dk);
    b.rect(2, 4, 8, 6, head);
    b.rect(2, 4, 8, 1, withAlpha('#ffffff', 0.7));
    b.set(3, 5, withAlpha('#ffffff', 0.85));
    b.rect(5, 4, 2, 6, withAlpha(IRON.dk, 0.55));
    b.rect(2, 1, 8, 2, IRON.lt);
    b.outline();
    b.shadow(6, 78, 6, 1.5, SHADOW, 0.22);
  });
}

/**
 * Coloured lights wound round a post.
 * @param {PixelBuf} b @param {number} x @param {number} y0 @param {number} y1 @param {readonly string[]} colours
 */
function wind(b, x, y0, y1, colours) {
  for (let y = y0, k = 0; y < y1; y += 3, k++) {
    const dx = Math.round(Math.sin(y / 3) * 2);
    b.set(x + dx, y, colours[k % colours.length]);
    b.set(x + dx + 1, y, withAlpha(colours[k % colours.length], 0.4));
  }
}

/** The lamp with coloured lights wound round it (Christmas), 12 by 80. */
export function christmasLamp() {
  return make(12, 80, (b) => {
    b.draw(lamp(), 0, 0);
    wind(b, 5, 14, 66, ['#e5423f', '#4cc36a', '#ffd95a', '#3d7be0']);
    b.rect(2, 1, 8, 1, SNOW.base);
    b.rect(3, 0, 6, 1, SNOW.hi);
  });
}

/** The lamp of Halloween, 20 by 80: a warm orange head, a pool of light on the ground, orange and purple lights wound round the post, a paper jack-o'-lantern hanging from an arm. */
export function halloweenLamp() {
  return make(20, 80, (b) => {
    for (let y = 72; y < 80; y++) for (let x = 0; x < 20; x++) {
      const d = ((x - 9.5) / 9.5) ** 2 + ((y - 76) / 4) ** 2;
      if (d <= 1) b.set(x, y, withAlpha('#ffa94d', 0.3 * (1 - d) + 0.06));
    }
    b.draw(lamp('#ffb257'), 4, 0);
    wind(b, 10, 14, 64, ['#f28a2e', '#8a4fd0']);
    b.hline(11, 16, 9, IRON.base);
    b.vline(16, 10, 12, IRON.base);
    b.stamp(['..s..', '.ooo.', 'oeoeo', 'ommmo', '.ooo.'], 14, 13, { s: '#4d7a3a', o: '#e9822e', e: '#ffe27a', m: '#ffc94a' });
  });
}

/**
 * The crown of a tree in a dress: snow on its top, a string of bulbs, blossoms or a cobweb.
 * @param {PixelBuf} b @param {TreeWord} word
 */
function dressCrown(b, word) {
  if (word === 'snow' || word === 'lights') {
    for (let y = 2; y < 40; y++) for (let x = 2; x < 62; x++) {
      if (!b.alpha(x, y)) continue;
      const k = Math.sin(x * 0.31) * 3 + Math.sin(x * 0.11) * 4;
      if (y < 20 + k - Math.abs(x - 32) * 0.45) b.set(x, y, grain(x, y, 74) < 0.07 ? SNOW.hi : y % 7 === 6 ? SNOW.shade : SNOW.base);
    }
  }
  if (word === 'lights') {
    const bulbs = ['#ffd95a', '#e5423f', '#4cc36a', '#3d7be0'];
    for (const [row, from, to] of [[22, 10, 54], [34, 5, 59], [46, 9, 55]]) {
      for (let x = from, k = 0; x <= to; x += 4, k++) {
        const y = row + Math.round(Math.sin(x / 4) * 2);
        b.set(x, y - 1, withAlpha(bulbs[k % 4], 0.3));
        b.set(x, y, bulbs[k % 4]);
      }
    }
  }
  if (word === 'blossoms') {
    for (let y = 6; y < 66; y += 2) for (let x = 4; x < 60; x += 2) {
      if (b.alpha(x, y) && grain(x, y, 81) < 0.28) b.set(x, y, grain(x, y, 82) < 0.5 ? '#f4b6d2' : '#f07ab8');
    }
  }
  if (word === 'cobweb') {
    const cx = 46;
    const cy = 48;
    for (let k = 0; k < 6; k++) b.line(cx, cy, cx + Math.round(Math.cos((k * Math.PI) / 3) * 10), cy + Math.round(Math.sin((k * Math.PI) / 3) * 8), withAlpha('#e6e3ee', 0.85));
    for (const r of [3, 6, 9]) for (let t = 0; t < 24; t++) b.set(cx + Math.round(r * Math.cos((t * Math.PI) / 12)), cy + Math.round(r * 0.8 * Math.sin((t * Math.PI) / 12)), withAlpha('#e6e3ee', 0.7));
    b.vline(cx, cy + 8, cy + 14, withAlpha('#e6e3ee', 0.8));
    b.stamp(['l.l', '.k.', 'l.l'], cx - 1, cy + 14, { k: '#1f1a2b', l: '#4a3d55' });
  }
}

/**
 * A round tree, 64 by 112 (3.0 figures): a trunk with its roots, a crown lit from the top left with leaf clumps and a dark grain, a soft shadow; `word` is the
 * date's dress of the tree (the crown's colour or what hangs on it).
 * @param {TreeWord} [word]
 * @returns {PixelBuf}
 */
export function tree(word = 'plain') {
  const crown = word === 'orange' || word === 'red' || word === 'ochre' || word === 'brown' ? CROWN[word] : CROWN.green;
  const c = ramp(crown, 0.07);
  const bark = ramp('#7a5236', 0.07);
  return make(64, 112, (b) => {
    b.rect(29, 66, 6, 40, bark.base);
    b.vline(29, 66, 105, bark.lt);
    b.vline(34, 66, 105, bark.dk);
    b.rect(27, 102, 10, 4, bark.base);
    b.hline(27, 36, 105, bark.dk);
    b.ellipse(32, 38, 30, 33, c.dk);
    b.ellipse(31, 37, 28, 31, c.base);
    b.ellipse(25, 28, 17, 18, c.lt);
    b.ellipse(21, 20, 8, 7, c.hi);
    for (const [x, y] of [[9, 46], [54, 44], [32, 62], [14, 18], [50, 20], [36, 8], [22, 56], [44, 56]]) b.ellipse(x, y, 6, 5, x < 32 && y < 36 ? c.lt : c.base);
    for (let y = 6; y < 70; y++) for (let x = 3; x < 61; x++) if (b.alpha(x, y) && grain(x, y, 21) < 0.1) b.set(x, y, c.dk);
    dressCrown(b, word);
    b.outline();
    b.shadow(32.5, 108, 22, 3.5, SHADOW, 0.22);
  });
}

/**
 * A pine, 44 by 120 (3.2 figures): six tiers of needles lit on the left and a trunk; `word` is `snow` (snow on each tier) or `olive` (darker needles, autumn).
 * @param {'plain' | 'snow' | 'olive'} [word]
 * @returns {PixelBuf}
 */
export function pine(word = 'plain') {
  const c = ramp(word === 'olive' ? '#4f5f2c' : '#2f7a4a', 0.07);
  const bark = ramp('#6d4a31', 0.07);
  /** the tiers from the top: the top row, the height and the half width at the bottom of each */
  const tiers = [[4, 20, 9], [18, 22, 13], [34, 24, 17], [52, 26, 20], [70, 28, 21]];
  return make(44, 120, (b) => {
    b.rect(19, 92, 6, 22, bark.base);
    b.vline(24, 92, 113, bark.dk);
    for (const [top, tall, half] of tiers) {
      for (let y = 0; y < tall; y++) {
        const w = Math.max(0, Math.round(((y + 1) / tall) * half));
        const yy = top + y;
        b.hline(22 - w, 21 + w, yy, c.base);
        b.hline(22, 21 + w, yy, y > tall - 4 ? c.dd : c.dk);
        b.hline(22 - w, Math.min(21, 22 - w + 3), yy, c.lt);
      }
      if (word === 'snow') {
        const y = top + tall - 1;
        for (let dx = -half + 1; dx <= half - 1; dx++) b.set(22 + dx, y - (Math.abs(dx) < half / 2 ? 1 : 0), Math.abs(dx) < 3 ? SNOW.hi : SNOW.base);
        b.set(22, top, SNOW.hi);
      }
    }
    b.outline();
    b.shadow(22, 115, 14, 2.5, SHADOW, 0.22);
  });
}

/**
 * A hedge, 34 by 24 (the waist, 0.65 figures): a lit top and a shaded front, leaf texture and a soft shadow; `word` is `snow`, `cobweb` or an autumn tone.
 * @param {'plain' | 'snow' | 'cobweb' | 'olive' | 'rust' | 'ochre'} [word]
 * @returns {PixelBuf}
 */
export function hedge(word = 'plain') {
  const c = ramp(word === 'olive' || word === 'rust' || word === 'ochre' ? HEDGE[word] : HEDGE.green, 0.07);
  return make(34, 24, (b) => {
    b.rect(1, 5, 32, 17, c.dk);
    b.rect(1, 3, 32, 10, c.base);
    b.rect(2, 2, 30, 1, c.lt);
    b.hline(2, 31, 3, c.hi);
    for (let y = 3; y < 21; y++) for (let x = 1; x < 33; x++) if (grain(x, y, 31) < 0.12) b.set(x, y, y < 12 ? c.lt : c.dd);
    b.clear(1, 2);
    b.clear(32, 2);
    if (word === 'snow') {
      for (let x = 2; x < 32; x++) {
        b.set(x, 2, SNOW.hi);
        b.set(x, 3, SNOW.base);
        if (grain(x, 4, 91) < 0.5) b.set(x, 4, SNOW.shade);
      }
    }
    if (word === 'cobweb') {
      for (let k = 0; k < 5; k++) b.line(7, 4, 7 + Math.round(Math.cos((k * Math.PI) / 5) * 8), 4 + Math.round(Math.sin((k * Math.PI) / 5) * 9), withAlpha('#ece9f2', 0.75));
      for (const r of [3, 6, 9]) for (let t = 0; t <= 10; t++) b.set(7 + Math.round(r * Math.cos((t * Math.PI) / 10)), 4 + Math.round(r * Math.sin((t * Math.PI) / 10)), withAlpha('#ece9f2', 0.65));
    }
    b.outline();
    b.shadow(17, 22, 16, 1.5, SHADOW, 0.22);
  });
}

/**
 * A park bench with a backrest, 48 by 22, foot (24, 20): two slatted boards on dark legs, about 1.3 figures wide.
 * @returns {PixelBuf}
 */
export function bench() {
  const wood = ramp('#7a5232', 0.08);
  return make(48, 22, (b) => {
    b.rect(5, 13, 3, 7, '#2e3648');
    b.rect(40, 13, 3, 7, '#2e3648');
    for (const y of [1, 9]) {
      b.rect(1, y, 46, 5, wood.base);
      b.hline(1, 46, y, wood.lt);
      b.hline(1, 46, y + 4, wood.dk);
    }
    b.hline(1, 46, 5, '#5b3c25');
    b.hline(1, 46, 13, '#5b3c25');
    b.outline();
    b.shadow(24, 20.5, 21, 1.8, SHADOW, 0.22);
  });
}

/**
 * A garden table with a striped parasol and two chairs, 32 by 52, foot (16, 51): the canopy stands above a person's head.
 * @param {number} [seed]
 * @returns {PixelBuf}
 */
export function parasol(seed = 0) {
  const palettes = [['#e8574a', '#f6efe2', '#a83a33'], ['#2fb3a3', '#f6efe2', '#1f8579'], ['#f2b33d', '#fbf4e4', '#c88a1f']];
  const [a, w, dk] = palettes[seed % palettes.length];
  const D = 18; // the table and the chairs stand this many rows lower than in a 34 row picture
  return make(32, 52, (b) => {
    b.shadow(16, 31 + D, 12, 3, SHADOW, 0.24);
    b.rect(2, 24 + D, 6, 5, '#5b3c25');
    b.rect(24, 24 + D, 6, 5, '#5b3c25');
    b.rect(2, 24 + D, 6, 2, '#a0703f');
    b.rect(24, 24 + D, 6, 2, '#a0703f');
    b.rect(10, 24 + D, 12, 5, '#d8dde3');
    b.rect(10, 24 + D, 12, 2, '#f4f6f8');
    b.hline(10, 21, 28 + D, '#8d96a3');
    b.rect(15, 11, 2, 14 + D, '#4a5468');
    for (let y = 0; y <= 15; y++) for (let x = 0; x < 32; x++) {
      const dx = (x - 15.5) / 14.5;
      const dy = (y - 8) / 7.5;
      const d = Math.abs(dx) + Math.abs(dy) * 0.55 + Math.hypot(dx, dy) * 0.45;
      if (d > 1) continue;
      const gore = Math.floor(((Math.atan2(y - 8, x - 15.5) + Math.PI) / (Math.PI * 2)) * 8) % 2;
      b.set(x, y, d > 0.86 ? dk : gore ? (y < 7 ? '#ffffff' : w) : y < 7 ? a : dk);
    }
    b.set(15, 8, '#2e3648');
    b.set(16, 8, '#2e3648');
  });
}

/**
 * The entrance path's pavement, 36 by 88: the door's width, from the building's south edge to the sidewalk, with a kerb line on each side.
 * @returns {PixelBuf}
 */
export function path() {
  return make(36, 88, (b) => {
    pavement(b, 0, 0, 36, 88);
    b.vline(0, 0, 87, shade('#b9b4aa', -0.25));
    b.vline(35, 0, 87, shade('#b9b4aa', -0.25));
  });
}

/**
 * The patio east of a building, 260 by 170: a wooden deck with a stone edge.
 * @returns {PixelBuf}
 */
export function patio() {
  return make(260, 170, (b) => {
    drawFloor(b, 'wood', 0, 0, 260, 170, { seed: 8 });
    b.rect(0, 0, 260, 2, '#8d8a82');
    b.rect(0, 168, 260, 2, '#8d8a82');
    b.rect(0, 0, 2, 170, '#8d8a82');
    b.rect(258, 0, 2, 170, '#8d8a82');
    b.rect(0, 0, 260, 1, '#d8d4ca');
  });
}
