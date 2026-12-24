// @ts-check
// The art of each dress of the world, as one object per dress (the eight of the world's dress: the four holidays and the four seasons). Each object holds the hooks
// of every layer the pictures draw (the outside of the building, the sample room, the costumes), which the layer engines in scenes.js (`outsideWith`,
// `sampleRoomWith`) call in a fixed drawing order; a hook missing draws the plain picture's layer. The calendar of the page (js/office/dress/calendar.js)
// holds one row per dress and points at its art. This module does not import scenes.js: the outside's geometry reaches each hook as its `geo` argument.

import * as H from './holidays.js';
import * as S from './seasons.js';
import * as O from './outdoor.js';

/** @typedef {import('./scenes.js').DressArt} DressArt */

/** Twelve tombstones on the lawn below the road and beside the building, some in groups of two or three, never on a path. */
const TOMBSTONES = [[120, 530], [136, 534], [300, 548], [560, 520], [576, 526], [592, 520], [900, 540], [1080, 560], [1096, 556], [1004, 300], [1012, 330], [1300, 520]]
  .map(([x, y], i) => /** @type {[number, number, 'rounded' | 'cross']} */ ([x, y, i % 3 === 1 ? 'cross' : 'rounded']));

/** The crowns of the autumn trees, in the order of the trees. */
const CROWNS = /** @type {const} */ (['orange', 'red', 'ochre', 'brown', 'orange', 'red']);
/** The hedges of the autumn, in the order of the hedges. */
const AUTUMN_HEDGES = /** @type {const} */ (['olive', 'rust', 'ochre', 'olive']);

/** @type {NonNullable<DressArt['outside']>['ground']} */
const leavesOnPavements = (b, geo) => {
  O.scatter(b, 0, geo.UPPER_PAVE.y, geo.W, geo.UPPER_PAVE.h - 2, 'leaves', 0.5);
  O.scatter(b, 0, geo.LOWER_PAVE.y + 2, geo.W, geo.LOWER_PAVE.h - 2, 'leaves', 0.5);
};

/** The eight dresses, by the date's name. */
export const DRESSES = Object.freeze({
  christmas: /** @type {DressArt} */ ({
    id: 'christmas',
    outside: {
      lawn: 'snow',
      hedge: () => O.hedgeIn('snow'),
      tree: (_i, _t, nearest) => (nearest ? 'lights' : 'snow'),
      pine: () => O.pineIn('snow'),
      snowBanks: true,
      sign: () => O.signWithWreath(),
      lamp: () => O.christmasLamp(),
      // four snowmen on the lawn
      afterLamps: (b, geo) => { for (const [x, y] of [[300, 336], [700, 340], [420, 520], [1060, 520]]) { const p = geo.at(x, y); b.draw(S.snowman(), p.x, p.y); } },
    },
    room: {
      wall: () => H.christmasWallLights(0),
      window: () => H.christmasWindow(0),
      rug: () => H.christmasRug(),
      plantOverlay: () => H.frostOverlay(2),
      props: () => [{ kind: 'prop', x: 6, y: 90, buf: H.christmasTree() }, { kind: 'prop', x: 54, y: 136, buf: H.gifts() }, { kind: 'prop', x: 160, y: 140, buf: H.snowPile() }],
    },
    costumes: ['santa'],
  }),
  halloween: /** @type {DressArt} */ ({
    id: 'halloween',
    outside: {
      hedge: (b, i, at) => {
        if (i % 2 === 0) b.draw(O.hedgePumpkin(), at.x + 12, at.y + 12);
        return i % 3 === 0 ? O.hedgeIn('cobweb') : null;
      },
      tree: (i) => (i % 5 === 2 ? 'cobweb' : 'plain'),
      // the dusk grade over the whole outside (never the inside), then its pieces in their own colours
      last: (b, geo) => {
        const { BUILDING, ENTRANCE } = geo;
        const inside = (/** @type {number} */ xx, /** @type {number} */ yy) => xx >= BUILDING.x + 8 && xx < BUILDING.x + BUILDING.w - 8 && yy >= BUILDING.y && yy < BUILDING.y + BUILDING.h - 12;
        O.dusk(b, 0, 0, geo.W, geo.H, inside);
        for (const l of [...geo.OUTSIDE.upperLamps, ...geo.OUTSIDE.lowerLamps]) b.draw(O.halloweenLamp(), l.x - 5, l.y);
        for (const dy of [300, 330, 360]) {
          const y = geo.at(0, dy).y;
          b.draw(O.pathLantern(), ENTRANCE.x - 24, y);
          b.draw(O.pathLantern(), ENTRANCE.x + ENTRANCE.w + 1, y);
        }
        for (const [x, y, kind] of TOMBSTONES) { const p = geo.at(x, y); b.draw(O.tombstone(kind), p.x, p.y); }
        for (const [x, y] of [[84, 318], [226, 322], [366, 316], [628, 320], [768, 318]]) { const p = geo.at(x, y); b.draw(O.smallBat(), p.x, p.y); }
      },
    },
    room: {
      wall: () => H.halloweenWallLights(0),
      rug: () => H.halloweenRug(),
      props: () => [{ kind: 'prop', x: 10, y: 128, buf: H.pumpkin() }, { kind: 'air', x: 40, y: 96, buf: H.ghost(0) }, { kind: 'air', x: 124, y: 90, buf: H.bat(0) }],
    },
    costumes: ['witch', 'pumpkin', 'vampire'],
  }),
  carnival: /** @type {DressArt} */ ({
    id: 'carnival',
    outside: {
      ground: (b, geo) => {
        O.scatter(b, 0, geo.UPPER_PAVE.y, geo.W, geo.UPPER_PAVE.h - 2, 'confetti', 1);
        O.scatter(b, 0, geo.LOWER_PAVE.y + 2, geo.W, geo.LOWER_PAVE.h - 2, 'confetti', 1);
      },
      afterLamps: (b, geo) => {
        for (const row of [geo.OUTSIDE.upperLamps, geo.OUTSIDE.lowerLamps]) for (let i = 0; i + 1 < row.length; i++) b.draw(O.lampPairCarnival(row[i + 1].x - row[i].x + 10), row[i].x, row[i].y);
      },
    },
    room: {
      wall: () => H.pennantsWall(),
      rug: () => H.carnivalRug(),
      props: () => [{ kind: 'prop', x: 2, y: 100, buf: H.floorConfetti() }, { kind: 'air', x: 10, y: 96, buf: H.fallingConfetti(0) }, { kind: 'ceiling', x: 112, y: 84, buf: H.umbrellasCeiling() }],
    },
    costumes: ['mask', 'frevo'],
  }),
  june: /** @type {DressArt} */ ({
    id: 'june',
    outside: {
      ground: (b, geo) => { const p = geo.at(1145, 170); b.draw(H.bonfire(0), p.x, p.y); },
      patio: (b, geo) => { b.draw(O.patioLine(geo.PATIO.w - 8), geo.PATIO.x + 4, geo.PATIO.y - 30); },
    },
    room: {
      wall: () => H.flagsWall(),
      rug: () => H.juneRug(),
      props: () => [{ kind: 'prop', x: 24, y: 118, buf: H.bonfire(0) }, { kind: 'ceiling', x: 112, y: 84, buf: H.lanternsCeiling() }],
    },
    costumes: ['straw'],
  }),
  spring: /** @type {DressArt} */ ({
    id: 'spring',
    outside: { lawn: 'flowers', tree: () => 'blossoms' },
    room: {
      wall: () => S.wallTint('spring'),
      window: () => S.springWindow(0),
      rug: () => S.springRug(),
      plantOverlay: () => S.springOverlay(),
      props: () => [{ kind: 'prop', x: 16, y: 128, buf: S.wateringCan() }],
    },
    costumes: ['crown'],
  }),
  summer: /** @type {DressArt} */ ({
    id: 'summer',
    outside: {
      lawn: 'summer',
      ground: (b, geo) => { const p = geo.at(1110, 238); b.draw(O.beachTowel(), p.x, p.y); },
      afterHedges: (b, geo) => { for (const x of [100, 260, 420, 620, 860]) { const p = geo.at(x, 312); b.draw(O.sunflower(), p.x, p.y); } },
    },
    room: {
      wall: () => S.wallTint('summer'),
      window: () => S.summerWindow(),
      lightPatch: true,
      rug: () => S.summerRug(),
      plantOverlay: () => S.summerOverlay(),
      props: () => [{ kind: 'prop', x: 12, y: 112, buf: S.surfboard() }],
    },
    costumes: ['sunglasses'],
  }),
  autumn: /** @type {DressArt} */ ({
    id: 'autumn',
    outside: {
      lawn: 'leaves',
      leavesUnderTrees: true,
      ground: leavesOnPavements,
      autumnBeds: true,
      hedge: (_b, i) => O.hedgeIn(AUTUMN_HEDGES[i % 4]),
      tree: (i) => CROWNS[i % CROWNS.length],
      pine: () => O.pineIn('olive'),
    },
    room: {
      wall: () => S.wallTint('autumn'),
      window: () => S.autumnWindow(0),
      rug: () => S.autumnRug(),
      plantOverlay: () => S.autumnOverlay(),
      props: () => [{ kind: 'prop', x: 10, y: 136, buf: S.leafDrift() }],
    },
    costumes: ['beanie'],
  }),
  winter: /** @type {DressArt} */ ({
    id: 'winter',
    outside: {
      lawn: 'snow',
      hedge: () => O.hedgeIn('snow'),
      tree: () => 'snow',
      pine: () => O.pineIn('snow'),
      snowBanks: true,
    },
    room: {
      wall: () => S.wallTint('winter'),
      window: () => S.winterWindow(0),
      rug: () => S.winterRug(),
      plantOverlay: () => S.winterOverlay(),
      props: () => [{ kind: 'prop', x: 16, y: 108, buf: S.snowman() }, { kind: 'prop', x: 160, y: 140, buf: H.snowPile() }],
      wash: S.COOL_WASH,
    },
    costumes: ['scarf'],
  }),
});
