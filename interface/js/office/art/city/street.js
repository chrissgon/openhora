// @ts-check
// The ground pieces of the city as the wireframes' outside picture draws them (canvas UB-31, `decor/scenes.js` `outsideWith`): the entrance path's pavement, the
// patio's wooden deck and its striped umbrella (CITY-WORLD, 3.5; CITY-LOOK 5.1). The street pieces (the lamp, the tree, the pine, the hedge, with their dressed
// variants) are the kit's own pictures at the kit's own sizes (`decor/kit.js` and `decor/outdoor.js`); the bench, the cafe table, the bush and the rock, which the
// wireframes do not draw, are `props.js`'s (ported from Habblaud). New code, not ported: it uses the kit's palette. Pure: no DOM, no clock, no random.
import { grain, make, patioUmbrella, pavement } from '../decor/kit.js';
import { ramp } from '../core/color.js';

/** @typedef {import('../core/pixbuf.js').PixelBuf} PixelBuf */

/**
 * The entrance path's pavement, 36 by 88: the kit's pavement, as the wireframes' outside picture draws the entrance path (no kerb line of its own).
 * @returns {PixelBuf}
 */
export function path() {
  return make(36, 88, (b) => pavement(b, 0, 0, 36, 88));
}

/**
 * The patio east of a building, 260 by 170: the wooden boards of the wireframes' outside picture (a board line every 6 rows, a few light grains) and its
 * dark edge, which the picture draws 3 rows below the deck and which here takes the deck's last 3 rows.
 * @returns {PixelBuf}
 */
export function patio() {
  const deck = ramp('#b88a5a', 0.06);
  return make(260, 170, (b) => {
    for (let y = 0; y < 167; y++) for (let x = 0; x < 260; x++) b.set(x, y, y % 6 === 0 ? deck.dk : grain(x, y, 15) < 0.04 ? deck.lt : deck.base);
    b.rect(0, 167, 260, 3, deck.dd);
  });
}

/**
 * The patio's striped umbrella (the kit's `patioUmbrella`, as the wireframes' outside picture draws it on the deck): 32 by 38, the pole at x 16 and the base at y 33.
 * @returns {PixelBuf}
 */
export function umbrella() {
  return make(32, 38, (b) => patioUmbrella(b, 16, 33));
}
