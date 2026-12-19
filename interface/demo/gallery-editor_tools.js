// The gallery's section of UB-14, the editor tools: every state the three boards draw (the parts, the room on its own, the notices, the marks, the
// dialog, the editor in place on a computer at 900 px, and the phone), built once as a function and drawn for the dark column and again for the light
// one. Its data is fictional and lives here. The building's exported art and the pieces' art are not in the repository: the room is a ground stand-in
// with the interface marks over it, and a piece's art slot stays empty.

import { h } from "../js/dom.js";
import { createEditorTab, editorDim } from "../js/blocks/editor-tab.js";
import { createEditorHead } from "../js/blocks/editor-head.js";
import { createEditorBar } from "../js/blocks/editor-bar.js";
import { createEditorCatalog, pieceButton } from "../js/blocks/editor-catalog.js";
import { createEditorSelected } from "../js/blocks/editor-selected.js";
import { createEditorRoom } from "../js/blocks/editor-room.js";
import { createEditorNotice } from "../js/blocks/editor-notice.js";
import { createDiscardDialog } from "../js/blocks/editor-dialog.js";
import { createEditorMarks } from "../js/blocks/editor-marks.js";
import { createWorldControls } from "../js/blocks/world-controls.js";
import { createInboxButton } from "../js/blocks/inbox-button.js";

// --- the fictional data ---------------------------------------------------------------------------------------------------------

export const EDITOR_DATA = {
  pieces: [
    { id: "desk", name: "Desk", category: "Desks and seats", w: 2, h: 1 },
    { id: "office-chair", name: "Office chair", category: "Desks and seats", w: 1, h: 1 },
    { id: "bookshelf", name: "Bookshelf", category: "Storage", w: 2, h: 1 },
    { id: "filing-cabinet", name: "Filing cabinet", category: "Storage", w: 1, h: 1 },
    { id: "armchair", name: "Armchair", category: "Desks and seats", w: 1, h: 1 },
    { id: "sofa", name: "Sofa", category: "Break room", w: 3, h: 1 },
    { id: "fridge", name: "Fridge", category: "Break room", w: 1, h: 1 },
    { id: "window", name: "Window", category: "Wall", w: 1, h: 1 },
    { id: "plant", name: "Plant", category: "Plants", w: 1, h: 1 },
    { id: "owl-clock", name: "Owl clock", category: "Owl", w: 1, h: 1, exported: false },
    { id: "owl-poster", name: "Owl poster", category: "Owl", w: 1, h: 1, exported: false },
    { id: "owl-board", name: "Employee-of-the-month board", category: "Owl", w: 2, h: 1, exported: false },
  ],
  room: {
    name: "Engineering", floorKind: "Marble", floorColour: "#C9D1DC", paint: false, wallColour: "#EEF1F4", width: 16, depth: 12, slot: "4",
    slots: [{ value: "4", label: "Slot 4 (Engineering)" }, { value: "5", label: "Slot 5, free" }, { value: "6", label: "Slot 6, free" }],
  },
  bookshelf: { name: "Bookshelf", room: "Engineering", w: 2, h: 1, col: 13, row: 2, facing: "down", colour: "#B9895A" },
  reception: { name: "Reception desk", room: "Engineering", w: 3, h: 1, col: 2, row: 4, facing: "down", colour: "#B9895A", functional: true },
  armchair: { name: "Armchair", room: "Engineering", w: 1, h: 1, col: 6, row: 8, facing: "left", colour: "#5B7FBD", facingArt: [null, null, null, null] },
  desk: { name: "Desk", room: "Engineering", w: 2, h: 1, col: 2, row: 8, facing: "down", colour: "#B9895A" },
  command: "accept-config",
  problem: "two items stand on one tile in Engineering",
};

// The room's geometry at 2x, as the boards draw it: the room's box is 512 x 384 px, its floor starts 32 px in and 64 px down, 14 by 9 tiles of 32 px.
const GRID = { x: 32, y: 64, cols: 14, rows: 9, tile: 32 };
const ROOM_BOX = { w: 512, h: 384 };

const none = () => {};
const HANDLERS = {
  onLeave: none, onAskDiscard: none, onTab: none, onUndo: none, onRedo: none, onSave: none, onLoad: none, onCopy: none, onStopPlacing: none, onMove: none,
  onRotate: none, onColour: none, onRemove: none, onPlace: none, onSearch: none, onCategory: none, onPick: none, onFloorKind: none, onFloorColour: none,
  onPaint: none, onWallColour: none, onSize: none, onSlot: none,
};

// --- the cells -------------------------------------------------------------------------------------------------------------------

function cell(state, caption, ...content) {
  return h("figure", { class: "wb-gal-cell", "data-state": `ub-14/${state}` }, h("div", { class: "wb-blk" }, ...content), h("figcaption", { text: caption }));
}

// A part drawn alone in the list's card, as the boards draw each part.
function card(...content) {
  return h("section", { class: "pui-card wb-blk-ed-list" }, ...content);
}

function sec(...content) {
  return h("div", { class: "wb-blk-ed-sec" }, ...content);
}

function focus(node) {
  node.classList.add("is-focus");
  return node;
}

function bar(model) {
  const b = createEditorBar({ onUndo: none, onRedo: none, onCancel: none, onSave: none });
  b.set(model);
  return b;
}

function catalog(model = {}) {
  const c = createEditorCatalog({ onSearch: none, onCategory: none, onPick: none });
  c.set({ pieces: EDITOR_DATA.pieces, query: "", category: "All categories", placingId: null, ...model });
  return c;
}

function item(id, pressed = false) {
  const piece = EDITOR_DATA.pieces.find((p) => p.id === id);
  const b = pieceButton(piece, none);
  b.set({ pressed });
  return b.el;
}

function itemBox(node) {
  return h("div", { class: "wb-gal-ed-item" }, node);
}

function selected(model) {
  const s = createEditorSelected({ onMove: none, onRotate: none, onColour: none, onRemove: none, onPlace: none });
  s.set(model);
  return s.el;
}

function room(changes = {}) {
  const r = createEditorRoom({ onFloorKind: none, onFloorColour: none, onPaint: none, onWallColour: none, onSize: none, onSlot: none });
  r.set({ ...EDITOR_DATA.room, ...changes });
  return r.el;
}

function notice(model) {
  const n = createEditorNotice({ onLoad: none, onCopy: none });
  n.set(model);
  return n.el;
}

// The marks over the room's box at (x, y) of their host.
function marks(x, y, extra = {}) {
  const m = createEditorMarks();
  m.set({ box: { x, y, ...ROOM_BOX }, grid: GRID, ...extra });
  return m.el;
}

// The stand-in of the room's art at (x, y): the floor as a plain ground, and the tiles a state paints.
function roomArt(x, y, painted = []) {
  const art = h("div", { class: "wb-gal-ed-art" }, h("span", { class: "wb-gal-ed-floor" }));
  art.style.setProperty("--wb-gal-x", `${x}px`);
  art.style.setProperty("--wb-gal-y", `${y}px`);
  for (const [col, row] of painted) {
    const tile = h("span", { class: "wb-gal-ed-paint" });
    tile.style.setProperty("--wb-gal-x", `${GRID.x + col * GRID.tile}px`);
    tile.style.setProperty("--wb-gal-y", `${GRID.y + row * GRID.tile}px`);
    art.append(tile);
  }
  return art;
}

// The marks of each state of the room, in tiles of the floor; `ring` is the box of the brackets round the selected piece, in px of the room's box.
const PAINTED = [[2, 0], [2, 1], [3, 0], [3, 1], [4, 0], [4, 1]];
const ROOM_STATES = {
  clean: {},
  taken: { tiles: [{ kind: "bad", col: 8, row: 4, w: 2 }] },
  selected: { tiles: [{ kind: "sel", col: 12, row: 0, w: 2 }], ring: { x: 412, y: 16, w: 72, h: 84 } },
  rotated: { tiles: [{ kind: "sel", col: 5, row: 6 }], ring: { x: 188, y: 230, w: 40, h: 60 } },
  painting: { tiles: [{ kind: "brush", col: 5, row: 0 }], painted: PAINTED },
  valid: { tiles: [{ kind: "ok", col: 1, row: 6, w: 2 }] },
  cutOff: { tiles: [{ kind: "bad", col: 6, row: 8, w: 2 }] },
  moving: { tiles: [{ kind: "ok", col: 3, row: 6, w: 2 }], ring: { x: 126, y: 224, w: 68, h: 68 } },
};

function world(state) {
  const { painted = [], ...extra } = ROOM_STATES[state];
  return h("div", { class: "wb-gal-ed-world" }, roomArt(2, 8, painted), marks(2, 8, extra));
}

// A mark drawn alone, 192 x 112 px of the room, the room's box at (-80, -56).
function markCell(extra) {
  return h("div", { class: "wb-gal-ed-marks" }, roomArt(-80, -56), marks(-80, -56, extra));
}

// --- the editor in place on a computer at 900 px ---------------------------------------------------------------------------------

function editorModel(changes = {}) {
  return {
    phase: "clean", undo: 0, redo: 0, notice: null, selected: { mode: "none" },
    catalog: { pieces: EDITOR_DATA.pieces, query: "", category: "All categories", placingId: null },
    room: EDITOR_DATA.room, ...changes,
  };
}

function stage({ model, room: roomState, dialog = false, toast = false, card: cardOpen = false, scrollRoom = false }) {
  const tab = createEditorTab(HANDLERS);
  tab.set(model);
  tab.el.classList.add("is-placed");
  const controls = createWorldControls({ onZoomOut: none, onZoomIn: none, onFit: none, onEdit: none });
  controls.set({ canEdit: false });
  controls.el.style.setProperty("--wb-blk-wtools-bottom", "66px");
  const inbox = createInboxButton({ onOpen: none });
  inbox.set({ state: "ready", count: 4 });
  const { painted = [], ...extra } = ROOM_STATES[roomState];
  const top = h("div", { class: "wb-blk-panel wb-gal-ed-top", inert: true }, h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: "top bar (UB-01), dimmed and inert" }));
  const feed = h("div", { class: "wb-blk-panel wb-gal-ed-feed", inert: true }, h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: "feed, closed, dimmed and inert" }));
  const topDim = editorDim();
  topDim.classList.add("wb-gal-ed-top");
  const feedDim = editorDim();
  feedDim.classList.add("wb-gal-ed-feed");
  const parts = [roomArt(336, 240, painted), marks(336, 240, extra), top, topDim, feed, feedDim, tab.el, controls.el];
  if (cardOpen) parts.push(h("div", { class: "wb-gal-ed-drawer", text: "decision card in the drawer, 380 px" }));
  if (dialog) {
    const backdrop = editorDim();
    backdrop.classList.add("wb-gal-ed-backdrop");
    const discard = createDiscardDialog({ onKeep: none, onDiscard: none });
    discard.el.hidden = false;
    focus(discard.buttons.keep);
    discard.el.classList.add("wb-gal-ed-dialog");
    parts.push(backdrop, discard.el);
  }
  if (toast || cardOpen) parts.push(h("div", { class: `wb-blk-panel wb-gal-ed-toast${cardOpen ? " is-shifted" : ""}`, text: "toast: Bruno needs you in Northwind site: effect" }));
  const live = h("div", { class: "wb-gal-ed-inbox" }, inbox.el);
  parts.push(live);
  if (scrollRoom) {
    const { scroll, room: roomPart } = tab.parts;
    setTimeout(() => { scroll.scrollTop = (roomPart.el.offsetTop || 0) - (scroll.offsetTop || 0); }, 0);
  }
  return h("div", { class: "wb-gal-ed-stage" }, ...parts);
}

// --- the states ------------------------------------------------------------------------------------------------------------------

function entry() {
  const controls = createWorldControls({ onZoomOut: none, onZoomIn: none, onFit: none, onEdit: none });
  controls.set({ canEdit: true });
  return h("div", { class: "wb-gal-ed-entry" }, controls.el);
}

function head(focusEdit) {
  const hd = createEditorHead({ onBack: none, onTab: none });
  if (focusEdit) focus(hd.tabs[2]);
  return card(hd.el);
}

function barGroup(col) {
  const undone = bar({ phase: "dirty", undo: 2, redo: 1 });
  focus(undone.buttons.undo);
  const saveFocus = bar({ phase: "dirty", undo: 3, redo: 0 });
  focus(saveFocus.buttons.save);
  col.append(
    cell("tab-focus", "The Edit tab with keyboard focus", head(true)),
    cell("bar-clean", "The editor's bar, nothing changed: Undo and Redo disabled, Cancel leaves at once, Save disabled", card(bar({ phase: "clean", undo: 0, redo: 0 }).el)),
    cell("bar-saved", "Saved: the line \"Layout saved\" for 2 seconds, then the editor closes and the building shows the saved layout", card(bar({ phase: "saved", undo: 3, redo: 0 }).el)),
    cell("entry", "Entry: \"Edit the office\", the pencil icon at the foot of the floating world group's vertical stack, drawn only with layout-write and a readable layout (UB-03 draws the group in place and without the button)", entry()),
    cell("bar-edited", "The bar after an edit: Undo enabled, Save enabled, the badge and the count of steps", card(bar({ phase: "dirty", undo: 3, redo: 0 }).el)),
    cell("bar-saving", "Saving: Save shows the scale's spinner and \"Saving...\", every control disabled; under reduced motion the spinner holds still", card(bar({ phase: "saving", undo: 3, redo: 0 }).el)),
    cell("head", "Exit and tabs: the list's header while editing: \"Back to the city\" and the three tabs, the third, \"Edit\", only while the editor is open", head(false)),
    cell("bar-undone", "The bar after an undo: Redo enabled too", card(undone.el)),
    cell("save-focus", "Save with keyboard focus", card(saveFocus.el)),
  );
}

function catalogGroup(col) {
  const searchFocus = catalog();
  focus(searchFocus.parts.input);
  const categoryFocus = catalog({ category: "Storage" });
  focus(categoryFocus.parts.select);
  col.append(
    cell("search", "Search, default", card(sec(catalog().parts.search))),
    cell("item-placing", "Item, pressed: placing (the soft theme style)", itemBox(item("desk", true))),
    cell("category", "Category select, \"All categories\" (Desks and seats, Storage, Plants, Wall, Break room, Owl)", card(sec(catalog().parts.category))),
    cell("item-wall", "A wall piece", itemBox(item("window"))),
    cell("search-none", "Search with no match: the field keeps its text and the sentence stands", card(catalog({ query: "rocket" }).el)),
    cell("catalog", "The catalog whole, the first two rows of eight, the tab scrolls inside the panel", card(catalog().el)),
    cell("item", "Item, default: the piece's exported art at 2x and its name", itemBox(item("desk"))),
    cell("item-focus", "Item, keyboard focus", itemBox(focus(item("desk")))),
    cell("item-wide", "A wide piece, 3 tiles", itemBox(item("sofa"))),
    cell("search-focus", "Search, keyboard focus", card(sec(searchFocus.parts.search))),
    cell("search-text", "Search, with text", card(sec(catalog({ query: "sofa" }).parts.search))),
    cell("category-focus", "Category select with keyboard focus", card(sec(categoryFocus.parts.category))),
    cell("item-tall", "A tall piece", itemBox(item("fridge"))),
    cell("item-missing", "Art not exported yet: captioned as missing, never drawn by hand", itemBox(item("owl-clock"))),
    cell("catalog-filtered", "The catalog filtered to Plants and Wall is the same grid with fewer items; the grid never draws a skeleton", card(catalog({ category: "Plants" }).el)),
  );
}

function selectedGroup(col) {
  const d = EDITOR_DATA;
  col.append(
    cell("selected-none", "Nothing selected", card(selected({ mode: "none" }))),
    cell("selected-functional", "A functional object (the Reception desk): Remove disabled, with its reason", card(selected({ mode: "selected", piece: d.reception }))),
    cell("placing-cut-off", "Placing where a seat would be cut off from the door",
      card(selected({ mode: "placing", piece: { ...d.bookshelf, col: 7, row: 10 }, refusal: { kind: "seat", agent: "Ada" } }))),
    cell("selected", "A piece selected: its position as two number fields (the form twin of dragging), Rotate, Colour (any colour) and Remove", card(selected({ mode: "selected", piece: d.bookshelf }))),
    cell("placing", "Placing the desk: Column and Row are the form twin of the pointer; Place is enabled on a valid spot", card(selected({ mode: "placing", piece: d.desk, refusal: null }))),
    cell("selected-rotated", "An armchair rotated once: the four facings and the current one marked", card(selected({ mode: "selected", piece: d.armchair }))),
    cell("placing-taken", "Placing on a spot that is taken: Place disabled, the reason beside it",
      card(selected({ mode: "placing", piece: { ...d.desk, col: 9, row: 6 }, refusal: { kind: "taken", piece: "Desk" } }))),
  );
}

function roomGroup(col) {
  col.append(
    cell("room", "The room's section: floor kind and colour, Paint floor (off), wall colour, size, slot", card(room())),
    cell("room-paint", "Paint floor on (the soft theme style, aria-pressed): each press in the room paints one tile", card(room({ paint: true }))),
    cell("room-size-error", "Size over the limit: the field's error", card(room({ width: 65 }))),
  );
}

function worldGroup(col) {
  col.append(
    cell("world", "The editor open on the Engineering room, nothing changed: the tile grid over the floor; the rest of the building is shown as it is", world("clean")),
    cell("world-taken", "Placing on a tile that is taken (the desks): the footprint in the error colour; a press places nothing", world("taken")),
    cell("world-selected", "A piece selected (the bookshelf): the footprint in the theme colour and the brackets; it can be dragged, or moved from the tab's fields", world("selected")),
    cell("world-rotated", "Rotated once: the armchair now faces left, still selected", world("rotated")),
    cell("world-painting", "Painting the floor: six tiles of wood (three by two) painted, the tile under the pointer outlined", world("painting")),
    cell("world-valid", "Placing a desk on a valid spot: the piece follows the pointer at 60% opacity, snapped to the tiles, its footprint in the success colour", world("valid")),
    cell("world-cut-off", "Placing where Ada's seat would be cut off from the door: the footprint in the error colour, the reason in the tab", world("cutOff")),
    cell("world-moving", "Moving the desk two tiles: dragged, it follows the pointer on the tiles, the valid footprint under it; the tile it left is empty again (the motion is described here, never drawn)", world("moving")),
    cell("world-removed", "Removed: the desk added before is gone from the room and the tab reads \"Select a piece\"; Undo brings it back (the room is drawn as the building shows it)", world("clean")),
  );
}

function noticeGroup(col) {
  col.append(
    cell("notice-changed", "The stored layout changed since the editor opened (another tab or the terminal); the draft is kept and Save is refused until it is loaded", card(notice({ kind: "changed" }))),
    cell("notice-config", "Save refused, the project's configuration is not accepted (412): the accept command to copy, the draft kept", card(notice({ kind: "config", command: EDITOR_DATA.command }))),
    cell("notice-base", "Save refused, the base changed: nothing was written, the draft kept", card(notice({ kind: "base" }))),
    cell("notice-check", "Save refused by a check: the first problem, named", card(notice({ kind: "check", problem: EDITOR_DATA.problem }))),
    cell("notice-unreadable", "The stored layout could not be read (a hand-edited file, a newer schema): the default layout is drawn, the editor opens on it and Save would replace the stored file (EDGE-1)", card(notice({ kind: "unreadable" }))),
  );
}

function marksGroup(col) {
  const dialog = createDiscardDialog({ onKeep: none, onDiscard: none });
  dialog.el.hidden = false;
  focus(dialog.buttons.keep);
  col.append(
    cell("mark-grid", "The tile grid: thin lines on the floor of the room being edited, one tile a cell (16 art px, 32 px at 2x); every piece snaps to it", markCell({})),
    cell("mark-refused", "A spot that is refused: the footprint in the error colour", markCell({ tiles: [{ kind: "bad", col: 2, row: 1, w: 2 }] })),
    cell("dialog", "Leaving with unsaved changes (Cancel, Escape, \"Back to the city\" or a link): the safe answer, Keep editing, is first, solid and holds the focus", dialog.el),
    cell("mark-brush", "The brush while Paint floor is on: the tile under the pointer, outlined in the theme colour", markCell({ tiles: [{ kind: "brush", col: 3, row: 0 }] })),
    cell("mark-valid", "A valid spot: the footprint in the success colour", markCell({ tiles: [{ kind: "ok", col: 2, row: 1, w: 2 }] })),
    cell("mark-selected", "The selection: the footprint in the theme colour and the four corner brackets round the piece (REQ-84)",
      markCell({ tiles: [{ kind: "sel", col: 2, row: 1, w: 2 }], ring: { x: 92, y: 54, w: 72, h: 78 } })),
  );
}

function inPlaceGroup(col) {
  const d = EDITOR_DATA;
  const placing = (piece, refusal) => ({ selected: { mode: "placing", piece, refusal }, catalog: { pieces: d.pieces, query: "", category: "All categories", placingId: "desk" } });
  const edited = { phase: "dirty", undo: 3, redo: 0, selected: { mode: "selected", piece: d.bookshelf } };
  col.append(
    cell("in-place", "The editor open on a computer at 900 px, nothing changed: the Edit tab in the list's place with Back to the city, the grid over the room, the top bar and the feed dimmed, the inbox icon live",
      stage({ model: editorModel(), room: "clean" })),
    cell("in-place-placing", "Placing a desk on a valid spot: the Desk tile is pressed, the ghost sits on the tiles with its success footprint, Place is enabled; Escape stops placing",
      stage({ model: editorModel(placing(d.desk, null)), room: "valid" })),
    cell("in-place-taken", "Placing on a taken tile: the footprint in the error colour, Place disabled, the reason under the fields; a press in the room places nothing",
      stage({ model: editorModel(placing({ ...d.desk, col: 9, row: 6 }, { kind: "taken", piece: "Desk" })), room: "taken" })),
    cell("in-place-selected", "A piece selected after earlier edits: the brackets and the theme footprint, the tab's Selected section with the piece's fields, Undo and Save enabled",
      stage({ model: editorModel(edited), room: "selected" })),
    cell("in-place-painting", "Painting the floor: the tab shown scrolled to its Room section (a live scroll, scrolling up reaches Selected and the catalog) with Paint floor on, six tiles of wood painted and the brush tile outlined (the bar stays at the top)",
      stage({ model: editorModel({ phase: "dirty", undo: 2, redo: 0, room: { ...d.room, paint: true, floorKind: "Wood" } }), room: "painting", scrollRoom: true })),
    cell("in-place-leave", "Leaving with unsaved changes (Escape, Cancel or Back to the city): the dialog over a dimmed page, Keep editing first and holding the focus; the inbox icon and the toast stay live above the dimming",
      stage({ model: editorModel(edited), room: "selected", dialog: true, toast: true })),
    cell("in-place-saving", "Saving: Save shows the spinner and \"Saving...\", every control of the tab is disabled and the room cannot be edited",
      stage({ model: editorModel({ ...edited, phase: "saving" }), room: "selected" })),
    cell("in-place-refused", "Save refused, the base changed: the notice and \"Load the stored layout\" under the bar, the draft kept; Save is refused until the stored layout is loaded",
      stage({ model: editorModel({ ...edited, notice: { kind: "base" } }), room: "selected" })),
    cell("in-place-card", "A card opened from the toast while editing: the drawer opens over the editor, 8 px left of the column that holds the group of controls, which does not move, the draft stays; the inbox icon and the toast stay live",
      stage({ model: editorModel(edited), room: "selected", card: true })),
    cell("phone", "At 899 px or less the editor is not offered: no edit control in the phone building (only its zoom buttons), and the route #/p/<id>/edit opens the building with no draft",
      h("div", { class: "wb-gal-ed-phone" }, h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: "phone building, its zoom buttons only: no edit control" }))),
  );
}

function draw(col) {
  barGroup(col);
  catalogGroup(col);
  selectedGroup(col);
  roomGroup(col);
  worldGroup(col);
  noticeGroup(col);
  marksGroup(col);
  inPlaceGroup(col);
}

export const EDITOR_TOOLS = { id: "ub-14", title: "UB-14 · Editor tools", draw };
