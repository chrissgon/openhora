// @ts-check
// The holiday pieces of the world's dress (wireframe canvas UB-22 Christmas, UB-23 Halloween, UB-24 Carnival, UB-25 Festa Junina). New procedural code
// written for the interface in the style of Habblaud's art (see kit.js); the figures' Christmas and Halloween costumes are the ported renderer's own
// (character/render.js). Decor is an overlay only: no piece here is a desk, a seat, a plant or a walk path, and none moves one. A strip's frame 0 is its
// still frame, the one drawn under reduced motion.

import { mix, ramp, shade, withAlpha } from '../core/color.js';
import { PixelBuf } from '../core/pixbuf.js';
import { SHADOW, cord, disc, elevatorDoor, grain, hang, make, monstera, PLANT_LEAVES, ring, rug, seeded, sky, wall, windowPane } from './kit.js';

// ---------------------------------------------------------------- shared small motifs

/**
 * A five-point star of radius about 3 centred on (cx, cy).
 * @param {PixelBuf} b
 * @param {number} cx
 * @param {number} cy
 * @param {string} c
 */
function star(b, cx, cy, c) {
  b.stamp(['..x..', '.xxx.', 'xxxxx', '.xxx.', 'x...x'], cx - 2, cy - 2, { x: c });
  b.set(cx, cy - 1, shade(c, 0.2));
}

/**
 * A snowflake of 5 by 5 centred on (cx, cy).
 * @param {PixelBuf} b
 * @param {number} cx
 * @param {number} cy
 * @param {string} c
 */
export function flake(b, cx, cy, c) {
  b.stamp(['x.x.x', '.xxx.', 'xx.xx', '.xxx.', 'x.x.x'], cx - 2, cy - 2, { x: c });
}

/**
 * A small pumpkin face lantern, 5 by 5, its top left at (x, y); `lit` lights the carved face.
 * @param {PixelBuf} b
 * @param {number} x
 * @param {number} y
 * @param {boolean} [lit]
 */
function miniPumpkin(b, x, y, lit = true) {
  b.stamp(['..s..', '.ooo.', 'oeoeo', 'ommmo', '.ooo.'], x, y, { s: '#4d7a3a', o: '#e9822e', e: lit ? '#ffe27a' : '#5a2a17', m: lit ? '#ffc94a' : '#5a2a17' });
}

// ---------------------------------------------------------------- Christmas

const XMAS = { red: '#c33a3f', red2: '#9e2b35', green: '#2f7a4c', gold: '#e8b54a', cream: '#f4ecd8', pine: '#2e6e45' };

export function christmasRug() {
  return rug({
    field: XMAS.red2, grain: '#8b2430', texture: 'weave', band: XMAS.green, edge: XMAS.gold, fringe: XMAS.cream,
    motif: (b, x, y, i) => (i % 2 ? flake(b, x + 2, y + 2, XMAS.cream) : b.stamp(['.g.', 'ggg', 'ggg', '.t.'], x, y, { g: '#5cb26a', t: '#7a4a2b' })),
    corner: (b, x, y) => {
      b.stamp(['.gg..gg.', 'gggggggg', '.ggrrgg.', '..rrrr..', '..rrrr..', '.ggrrgg.', 'gggggggg', '.gg..gg.'], x, y, { g: '#3f9a58', r: XMAS.red });
    },
    medallion: (b, cx, cy) => {
      disc(b, cx, cy, XMAS.cream, XMAS.gold);
      b.stamp(['....x....', '...xxx...', '..xxxxx..', '.xxxxxxx.', '..xxxxx..', '.xxxxxxx.', 'xxxxxxxxx', '....t....', '....t....'], cx - 4, cy - 5, { x: XMAS.green, t: '#7a4a2b' });
      star(b, cx, cy - 6, XMAS.gold);
      b.set(cx - 2, cy, XMAS.red);
      b.set(cx + 2, cy - 2, XMAS.gold);
      b.set(cx + 1, cy + 1, XMAS.red);
    },
  });
}

/**
 * The pine swag along the wall: a bushy garland from peak to peak (x 0, 32, 64, 96), bows at the peaks, capped bulbs along it and ornaments at the lows.
 * @param {PixelBuf} b
 * @param {boolean} lit The soft lights: a halo round each bulb, the bulbs of `phase` brighter.
 * @param {number} phase
 */
function garland(b, lit, phase) {
  const g = ramp(XMAS.pine, 0.07);
  const bulbs = ['#e5423f', '#f2c14e', '#3d7be0', '#4cc36a'];
  for (let peak = 0; peak < 96; peak += 32) {
    const at = (/** @type {number} */ x) => Math.round(5 + 9 * Math.sin(((x - peak) / 32) * Math.PI));
    for (let x = peak; x < peak + 32; x++) {
      const y = at(x);
      for (let dy = -2; dy <= 2; dy++) b.set(x, y + dy, dy < 0 ? g.lt : dy === 2 ? g.dk : g.base);
      if (grain(x, y, 41) < 0.35) b.set(x, y - 3, g.lt);
      if (grain(x, y, 42) < 0.35) b.set(x, y + 3, g.dk);
    }
    // bulbs every 5 px, with a cap
    let k = 0;
    for (let x = peak + 3; x < peak + 31; x += 5) {
      const y = at(x) + 3;
      const c = bulbs[(k + peak / 32) % 4];
      const bright = lit && (k + phase) % 2 === 0;
      if (lit) ring(x + 0.5, y + 1.5, 3, 0, (px, py, _a, d) => b.set(px, py, withAlpha(c, bright ? 0.32 - d * 0.08 : 0.16 - d * 0.04)));
      b.set(x, y, '#8c8f99');
      b.set(x, y + 1, bright ? shade(c, 0.18) : c);
      b.set(x, y + 2, shade(c, -0.12));
      k++;
    }
    // an ornament at the low
    const lx = peak + 16;
    const ly = at(lx) + 4;
    b.vline(lx, ly - 1, ly, '#c9a24a');
    b.ellipse(lx + 0.5, ly + 2.5, 2, 2, peak % 64 ? XMAS.gold : XMAS.red);
    b.set(lx - 1, ly + 1, withAlpha('#ffffff', 0.7));
  }
  // a red bow at each peak
  for (const px of [0, 32, 64, 95]) {
    b.stamp(['rr.rr', 'rrkrr', '.r.r.', '.r..r'], px - 2, 2, { r: XMAS.red, k: '#7f1f2a' });
  }
}

export function christmasWall() {
  return make(96, 32, (b) => {
    b.draw(wall(), 0, 0);
    const over = new PixelBuf(96, 32);
    garland(over, false, 0);
    over.outline();
    b.draw(over, 0, 0);
  });
}

/** @param {number} frame */
export function christmasWallLights(frame) {
  return make(96, 32, (b) => {
    b.draw(wall(), 0, 0);
    const over = new PixelBuf(96, 32);
    garland(over, true, frame);
    b.draw(over, 0, 0);
  });
}

/** The wreath, 24 by 29: a round ring of needle clusters, berry clusters, small baubles and a red bow with tails. */
export function wreath() {
  return make(24, 29, (b) => {
    const g = ramp('#2f7a4c', 0.08);
    ring(12, 12, 11, 5.5, (x, y, a, d) => {
      const n = grain(x, y, 51);
      const lightSide = Math.cos(a + 2.3) > 0.2;
      b.set(x, y, n < 0.2 ? g.dk : lightSide ? g.lt : d > 9.5 ? g.dk : g.base);
      if (n > 0.9) b.set(x, y, g.hi);
    });
    for (const [x, y] of [[5, 6], [18, 5], [20, 14], [4, 15], [12, 2]]) {
      b.set(x, y, '#d6283a');
      b.set(x + 1, y, '#b11d30');
      b.set(x, y + 1, '#b11d30');
    }
    for (const [x, y, c] of [[16, 19, '#e8b54a'], [7, 19, '#4a86d8'], [21, 9, '#e8b54a']]) {
      b.ellipse(Number(x) + 0.5, Number(y) + 0.5, 1.5, 1.5, String(c));
      b.set(Number(x), Number(y), withAlpha('#ffffff', 0.7));
    }
    b.stamp(['rr...rr', 'rrrkrrr', '.rrkrr.', 'rr.r.rr', 'r..r..r', '..r.r..', '..r..r.', '.r...r.', '.r...r.'], 9, 19, { r: XMAS.red, k: '#7f1f2a' });
    b.outline();
  });
}

export function christmasElevator() {
  return make(34, 49, (b) => {
    b.draw(elevatorDoor(), 0, 0);
    b.draw(wreath(), 5, 8);
  });
}

/** @param {number} frame */
export function christmasWindow(frame) {
  return windowPane(24, 15, (b, x, y, w, h) => {
    sky(b, x, y, w, h, '#1f2a4f', '#41548a');
    b.rect(x, y + h - 2, w, 2, '#e9eef7');
    falling(b, x, y, w, h - 2, frame);
  }, { sill: (b, x, y, w) => { b.hline(x + 1, x + w - 2, y - 1, '#f6f8fc'); b.set(x + 3, y - 2, '#f6f8fc'); b.set(x + w - 5, y - 2, '#f6f8fc'); } });
}

/**
 * Snow falling behind the glass, `frame` steps of 2 px down.
 * @param {PixelBuf} b
 * @param {number} x
 * @param {number} y
 * @param {number} w
 * @param {number} h
 * @param {number} frame
 */
function falling(b, x, y, w, h, frame) {
  const r = seeded(77);
  for (let i = 0; i < Math.max(4, Math.round((w * h) / 18)); i++) {
    const px = Math.floor(r() * w);
    const py = (Math.floor(r() * h) + frame * 2) % h;
    b.set(x + px, y + py, i % 3 ? '#f6f8fc' : '#c9d8ee');
  }
}

/** The tree, 48 by 64: layered branches, a garland, highlighted ornaments, a star and a stand. */
export function christmasTree() {
  return make(48, 64, (b) => {
    const g = ramp('#2f7a4c', 0.07);
    // the stand
    const stand = ramp('#b8352f', 0.07);
    b.rect(18, 52, 12, 7, stand.base);
    b.hline(18, 29, 52, stand.lt);
    b.vline(29, 52, 58, stand.dk);
    b.rect(22, 49, 4, 3, '#6d452c');
    // five layers of branches, each a fan wider at its foot, lit on the left
    const layers = [[6, 8, 6], [12, 10, 10], [19, 11, 14], [27, 12, 18], [36, 13, 22]];
    for (const [top, tall, half] of layers) {
      for (let y = 0; y < tall; y++) {
        const w = Math.round(((y + 2) / (tall + 1)) * half);
        const yy = top + y;
        b.hline(24 - w, 23 + w, yy, g.base);
        b.hline(24 - w, 24 - w + Math.max(1, Math.floor(w / 2)), yy, g.lt);
        b.hline(24 + Math.floor(w / 2), 23 + w, yy, g.dk);
        if (y === tall - 1) for (let x = 24 - w; x <= 23 + w; x += 2) b.set(x, yy + 1, g.dk);
      }
    }
    for (let y = 6; y < 49; y++) for (let x = 2; x < 46; x++) if (b.alpha(x, y) && grain(x, y, 61) < 0.07) b.set(x, y, g.hi);
    // the garland: a gold swag across each layer
    for (const [y0, w] of [[15, 7], [24, 11], [33, 15], [43, 19]]) {
      for (let dx = -w; dx <= w; dx++) {
        const y = Math.round(y0 + (dx * dx) / (w * 2.2) - 2);
        if (b.alpha(24 + dx, y)) b.set(24 + dx, y, dx % 2 ? '#f2cf6b' : '#d7a63c');
      }
    }
    // ornaments with a highlight
    const balls = [[20, 13, '#d6283a'], [28, 18, '#3d7be0'], [17, 22, '#e8b54a'], [30, 27, '#d6283a'], [14, 31, '#3d7be0'], [24, 30, '#e8b54a'],
      [33, 36, '#e8b54a'], [19, 38, '#d6283a'], [10, 42, '#e8b54a'], [27, 44, '#3d7be0'], [37, 44, '#d6283a'], [24, 22, '#c76bd9']];
    for (const [x, y, c] of balls) {
      b.ellipse(Number(x) + 0.5, Number(y) + 0.5, 1.6, 1.6, String(c));
      b.set(Number(x) - 1, Number(y) - 1, withAlpha('#ffffff', 0.8));
    }
    // the star on top
    b.stamp(['....x....', '...xxx...', 'xxxxxxxxx', '.xxxxxxx.', '..xxxxx..', '.xx...xx.'], 20, 0, { x: '#f6c445' });
    b.set(24, 2, '#fff3b8');
    b.outline();
    b.shadow(24, 59, 16, 3, SHADOW, 0.24);
  });
}

/**
 * One gift box in 3/4 at (x, y), `w` wide: a lit top, a shaded front, a ribbon both ways and a bow; `pattern` adds stripes or dots.
 * @param {PixelBuf} b
 * @param {number} x
 * @param {number} y
 * @param {number} w
 * @param {number} hFront
 * @param {string} paper
 * @param {string} ribbon
 * @param {'stripes' | 'dots' | 'plain'} pattern
 */
function giftBox(b, x, y, w, hFront, paper, ribbon, pattern) {
  const p = ramp(paper, 0.08);
  const top = 4;
  b.rect(x, y + 3, w, top, p.lt);
  b.hline(x, x + w - 1, y + 3, p.hi);
  b.rect(x, y + 3 + top, w, hFront, p.base);
  b.vline(x + w - 1, y + 3 + top, y + 2 + top + hFront, p.dk);
  b.hline(x, x + w - 1, y + 2 + top + hFront, p.dk);
  for (let yy = y + 3 + top; yy < y + 3 + top + hFront; yy++) {
    for (let xx = x; xx < x + w - 1; xx++) {
      if (pattern === 'stripes' && (xx + yy) % 4 === 0) b.set(xx, yy, p.dk);
      if (pattern === 'dots' && xx % 3 === 1 && yy % 3 === 1) b.set(xx, yy, p.hi);
    }
  }
  const mid = x + Math.floor(w / 2);
  b.vline(mid, y + 3, y + 2 + top + hFront, ribbon);
  b.hline(x, x + w - 1, y + 3 + Math.floor(top / 2), shade(ribbon, 0.1));
  b.stamp(['rr.rr', 'rrkrr', '.r.r.'], mid - 2, y, { r: ribbon, k: shade(ribbon, -0.25) });
}

/** Three gifts, 32 by 19. */
export function gifts() {
  return make(32, 19, (b) => {
    giftBox(b, 1, 3, 12, 8, '#3d7be0', '#f2c14e', 'dots');
    giftBox(b, 18, 5, 12, 6, '#2f8a52', '#e5423f', 'stripes');
    giftBox(b, 9, 6, 13, 7, '#d6283a', '#f4ecd8', 'plain');
    b.outline();
    b.shadow(16, 17.5, 15, 1.5, SHADOW, 0.22);
  });
}

/** One gift, 17 by 15. */
export function gift() {
  return make(17, 15, (b) => {
    giftBox(b, 2, 0, 13, 7, '#d6283a', '#f2c14e', 'stripes');
    b.outline();
    b.shadow(8.5, 13.5, 8, 1.5, SHADOW, 0.22);
  });
}

/** A snow pile inside the office, 28 by 14: a low mound, white on top and blue in its shade. */
export function snowPile() {
  return make(28, 14, (b) => {
    b.ellipse(14, 10, 13, 4, '#c9d8ee');
    b.ellipse(13, 9, 11, 4, '#e9f0fa');
    b.ellipse(9, 7, 5, 3, '#f6f9fe');
    b.ellipse(18, 8, 5, 3, '#eef4fc');
    b.ellipse(8, 6, 2, 1.5, '#ffffff');
    b.outline();
    b.shadow(14, 12.5, 13, 1.5, SHADOW, 0.16);
  });
}

/**
 * Frost on the monstera's leaves (white tips and edges) and, with `snow`, a little snow on their tops: the overlay alone, 27 by 40.
 * @param {number} snow How many pixels of snow lie on each leaf's top, 0 to 3.
 */
export function frostOverlay(snow) {
  return make(27, 40, (b) => {
    for (const leaf of PLANT_LEAVES) {
      for (let dx = -leaf.rx + 1; dx < leaf.rx; dx++) {
        const edgeY = Math.round(leaf.cy - leaf.ry * Math.sqrt(Math.max(0, 1 - (dx * dx) / (leaf.rx * leaf.rx))));
        b.set(leaf.cx + dx, edgeY + 1, withAlpha('#dff0ff', 0.9));
        for (let s = 0; s < snow; s++) if (Math.abs(dx) < leaf.rx - 1 - s) b.set(leaf.cx + dx, edgeY - s, s === snow - 1 ? '#ffffff' : '#eef5fd');
      }
      b.set(leaf.cx + leaf.rx - 2, leaf.cy + 1, '#e6f2ff');
      b.set(leaf.cx - leaf.rx + 2, leaf.cy + 2, '#e6f2ff');
    }
  });
}

/** The plant with frost and snow, 27 by 40. */
export function christmasPlant() {
  return make(27, 40, (b) => {
    b.draw(monstera(), 0, 0);
    b.draw(frostOverlay(2), 0, 0);
  });
}

// ---------------------------------------------------------------- Halloween

const HALL = { orange: '#e9822e', purple: '#4b2e5e', purple2: '#3d2550', black: '#26212f', web: '#8f89a3' };

export function halloweenRug() {
  return rug({
    field: HALL.purple, grain: HALL.purple2, texture: 'check', band: HALL.orange, edge: HALL.black, fringe: '#d9c7a3',
    motif: (b, x, y) => b.stamp(['k..k', 'kkkk', '.kk.'], x, y + 1, { k: HALL.black }),
    corner: (b, x, y) => {
      b.stamp(['wwwwwww.', 'w..w..w.', 'w.www.w.', 'wwwkwww.', 'w.www.w.', 'w..w..w.', 'wwwwwww.', '........'], x, y, { w: '#3b2a4a', k: HALL.black });
    },
    medallion: (b, cx, cy) => {
      disc(b, cx, cy, '#2c1f3a', HALL.black);
      b.ellipse(cx, cy + 1, 8, 6, HALL.orange);
      b.ellipse(cx - 3, cy, 3, 5, '#f39a46');
      b.vline(cx, cy - 7, cy - 5, '#4d7a3a');
      b.stamp(['y...y', 'yy.yy', '.....', 'y.y.y', '.y.y.'], cx - 2, cy - 2, { y: '#ffe27a' });
    },
  });
}

/**
 * The Halloween line along the wall: fine spiral cobwebs in the top corners, a small spider on a thread, a cord with small jack-o'-lantern lights.
 * @param {PixelBuf} b
 * @param {boolean} lit
 * @param {number} phase
 */
function halloweenLine(b, lit, phase) {
  // spiral webs in the two top corners
  for (const [cx, flip] of [[0, 1], [95, -1]]) {
    for (let k = 0; k < 5; k++) b.line(cx, 2, cx + flip * Math.round(14 * Math.cos((k * Math.PI) / 8)), 2 + Math.round(14 * Math.sin((k * Math.PI) / 8)), withAlpha(HALL.web, 0.8));
    for (const r of [4, 8, 12]) {
      for (let t = 0; t <= 16; t++) {
        const a = (t / 16) * (Math.PI / 2);
        b.set(cx + flip * Math.round(r * Math.cos(a)), 2 + Math.round(r * Math.sin(a)), withAlpha(HALL.web, 0.7));
      }
    }
  }
  // the spider on its thread
  b.vline(88, 2, 17, withAlpha(HALL.web, 0.8));
  b.stamp(['l.l.l', '.kkk.', 'lkkkl', '.kkk.', 'l...l'], 86, 17, { k: HALL.black, l: '#4a3d55' });
  b.set(87, 18, '#e94a3a');
  b.set(89, 18, '#e94a3a');
  // the cord and its pumpkin lights
  const at = cord(b, 14, 6, 82, 6, 7, '#3a3340');
  for (let i = 0, x = 20; x < 80; x += 10, i++) {
    const y = at(x) + 1;
    if (lit) ring(x + 2.5, y + 2.5, 5, 0, (px, py, _a, d) => b.set(px, py, withAlpha('#ffb347', ((i + phase) % 2 ? 0.14 : 0.28) - d * 0.05)));
    miniPumpkin(b, x, y, lit);
  }
}

export function halloweenWall() {
  return make(96, 32, (b) => {
    b.draw(wall(), 0, 0);
    halloweenLine(b, false, 0);
  });
}

/** @param {number} frame */
export function halloweenWallLights(frame) {
  return make(96, 32, (b) => {
    b.draw(wall(), 0, 0);
    halloweenLine(b, true, frame);
  });
}

/**
 * The bat, 39 by 23: a wingspan about three times its body, finger bones, a scalloped membrane in two tones, pointed ears, glowing eyes.
 * Frame 0 wings level (the still frame), frame 1 wings raised.
 * @param {number} frame
 * @param {number} [scale] 1, or 0.7 for the outside's smaller bat.
 */
export function bat(frame, scale = 1) {
  const W = Math.round(39 * scale);
  const H = Math.round(23 * scale);
  const full = make(39, 23, (b) => {
    const m1 = '#3a2d4a';
    const m2 = '#2a2036';
    const bone = '#18131f';
    const lift = frame ? -5 : 0;
    // the body and head
    b.ellipse(19.5, 12.5, 3, 5, '#2a2233');
    b.ellipse(19.5, 7.5, 3, 2.5, '#2a2233');
    b.set(17, 4, '#2a2233');
    b.set(17, 3, '#2a2233');
    b.set(22, 4, '#2a2233');
    b.set(22, 3, '#2a2233');
    b.set(18, 7, '#ffcf4a');
    b.set(21, 7, '#ffcf4a');
    // each wing: three finger bones from the shoulder, the membrane between them scalloped at its lower edge
    for (const side of [-1, 1]) {
      const sx = 19.5 + side * 2;
      const tips = [[19.5 + side * 18, 6 + lift], [19.5 + side * 14, 14 + lift / 2], [19.5 + side * 8, 18]];
      for (let t = 0; t < tips.length; t++) {
        const [tx, ty] = tips[t];
        const prev = t === 0 ? [sx, 9] : tips[t - 1];
        // fill the triangle shoulder, prev, tip
        const minX = Math.floor(Math.min(sx, prev[0], tx));
        const maxX = Math.ceil(Math.max(sx, prev[0], tx));
        for (let x = minX; x <= maxX; x++) {
          for (let y = 0; y < 23; y++) {
            if (inTri(x + 0.5, y + 0.5, [sx, 9], prev, [tx, ty])) b.set(x, y, t % 2 ? m2 : m1);
          }
        }
      }
      // the bones
      b.line(sx, 9, tips[0][0], tips[0][1], bone);
      b.line(sx + side * 4, 8 + lift / 2, tips[1][0], tips[1][1], bone);
      b.line(sx + side * 3, 9, tips[2][0], tips[2][1], bone);
      // scallops: cut the membrane's lower edge between the tips
      for (let t = 0; t < 2; t++) {
        const [ax, ay] = tips[t];
        const [bx, by] = tips[t + 1];
        const mx = Math.round((ax + bx) / 2);
        const my = Math.round((ay + by) / 2);
        b.clear(mx, my);
        b.clear(mx, my - 1);
        b.clear(mx + side, my);
      }
    }
    b.outline();
  });
  if (scale === 1) return full;
  // the smaller bat: the same drawing sampled down (nearest pixel), then outlined again
  return make(W, H, (b) => {
    for (let y = 0; y < H; y++) {
      for (let x = 0; x < W; x++) {
        const sx = Math.min(38, Math.floor((x + 0.5) / scale));
        const sy = Math.min(22, Math.floor((y + 0.5) / scale));
        const i = (sy * 39 + sx) * 4;
        if (full.data[i + 3]) b.put(x, y, [full.data[i], full.data[i + 1], full.data[i + 2], full.data[i + 3]]);
      }
    }
  });
}

/**
 * @param {number} px
 * @param {number} py
 * @param {number[]} a
 * @param {number[]} b
 * @param {number[]} c
 */
function inTri(px, py, a, b, c) {
  const s = (/** @type {number[]} */ p, /** @type {number[]} */ q, /** @type {number[]} */ r) => (p[0] - r[0]) * (q[1] - r[1]) - (q[0] - r[0]) * (p[1] - r[1]);
  const pt = [px, py];
  const d1 = s(pt, a, b);
  const d2 = s(pt, b, c);
  const d3 = s(pt, c, a);
  const neg = d1 < 0 || d2 < 0 || d3 < 0;
  const pos = d1 > 0 || d2 > 0 || d3 > 0;
  return !(neg && pos);
}

/** The elevator door with the bat, 39 by 39: the door's top part with the bat spread over its frame. */
export function halloweenElevator() {
  return make(39, 39, (b) => {
    b.draw(elevatorDoor().crop(0, 0, 34, 31), 2, 8);
    b.draw(bat(0), 0, 0);
  });
}

/** The pumpkin, 28 by 24: rounder, with ribs, a curved stem and a carved face lit from inside. */
export function pumpkin() {
  return make(28, 24, (b) => {
    const o = ramp('#e9822e', 0.08);
    for (const [cx, rx, c] of [[7, 6, o.dk], [21, 6, o.dk], [10, 6, o.base], [18, 6, o.base], [14, 6, o.lt]]) b.ellipse(Number(cx), 14, Number(rx), 8.5, String(c));
    for (const x of [9, 14, 19]) b.vline(x, 8, 20, o.dk);
    b.set(10, 9, o.hi);
    b.set(11, 8, o.hi);
    // the stem, curved
    b.stamp(['..ss', '.ss.', '.s..', 'ss..'], 12, 2, { s: '#4d7a3a' });
    // the face: triangle eyes, a jagged mouth, lit from inside
    b.stamp(['y.....y', 'yy...yy', 'yyy.yyy'], 10, 11, { y: '#ffd95a' });
    b.stamp(['y.yyyy.y', 'yyy..yyy', '.yy..yy.'], 10, 16, { y: '#ffc23a' });
    b.outline();
    b.shadow(14, 22.5, 12, 1.5, SHADOW, 0.24);
  });
}

/**
 * The ghost, 28 by 38: a smooth leaning sheet with no arms, a flared ragged hem, lavender fold shading and big dark eyes. Frame 1 floats 1 px up with its hem
 * the other way.
 * @param {number} frame
 */
export function ghost(frame) {
  return make(28, 38, (b) => {
    const up = frame ? -1 : 0;
    const sheet = '#f3f1f8';
    const fold = '#c9bde4';
    for (let y = 3; y < 34; y++) {
      const t = (y - 3) / 30;
      const lean = Math.round((1 - t) * 3);
      const half = Math.round(5 + Math.sqrt(t) * 7 + (t > 0.75 ? (t - 0.75) * 12 : 0));
      const cx = 14 + lean;
      b.hline(cx - half, cx + half, y + up, sheet);
      if (t > 0.25) b.set(cx + half - 1, y + up, fold);
      if (t > 0.45) b.set(cx - 2 + Math.round(Math.sin(t * 6) * 2), y + up, fold);
      if (t > 0.6) b.set(cx + 3, y + up, fold);
    }
    // the ragged hem
    for (let x = 2; x < 27; x++) {
      const tooth = (x + frame * 2) % 5;
      if (tooth < 2) for (let k = 0; k <= tooth; k++) b.clear(x, 33 + up - k);
      else b.set(x, 34 + up, sheet);
    }
    // the head's top lit, the eyes
    b.set(15, 4 + up, '#ffffff');
    b.set(16, 4 + up, '#ffffff');
    b.rect(13, 10 + up, 2, 4, '#1f1a2b');
    b.rect(18, 10 + up, 2, 4, '#1f1a2b');
    b.set(13, 10 + up, '#4b4060');
    b.set(18, 10 + up, '#4b4060');
    b.ellipse(16.5, 17 + up, 1.5, 1.5, '#3b2f4f');
    b.outline();
    b.shadow(14, 36.5, 9, 1.5, SHADOW, frame ? 0.14 : 0.2);
  });
}

// ---------------------------------------------------------------- Carnival

const CARN = ['#e5423f', '#f2c14e', '#3fb6a8', '#7b5be0', '#f07ab8', '#4cc36a', '#3d7be0'];

export function carnivalRug() {
  return rug({
    field: '#2b8f9a', grain: '#23808a', texture: 'speckle', band: '#f2c14e', edge: '#7b3fb0', fringe: '#f4ecd8',
    motif: (b, x, y, i) => b.stamp(['.a.', 'aaa', '.a.'], x, y, { a: CARN[i % CARN.length] }),
    corner: (b, x, y) => b.stamp(['pppppppp', 'pw.pp.wp', 'pk.pp.kp', '.pppppp.', '..pppp..', '...gg...', '...gg...', '........'], x, y, { p: '#e5423f', w: '#f4ecd8', k: '#26212f', g: '#7b3fb0' }),
    medallion: (b, cx, cy) => {
      disc(b, cx, cy, '#f4ecd8', '#7b3fb0');
      b.stamp(['.pppp...pppp.', 'pppppppppppp.', 'pkkpppppkkpp.', 'pkkpppppkkpp.', '.pppp.pppppp.', '..ppp..pppp..'], cx - 6, cy - 3, { p: '#e5423f', k: '#26212f' });
      b.stamp(['y.y.y', '.y.y.'], cx - 2, cy - 7, { y: '#f2c14e' });
      b.set(cx - 5, cy + 4, '#3fb6a8');
      b.set(cx + 5, cy + 4, '#f07ab8');
    },
  });
}

/** Streamers on the wall, 96 by 32: curling serpentines in many colours hanging in loops from the top. */
export function streamersWall() {
  return make(96, 32, (b) => {
    b.draw(wall(), 0, 0);
    for (let i = 0; i < 8; i++) {
      const x0 = 4 + i * 12;
      const c = CARN[i % CARN.length];
      for (let y = 2; y < 24 - (i % 3) * 3; y++) {
        const x = x0 + Math.round(Math.sin(y / 2.2 + i) * 2.5);
        b.set(x, y, c);
        b.set(x + 1, y, shade(c, -0.15));
      }
      b.hline(x0 - 3, x0 + 3, 2, CARN[(i + 2) % CARN.length]);
    }
  });
}

/** Pennants on the wall, 96 by 32: two sagging lines of coloured triangles. */
export function pennantsWall() {
  return make(96, 32, (b) => {
    b.draw(wall(), 0, 0);
    for (const [y0, sag, off] of [[3, 6, 0], [13, 5, 3]]) {
      const at = cord(b, 0, y0, 95, y0, sag, '#5a4f45');
      for (let x = 2 + off, i = off; x < 93; x += 7, i++) {
        const y = at(x + 2) + 1;
        const c = CARN[i % CARN.length];
        b.stamp(['ccccc', 'ccccc', '.ccc.', '.ccc.', '..c..'], x, y, { c });
        b.hline(x, x + 4, y, shade(c, 0.15));
      }
    }
  });
}

/** Ribbon strips on the wall, 96 by 32: vertical strips in colours, each ending in a pom-pom. */
export function ribbonWall() {
  return make(96, 32, (b) => {
    b.draw(wall(), 0, 0);
    b.hline(0, 95, 2, '#5a4f45');
    for (let i = 0; i < 12; i++) {
      const x = 3 + i * 8;
      const c = CARN[i % CARN.length];
      const len = 12 + ((i * 5) % 9);
      for (let y = 3; y < 3 + len; y++) b.set(x + (y % 4 < 2 ? 0 : 1), y, c);
      b.ellipse(x + 1, 3 + len + 1, 2, 2, CARN[(i + 3) % CARN.length]);
      b.set(x, 3 + len, withAlpha('#ffffff', 0.6));
    }
  });
}

/**
 * One open umbrella seen from below and the side: a rainbow canopy of `w` px, the shaft and the handle.
 * @param {PixelBuf} b
 * @param {number} cx
 * @param {number} top
 * @param {number} half
 */
function rainbowUmbrella(b, cx, top, half) {
  const bands = ['#e5423f', '#f28a2e', '#f2c14e', '#4cc36a', '#3d7be0', '#7b5be0'];
  for (let r = 0; r <= half; r++) {
    const y = top + Math.round((r * 5) / half);
    for (let dx = -r; dx <= r; dx++) {
      if (Math.abs(dx) === r || r === half) b.set(cx + dx, y, bands[Math.floor(((dx + half) / (2 * half + 1)) * bands.length)]);
    }
  }
  for (let y = top; y <= top + 5; y++) {
    const r = Math.round(((y - top) * half) / 5);
    for (let dx = -r; dx <= r; dx++) b.set(cx + dx, y, bands[Math.min(bands.length - 1, Math.floor(((dx + half) / (2 * half + 1)) * bands.length))]);
  }
  for (let dx = -half; dx <= half; dx += 2) b.set(cx + dx, top + 6, '#2a2a33');
  b.vline(cx, top + 6, top + 12, '#6d6a72');
  b.stamp(['.h', 'h.', 'h.'], cx - 1, top + 12, { h: '#6d452c' });
}

/** Umbrellas hanging from the ceiling, 48 by 59: three rainbow umbrellas on cords, a soft floor shadow under each. */
export function umbrellasCeiling() {
  return make(48, 59, (b) => {
    const hung = [[11, 14, 7], [33, 8, 8], [24, 25, 6]];
    for (const [cx, top, half] of hung) hang(b, cx, top, 56, half - 1);
    const art = new PixelBuf(48, 59);
    for (const [cx, top, half] of hung) rainbowUmbrella(art, cx, top, half);
    art.outline();
    b.draw(art, 0, 0);
  });
}

/**
 * Confetti on the floor, 64 by 48 (still): small pieces in the carnival's colours, scattered.
 */
export function floorConfetti() {
  return make(64, 48, (b) => {
    const r = seeded(303);
    for (let i = 0; i < 120; i++) {
      const x = Math.floor(r() * 62) + 1;
      const y = Math.floor(r() * 46) + 1;
      const c = CARN[i % CARN.length];
      b.set(x, y, c);
      if (i % 3 === 0) b.set(x + 1, y, shade(c, -0.15));
      else if (i % 3 === 1) b.set(x, y + 1, shade(c, -0.15));
    }
  });
}

/**
 * Confetti falling, 48 by 40, frame by frame (3 frames: each piece 4 px lower and turned).
 * @param {number} frame
 */
export function fallingConfetti(frame) {
  return make(48, 40, (b) => {
    const r = seeded(404);
    for (let i = 0; i < 46; i++) {
      const x = Math.floor(r() * 46) + 1;
      const y = (Math.floor(r() * 38) + frame * 4) % 38 + 1;
      const c = CARN[i % CARN.length];
      const turn = (i + frame) % 3;
      b.set(x, y, c);
      if (turn === 0) b.set(x + 1, y, shade(c, -0.2));
      else if (turn === 1) b.set(x, y + 1, shade(c, -0.2));
    }
  });
}

// ---------------------------------------------------------------- Festa Junina

const JUNE = ['#e5423f', '#f2c14e', '#3d7be0', '#4cc36a', '#f07ab8', '#f28a2e'];

export function juneRug() {
  return rug({
    field: '#f4ecd8', grain: '#d6403c', texture: 'gingham', band: '#3d6fb8', edge: '#f2c14e', fringe: '#f4ecd8',
    motif: (b, x, y, i) => b.stamp(['ccc', 'ccc', 'c.c'], x, y, { c: JUNE[i % JUNE.length] }),
    corner: (b, x, y) => b.stamp(['...yy...', '..yooy..', '..oyyo..', '.oorroo.', '..rrrr..', 'bbbbbbbb', '.b.bb.b.', '........'], x, y, { y: '#ffe27a', o: '#f28a2e', r: '#e5423f', b: '#6d452c' }),
    medallion: (b, cx, cy) => {
      disc(b, cx, cy, '#f4ecd8', '#3d6fb8');
      b.stamp(['...k...', '..ccc..', '.ccccc.', 'cyyyyyc', '.ccccc.', '..ccc..', '...f...', '..f.f..'], cx - 3, cy - 5, { k: '#3a3340', c: '#e5423f', y: '#f2c14e', f: '#f28a2e' });
    },
  });
}

/** Paper flags on the wall, 96 by 32: two sagging lines of small rectangular flags with a V cut. */
export function flagsWall() {
  return make(96, 32, (b) => {
    b.draw(wall(), 0, 0);
    for (const [y0, sag, off] of [[3, 7, 0], [12, 6, 2]]) {
      const at = cord(b, 0, y0, 95, y0, sag, '#5a4f45');
      for (let x = 1 + off, i = off; x < 93; x += 5, i++) {
        const y = at(x + 1) + 1;
        const c = JUNE[i % JUNE.length];
        b.stamp(['ccc', 'ccc', 'ccc', 'ccc', 'c.c'], x, y, { c });
        b.set(x, y, shade(c, 0.15));
      }
    }
  });
}

/**
 * A faceted paper lantern (the June paper balloon): a cord at the top, a faceted body in bands and a tail; `lit` adds the glow.
 * @param {PixelBuf} b
 * @param {number} cx
 * @param {number} top
 * @param {number} i colour index
 * @param {boolean} lit
 */
function faceted(b, cx, top, i, lit) {
  const c1 = JUNE[i % JUNE.length];
  const c2 = JUNE[(i + 1) % JUNE.length];
  const rows = [2, 4, 6, 7, 8, 8, 8, 7, 7, 6, 6, 5, 5, 4, 4, 3, 3, 2, 2, 1];
  if (lit) ring(cx + 0.5, top + 12, 11, 0, (x, y, _a, d) => b.set(x, y, withAlpha('#ffd27a', 0.3 - d * 0.026)));
  b.hline(cx - 1, cx + 1, top, '#3a3340');
  rows.forEach((half, r) => {
    const y = top + 1 + r;
    const band = Math.floor(r / 4) % 2 ? c2 : c1;
    for (let dx = -half; dx <= half; dx++) b.set(cx + dx, y, dx === -half ? shade(band, 0.15) : dx === half ? shade(band, -0.2) : dx % 3 === 0 ? shade(band, -0.08) : band);
    if (lit) b.set(cx, y, mix(band, '#fff1b8', 0.45));
  });
  // the tail: paper strips
  for (const dx of [-1, 0, 1]) b.vline(cx + dx, top + 21, top + 23 + (dx === 0 ? 2 : 0), JUNE[(i + 2 + dx + 3) % JUNE.length]);
}

/** A faceted lantern by itself, 19 by 36 (`lit`: 23 by 38 with its glow). */
export function facetedLantern(lit = false) {
  const w = lit ? 23 : 19;
  const h = lit ? 38 : 36;
  return make(w, h, (b) => {
    const cx = Math.floor(w / 2);
    b.vline(cx, 0, lit ? 7 : 6, '#4a4a55');
    const art = new PixelBuf(w, h);
    faceted(art, cx, lit ? 8 : 7, 0, false);
    art.outline();
    if (lit) ring(cx + 0.5, 20, 11.5, 0, (x, y, _a, d) => b.set(x, y, withAlpha('#ffd27a', 0.34 - d * 0.028)));
    b.draw(art, 0, 0);
    if (lit) for (let y = 10; y < 26; y++) b.set(cx, y, withAlpha('#fff1b8', 0.55));
    b.shadow(cx + 0.5, h - 2.5, 5, 1.5, SHADOW, 0.18);
  });
}

/**
 * A round accordion lantern, its top at (cx, top): ribbed bands, a cap and a tassel.
 * @param {PixelBuf} b
 * @param {number} cx
 * @param {number} top
 * @param {number} i
 */
function accordion(b, cx, top, i) {
  const c = JUNE[i % JUNE.length];
  const rows = [3, 5, 6, 7, 7, 7, 7, 7, 6, 5, 3];
  b.hline(cx - 2, cx + 2, top, '#3a3340');
  rows.forEach((half, r) => {
    const y = top + 1 + r * 1;
    const tone = r % 2 ? shade(c, -0.12) : c;
    for (let dx = -half; dx <= half; dx++) b.set(cx + dx, y, dx < -half + 2 ? shade(tone, 0.12) : dx > half - 2 ? shade(tone, -0.15) : tone);
  });
  b.hline(cx - 2, cx + 2, top + 12, '#3a3340');
  b.vline(cx, top + 13, top + 16, JUNE[(i + 2) % JUNE.length]);
}

/** An accordion lantern by itself, 18 by 27. */
export function accordionLantern() {
  return make(18, 27, (b) => {
    b.vline(9, 0, 6, '#4a4a55');
    const art = new PixelBuf(18, 27);
    accordion(art, 9, 7, 2);
    art.outline();
    b.draw(art, 0, 0);
    b.shadow(9.5, 25, 5, 1.5, SHADOW, 0.18);
  });
}

/** Paper lanterns hanging from the ceiling, 47 by 60: a small cluster on cords, each with its floor shadow. */
export function lanternsCeiling() {
  return make(47, 60, (b) => {
    const art = new PixelBuf(47, 60);
    hang(b, 10, 6, 57, 5);
    faceted(art, 10, 6, 0, false);
    hang(b, 34, 3, 57, 6);
    accordion(art, 34, 3, 2);
    hang(b, 23, 22, 57, 5);
    faceted(art, 23, 22, 3, false);
    art.outline();
    b.draw(art, 0, 0);
  });
}

/**
 * The bonfire, 26 by 24, decor only (it blocks nothing; its glow at night is `paintLightTile`'s): crossed logs and stones, its flames in 3 frames.
 * @param {number} frame
 */
export function bonfire(frame) {
  return make(26, 24, (b) => {
    const stone = ramp('#8c8a86', 0.07);
    for (const x of [2, 7, 13, 19, 23]) b.ellipse(x + 0.5, 20.5, 2.2, 1.6, x % 2 ? stone.base : stone.lt);
    const log = ramp('#7a4a2b', 0.08);
    b.line(4, 20, 21, 13, log.base, 2);
    b.line(4, 13, 21, 20, log.dk, 2);
    b.line(9, 11, 16, 21, log.lt, 2);
    const heights = [[9, 12, 8], [12, 8, 11], [10, 13, 7]][frame % 3];
    const flame = (/** @type {number} */ cx, /** @type {number} */ hgt, /** @type {string} */ c) => {
      for (let y = 0; y < hgt; y++) {
        const half = Math.max(0, Math.round((y / hgt) * 3.2));
        b.hline(cx - half, cx + half, 17 - hgt + y, c);
      }
    };
    flame(10, heights[0], '#e5423f');
    flame(16, heights[2], '#e5423f');
    flame(13, heights[1], '#f28a2e');
    flame(13, Math.max(3, heights[1] - 4), '#ffd95a');
    b.set(13 + (frame % 2), 17 - heights[1] - 2, '#f28a2e');
    b.outline();
    b.shadow(13, 22.5, 12, 1.5, SHADOW, 0.22);
  });
}
