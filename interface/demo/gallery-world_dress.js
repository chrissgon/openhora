// The gallery's section of the world's dress (UB-22 to UB-31): one state for each board, drawn for the dark column and again for the light one. The
// pictures are painted by the art's own code (js/office/art/decor/) on the gallery's fictional figures, Ada, Bruno and Clara; each piece is painted once
// and shared by both columns. Nothing here reaches the network.

import { h } from "../js/dom.js";
import { createWorldDress, DRESS_BOARDS } from "../js/blocks/world-dress.js";
import { paintPiece } from "../js/office/art/decor/pieces.js";
import { LOOKS } from "./gallery-data.js";

const painted = new Map();

/** The painter the block is given: a piece's frame, on a figure's look when it wears a costume, painted once. */
function paint(piece, frame, look) {
  const key = `${piece}|${frame}|${look || ""}`;
  if (!painted.has(key)) painted.set(key, paintPiece(piece, frame, look ? LOOKS[look] : undefined));
  return painted.get(key);
}

function draw(col) {
  for (const board of DRESS_BOARDS) {
    const block = createWorldDress({ board, paint });
    col.append(h("figure", { class: "wb-gal-cell", "data-state": board.state }, block.el, h("figcaption", { text: board.name })));
  }
}

/** The entry of the gallery's list of blocks. */
export const WORLD_DRESS_BLOCK = { id: "ub-22", title: "UB-22 to UB-31 · Holiday, season and outdoor pieces", draw };
