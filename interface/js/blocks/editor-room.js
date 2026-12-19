// @ts-check
// The Room section of the Edit tab (UB-14, world-layout REQ-24, REQ-25, REQ-63, REQ-91): "Room: <name>", the select "Floor kind", the colour field
// "Floor colour", the toggle "Paint floor" (pressed in the soft theme style: each press in the room paints one tile), the colour field "Wall colour",
// the number fields "Width" and "Depth" in tiles (over the limit, "At most 64 tiles."), and the select "Slot", which moves the room. It changes nothing
// itself: it calls its handlers.

import { h } from "../dom.js";
import { icon } from "../frame/icons.js";
import { colourField, numberField, selectField, setDisabled } from "./editor-fields.js";
import { FLOOR_KINDS, sizeError } from "./editor-model.js";

/**
 * @typedef {{ name: string, floorKind: string, floorColour: string, paint: boolean, wallColour: string, width: number, depth: number,
 *   slots: readonly { value: string, label: string }[], slot: string, disabled?: boolean }} RoomModel
 */

/**
 * @param {{ onFloorKind: (kind: string) => void, onFloorColour: (hex: string) => void, onPaint: (on: boolean) => void, onWallColour: (hex: string) => void,
 *   onSize: (width: number, depth: number) => void, onSlot: (slot: string) => void }} handlers
 */
export function createEditorRoom({ onFloorKind, onFloorColour, onPaint, onWallColour, onSize, onSlot }) {
  const title = h("h3", { class: "wb-blk-t-section" });
  const kind = selectField("Floor kind", (value) => onFloorKind(value));
  const floor = colourField("Floor colour", (hex) => onFloorColour(hex));
  const paint = h("button", { type: "button", class: "pui-btn pui-outline pui-surface wb-blk-ed-btn", "aria-pressed": "false" }, icon("grid-3x3", 16), "Paint floor");
  paint.addEventListener("click", () => onPaint(paint.getAttribute("aria-pressed") !== "true"));
  const wall = colourField("Wall colour", (hex) => onWallColour(hex));
  const size = { width: 0, depth: 0 };
  const width = numberField("Width", (value) => { size.width = value; onSize(size.width, size.depth); });
  const depth = numberField("Depth", (value) => { size.depth = value; onSize(size.width, size.depth); });
  const slot = selectField("Slot", (value) => onSlot(value));
  const el = h("div", { class: "wb-blk-ed-sec" },
    h("div", { class: "wb-blk-ed-h" }, title),
    kind.el, floor.el,
    h("div", { class: "wb-blk-ed-actions" }, paint, h("span", { class: "wb-blk-ed-reason", text: "One tile at a time" })),
    wall.el,
    h("div", { class: "wb-blk-ed-row2" }, width.el, depth.el),
    slot.el);

  /** @param {RoomModel} model */
  function set(model) {
    const disabled = Boolean(model.disabled);
    title.textContent = `Room: ${model.name}`;
    kind.set({ options: FLOOR_KINDS.map((k) => ({ value: k, label: k })), value: model.floorKind, disabled });
    floor.set({ value: model.floorColour, disabled });
    paint.setAttribute("aria-pressed", String(model.paint));
    paint.setAttribute("class", `pui-btn ${model.paint ? "pui-soft pui-theme" : "pui-outline pui-surface"} wb-blk-ed-btn`);
    setDisabled(paint, disabled);
    wall.set({ value: model.wallColour, disabled });
    size.width = model.width;
    size.depth = model.depth;
    width.set({ value: model.width, error: sizeError(model.width), disabled });
    depth.set({ value: model.depth, error: sizeError(model.depth), disabled });
    slot.set({ options: model.slots, value: model.slot, disabled });
  }
  return { el, set };
}
