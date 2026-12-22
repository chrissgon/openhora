// @ts-check
// Ported from habblaud (the repository marmottajr/habblaud on GitHub), commit faa1a01, client/src/world/city/facade.ts (paintTheme, paintGarland). MIT License, Copyright (c) 2026 Márcio Junior. // validate: allow english-only -- the copyright holder's name
// Changes: (CITY-LOOK, CL3) the roof's snow without a veil: `snowDeck` is gone, snow lies on the coping and the cornice's top, in drifts on the membrane and as a cap on each unit's top face (the hooks read `g.roof`, `g.coping`, `g.membrane` and the unit list); the Christmas and Halloween decor of paintTheme and paintGarland scaled to the 108 px facade (snow cap, eave lights, garland, cobwebs, bats); the seasonal sprites replaced by the office's pieces (outdoor.js) and small stamps; the carnival, june, spring, summer, autumn and winter decor and every ground decor are new; one table keyed by the calendar's ids; the facade hooks (snowCap, eaveLights, bunting, garland and the dresses' own) take the facade's width and its rows, so they dress the 108 px facade as before and a facade over a footprint of any width (CITY-WORLD R3-M2, from the `g` metrics of paintBuildingFacade).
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
import { rowOf } from '../../dress/calendar.js';
import { hash32, mulberry32 } from '../core/rng.js';

/** @typedef {import('../core/pixbuf.js').PixelBuf} PixelBuf */
/** @typedef {import('./facade.js').FacadeSpec} FacadeSpec */
/** @typedef {import('./ground.js').CityGeo} CityGeo */
/** @typedef {import('../decor/scenes.js').DressArt} DressArt */
/**
 * A city dress: the facade hook, the old city's ground hook, the pine swap, and the world's ground hook, `confetti(cx, cy)`: the piece of confetti, if any, that lies in the 16 px
 * world cell (cx, cy) of a sidewalk (`dx`, `dy` inside the cell, `c` its colour), a pure function of the cell so that tiles and mips agree across their seams.
 * @typedef {{ facade?: (b: PixelBuf, m: FacadeSpec) => void, ground?: (b: PixelBuf, geo: CityGeo) => void, pineSwap?: () => PixelBuf, confetti?: (cx: number, cy: number) => { dx: number, dy: number, c: string } | null }} CityDress
 */

// The flag and pennant colours of the carnival and of the June festival, copied from decor/holidays.js (where they are private).
const CARN = ['#e5423f', '#f2c14e', '#3fb6a8', '#7b5be0', '#f07ab8', '#4cc36a', '#3d7be0'];
const JUNE = ['#e5423f', '#f2c14e', '#3d7be0', '#4cc36a', '#f07ab8', '#f28a2e'];
const SNOW = '#f4f8fb';

/**
 * Snow along the roof's edge and its cap, over `w` px (the old facade's 108 when it is not given). `top` is the row where the snow on the roof's far edge starts and
 * `band` the row of the cap along the eave. A facade over a footprint is dressed by `snowRoof` instead.
 * @param {PixelBuf} b @param {number} [w] @param {number} [top] @param {number} [band]
 */
export function snowCap(b, w = 108, top = 1, band = 8) {
  for (let x = 1; x < w - 1; x++) {
    const k = Math.sin(x * 0.23) + Math.sin(x * 0.073);
    if (k > -0.4) b.rect(x, top, 1, k > 0.8 ? 3 : 2, SNOW);
  }
  b.rect(0, band, w, 2, SNOW);
  b.rect(0, band + 2, w, 1, '#dbe6ee');
}

/**
 * The snow on the roof of a facade over a footprint (F1): no veil. The coping has two rows of snow and one of shade, the cornice's top two rows are snow, `round(w / 96)`
 * drifts lie on the membrane (ellipses of radius 12 to 24 by 2 to 3, kept clear of the units) and each unit's top face wears a cap of two to three rows. A unit's faces are
 * never painted over.
 * @param {PixelBuf} b @param {FacadeSpec} m
 */
function snowRoof(b, m) {
  const g = /** @type {import('./facade.js').FacadeMetrics} */ (m.g);
  const w = g.w;
  const units = m.units || [];
  // the coping and the cornice's top, but where a unit stands over them
  const strip = (/** @type {number} */ y, /** @type {number} */ rows, /** @type {string} */ c) => {
    const cut = units.filter((u) => u.y < y + rows && u.y + u.h > y).sort((p, q) => p.x - q.x);
    let x = 0;
    for (const u of cut) {
      if (u.x > x) b.rect(x, y, u.x - x, rows, c);
      x = Math.max(x, u.x + u.w);
    }
    if (x < w) b.rect(x, y, w - x, rows, c);
  };
  strip(g.coping, 2, SNOW);
  strip(g.coping + 2, 1, '#dbe6ee');
  if (g.coping !== g.cornice) strip(g.cornice, 2, SNOW);
  if (g.membrane && g.membrane[1] - g.membrane[0] >= 6) {
    const [m0, m1] = g.membrane;
    const rng = mulberry32(hash32('drifts|' + m.variant + '|' + w));
    const clear = (/** @type {number} */ x, /** @type {number} */ y, /** @type {number} */ rx, /** @type {number} */ ry) =>
      units.every((u) => x + rx + 2 < u.x || x - rx - 2 > u.x + u.w || y + ry + 2 < u.y || y - ry - 2 > u.y + u.h + 3);
    for (let i = 0, n = Math.round(w / 96); i < n; i++) {
      for (let tries = 0; tries < 8; tries++) {
        const rx = 12 + Math.floor(rng() * 13);
        const ry = 2 + Math.floor(rng() * 2);
        const x = rx + 4 + Math.floor(rng() * Math.max(1, w - 2 * rx - 8));
        const y = m0 + ry + Math.floor(rng() * Math.max(1, m1 - m0 - 2 * ry - 1));
        if (!clear(x, y, rx, ry)) continue;
        b.ellipse(x, y + 1, rx, ry, '#dbe6ee');
        b.ellipse(x, y, rx, ry, SNOW);
        break;
      }
    }
  }
  for (const u of units) {
    const c = u.cap;
    if (c.round) b.ellipse(c.x + c.w / 2, c.y + 1, c.w / 2, 2, SNOW);
    else b.rect(c.x, c.y, c.w, c.h, SNOW);
  }
}

/**
 * A string of lights under the eave, along `w` px, at row `y`.
 * @param {PixelBuf} b @param {readonly string[]} colors @param {number} [w] @param {number} [y]
 */
export function eaveLights(b, colors, w = 108, y = 14) {
  for (let x = 3, i = 0; x < w - 3; x += 6, i++) b.rect(x, y + (i % 2), 2, 1, colors[i % colors.length]);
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

/**
 * A cord under the eave with pennants hung on it, along `w` px, at row `y`.
 * @param {PixelBuf} b @param {readonly string[]} rows @param {readonly string[]} palette @param {number} step @param {number} [w] @param {number} [y]
 */
export function bunting(b, rows, palette, step, w = 108, y = 14) {
  b.rect(0, y, w, 1, '#5a4f45');
  for (let x = 2, i = 0; x + rows[0].length <= w - 2; x += step, i++) b.stamp(rows, x, y + 1, { c: palette[i % palette.length] });
}

const TREE = ['...y...', '...g...', '..ggg..', '..gog..', '.ggggg.', '.ggogg.', 'ggggggg', 'gggoggg', '...k...', '...k...'];
const GIFT = ['rryrr', 'rryrr', 'yyyyy', 'rryrr'];

/**
 * Where a dress's pieces stand on a facade: the old facade's metrics (108 px wide, its roof rows 1 to 14) or, for a facade over a footprint, the rows of its
 * `FacadeMetrics` (3.6): the eave row, the cap row and the roof's first row, the width, and the door's left edge.
 * @param {FacadeSpec} m
 */
function frameOf(m) {
  const g = m.g;
  if (!g) return { w: 108, roof: 1, cap: 8, eave: 14, door: 44, ground: m.height - 16, floor: m.height, front: m.side === 'front', over: 15 };
  return { w: g.w, roof: 1, cap: g.cornice, eave: g.cornice + 14, door: g.doorX, ground: g.ground, floor: 464, front: true, over: g.cornice + 16 };
}

/** Whether a box of the roof meets a rooftop unit of the facade, which a dress never paints over. @param {FacadeSpec} m @param {number} x @param {number} y @param {number} w @param {number} h */
function over(m, x, y, w, h) {
  return (m.units || []).some((u) => x < u.x + u.w && u.x < x + w && y < u.y + u.h + 3 && u.y < y + h);
}

/** @type {CityDress} */
const christmas = {
  facade(b, m) {
    const f = frameOf(m);
    if (m.g) snowRoof(b, m);
    else snowCap(b, f.w, f.roof, f.cap);
    eaveLights(b, ['#ff5a5a', '#ffd76a', '#6ad1ff', '#7be07b'], f.w, f.eave);
    if (m.g) {
      garland(b, f.door + 8, f.ground + 28, 20);
      b.stamp(TREE, f.door + 70, f.floor - 12, { g: '#2f7a3a', o: '#e5423f', y: '#f2c14e', k: '#6b4a2b' });
      b.stamp(GIFT, f.door - 40, f.floor - 6, { r: '#c93945', y: '#f2c14e' });
      return;
    }
    const H = m.height;
    const gt = H - 16;
    if (m.side === 'front') garland(b, 44, gt + 9, 20);
    else garland(b, 45, gt + 8, 18);
    b.stamp(TREE, m.side === 'front' ? 90 : 68, H - 11, { g: '#2f7a3a', o: '#e5423f', y: '#f2c14e', k: '#6b4a2b' });
    if (m.side === 'front') b.stamp(GIFT, 82, H - 5, { r: '#c93945', y: '#f2c14e' });
  },
  pineSwap: () => O.snowman(),
};

/** @type {CityDress} */
const halloween = {
  facade(b, m) {
    const f = frameOf(m);
    eaveLights(b, ['#b06ae6', '#ff9a3c'], f.w, f.eave);
    const web = ['wwwww', 'ww.w.', 'w.w..', 'ww...', 'w....'];
    b.stamp(web, 3, f.over, { w: 'rgba(230,220,240,0.8)' });
    b.stamp(web, f.w - 8, f.over, { w: 'rgba(230,220,240,0.8)' }, true);
    // the bats over the roof: on the membrane when the roof has one, none when it has not
    if (!m.g) for (const x of [20, 76]) b.stamp(['bb.bb', '.bbb.'], x, 1, { b: '#47344f' });
    else if (m.g.membrane) for (const x of [20, f.w - 80]) if (!over(m, x, m.g.membrane[0] + 2, 5, 2)) b.stamp(['bb.bb', '.bbb.'], x, m.g.membrane[0] + 2, { b: '#47344f' });
    if (m.g) {
      for (const x of [f.door - 44, f.door + 80]) b.draw(O.hedgePumpkin(), x, f.floor - 9);
      return;
    }
    for (const x of m.side === 'front' ? [22, 78] : [66, 96]) b.draw(O.hedgePumpkin(), x, m.height - 9);
  },
  pineSwap: () => O.pumpkin(),
};

/** @type {CityDress} */
const carnival = {
  facade: (b, m) => {
    const f = frameOf(m);
    bunting(b, ['ccccc', '.ccc.', '..c..'], CARN, 6, f.w, f.eave);
  },
  ground(b, geo) {
    O.scatter(b, 0, geo.T, geo.W, 16, 'confetti', 2);
    O.scatter(b, 0, geo.T + 96, geo.W, 16, 'confetti', 2);
  },
  confetti(cx, cy) {
    const h = hash32(`confetti|${cx}|${cy}`);
    if (h % 100 >= 14) return null;
    return { dx: (h >>> 8) % 14, dy: (h >>> 12) % 14, c: CARN[(h >>> 16) % CARN.length] };
  },
};

/** @type {CityDress} */
const june = {
  facade: (b, m) => {
    const f = frameOf(m);
    bunting(b, ['cccc', 'cccc', 'cccc', 'c..c'], JUNE, 6, f.w, f.eave);
  },
  pineSwap: () => O.bonfire(0),
};

/** @type {CityDress} */
const winter = {
  facade: (b, m) => {
    const f = frameOf(m);
    if (m.g) snowRoof(b, m);
    else snowCap(b, f.w, f.roof, f.cap);
  },
};

/** @type {CityDress} */
const spring = {
  facade(b, m) {
    if (m.g) {
      // a window box under the window of every bay of the lowest upper storey
      const y = m.g.storeys[0] + 20 + 44;
      for (let bay = 0; bay < m.g.bays; bay++) {
        const x = bay * 64 + 17;
        b.rect(x, y + 1, 30, 4, '#7a5a3a');
        for (let xx = x; xx < x + 30; xx += 2) b.set(xx, y, ['#f07ab8', '#f2c14e', '#ffffff'][(xx >> 1) % 3]);
      }
      return;
    }
    for (let i = 0; i < 4; i++) {
      const r = windowRect(m.drawn, i);
      b.rect(r.x, r.y + 7, 12, 2, '#7a5a3a');
      for (let xx = r.x; xx < r.x + 12; xx += 2) b.set(xx, r.y + 6, ['#f07ab8', '#f2c14e', '#ffffff'][(xx >> 1) % 3]);
    }
  },
};

/** @type {CityDress} */
const summer = {
  facade(b, m) {
    if (m.g) {
      for (const x of [24, m.g.doorX + 80]) b.draw(O.sunflower(), x, 464 - 15);
      return;
    }
    const H = m.height;
    for (const x of m.side === 'front' ? [24, 75] : [68]) b.draw(O.sunflower(), x, H - 15);
  },
};

/** @type {CityDress} */
const autumn = {
  facade(b, m) {
    const rng = mulberry32(hash32('autumn|' + m.variant));
    const w = m.w ?? 108;
    const top = m.g ? (m.g.membrane ? m.g.membrane[0] : m.g.cornice + 2) : 1;
    for (let n = 0; n < Math.round((w * 9) / 108); n++) {
      const x = 2 + Math.floor(rng() * (w - 4));
      const y = top + Math.floor(rng() * 6);
      const c = ['#c8742c', '#a8432a', '#d9a441'][n % 3];
      if (!over(m, x, y, 1, 1)) b.set(x, y, c);
    }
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

/**
 * The calendar row of a dress id and its city decor, for a painter that is given the id and nothing else (a Worker job carries no functions): `art` is the row's
 * outside art, `city` its city dress. An id the calendar does not know gives nulls.
 * @param {string | null | undefined} id
 * @returns {{ art: DressArt | null, city: CityDress | null }}
 */
export function dressOfId(id) {
  const row = id ? rowOf(id) : null;
  const art = row ? row.art : null;
  return { art, city: cityDressOf(art) };
}
