// @ts-check
// Ported from habblaud (the repository marmottajr/habblaud on GitHub), commit faa1a01, client/src/world/layout/corridor.ts. MIT License, Copyright (c) 2026 Márcio Junior. // validate: allow english-only -- the copyright holder's name
// Changes: TypeScript types moved into JSDoc, comments translated to English; ids and talk groups renamed to English (core:corridor, talk:corridor)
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

// The corridor that crosses the building from west to east, with water coolers, benches and plants.
import { COL_W, CORE_COLS, CORRIDOR_H, CORRIDOR_Y } from "./constants.js";
import { AreaBuilder } from "./builder.js";
/** @typedef {import("./types.js").AreaLayout} AreaLayout */

export const CORRIDOR_ID = "core:corridor";

const TALL = Object.freeze(["ficus", "palm", "monstera", "bonsai"]);
const SMALL = Object.freeze(["fern", "succulent", "flower"]);
/** The runner rug: one colour family (a discreet blue-grey), with a slight variation of tone. */
const RUNNERS = Object.freeze(["#8b9bb0", "#8597ab", "#909fb3"]);

/**
 * @param {number} cols
 * @returns {AreaLayout}
 */
export function layoutCorridor(cols) {
  const w = cols * COL_W;
  const b = new AreaBuilder(CORRIDOR_ID, "corridor", { x: 0, y: CORRIDOR_Y, w, h: CORRIDOR_H });
  b.floor("concrete", 0, 0, w, CORRIDOR_H, 501);
  // glass fronts at the ends of the corridor (the main entrance is to the west)
  for (let ly = 0; ly < CORRIDOR_H; ly++) {
    b.furn("glass_partition", 0, ly, ly === 0 || ly === CORRIDOR_H - 1 ? "end" : "v", { order: 0.1 });
    b.furn("glass_partition", w - 1, ly, ly === 0 || ly === CORRIDOR_H - 1 ? "end" : "v", { order: 0.1 });
  }
  b.walk(1, 0, w - 2, CORRIDOR_H);

  for (let c = 0; c < cols; c++) {
    const x = c * COL_W;
    const last = c === cols - 1;
    if (c === 0) {
      b.furn("plant_tall", x + 2, 4, "palm", { order: 0.5 });
      b.furn("plant_small", x + 13, 4, "flower", { order: 0.5 });
    } else if (c === 1) {
      const bench = b.furn("bench", x + 2, 0, undefined, { order: 0.5 });
      for (let i = 0; i < 2; i++) b.seat("bench", "bench", x + 2 + i, 0, "down", undefined, { noFurniture: true, furnitureId: bench });
      b.furn("plant_tall", x + 13, 0, "monstera", { order: 0.5 });
    } else {
      // the project columns alternate: a water cooler (even) and a waiting bench (odd)
      const k = c - CORE_COLS;
      if (k % 2 === 0) {
        b.furn("water_cooler", x + 3, 0, undefined, { order: 0.5 });
        b.spot("water", x + 3, 1, "up", { dy: -3 });
        b.furn("plant_small", x + 4, 0, SMALL[k % SMALL.length], { order: 0.5 });
      } else {
        const bench = b.furn("bench", x + 11, 0, undefined, { order: 0.5 });
        for (let i = 0; i < 2; i++) b.seat("bench", "bench", x + 11 + i, 0, "down", undefined, { noFurniture: true, furnitureId: bench });
        b.furn("plant_tall", x + 13, 0, TALL[k % TALL.length], { order: 0.5 });
      }
      if (k % 2 === 1) b.furn("plant_small", x + 12, 4, SMALL[(k + 1) % SMALL.length], { order: 0.5 });
    }
    // a tall plant where the rooms' walls meet (every other column)
    if (!last && c % 2 === 1) b.furn("plant_tall", x + 15, 4, TALL[(c + 1) % TALL.length], { order: 0.5 });
    // a narrow runner rug (one stretch per column), centred in the corridor
    b.rug(x + 2, 1.95, COL_W - 4, 1.1, RUNNERS[c % RUNNERS.length], 502 + c);
    // talking points in the middle of the corridor
    b.spot("talk", x + 5, 2, "right", { group: `talk:corridor:${c}`, dx: -1 });
    b.spot("talk", x + 6, 2, "left", { group: `talk:corridor:${c}`, dx: 1 });
  }
  return b.build();
}
