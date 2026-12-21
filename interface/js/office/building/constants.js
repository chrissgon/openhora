// @ts-check
// Ported from habblaud (the repository marmottajr/habblaud on GitHub), commit faa1a01, client/src/world/constants.ts. MIT License, Copyright (c) 2026 Márcio Junior. // validate: allow english-only -- the copyright holder's name
// Changes: TypeScript types moved into JSDoc, comments translated to English; only the building's dimensions, the door and foot constants and the walking and running speeds are kept (not the zoom, the build or the dismantle times, or the margins of the outside); the walking and running speeds are kept: the walking speed is decision 12 of 2026-12-21 and the run speed is decision D4 of WP-IDLE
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

// The building's dimensions and the walking speed. Everything is in tiles (TILE px) unless said otherwise.
import { TILE } from "../art/api.js";

export { TILE };

/** Width of a column of the building (one room to the north and one to the south). */
export const COL_W = 16;
/** Height of a room: 2 rows of the north wall's face, 9 of floor and 1 of the south wall. */
export const ROOM_H = 12;
/** Height of the corridor that cuts the building from east to west. */
export const CORRIDOR_H = 5;
/** Columns of the core (the Reception and the Archive; the control room and the break room). */
export const CORE_COLS = 2;

export const NORTH_Y = 0;
export const CORRIDOR_Y = ROOM_H;
export const SOUTH_Y = ROOM_H + CORRIDOR_H;
export const BUILDING_H = ROOM_H * 2 + CORRIDOR_H;

/** First column (local) of the rooms' 2-tile door. */
export const DOOR_X = 7;
export const DOOR_W = 2;

/** Speed of a walking figure, in world px per second (decision 12 of 2026-12-21: 3.2 tiles a second, Habblaud's). */
export const WALK_SPEED = 3.2 * TILE;

/** Speed of a running figure, in world px per second: 6 tiles a second, Habblaud's (decision D4 of WP-IDLE: the way back to the desk past 12 tiles). */
export const RUN_SPEED = 6 * TILE;

/** Offset of the feet inside the tile a figure stands on. */
export const FOOT_DX = TILE / 2;
export const FOOT_DY = 11;
