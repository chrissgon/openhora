// @ts-check
// Ported from habblaud (the repository marmottajr/habblaud on GitHub), commit faa1a01, client/src/world/layout/core.ts. MIT License, Copyright (c) 2026 Márcio Junior. // validate: allow english-only -- the copyright holder's name
// Changes: TypeScript types moved into JSDoc, comments translated to English; only the walls, the lifts, layoutReception and layoutLounge are kept (the restroom and the cafe are not ported); ids and talk groups renamed to English (core:reception, core:break-room); the break room's arcades and shelves are a kitchen counter (the break room holds the coffee; open decision 6)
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

// The core of the building (columns 0 and 1): the Reception with its lifts and the break room. The Archive and the control room are in rooms.js.
import { COL_W, NORTH_Y, ROOM_H, SOUTH_Y, TILE } from "./constants.js";
import { AreaBuilder, SEATED_SORT_BIAS } from "./builder.js";
/** @typedef {import("../art/api.js").WallStyle} WallStyle */
/** @typedef {import("./types.js").AreaLayout} AreaLayout */

export const RECEPTION_ID = "core:reception";
export const LOUNGE_ID = "core:break-room";

/** The core's walls: light, neutral (cool) tones, with a different finish for each room. */
export const CORE_WALLS = {
  reception: /** @type {WallStyle} */ ({ base: "#e9e5dc", trim: "#a88e6c", pattern: "wood_panel" }),
  restroom: /** @type {WallStyle} */ ({ base: "#dce8ee", trim: "#8fb0c0", pattern: "tiles" }),
  cafe: /** @type {WallStyle} */ ({ base: "#eef0ee", trim: "#9aa6ad", pattern: "plain" }),
  cafeSplash: /** @type {WallStyle} */ ({ base: "#d9dcdf", trim: "#8d969e", pattern: "marble" }),
  lounge: /** @type {WallStyle} */ ({ base: "#e6e2ea", trim: "#8f8aa3", pattern: "plain" }),
  glass: /** @type {WallStyle} */ ({ base: "#cfe6f0", trim: "#9fb9c6", pattern: "glass" }),
};

/** The centres (local tiles) of the two lifts on the Reception's north face. */
export const ELEVATOR_CX = Object.freeze([3, 6.5]);

/** @returns {AreaLayout} */
export function layoutReception() {
  const b = new AreaBuilder(RECEPTION_ID, "reception", { x: 0, y: NORTH_Y, w: COL_W, h: ROOM_H });
  const wall = CORE_WALLS.reception;
  b.floor("marble", 0, 0, 16, 12, 101);
  b.rug(1.5, 2.2, 6.5, 2.6, "#3d5a80", 102);
  b.rug(8.6, 6.4, 5.2, 3.2, "#b65f3a", 103);
  b.face(0.5, 15, wall);
  b.cap(0, 0, 0.5, 12, wall);
  b.cap(15.5, 0, 0.5, 12, wall);

  // the lifts (it is how everyone arrives and leaves)
  ELEVATOR_CX.forEach((cx, i) => {
    b.wall("elevator", cx, undefined, { order: 0.2 + i * 0.1 });
    const lx = Math.floor(cx - 0.5);
    b.spot("elevator", lx, 2, "up", { x: b.px(cx), y: b.py(2) + 2, group: `elevator:${i}` });
  });
  b.wall("sign", 11, undefined, { order: 0.9 });
  b.wall("clock", 8.15, undefined, { order: 0.7 });
  b.wall("painting", 14.25, undefined, { order: 0.6 });

  b.furn("plant_tall", 1, 2, "monstera", { order: 0.2 });
  b.furn("plant_tall", 14, 4, "ficus", { order: 0.21 });
  b.furn("reception_desk", 9, 5, undefined, { order: 0.4 });
  b.furn("plant_small", 12, 5, "flower", { order: 0.45 });
  b.furn("filing_cabinet", 8, 5, undefined, { order: 0.42 });
  // a waiting corner with armchairs
  b.seat("armchair", "armchair", 9, 8, "right", "right", { order: 0.6 });
  b.furn("coffee_table", 10, 8, undefined, { order: 0.58 });
  b.seat("armchair", "armchair", 12, 8, "left", "left", { order: 0.61 });
  b.furn("plant_tall", 14, 9, "palm", { order: 0.22 });

  // a waiting bench (facing down)
  const bench = b.furn("bench", 2, 7, undefined, { order: 0.5 });
  for (let i = 0; i < 2; i++) b.seat("bench", "bench", 2 + i, 7, "down", undefined, { noFurniture: true, furnitureId: bench });
  b.furn("plant_small", 4, 7, "fern", { order: 0.52 });
  b.furn("water_cooler", 1, 7, undefined, { order: 0.53 });
  b.spot("water", 1, 8, "up", { dy: -3 });

  // open to the corridor: glass partitions at the ends
  for (const lx of [1, 2, 3, 12, 13, 14]) b.furn("glass_partition", lx, 11, "h", { order: 0.15 });
  b.walk(1, 2, 14, 10);
  b.spot("talk", 6, 9, "right", { group: "talk:reception", dx: -1 });
  b.spot("talk", 7, 9, "left", { group: "talk:reception", dx: 1 });

  const a = b.build();
  a.shade = undefined;
  return a;
}

/** @returns {AreaLayout} */
export function layoutLounge() {
  const b = new AreaBuilder(LOUNGE_ID, "lounge", { x: COL_W, y: SOUTH_Y, w: COL_W, h: ROOM_H });
  const wall = CORE_WALLS.lounge;
  b.floor("wood", 0, 0, 16, 12, 401);
  b.rug(1.5, 3.2, 7, 5.2, "#4f8a5b", 402);
  b.rug(9.2, 4.6, 5.6, 4.4, "#d7c8a8", 403);
  // a wall with a TV to the west; glass to the east; a wide passage in the middle
  b.face(0.5, 6.5, wall);
  b.face(10, 5.5, CORE_WALLS.glass);
  b.south(0.5, 15, 11, { ...wall, exterior: true });
  b.cap(0, 0, 0.5, 12, wall);
  b.cap(15.5, 0, 0.5, 12, wall);
  b.walk(1, 2, 14, 9);
  b.walk(7, 0, 3, 2);
  b.area.door = { x: COL_W + 7, y: SOUTH_Y, w: 3, h: 2 };

  b.wall("tv", 4.5, undefined, { order: 0.4 });
  b.wall("painting", 1.75, undefined, { order: 0.5 });

  // a sofa with its back to the camera, facing the TV
  const sofa = b.furn("sofa", 3, 6, "up", { order: 0.5 });
  for (let i = 0; i < 3; i++) b.seat("sofa", "sofa", 3 + i, 6, "up", "up", { noFurniture: true, furnitureId: sofa });
  b.furn("coffee_table", 3, 4, undefined, { dx: TILE / 2, order: 0.45 });
  b.block(5, 4, 1, 1);
  b.seat("armchair", "armchair", 2, 4, "right", "right", { order: 0.55 });
  b.seat("armchair", "armchair", 6, 4, "left", "left", { order: 0.56 });

  // ping-pong (the players at the west and east ends)
  b.furn("pingpong_table", 10, 6, undefined, { order: 0.4 });
  const ppY = b.py(7) + 5;
  const ppSort = b.py(8) + SEATED_SORT_BIAS;
  b.spot("pingpong", 9, 7, "right", { x: b.px(10) - 8, y: ppY, group: "pingpong", sortY: ppSort });
  b.spot("pingpong", 13, 7, "left", { x: b.px(13) + 8, y: ppY, group: "pingpong", sortY: ppSort });

  // the kitchen counter (the arcades and shelves are not here: the break room holds the coffee; open decision 6)
  b.furn("fridge", 10, 2, undefined, { order: 0.3 });
  b.spot("fridge", 10, 3, "up", { dy: -3 });
  b.furn("counter_sink", 11, 2, undefined, { order: 0.31 });
  b.spot("sink", 11, 3, "up", { dy: -3 });
  for (const lx of [12, 13]) {
    const m = b.furn("coffee_machine", lx, 2, undefined, { order: 0.32 });
    b.spot("coffee", lx, 3, "up", { dy: -3, furnitureId: m });
  }
  b.furn("counter", 14, 2, "plain", { order: 0.34 });
  // a low plant under the picture (a tall one would cover the painting)
  b.furn("plant_small", 1, 2, "fern", { order: 0.2 });
  b.furn("plant_tall", 6, 2, "palm", { order: 0.21 });
  b.furn("printer", 1, 10, undefined, { order: 0.3 });
  b.furn("floor_lamp", 1, 7, undefined, { order: 0.32 });
  b.furn("plant_tall", 14, 10, "monstera", { order: 0.22 });

  // beanbags
  ["red", "blue", "yellow"].forEach((c, i) => {
    b.seat("beanbag", "beanbag", 6 + i * 2, 9, "down", c, { order: 0.6 + i * 0.02 });
  });
  b.spot("talk", 11, 9, "right", { group: "talk:lounge", dx: -1 });
  b.spot("talk", 12, 9, "left", { group: "talk:lounge", dx: 1 });
  // the ping-pong fans: behind the table, facing the camera
  b.spot("watch", 10, 5, "down", { group: "watch:pingpong", dx: 2 });
  b.spot("watch", 12, 5, "down", { group: "watch:pingpong", dx: -2 });
  return b.build();
}
