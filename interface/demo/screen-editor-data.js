// @ts-check
// The fictional data of SCREEN-23's demo: the catalog of 19 pieces (the board shows its count and its first row: Desk, Office chair, Bookshelf and Filing
// cabinet), the Engineering room of Northwind site as its Room section shows it, and where the camera puts that room's box and its floor's tile grid on the
// 1440 x 900 board. The pieces' exported art is not in the repository: a piece's art slot stays empty, and the Owl pieces are not exported yet. Every name
// here is made up.

/** @typedef {import("../js/blocks/editor-tab.js").EditorModel} EditorModel */
/** @typedef {import("../js/blocks/editor-marks.js").MarksModel} MarksModel */
/** @typedef {import("../js/blocks/editor-model.js").Piece} Piece */
/** @typedef {import("../js/blocks/editor-room.js").RoomModel} RoomModel */

/** @type {readonly Piece[]} */
export const PIECES = Object.freeze([
  { id: "desk", name: "Desk", category: "Desks and seats", w: 2, h: 1 },
  { id: "office-chair", name: "Office chair", category: "Desks and seats", w: 1, h: 1 },
  { id: "bookshelf", name: "Bookshelf", category: "Storage", w: 2, h: 1 },
  { id: "filing-cabinet", name: "Filing cabinet", category: "Storage", w: 1, h: 1 },
  { id: "armchair", name: "Armchair", category: "Desks and seats", w: 1, h: 1 },
  { id: "standing-desk", name: "Standing desk", category: "Desks and seats", w: 2, h: 1 },
  { id: "meeting-table", name: "Meeting table", category: "Desks and seats", w: 3, h: 2 },
  { id: "locker", name: "Locker", category: "Storage", w: 1, h: 1 },
  { id: "plant", name: "Plant", category: "Plants", w: 1, h: 1 },
  { id: "tall-plant", name: "Tall plant", category: "Plants", w: 1, h: 1 },
  { id: "cactus", name: "Cactus", category: "Plants", w: 1, h: 1 },
  { id: "window", name: "Window", category: "Wall", w: 1, h: 1 },
  { id: "whiteboard", name: "Whiteboard", category: "Wall", w: 2, h: 1 },
  { id: "wall-clock", name: "Wall clock", category: "Wall", w: 1, h: 1 },
  { id: "sofa", name: "Sofa", category: "Break room", w: 3, h: 1 },
  { id: "fridge", name: "Fridge", category: "Break room", w: 1, h: 1 },
  { id: "coffee-machine", name: "Coffee machine", category: "Break room", w: 1, h: 1 },
  { id: "owl-clock", name: "Owl clock", category: "Owl", w: 1, h: 1, exported: false },
  { id: "owl-poster", name: "Owl poster", category: "Owl", w: 1, h: 1, exported: false },
]);

/** The Engineering room as the board's Room section shows it: marble floor, its colours, 16 by 12 tiles, in slot 4. */
/** @type {RoomModel} */
export const ROOM = Object.freeze({
  name: "Engineering", floorKind: "Marble", floorColour: "#C9D1DC", paint: false, wallColour: "#EEF1F4", width: 16, depth: 12, slot: "4",
  slots: [{ value: "4", label: "Slot 4 (Engineering)" }, { value: "5", label: "Slot 5, free" }, { value: "6", label: "Slot 6, free" }],
});

/** The bookshelf of Engineering, the piece a state selects. */
export const BOOKSHELF = Object.freeze({ name: "Bookshelf", room: "Engineering", w: 2, h: 1, col: 12, row: 0, facing: /** @type {const} */ ("down"), colour: "#B9895A" });

/** The Edit tab as the board opens it: nothing changed, nothing selected, every piece of the catalog, the room's section. */
/** @type {EditorModel} */
export const CLEAN = Object.freeze(/** @type {EditorModel} */ ({
  phase: "clean", undo: 0, redo: 0, notice: null, selected: { mode: "none" },
  catalog: { pieces: PIECES, query: "", category: "All categories", placingId: null }, room: ROOM,
}));

/** The room's box on the board, where the camera put Engineering (512 x 384 px at 622, 248), and its floor's grid: 14 by 9 tiles of 32 px from (32, 64). */
/** @type {MarksModel} */
export const MARKS = Object.freeze({ box: { x: 622, y: 248, w: 512, h: 384 }, grid: { x: 32, y: 64, cols: 14, rows: 9, tile: 32 } });
