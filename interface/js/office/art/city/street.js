// @ts-check
// The two ground pieces of the city that the kit does not draw: the entrance path's pavement and the patio east of a building (CITY-WORLD, 3.5; CITY-LOOK 5.1).
// The street pieces (the lamp, the tree, the pine, the hedge, with their dressed variants) are the kit's own pictures at the kit's own sizes (`decor/kit.js`
// and `decor/outdoor.js`), and the bench and the parasol are `props.js`'s (ported from Habblaud). New code, not ported: it uses the kit's palette. Pure: no DOM,
// no clock, no random.
import { make, pavement } from '../decor/kit.js';
import { shade } from '../core/color.js';
import { drawFloor } from '../surfaces/draw.js';

/** @typedef {import('../core/pixbuf.js').PixelBuf} PixelBuf */

/**
 * The entrance path's pavement, 36 by 88: the door's width, from the building's south edge to the sidewalk, with a kerb line on each side.
 * @returns {PixelBuf}
 */
export function path() {
  return make(36, 88, (b) => {
    pavement(b, 0, 0, 36, 88);
    b.vline(0, 0, 87, shade('#b9b4aa', -0.25));
    b.vline(35, 0, 87, shade('#b9b4aa', -0.25));
  });
}

/**
 * The patio east of a building, 260 by 170: a wooden deck with a stone edge.
 * @returns {PixelBuf}
 */
export function patio() {
  return make(260, 170, (b) => {
    drawFloor(b, 'wood', 0, 0, 260, 170, { seed: 8 });
    b.rect(0, 0, 260, 2, '#8d8a82');
    b.rect(0, 168, 260, 2, '#8d8a82');
    b.rect(0, 0, 2, 170, '#8d8a82');
    b.rect(258, 0, 2, 170, '#8d8a82');
    b.rect(0, 0, 260, 1, '#d8d4ca');
  });
}
