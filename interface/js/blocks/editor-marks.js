// @ts-check
// The editor's marks over the room (UB-14, world-layout REQ-88): the tile grid of thin lines over the floor of the room being edited (one cell a tile,
// 16 art px, 32 px at 2x), the footprints of a piece (the success colour for a spot where it can stand, the error colour for a refused one, the theme
// colour for the selected piece, with the four corner brackets round it) and the brush of Paint floor (the tile under the pointer outlined in the theme
// colour). They are interface marks over the art, never drawn into it; the layer takes no pointer event. Places are pixels of the room's box, which
// the screen gives from its camera.

import { h } from "../dom.js";

/** @typedef {{ x: number, y: number, w: number, h: number }} Box */
/** @typedef {{ kind: "ok" | "bad" | "sel" | "brush", col: number, row: number, w?: number, h?: number }} TileMark */
/**
 * `box`: the room's box over the world; `grid`: where the floor starts in that box, its size in tiles and a tile's size in px; `tiles`: the footprints and
 * the brush; `ring`: the brackets round the selected piece (its art's box), or null; `ghost`: the address of the piece's art following the pointer
 * while it is placed, drawn at 60% opacity over its footprint, or null.
 * @typedef {{ box: Box, grid: { x: number, y: number, cols: number, rows: number, tile: number }, tiles?: readonly TileMark[], ring?: Box | null,
 *   ghost?: { src: string, box: Box } | null }} MarksModel
 */

/** @param {HTMLElement} node @param {Box} box */
function place(node, box) {
  node.style.setProperty("--wb-x", `${box.x}px`);   // a script writes only the page's own position properties: the corner in --wb-x and --wb-y,
  node.style.setProperty("--wb-y", `${box.y}px`);   // the width and the height in --wb-c and --wb-d
  node.style.setProperty("--wb-c", `${box.w}px`);
  node.style.setProperty("--wb-d", `${box.h}px`);
  return node;
}

/** The marks' layer. */
export function createEditorMarks() {
  const el = h("div", { class: "wb-blk wb-blk-ed-room", "aria-hidden": "true" });

  /** @param {MarksModel} model */
  function set({ box, grid, tiles = [], ring = null, ghost = null }) {
    place(el, box);
    /** @type {HTMLElement[]} */
    const parts = [place(h("span", { class: "wb-blk-ed-lines" }), { x: grid.x, y: grid.y, w: grid.cols * grid.tile, h: grid.rows * grid.tile })];
    if (ghost) parts.push(place(h("img", { class: "wb-blk-ed-ghost", src: ghost.src, alt: "", draggable: "false" }), ghost.box));
    for (const mark of tiles) {
      const w = mark.w || 1, ht = mark.h || 1;
      parts.push(place(h("span", { class: `wb-blk-ed-tile is-${mark.kind}` }), { x: grid.x + mark.col * grid.tile, y: grid.y + mark.row * grid.tile, w: w * grid.tile, h: ht * grid.tile }));
    }
    if (ring) {
      parts.push(place(h("span", { class: "wb-blk-ed-ring" }, ...["tl", "tr", "bl", "br"].map((corner) => h("span", { class: `wb-blk-ed-br is-${corner}` }))), ring));
    }
    el.replaceChildren(...parts);
  }
  return { el, set };
}
