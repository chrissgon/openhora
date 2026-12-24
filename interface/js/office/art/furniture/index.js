// @ts-check
// Ported from habblaud (the repository marmottajr/habblaud on GitHub), commit faa1a01, client/src/art/furniture/index.ts. MIT License, Copyright (c) 2026 Márcio Junior. // validate: allow english-only -- the copyright holder's name
// Changes: TypeScript types moved into JSDoc, comments translated to English.
//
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

// Dispatch of the furniture by kind (pure). Each combination (kind, variant, state, variation) is generated once
// and cached by the caller (the source's art/index.ts did this with canvases).
import { FURNITURE } from '../api.js';
/** @typedef {import('../api.js').FurnitureKind} FurnitureKind */
import { trim } from '../core/sprite.js';
/** @typedef {import('../core/sprite.js').BufFurniture} BufFurniture */
import * as C from './common.js';
import * as O from './office.js';
import * as W from './wall.js';

/**
 * How many variations of detail (seed) each kind has; the others ignore the seed.
 * @type {Partial<Record<FurnitureKind, number>>}
 */
export const SEED_VARIATIONS = {
  desk: 6,
  desk_back: 4,
  bookshelf: 4,
  binder_shelf: 4,
  meeting_table: 2,
  shelf_wall: 3,
  painting: 2,
  coffee_table: 2,
  plant_small: 3,
  plant_tall: 3,
};

/**
 * Normalizes the variant and the state to valid values of the catalogue.
 * @param {string} [variant]
 * @param {number} [state]
 * @param {number} [seed]
 * @returns {{ variant: string | undefined; state: number; vseed: number }}
 */
export function normalizeFurniture(/** @type {FurnitureKind} */ kind, variant, state, seed) {
  const def = FURNITURE[kind];
  const v = def.variants ? (variant && def.variants.includes(variant) ? variant : def.variants[0]) : undefined;
  const states = def.states ?? 1;
  const st = Math.max(0, Math.min(states - 1, Math.floor(state ?? 0)));
  const n = SEED_VARIATIONS[kind] ?? 1;
  const vseed = n > 1 ? (((Math.floor(seed ?? 0) % n) + n) % n) : 0;
  return { variant: v, state: st, vseed };
}

/**
 * @returns {BufFurniture}
 */
function build(/** @type {FurnitureKind} */ kind, /** @type {string | undefined} */ variant, /** @type {number} */ state, /** @type {number} */ seed) {
  switch (kind) {
    case 'desk':
      return O.desk(variant, seed);
    case 'desk_back':
      return O.deskBack(variant, seed);
    case 'office_chair':
      return O.officeChair(variant);
    case 'office_chair_front':
      return O.officeChairFront(variant);
    case 'bookshelf':
      return O.bookshelf(seed);
    case 'filing_cabinet':
      return O.filingCabinet();
    case 'printer':
      return O.printer();
    case 'trash_bin':
      return O.trashBin();
    case 'plant_small':
      return O.plantSmall(variant, seed);
    case 'plant_tall':
      return O.plantTall(variant, seed);
    case 'glass_partition':
      return O.glassPartition(variant);
    case 'binder_shelf':
      return O.binderShelf(seed);
    case 'meeting_table':
      return O.meetingTable(seed);
    case 'stool':
      return O.stool();
    case 'floor_lamp':
      return O.floorLamp();
    case 'water_cooler':
      return O.waterCooler();
    case 'whiteboard':
      return W.whiteboard();
    case 'window':
      return W.windowItem();
    case 'clock':
      return W.clock();
    case 'poster':
      return W.poster(variant);
    case 'painting':
      return W.painting(seed);
    case 'tv':
      return W.tv();
    case 'light_switch':
      return W.lightSwitch(variant);
    case 'elevator':
      return W.elevator(state);
    case 'door_frame':
      return W.doorFrame();
    case 'sign':
      return W.sign();
    case 'mirror':
      return W.mirror();
    case 'shelf_wall':
      return W.shelfWall(seed);
    case 'counter':
      return C.counter(variant);
    case 'counter_sink':
      return C.counterSink();
    case 'coffee_machine':
      return C.coffeeMachine(state);
    case 'microwave':
      return C.microwave();
    case 'fridge':
      return C.fridge();
    case 'vending_machine':
      return C.vendingMachine();
    case 'cafe_table':
      return C.cafeTable();
    case 'cafe_chair':
      return C.cafeChair(variant);
    case 'sofa':
      return C.sofa(variant);
    case 'armchair':
      return C.armchair(variant);
    case 'coffee_table':
      return C.coffeeTable(seed);
    case 'pingpong_table':
      return C.pingpongTable();
    case 'beanbag':
      return C.beanbag(variant);
    case 'arcade':
      return C.arcade();
    case 'toilet_stall':
      return C.toiletStall(state);
    case 'sink':
      return C.sink();
    case 'reception_desk':
      return C.receptionDesk(seed);
    case 'bench':
      return C.bench();
  }
}

/**
 * Generates the sprites (as buffers) of a piece of furniture, trimmed to the content.
 * @param {string} [variant]
 * @param {number} [state]
 * @param {number} [seed]
 * @returns {BufFurniture}
 */
export function renderFurniture(/** @type {FurnitureKind} */ kind, variant, state, seed) {
  const n = normalizeFurniture(kind, variant, state, seed);
  const f = build(kind, n.variant, n.state, n.vseed);
  return { base: trim(f.base), front: f.front ? trim(f.front) : undefined };
}
