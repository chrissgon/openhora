// @ts-check
// Ported from habblaud (the repository marmottajr/habblaud on GitHub), commit faa1a01, client/src/world/city/facade.ts (paintTheme, paintGarland). MIT License, Copyright (c) 2026 Márcio Junior. // validate: allow english-only -- the copyright holder's name
// Changes: the Christmas and Halloween decor of paintTheme and paintGarland scaled to the 72 px facade (snow cap, eave lights, garland, cobwebs, bats); the seasonal sprites replaced by the office's pieces (outdoor.js) and small stamps; the carnival, june, spring, summer, autumn and winter decor and every ground decor are new; one table keyed by the calendar's ids.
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

// The city's decor: what each date of the calendar puts on the city's buildings (their facades) and on its ground, as a table keyed by the calendar's ids.
// A calendar row's art may carry its own `city` and so override the table. The table's keys are the dates of decor/scenes.js `DATES`.
import * as O from '../decor/outdoor.js';
import { windowRect } from './facade.js';
import { hash32, mulberry32 } from '../core/rng.js';

/** @typedef {import('../core/pixbuf.js').PixelBuf} PixelBuf */
/** @typedef {import('./facade.js').FacadeSpec} FacadeSpec */
/** @typedef {import('./ground.js').CityGeo} CityGeo */
/** @typedef {import('../decor/scenes.js').DressArt} DressArt */
/** @typedef {{ facade?: (b: PixelBuf, m: FacadeSpec) => void, ground?: (b: PixelBuf, geo: CityGeo) => void, pineSwap?: () => PixelBuf }} CityDress */

// The flag and pennant colours of the carnival and of the June festival, copied from decor/holidays.js (where they are private).
const CARN = ['#e5423f', '#f2c14e', '#3fb6a8', '#7b5be0', '#f07ab8', '#4cc36a', '#3d7be0'];
const JUNE = ['#e5423f', '#f2c14e', '#3d7be0', '#4cc36a', '#f07ab8', '#f28a2e'];
const SNOW = '#f4f8fb';

/** Snow along the roof's edge and its cap. @param {PixelBuf} b */
export function snowCap(b) {
  for (let x = 1; x < 71; x++) {
    const k = Math.sin(x * 0.35) + Math.sin(x * 0.11);
    if (k > -0.4) b.rect(x, 1, 1, k > 0.8 ? 2 : 1, SNOW);
  }
  b.rect(0, 5, 72, 1, SNOW);
  b.rect(0, 6, 72, 1, '#dbe6ee');
}

/** A string of lights under the eave. @param {PixelBuf} b @param {readonly string[]} colors */
export function eaveLights(b, colors) {
  for (let x = 2, i = 0; x < 70; x += 4, i++) b.set(x, 9 + (i % 2), colors[i % colors.length]);
}

/** A garland of fir with small lights and a bow at each end. @param {PixelBuf} b @param {number} x @param {number} y @param {number} w */
export function garland(b, x, y, w) {
  for (let i = 0; i < w; i++) {
    const sag = Math.round(Math.sin((i / w) * Math.PI));
    b.rect(x + i, y + sag, 1, 2, i % 3 === 0 ? '#245644' : '#347653');
    if (i % 4 === 2) b.set(x + i, y + sag + 1, ['#ffd76a', '#ff5a5a', '#6ad1ff'][(i >> 2) % 3]);
  }
  b.rect(x - 1, y - 1, 2, 2, '#c93945');
  b.rect(x + w - 1, y - 1, 2, 2, '#c93945');
}

/** A cord under the eave with pennants hung on it. @param {PixelBuf} b @param {readonly string[]} rows @param {readonly string[]} palette */
export function bunting(b, rows, palette) {
  b.rect(0, 9, 72, 1, '#5a4f45');
  for (let x = 1, i = 0; x < 69; x += 4, i++) b.stamp(rows, x, 10, { c: palette[i % palette.length] });
}

const TREE = ['...y...', '...g...', '..ggg..', '..gog..', '.ggggg.', '.ggogg.', 'ggggggg', 'gggoggg', '...k...', '...k...'];
const GIFT = ['rryrr', 'rryrr', 'yyyyy', 'rryrr'];

/** @type {CityDress} */
const christmas = {
  facade(b, m) {
    const H = m.height;
    const gt = H - 16;
    snowCap(b);
    eaveLights(b, ['#ff5a5a', '#ffd76a', '#6ad1ff', '#7be07b']);
    if (m.side === 'front') garland(b, 29, gt + 6, 14);
    else garland(b, 31, gt + 6, 10);
    b.stamp(TREE, m.side === 'front' ? 60 : 46, H - 11, { g: '#2f7a3a', o: '#e5423f', y: '#f2c14e', k: '#6b4a2b' });
    if (m.side === 'front') b.stamp(GIFT, 52, H - 5, { r: '#c93945', y: '#f2c14e' });
  },
  pineSwap: () => O.snowman(),
};

/** @type {CityDress} */
const halloween = {
  facade(b, m) {
    const H = m.height;
    eaveLights(b, ['#b06ae6', '#ff9a3c']);
    const web = ['wwwww', 'ww.w.', 'w.w..', 'ww...', 'w....'];
    b.stamp(web, 2, 10, { w: 'rgba(230,220,240,0.8)' });
    b.stamp(web, 65, 10, { w: 'rgba(230,220,240,0.8)' }, true);
    for (const x of [14, 50]) b.stamp(['bb.bb', '.bbb.'], x, 1, { b: '#47344f' });
    for (const x of m.side === 'front' ? [15, 48] : [20, 43]) b.draw(O.hedgePumpkin(), x, H - 9);
  },
  pineSwap: () => O.pumpkin(),
};

/** @type {CityDress} */
const carnival = {
  facade: (b) => bunting(b, ['ccc', '.c.'], CARN),
  ground(b, geo) {
    O.scatter(b, 0, geo.T, geo.W, 16, 'confetti', 2);
    O.scatter(b, 0, geo.T + 96, geo.W, 16, 'confetti', 2);
  },
};

/** @type {CityDress} */
const june = {
  facade: (b) => bunting(b, ['ccc', 'ccc', 'c.c'], JUNE),
  pineSwap: () => O.bonfire(0),
};

/** @type {CityDress} */
const winter = { facade: (b) => snowCap(b) };

/** @type {CityDress} */
const spring = {
  facade(b, m) {
    for (let i = 0; i < 4; i++) {
      const r = windowRect(m.drawn, i);
      b.rect(r.x, r.y + 5, 8, 1, '#7a5a3a');
      for (let xx = r.x; xx < r.x + 8; xx += 2) b.set(xx, r.y + 4, ['#f07ab8', '#f2c14e', '#ffffff'][(xx >> 1) % 3]);
    }
  },
};

/** @type {CityDress} */
const summer = {
  facade(b, m) {
    const H = m.height;
    for (const x of m.side === 'front' ? [16, 47] : [46]) b.draw(O.sunflower(), x, H - 15);
  },
};

/** @type {CityDress} */
const autumn = {
  facade(b, m) {
    const rng = mulberry32(hash32('autumn|' + m.variant));
    for (let n = 0; n < 6; n++) b.set(2 + Math.floor(rng() * 68), 1 + Math.floor(rng() * 4), ['#c8742c', '#a8432a', '#d9a441'][n % 3]);
  },
};

export const CITY_DRESSES = Object.freeze({ christmas, carnival, june, halloween, spring, summer, autumn, winter });

/**
 * The city decor of a calendar row's art: its own `city` when it has one, else the table's entry for its id, else null.
 * @param {DressArt | null} art
 * @returns {CityDress | null}
 */
export function cityDressOf(art) {
  if (!art) return null;
  const own = /** @type {DressArt & { city?: CityDress }} */ (art).city;
  if (own) return own;
  return Object.prototype.hasOwnProperty.call(CITY_DRESSES, art.id) ? /** @type {Record<string, CityDress>} */ (CITY_DRESSES)[art.id] : null;
}
