// @ts-check
// The Selected section of the Edit tab (UB-14), the form twin of the pointer (world-layout REQ-27, REQ-89, REQ-90): with nothing selected, one sentence;
// with a piece selected, "Selected: <piece>", its room and size, the number fields Column and Row, Rotate with the facing it reads, Colour (any colour)
// and Remove, disabled with its reason for a functional object; while a piece is being placed, "Place: <piece>", Column and Row, the reason of a refused
// spot in the error ink and Place, disabled while the spot is refused. It moves nothing itself: it calls its handlers.

import { h } from "../dom.js";
import { icon } from "../frame/icons.js";
import { syncChildren } from "./children.js";
import { colourField, numberField, setDisabled } from "./editor-fields.js";
import { FACINGS, facingWord, refusalText, sizeLine } from "./editor-model.js";

/** @typedef {import("./editor-model.js").Facing} Facing */
/** @typedef {import("./editor-model.js").Refusal} Refusal */
/**
 * The piece the section shows. `functional`: an object that opens a panel (it can be moved, never removed). `facingArt`: the art of the four facings,
 * in the order up, right, down, left; when given, the four facings are drawn with the current one marked (an empty slot for a facing with no address).
 * @typedef {{ name: string, room: string, w: number, h: number, col: number, row: number, facing: Facing, colour: string, functional?: boolean, facingArt?: readonly (string | null)[] }} SelectedPiece
 */
/** @typedef {{ mode: "none" } | { mode: "selected", piece: SelectedPiece, disabled?: boolean } | { mode: "placing", piece: SelectedPiece, refusal?: Refusal | null, disabled?: boolean }} SelectedModel */

/** The reason under a disabled Remove (world-layout EDGE-16). */
export const FUNCTIONAL_REASON = "This object opens a panel; it can be moved, not removed.";
/** The one sentence with nothing selected. */
export const NOTHING_SELECTED = "Select a piece in the room to move, rotate, recolour or remove it.";

/**
 * @param {{ onMove: (col: number, row: number) => void, onRotate: () => void, onColour: (hex: string) => void, onRemove: () => void, onPlace: () => void }} handlers
 */
export function createEditorSelected({ onMove, onRotate, onColour, onRemove, onPlace }) {
  const title = h("h3", { class: "wb-blk-t-section" });
  const head = h("div", { class: "wb-blk-ed-h" }, title);
  const nothing = h("p", { class: "wb-blk-ed-reason", text: NOTHING_SELECTED });
  const size = h("p", { class: "wb-blk-ed-reason" });
  /** @type {{ col: number, row: number }} */
  const at = { col: 0, row: 0 };
  const column = numberField("Column", (value) => { at.col = value; onMove(at.col, at.row); });
  const row = numberField("Row", (value) => { at.row = value; onMove(at.col, at.row); });
  const position = h("div", { class: "wb-blk-ed-row2" }, column.el, row.el);

  const cells = FACINGS.map((facing) => h("span", { class: "wb-blk-ed-rot-cell" }, h("span", { class: "wb-blk-ed-rot-art" }), h("span", { text: facing })));
  const facings = h("div", { class: "wb-blk-ed-rot", role: "img" }, ...cells);
  const rotate = h("button", { type: "button", class: "pui-btn pui-outline pui-surface wb-blk-ed-btn" }, icon("rotate-cw", 16), "Rotate");
  const facingLine = h("span", { class: "wb-blk-ed-reason" });
  rotate.addEventListener("click", () => onRotate());
  const rotateRow = h("div", { class: "wb-blk-ed-actions" }, rotate, facingLine);

  const colour = colourField("Colour", (hex) => onColour(hex));
  const remove = h("button", { type: "button", class: "pui-btn pui-outline pui-surface wb-blk-ed-btn" }, icon("trash-2", 16), "Remove");
  remove.addEventListener("click", () => onRemove());
  const removeRow = h("div", { class: "wb-blk-ed-actions" }, remove);
  const functional = h("p", { class: "wb-blk-ed-reason", text: FUNCTIONAL_REASON });

  const refusal = h("p", { class: "wb-blk-ed-reason is-error", role: "alert" });
  const place = h("button", { type: "button", class: "pui-btn pui-solid pui-theme wb-blk-ed-btn" }, icon("check", 16), "Place");
  place.addEventListener("click", () => onPlace());
  const placeRow = h("div", { class: "wb-blk-ed-actions" }, place, h("span", { class: "wb-blk-ed-reason", text: "Press Esc to stop placing" }));

  const el = h("div", { class: "wb-blk-ed-sec" });

  /** @param {SelectedModel} model */
  function set(model) {
    if (model.mode === "none") {
      title.textContent = "Selected";
      syncChildren(el, [head, nothing]);
      return;
    }
    const { piece } = model;
    const disabled = Boolean(model.disabled);
    at.col = piece.col;
    at.row = piece.row;
    size.textContent = sizeLine(piece.room, piece.w, piece.h);
    column.set({ value: piece.col, disabled });
    row.set({ value: piece.row, disabled });
    if (model.mode === "placing") {
      title.textContent = `Place: ${piece.name}`;
      const why = model.refusal ? refusalText(model.refusal) : null;
      refusal.textContent = why || "";
      setDisabled(place, Boolean(why) || disabled);
      syncChildren(el, why ? [head, size, position, refusal, placeRow] : [head, size, position, placeRow]);
      return;
    }
    title.textContent = `Selected: ${piece.name}`;
    facingLine.textContent = facingWord(piece.facing);
    setDisabled(rotate, disabled);
    colour.set({ value: piece.colour, disabled });
    setDisabled(remove, Boolean(piece.functional) || disabled);
    /** @type {HTMLElement[]} */
    const wanted = [head, size, position];
    if (piece.facingArt) {
      facings.setAttribute("aria-label", `Facing ${piece.facing} of four`);
      cells.forEach((cell, i) => {
        cell.classList.toggle("is-current", FACINGS[i] === piece.facing);
        const slot = /** @type {HTMLElement} */ (cell.children[0]);
        const src = piece.facingArt ? piece.facingArt[i] : null;
        slot.replaceChildren(...(src ? [h("img", { src, alt: "", draggable: "false" })] : []));
      });
      wanted.push(facings);
    }
    wanted.push(rotateRow, colour.el, removeRow);
    if (piece.functional) wanted.push(functional);
    syncChildren(el, wanted);
  }
  set({ mode: "none" });
  return { el, set };
}
