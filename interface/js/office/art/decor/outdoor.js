// @ts-check
// The outdoor pieces of the world's dress (wireframe canvas UB-30): the outside of the building is dressed in four places with the same grid for every
// date (the lawn, the trees, the street lamps and pavement, the patio). New procedural code written for the interface in the style of Habblaud's art
// (see kit.js). Every piece is an overlay: no tree, lamp, hedge, bench, path, umbrella or road moves, is removed or is replaced; a tree keeps its trunk, its
// place and its outline, and only its crown is recoloured or overlaid.

import { parseColor, rgbToHsl, hslToRgb, ramp, shade, withAlpha } from '../core/color.js';
import { PixelBuf } from '../core/pixbuf.js';
import { CROWN, HEDGE, LAWN, PINE_TIERS, SHADOW, blob, cord, entranceSign, flowerBed, grain, grass, hedge, lamp, make, pavement, pine, ring, roundTree, seeded } from './kit.js';
import { bat, bonfire, pumpkin, wreath } from './holidays.js';
import { snowman } from './seasons.js';

const SNOW = { hi: '#ffffff', base: '#eef4fc', shade: '#c9d8ee', blue: '#b9cde8' };

// ---------------------------------------------------------------- the lawn and the pavement

/**
 * A 64 by 32 patch of lawn in one of its dresses.
 * @param {'plain' | 'snow' | 'flowers' | 'summer' | 'leaves' | 'dusk'} dress
 */
export function lawnPatch(dress) {
  return make(64, 32, (b) => paintLawn(b, 0, 0, 64, 32, dress));
}

/**
 * Lawn in a rectangle of the picture, in one of its dresses.
 * @param {PixelBuf} b
 * @param {number} x
 * @param {number} y
 * @param {number} w
 * @param {number} h
 * @param {'plain' | 'snow' | 'flowers' | 'summer' | 'leaves' | 'dusk'} dress
 */
export function paintLawn(b, x, y, w, h, dress) {
  const tone = dress === 'summer' ? '#7dbf4a' : dress === 'leaves' ? '#8a8a4a' : LAWN.base;
  grass(b, x, y, w, h, tone);
  if (dress === 'snow') {
    for (let yy = y; yy < y + h; yy++) {
      for (let xx = x; xx < x + w; xx++) {
        const patch = blob(xx, yy, 10, 71);
        if (patch < 0.2) continue;
        const n = blob(xx, yy, 5, 72);
        b.set(xx, yy, patch < 0.26 ? SNOW.shade : n < 0.3 ? SNOW.blue : n < 0.5 ? SNOW.shade : grain(xx, yy, 73) < 0.08 ? SNOW.hi : SNOW.base);
      }
    }
  } else if (dress === 'flowers') {
    const r = seeded(x * 7 + y * 13 + 5);
    for (let i = 0; i < Math.round((w * h) / 90); i++) {
      const fx = x + 1 + Math.floor(r() * (w - 2));
      const fy = y + 1 + Math.floor(r() * (h - 2));
      const c = ['#f4f2ee', '#f2c14e', '#f07ab8', '#c9a0ef'][i % 4];
      b.set(fx, fy, c);
      b.set(fx, fy + 1, '#4f8a3a');
    }
  } else if (dress === 'leaves') {
    const r = seeded(x * 11 + y * 3 + 9);
    for (let i = 0; i < Math.round((w * h) / 22); i++) {
      const fx = x + Math.floor(r() * w);
      const fy = y + Math.floor(r() * h);
      const c = ['#c84a2a', '#e07b2e', '#d4a23a', '#8b5a34'][i % 4];
      b.set(fx, fy, c);
      if (i % 2) b.set(fx + 1, fy, shade(c, -0.15));
    }
  } else if (dress === 'dusk') {
    dusk(b, x, y, w, h);
  }
}

/**
 * The Halloween dusk grade over a rectangle: about 25 percent desaturated and 25 percent shifted toward a grey purple.
 * @param {PixelBuf} b
 * @param {number} x
 * @param {number} y
 * @param {number} w
 * @param {number} h
 * @param {(x: number, y: number) => boolean} [skip] Pixels left as they are (the inside of the building).
 */
export function dusk(b, x, y, w, h, skip) {
  const target = parseColor('#6c5f84');
  for (let yy = Math.max(0, y); yy < Math.min(b.h, y + h); yy++) {
    for (let xx = Math.max(0, x); xx < Math.min(b.w, x + w); xx++) {
      if (skip && skip(xx, yy)) continue;
      const i = (yy * b.w + xx) * 4;
      if (!b.data[i + 3]) continue;
      const [hh, s, l] = rgbToHsl(b.data[i], b.data[i + 1], b.data[i + 2]);
      const [r, g, bl] = hslToRgb(hh, s * 0.75, l);
      b.data[i] = r + (target[0] - r) * 0.25;
      b.data[i + 1] = g + (target[1] - g) * 0.25;
      b.data[i + 2] = bl + (target[2] - bl) * 0.25;
    }
  }
}

/**
 * A 64 by 32 patch of pavement in one of its dresses.
 * @param {'confetti' | 'leaves'} dress
 */
export function pavementPatch(dress) {
  return make(64, 32, (b) => {
    pavement(b, 0, 0, 64, 32, 30);
    scatter(b, 0, 0, 64, 29, dress, 1);
  });
}

/**
 * Confetti or leaves strewn on pavement.
 * @param {PixelBuf} b
 * @param {number} x
 * @param {number} y
 * @param {number} w
 * @param {number} h
 * @param {'confetti' | 'leaves'} dress
 * @param {number} density 1 sparse
 */
export function scatter(b, x, y, w, h, dress, density) {
  const r = seeded(x * 5 + y * 17 + (dress === 'leaves' ? 3 : 1));
  const tones = dress === 'leaves' ? ['#c84a2a', '#e07b2e', '#d4a23a', '#8b5a34'] : ['#e5423f', '#f2c14e', '#3fb6a8', '#7b5be0', '#f07ab8', '#4cc36a'];
  const n = Math.round(((w * h) / (dress === 'leaves' ? 60 : 26)) * density);
  for (let i = 0; i < n; i++) {
    const fx = x + Math.floor(r() * w);
    const fy = y + Math.floor(r() * h);
    const c = tones[i % tones.length];
    b.set(fx, fy, c);
    if (i % 3 === 0) b.set(fx + 1, fy, shade(c, -0.18));
  }
}

// ---------------------------------------------------------------- trees and hedges in their dresses

/**
 * Snow on the top of a crown (the round tree's): the top rows of each column of the crown turn white, deeper in the middle, with a few flakes caught lower.
 * @param {PixelBuf} b
 */
function snowCrown(b) {
  for (let x = 2; x < 34; x++) {
    let top = -1;
    for (let y = 0; y < 30; y++) if (b.alpha(x, y) > 200) { top = y; break; }
    if (top < 0) continue;
    const depth = Math.abs(x - 17) < 9 ? 4 : Math.abs(x - 17) < 13 ? 3 : 2;
    for (let k = 1; k <= depth; k++) b.set(x, top + k, k === 1 ? SNOW.hi : k === depth ? SNOW.shade : SNOW.base);
  }
  for (const [x, y] of [[8, 16], [24, 14], [15, 22], [27, 22], [11, 25]]) {
    b.set(x, y, SNOW.base);
    b.set(x + 1, y, SNOW.hi);
  }
}

/**
 * A round tree in a date's dress: its crown recoloured, or overlaid with snow, lights, blossoms or a cobweb.
 * @param {'snow' | 'lights' | 'blossoms' | 'cobweb' | 'orange' | 'red' | 'ochre' | 'brown' | 'plain'} dress
 */
export function treeIn(dress) {
  const crown = dress === 'orange' || dress === 'red' || dress === 'ochre' || dress === 'brown' ? CROWN[dress] : CROWN.green;
  return make(36, 48, (b) => {
    b.draw(roundTree(crown), 0, 0);
    if (dress === 'snow' || dress === 'lights') snowCrown(b);
    if (dress === 'lights') {
      const bulbs = ['#ffd95a', '#e5423f', '#4cc36a', '#3d7be0'];
      for (const [row, from, to] of [[10, 8, 28], [17, 4, 31], [24, 6, 29]]) {
        for (let x = from, k = 0; x <= to; x += 3, k++) {
          const y = row + Math.round(Math.sin(x / 3) * 1.5);
          b.set(x, y - 1, withAlpha(bulbs[k % 4], 0.3));
          b.set(x, y, bulbs[k % 4]);
        }
      }
    }
    if (dress === 'blossoms') {
      for (let y = 4; y < 31; y += 2) {
        for (let x = 3; x < 33; x += 2) {
          if (b.alpha(x, y) && grain(x, y, 81) < 0.28) b.set(x, y, grain(x, y, 82) < 0.5 ? '#f4b6d2' : '#f07ab8');
        }
      }
    }
    if (dress === 'cobweb') {
      // an orb web at the lower edge of the crown, a tiny spider hanging from it
      const cx = 25;
      const cy = 27;
      for (let k = 0; k < 6; k++) b.line(cx, cy, cx + Math.round(Math.cos((k * Math.PI) / 3) * 6), cy + Math.round(Math.sin((k * Math.PI) / 3) * 5), withAlpha('#e6e3ee', 0.85));
      for (const r of [2, 4]) ring(cx + 0.5, cy + 0.5, r + 0.5, r - 0.5, (x, y) => b.set(x, y, withAlpha('#e6e3ee', 0.75)));
      b.vline(cx, cy + 5, cy + 9, withAlpha('#e6e3ee', 0.8));
      b.stamp(['l.l', '.k.', 'l.l'], cx - 1, cy + 9, { k: '#1f1a2b', l: '#4a3d55' });
    }
  });
}

/**
 * A pine in a date's dress: snow on its tiers, or its needles a darker olive (autumn).
 * @param {'snow' | 'olive'} dress
 */
export function pineIn(dress) {
  return make(28, 48, (b) => {
    b.draw(pine(dress === 'olive' ? '#4f5f2c' : undefined), 0, 0);
    if (dress === 'snow') {
      for (const [top, tall, half] of PINE_TIERS) {
        const y = top + tall - 1;
        for (let dx = -half + 1; dx <= half - 1; dx++) b.set(14 + dx, y - (Math.abs(dx) < half / 2 ? 1 : 0), Math.abs(dx) < 2 ? SNOW.hi : SNOW.base);
        b.set(14, top, SNOW.hi);
      }
    }
  });
}

/**
 * A hedge in a date's dress.
 * @param {'snow' | 'cobweb' | 'olive' | 'rust' | 'ochre'} dress
 */
export function hedgeIn(dress) {
  const tone = dress === 'olive' || dress === 'rust' || dress === 'ochre' ? HEDGE[dress] : HEDGE.green;
  return make(34, 16, (b) => {
    b.draw(hedge(tone), 0, 0);
    if (dress === 'snow') {
      for (let x = 2; x < 32; x++) {
        b.set(x, 1, SNOW.hi);
        b.set(x, 2, SNOW.base);
        if (grain(x, 3, 91) < 0.5) b.set(x, 3, SNOW.shade);
      }
    }
    if (dress === 'cobweb') {
      for (let k = 0; k < 5; k++) b.line(6, 3, 6 + Math.round(Math.cos((k * Math.PI) / 5) * 7), 3 + Math.round(Math.sin((k * Math.PI) / 5) * 7), withAlpha('#ece9f2', 0.75));
      for (const r of [3, 6]) for (let t = 0; t <= 10; t++) b.set(6 + Math.round(r * Math.cos((t * Math.PI) / 10)), 3 + Math.round(r * Math.sin((t * Math.PI) / 10)), withAlpha('#ece9f2', 0.65));
    }
  });
}

/** A snow bank segment along the pavement's outer edge, 96 by 20. */
export function snowBank() {
  return make(96, 20, (b) => {
    for (let x = 1; x < 95; x++) {
      const top = 6 + Math.round(Math.sin(x / 7) * 2 + Math.sin(x / 3.1) * 1);
      for (let y = top; y < 17; y++) b.set(x, y, y === top ? SNOW.hi : y > 14 ? SNOW.shade : grain(x, y, 93) < 0.08 ? SNOW.blue : SNOW.base);
    }
    b.outline();
    b.shadow(48, 17.5, 46, 1.5, SHADOW, 0.14);
  });
}

// ---------------------------------------------------------------- lamps

/**
 * Coloured lights wound round a lamp's post, from y0 to y1, its post at x.
 * @param {PixelBuf} b
 * @param {number} x
 * @param {number} y0
 * @param {number} y1
 * @param {string[]} colours
 */
function wind(b, x, y0, y1, colours) {
  for (let y = y0, k = 0; y <= y1; y += 2, k++) {
    const side = k % 2 ? 2 : -1;
    b.set(x + side, y, colours[k % colours.length]);
    b.set(x + (k % 2 ? 1 : 0), y + 1, '#2a2d36');
  }
}

/** The lamp with coloured lights wound round it (Christmas), 10 by 36. */
export function christmasLamp() {
  return make(10, 36, (b) => {
    b.draw(lamp(), 0, 0);
    wind(b, 4, 8, 30, ['#e5423f', '#4cc36a', '#ffd95a', '#3d7be0']);
  });
}

/** The lamp of Halloween, 20 by 34: orange and purple lights wound round the post, a warm orange head, a pool of light, a small paper jack-o'-lantern. */
export function halloweenLamp() {
  return make(20, 34, (b) => {
    for (let y = 29; y < 34; y++) for (let x = 0; x < 20; x++) {
      const d = ((x - 9.5) / 9.5) ** 2 + ((y - 31.5) / 2.5) ** 2;
      if (d <= 1) b.set(x, y, withAlpha('#ffa94d', 0.32 * (1 - d) + 0.06));
    }
    const post = lamp('#ffb257').crop(0, 0, 10, 34);
    b.draw(post, 5, 0);
    ring(10, 3.5, 5, 0, (x, y, _a, d) => b.set(x, y, withAlpha('#ffb257', 0.22 - d * 0.04)));
    wind(b, 9, 8, 28, ['#f28a2e', '#8a4fd0']);
    // the arm and the lantern hanging from it
    b.hline(11, 16, 7, '#3d4250');
    b.vline(16, 8, 9, '#3d4250');
    b.stamp(['..s..', '.ooo.', 'oeoeo', 'ommmo', '.ooo.'], 14, 10, { s: '#4d7a3a', o: '#e9822e', e: '#ffe27a', m: '#ffc94a' });
  });
}

// ---------------------------------------------------------------- Halloween

/** A lit jack-o'-lantern on the entrance path, 23 by 17: 11 px wide with ribs, a stem and a carved face, a glow on the ground. */
export function pathLantern() {
  return make(23, 17, (b) => {
    for (let y = 9; y < 17; y++) for (let x = 0; x < 23; x++) {
      const d = ((x - 11.5) / 11.5) ** 2 + ((y - 13) / 4) ** 2;
      if (d <= 1) b.set(x, y, withAlpha('#ffb347', 0.36 * (1 - d) + 0.04));
    }
    const p = new PixelBuf(23, 17);
    const o = ramp('#e9822e', 0.08);
    p.ellipse(11.5, 10, 5.5, 4.5, o.base);
    p.ellipse(10, 9, 3, 3, o.lt);
    p.vline(9, 6, 14, o.dk);
    p.vline(14, 6, 14, o.dk);
    p.stamp(['.ss', 's..'], 11, 3, { s: '#4d7a3a' });
    p.stamp(['y...y', '.....', 'yyyyy', '.y.y.'], 9, 8, { y: '#ffd95a' });
    p.outline();
    b.draw(p, 0, 0);
  });
}

/** The smaller pumpkin behind a hedge, 9 by 9, unlit, with a stem. */
export function hedgePumpkin() {
  return make(9, 9, (b) => {
    const o = ramp('#e07b2e', 0.08);
    b.ellipse(4.5, 5.5, 3.5, 2.8, o.base);
    b.ellipse(3.5, 4.8, 1.5, 1.5, o.lt);
    b.vline(4, 3, 7, o.dk);
    b.set(4, 1, '#4d7a3a');
    b.set(5, 2, '#4d7a3a');
    b.outline();
  });
}

/**
 * A tombstone, 14 by 16, with no text: rounded or cross-topped.
 * @param {'rounded' | 'cross'} kind
 */
export function tombstone(kind) {
  return make(14, 16, (b) => {
    const st = ramp('#8e8b99', 0.07);
    if (kind === 'rounded') {
      b.ellipse(7, 6, 4.5, 4.5, st.base);
      b.rect(3, 6, 9, 7, st.base);
      b.vline(3, 3, 12, st.lt);
      b.vline(11, 6, 12, st.dk);
      b.hline(5, 9, 6, st.dk);
      b.hline(5, 9, 8, st.dk);
    } else {
      b.rect(6, 1, 3, 12, st.base);
      b.rect(3, 4, 9, 3, st.base);
      b.vline(6, 1, 12, st.lt);
      b.vline(8, 7, 12, st.dk);
      b.hline(3, 11, 6, st.dk);
    }
    b.rect(2, 12, 11, 2, '#5f7a45');
    b.outline();
    b.shadow(7.5, 14.5, 6, 1.2, SHADOW, 0.22);
  });
}

/** The bat at 70 percent, 27 by 13, over the treetops. */
export function smallBat() {
  return make(27, 13, (b) => {
    const full = bat(0, 0.7);
    const bb = full.bounds() || { x: 0, y: 0, w: full.w, h: full.h };
    b.draw(full, Math.floor((27 - bb.w) / 2) - bb.x, Math.floor((13 - bb.h) / 2) - bb.y);
  });
}

// ---------------------------------------------------------------- Carnival and Festa Junina

/**
 * A lamp pair, `w` by 33 (168 on the board): streamers and a pennant line strung between the two lamps' heads, sagging.
 * @param {number} [w]
 */
export function lampPairCarnival(w = 168) {
  return make(w, 33, (b) => {
    const left = lamp().crop(0, 0, 10, 33);
    const span = w - 16;
    b.draw(left, 0, 0);
    b.draw(left, w - 10, 0);
    const colours = ['#e5423f', '#f2c14e', '#3fb6a8', '#7b5be0', '#f07ab8', '#4cc36a'];
    // the streamers: three curling ribbons
    for (let k = 0; k < 3; k++) {
      const at = (/** @type {number} */ x) => Math.round(4 + 14 * 4 * ((x - 8) / span) * (1 - (x - 8) / span) + k * 2);
      for (let x = 9; x < w - 9; x++) b.set(x, at(x) + Math.round(Math.sin(x / 3 + k) * 1.2), colours[(k * 2) % colours.length]);
    }
    // the pennant line
    const at = cord(b, 9, 3, w - 10, 3, 10, '#5a4f45');
    for (let x = 12, i = 0; x < w - 14; x += 7, i++) {
      const y = at(x + 2) + 1;
      b.stamp(['ccccc', '.ccc.', '..c..'], x, y, { c: colours[i % colours.length] });
    }
  });
}

/**
 * The patio line, `w` by 37 (168 on the board): paper flags and paper lanterns on a line from two thin poles at its corners.
 * @param {number} [w]
 */
export function patioLine(w = 168) {
  return make(w, 37, (b) => {
    const pole = '#7a5236';
    b.vline(1, 2, 35, pole);
    b.vline(2, 2, 35, shade(pole, -0.15));
    b.vline(w - 3, 2, 35, pole);
    b.vline(w - 2, 2, 35, shade(pole, -0.15));
    b.shadow(2, 36, 3, 1, SHADOW, 0.2);
    b.shadow(w - 2, 36, 3, 1, SHADOW, 0.2);
    const flags = ['#e5423f', '#f2c14e', '#3d7be0', '#4cc36a', '#f07ab8', '#f28a2e'];
    const at = cord(b, 2, 3, w - 3, 3, 12, '#5a4f45');
    for (let x = 5, i = 0; x < w - 6; x += 5, i++) {
      const y = at(x + 1) + 1;
      if (i % 6 === 3) {
        const c = flags[(i + 1) % flags.length];
        b.vline(x + 1, y, y + 1, '#3a3340');
        b.stamp(['.cc.', 'cccc', 'cyyc', 'cccc', '.cc.', '..f.'], x - 1, y + 2, { c, y: '#fff1b8', f: '#f28a2e' });
      } else {
        b.stamp(['ccc', 'ccc', 'ccc', 'c.c'], x, y, { c: flags[i % flags.length] });
      }
    }
  });
}

export { bonfire, snowman, pumpkin };

// ---------------------------------------------------------------- spring, summer

/** A sunflower by the hedges, 9 by 15. */
export function sunflower() {
  return make(9, 15, (b) => {
    b.vline(4, 7, 14, '#3f8a45');
    b.set(3, 10, '#4f9a45');
    b.set(5, 12, '#4f9a45');
    b.stamp(['..yyy..', '.yybyy.', 'yybbbyy', '.yybyy.', '..yyy..'], 1, 1, { y: '#f6c445', b: '#6d452c' });
    b.outline();
  });
}

/**
 * The beach towel a person lies on, on the patio boards beside an umbrella, in the umbrellas' three-quarter view, 46 by 26: five clean wide bands, a rim in
 * shadow on the near and right edges, a highlight on the far and left, subtle wrinkles, one flat folded corner, a soft contact shadow, flip-flops and sunscreen.
 */
export function beachTowel() {
  return make(46, 26, (b) => {
    const bands = ['#2fb5b0', '#f4ecd8', '#f2806a', '#f4ecd8', '#2fb5b0'];
    // the towel: a parallelogram about 32 by 15, turned a little
    const towel = new PixelBuf(46, 26);
    for (let r = 0; r < 15; r++) {
      const x0 = 4 + Math.round(r * 0.45);
      for (let c = 0; c < 32; c++) {
        const band = bands[Math.min(4, Math.floor(c / 6.4))];
        let col = band;
        if (r === 0) col = shade(band, 0.08);
        if (r === 14) col = shade(band, -0.18);
        towel.set(x0 + c, 4 + r + Math.round(c * 0.06), col);
      }
      towel.set(x0, 4 + r, shade(bands[0], 0.08));
      towel.set(x0 + 31, 4 + r + 2, shade(bands[4], -0.18));
    }
    // a wrinkle or two
    for (let r = 4; r < 11; r++) towel.set(4 + 13 + Math.round(r * 0.45), 4 + r + 1, withAlpha('#1c2034', 0.12));
    // the folded corner, flat, with its shadow
    towel.clear(36, 16);
    towel.clear(37, 17);
    towel.clear(36, 17);
    towel.stamp(['ttt', 'tt.', 't..'], 33, 15, { t: shade(bands[4], 0.12) });
    towel.set(33, 18, withAlpha('#1c2034', 0.2));
    // the contact shadow, in the umbrella bases' tone
    b.shadow(22, 14, 21, 9, '#6c707c', 0.16);
    b.draw(towel, 0, 0);
    // flip-flops and sunscreen
    b.stamp(['ff.ff', 'ff.ff', 'ff.ff', '.f..f'], 39, 19, { f: '#3d7be0' });
    b.set(40, 19, '#f4ecd8');
    b.set(43, 19, '#f4ecd8');
    b.rect(1, 17, 3, 6, '#f2c14e');
    b.rect(1, 16, 3, 1, '#e5423f');
    b.set(1, 18, '#fff3b8');
    b.outline({ x: 0, y: 14, w: 46, h: 12 });
  });
}

// ---------------------------------------------------------------- the Christmas sign

/** The entrance sign with the wreath, 14 by 34. */
export function signWithWreath() {
  return make(14, 34, (b) => {
    b.draw(entranceSign(), 0, 0);
    const w = wreath();
    // the wreath, at half its size (every other pixel), hung on the post under the panel so the letters stay clear
    for (let y = 0; y < 29; y += 2) for (let x = 0; x < 24; x += 2) {
      const i = (y * 24 + x) * 4;
      if (w.data[i + 3] > 128) b.put(1 + x / 2, 17 + y / 2, [w.data[i], w.data[i + 1], w.data[i + 2], 255]);
    }
  });
}

/** A flower bed recoloured dry (autumn), 30 by 14. */
export function dryBed() {
  return flowerBed(true);
}
