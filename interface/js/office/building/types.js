// @ts-check
// Ported from habblaud (the repository marmottajr/habblaud on GitHub), commit faa1a01, client/src/world/layout/types.ts. MIT License, Copyright (c) 2026 Márcio Junior. // validate: allow english-only -- the copyright holder's name
// Changes: TypeScript types moved into JSDoc, comments translated to English; AreaKind gains "archive" and "control"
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

// The types of the office's layout. The layout modules are PURE (no DOM): they make descriptions that the renderer turns into pixels and that
// the simulation uses for paths and points of interest.

/** @typedef {import("../art/api.js").Dir} Dir */
/** @typedef {import("../art/api.js").FloorKind} FloorKind */
/** @typedef {import("../art/api.js").FurnitureKind} FurnitureKind */
/** @typedef {import("../art/api.js").WallStyle} WallStyle */

/** @typedef {"reception" | "restroom" | "cafe" | "lounge" | "room" | "corridor" | "archive" | "control"} AreaKind */

/**
 * A rectangle in tiles (absolute world coordinates).
 * @typedef {object} TileRect
 * @property {number} x
 * @property {number} y
 * @property {number} w
 * @property {number} h
 */

/**
 * A piece of floor furniture, placed.
 * @typedef {object} FurniturePlacement
 * @property {string} id
 * @property {FurnitureKind} kind
 * @property {string} [variant]
 * @property {number} tx Top left corner of the footprint, in absolute tiles.
 * @property {number} ty
 * @property {number} [dx] Offset of the drawing in px (for example a chair centred on a 2-tile desk). It does not change the footprint.
 * @property {number} [dy]
 * @property {number} order Relative order in the build animation (0..1).
 * @property {string} [seat] For desks: the index of the seat (the screen follows the activity of whoever sits there).
 */

/**
 * A wall-mounted item. `cx` = centre in world px; `baseY` = the baseboard line in px.
 * @typedef {object} WallItemPlacement
 * @property {string} id
 * @property {FurnitureKind} kind
 * @property {string} [variant]
 * @property {number} cx
 * @property {number} baseY
 * @property {"face" | "south"} on "face" = the north wall's face; "south" = on the low wall of the south wall.
 * @property {number} order
 */

/**
 * @typedef {object} Doorway
 * @property {number} x
 * @property {number} w
 */

/**
 * A stretch of wall in world px.
 * @typedef {{ kind: "face", x: number, y: number, w: number, style: WallStyle, doorways?: Doorway[] }
 *   | { kind: "south", x: number, y: number, w: number, style: WallStyle, doorways?: Doorway[] }
 *   | { kind: "cap", x: number, y: number, w: number, h: number, style: WallStyle }} WallSegment
 */

/**
 * @typedef {object} FloorPatch
 * @property {FloorKind} kind
 * @property {number} x World px.
 * @property {number} y
 * @property {number} w
 * @property {number} h
 * @property {number} seed
 * @property {string} [tint]
 * @property {string} [tint2]
 */

/**
 * @typedef {object} RugPatch
 * @property {number} x
 * @property {number} y
 * @property {number} w
 * @property {number} h
 * @property {string} color
 * @property {number} seed
 */

/**
 * The kinds of point of interest.
 * - desk: a work place (desk + chair); stool: the meeting table's stool; nook: an armchair or a beanbag in a project room (an extra work place, with a laptop);
 * - stand: a standing point inside the room (work with no desk); switch: a light switch; watch: the standing point of the fans (watching a game).
 * @typedef {"desk" | "stool" | "nook" | "stand" | "switch" | "whiteboard" | "coffee" | "water" | "snack" | "fridge" | "cafe_seat" | "sofa" | "armchair"
 *   | "beanbag" | "bench" | "pingpong" | "arcade" | "shelf" | "window" | "stall" | "sink" | "elevator" | "talk" | "watch"} SpotKind
 */

/**
 * A point of interest. The figure walks to the approach tile (tx, ty), which is walkable, and then "snaps" to the final position (x, y) in px, facing `dir`.
 * @typedef {object} SpotDef
 * @property {string} id
 * @property {SpotKind} kind
 * @property {string} areaId
 * @property {number} tx
 * @property {number} ty
 * @property {number} x
 * @property {number} y
 * @property {Dir} dir
 * @property {boolean} [seated]
 * @property {string} [furnitureId] The associated furniture (chair, machine, stall).
 * @property {number} [sortY] The depth to use when occupied (seats: just after the furniture).
 * @property {string} [group] Spots in pairs (ping-pong, talk) share the group.
 * @property {string} [deskId] The desk whose screen follows whoever sits here.
 * @property {number} [rank] Order of preference (desks).
 * @property {"S" | "N"} [side] Side of the island: "S" = back to the camera (screen visible), "N" = facing it.
 */

/**
 * @typedef {object} AreaLayout
 * @property {string} id
 * @property {AreaKind} kind
 * @property {TileRect} rect The area's rectangle in absolute tiles.
 * @property {FloorPatch[]} floors
 * @property {RugPatch[]} rugs
 * @property {WallSegment[]} walls
 * @property {WallItemPlacement[]} wallItems
 * @property {FurniturePlacement[]} furniture
 * @property {SpotDef[]} spots
 * @property {TileRect[]} walkable Walkable tiles (absolute), besides those blocked by furniture.
 * @property {TileRect[]} [blocked] Explicitly blocked tiles (partitions drawn as floor, and so on).
 * @property {TileRect} [door] The door's tiles (absolute).
 * @property {"north" | "south"} [side] For project rooms: the side of the corridor it is on.
 * @property {string} [floorTint] A tone (hex) laid lightly over the floor, so that each room has an identity of its own.
 * @property {{ x: number, y: number, w: number, h: number }} [shade] The rectangle (px) darkened when the light is off.
 * @property {string} [signId] The id of the wall item that is the name sign.
 */

/**
 * An outdoor decoration (a tree, a bush, a lamp post...) drawn by the world itself.
 * @typedef {object} ExteriorProp
 * @property {"tree" | "pine" | "bush" | "flowers" | "lamp" | "bench" | "rock" | "hedge" | "parasol" | "totem" | "paving"} kind
 * @property {number} x World px: the bottom centre point (the base).
 * @property {number} y
 * @property {number} seed
 * @property {number} [slot] The slot it belongs to (it goes away when a room is there).
 * @property {number} [whenRoom] The opposite: it appears only when there IS a room in this slot (for example the hedge that closes the garden path).
 */

export {};
