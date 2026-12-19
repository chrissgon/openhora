// @ts-check
// The editor's tools (UB-14, world-layout REQ-86): not a floating panel but the left list while the editor is open, with its header ("Back to the city"
// and the tabs Rooms, Places and Edit) and the Edit tab's panel: the bar fixed at its top with the status line and the notice line, then the sections
// Selected, Catalog and Room, which scroll inside the tab. Cancel, Escape and "Back to the city" leave at once while nothing changed and ask first when
// the draft changed (the screen opens the discard dialog); Escape while placing stops placing and does not leave; while saving every control of the tab
// is disabled and nothing leaves. The block keeps no draft: it shows the model it is given and calls its handlers.

import { h } from "../dom.js";
import { createEditorBar } from "./editor-bar.js";
import { createEditorCatalog } from "./editor-catalog.js";
import { createEditorHead } from "./editor-head.js";
import { leaveAction } from "./editor-model.js";
import { createEditorNotice } from "./editor-notice.js";
import { createEditorRoom } from "./editor-room.js";
import { createEditorSelected } from "./editor-selected.js";

/** @typedef {import("./editor-model.js").Phase} Phase */
/** @typedef {import("./editor-model.js").Notice} Notice */
/** @typedef {import("./editor-selected.js").SelectedModel} SelectedModel */
/** @typedef {import("./editor-catalog.js").CatalogModel} CatalogModel */
/** @typedef {import("./editor-room.js").RoomModel} RoomModel */
/** @typedef {import("./editor-head.js").TabKey} TabKey */
/**
 * @typedef {{ phase: Phase, undo: number, redo: number, notice?: Notice | null, selected: SelectedModel, catalog: CatalogModel, room: RoomModel }} EditorModel
 */
/**
 * @typedef {{ onLeave: () => void, onAskDiscard: () => void, onTab: (key: TabKey) => void, onUndo: () => void, onRedo: () => void, onSave: () => void,
 *   onLoad: () => void, onCopy: (command: string) => void, onStopPlacing: () => void, onMove: (col: number, row: number) => void, onRotate: () => void,
 *   onColour: (hex: string) => void, onRemove: () => void, onPlace: () => void, onSearch: (text: string) => void, onCategory: (category: string) => void,
 *   onPick: (id: string) => void, onFloorKind: (kind: string) => void, onFloorColour: (hex: string) => void, onPaint: (on: boolean) => void,
 *   onWallColour: (hex: string) => void, onSize: (width: number, depth: number) => void, onSlot: (slot: string) => void }} EditorHandlers
 */

let counter = 0;

/** A dimming layer over a part of the page the editor makes inert (the top bar, the feed); the screen places it. */
export function editorDim() {
  return h("span", { class: "wb-blk wb-blk-ed-dim", "aria-hidden": "true" });
}

/**
 * @param {EditorHandlers} handlers
 */
export function createEditorTab(handlers) {
  counter += 1;
  const panelId = `wb-blk-ed-panel-${counter}`;
  /** @type {EditorModel | null} */
  let model = null;

  const leave = () => {
    const action = leaveAction(model ? model.phase : "clean");
    if (action === "leave") handlers.onLeave();
    else if (action === "ask") handlers.onAskDiscard();
  };
  // while saving nothing leaves: a tab chosen by a click or an arrow key is not passed on (the header stays drawn as the board draws it)
  const head = createEditorHead({ onBack: leave, onTab: (key) => { if (!model || model.phase !== "saving") handlers.onTab(key); }, panelId });
  const bar = createEditorBar({ onUndo: () => handlers.onUndo(), onRedo: () => handlers.onRedo(), onCancel: leave, onSave: () => handlers.onSave() });
  const notice = createEditorNotice({ onLoad: () => handlers.onLoad(), onCopy: (command) => handlers.onCopy(command) });
  const selected = createEditorSelected({
    onMove: (col, row) => handlers.onMove(col, row), onRotate: () => handlers.onRotate(), onColour: (hex) => handlers.onColour(hex),
    onRemove: () => handlers.onRemove(), onPlace: () => handlers.onPlace(),
  });
  const catalog = createEditorCatalog({ onSearch: (text) => handlers.onSearch(text), onCategory: (category) => handlers.onCategory(category), onPick: (id) => handlers.onPick(id) });
  const room = createEditorRoom({
    onFloorKind: (kind) => handlers.onFloorKind(kind), onFloorColour: (hex) => handlers.onFloorColour(hex), onPaint: (on) => handlers.onPaint(on),
    onWallColour: (hex) => handlers.onWallColour(hex), onSize: (width, depth) => handlers.onSize(width, depth), onSlot: (slot) => handlers.onSlot(slot),
  });

  bar.el.append(notice.el);
  const scroll = h("div", { class: "wb-blk-ed-scroll" }, selected.el, catalog.el, room.el);
  const body = h("div", { class: "pui-card-content wb-blk-ed-body", role: "tabpanel", id: panelId, "aria-label": "Edit" }, bar.el, scroll);
  const el = h("section", { class: "wb-blk pui-card wb-blk-ed-list", "aria-label": "Rooms, places and the editor" }, head.el, body);

  el.addEventListener("keydown", (/** @type {{ key: string, preventDefault: () => void, stopPropagation: () => void }} */ event) => {
    if (event.key !== "Escape" || !model) return;
    event.preventDefault();
    event.stopPropagation();
    if (model.phase === "saving") return;
    if (model.selected.mode === "placing") handlers.onStopPlacing();
    else leave();
  });

  /** @param {EditorModel} next */
  function set(next) {
    model = next;
    const disabled = next.phase === "saving";
    const notes = next.notice || null;
    bar.set({ phase: next.phase, undo: next.undo, redo: next.redo });
    notice.set(notes);
    selected.set(next.selected.mode === "none" ? next.selected : { ...next.selected, disabled });
    catalog.set({ ...next.catalog, disabled });
    room.set({ ...next.room, disabled });
  }
  return { el, set, parts: { head, bar, notice, selected, catalog, room, body, scroll } };
}
