// @ts-check
// The Catalog section of the Edit tab (UB-14): the title with the count of pieces after it, the search field, the select "Category", then the pieces in
// two columns, each a button with the piece's exported art at 2x and its name, pressed (the soft theme style) while it is being placed. A search with no
// match keeps its text and says so; a piece whose art is not exported yet is a disabled tile with "No picture yet", never drawn by hand. The grid never
// draws a skeleton. It filters what it is given and calls its handlers; it places nothing.

import { h } from "../dom.js";
import { icon } from "../frame/icons.js";
import { syncChildren } from "./children.js";
import { fieldId, selectField, setDisabled } from "./editor-fields.js";
import { CATEGORIES, matchPieces, noMatchText } from "./editor-model.js";

/** @typedef {import("./editor-model.js").Piece} Piece */
/** @typedef {{ pieces: readonly Piece[], query: string, category: string, placingId?: string | null, disabled?: boolean }} CatalogModel */

/**
 * One piece's button. A screen may draw it alone; the catalog draws one for each piece it shows.
 * @param {Piece} piece @param {(id: string) => void} onPick
 */
export function pieceButton(piece, onPick) {
  const button = h("button", { type: "button", class: "pui-btn pui-outline pui-surface wb-blk-ed-item", "aria-pressed": "false" });
  const missing = piece.exported === false;
  if (missing) {
    button.append(h("span", { class: "wb-blk-ed-item-miss", text: "No picture yet" }));
  } else {
    button.append(h("span", { class: "wb-blk-ed-item-art" }, piece.art ? h("img", { src: piece.art, alt: "", width: String(piece.w * 32), draggable: "false" }) : null));
  }
  button.append(h("span", { class: "wb-blk-ed-item-name", text: piece.name }));
  button.addEventListener("click", () => onPick(piece.id));
  /** @param {{ pressed: boolean, disabled?: boolean }} model */
  function set({ pressed, disabled = false }) {
    button.setAttribute("aria-pressed", String(pressed));
    button.setAttribute("class", `pui-btn ${pressed ? "pui-soft pui-theme" : "pui-outline pui-surface"} wb-blk-ed-item`);
    setDisabled(button, missing || disabled);
  }
  set({ pressed: false });
  return { el: button, set };
}

/**
 * @param {{ onSearch: (text: string) => void, onCategory: (category: string) => void, onPick: (id: string) => void }} handlers
 */
export function createEditorCatalog({ onSearch, onCategory, onPick }) {
  const count = h("span", { class: "pui-badge pui-soft pui-muted pui-rounded-full", text: "0" });
  const head = h("div", { class: "wb-blk-ed-h" }, h("h3", { class: "wb-blk-t-section", text: "Catalog" }), count);

  const searchId = fieldId("q");
  const input = h("input", { id: searchId, class: "pui-input", type: "search", placeholder: "Search the catalog", "aria-label": "Search the catalog" });
  input.addEventListener("input", () => onSearch(/** @type {HTMLInputElement} */ (input).value));
  const search = h("label", { class: "pui-input-group wb-blk-ed-search" }, h("span", { class: "pui-addon", "aria-hidden": "true" }, icon("search", 16)), input);

  const category = selectField("Category", (value) => onCategory(value));
  const items = h("div", { class: "wb-blk-ed-items", role: "group", "aria-label": "Pieces" });
  const emptyText = h("span");
  const empty = h("div", { class: "wb-blk-ed-empty", role: "status" }, icon("search", 16), emptyText);
  const el = h("div", { class: "wb-blk-ed-sec" }, head, search, category.el, items);

  /** @type {Map<string, ReturnType<typeof pieceButton>>} */
  const buttons = new Map();
  /** @type {Map<string, string>} what each tile was drawn with */
  const looks = new Map();

  /** @param {CatalogModel} model */
  function set({ pieces, query, category: chosen, placingId = null, disabled = false }) {
    if (document.activeElement !== input) {
      /** @type {HTMLInputElement} */ (input).value = query;
      if (query) input.setAttribute("value", query); else input.removeAttribute("value");
    }
    setDisabled(input, disabled);
    category.set({ options: CATEGORIES.map((c) => ({ value: c, label: c })), value: chosen, disabled });
    const shown = matchPieces(pieces, query, chosen);
    count.textContent = String(shown.length);
    for (const id of [...buttons.keys()]) if (!pieces.some((p) => p.id === id)) { buttons.delete(id); looks.delete(id); }
    const wanted = shown.map((piece) => {
      // a tile is drawn again when what it shows changed: the name, the art's address or whether the art is exported yet
      const look = JSON.stringify([piece.name, piece.art || "", piece.exported !== false, piece.w]);
      let button = buttons.get(piece.id);
      if (!button || looks.get(piece.id) !== look) {
        button = pieceButton(piece, onPick);
        buttons.set(piece.id, button);
        looks.set(piece.id, look);
      }
      button.set({ pressed: piece.id === placingId, disabled });
      return button.el;
    });
    syncChildren(items, wanted);
    const none = shown.length === 0 && query.trim() !== "";
    emptyText.textContent = none ? noMatchText(query) : "";
    syncChildren(el, none ? [head, search, category.el, empty] : [head, search, category.el, items]);
  }
  return { el, set, parts: { head, search, input, category: category.el, select: category.select, items, empty } };
}
