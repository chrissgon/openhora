// @ts-check
// Ported from habblaud (the repository marmottajr/habblaud on GitHub), commit faa1a01, shared/appearance.ts and client/src/art/character/appearance.ts (the lists and appearanceKey only). MIT License, Copyright (c) 2026 Márcio Junior. // validate: allow english-only -- the copyright holder's name
// Changes: TypeScript types moved into JSDoc, comments translated to English; the editor, the validation of what the API sends, the names and the translations are not ported.
//
// MIT License
//
// Copyright (c) 2026 Márcio Junior // validate: allow english-only -- the copyright holder's name
//
// Permission is hereby granted, free of charge, to any person obtaining a copy
// of this software and associated documentation files (the "Software"), to deal
// in the Software without restriction, including without limitation the rights
// to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
// copies of the Software, and to permit persons to whom the Software is
// furnished to do so, subject to the following conditions:
//
// The above copyright notice and this permission notice shall be included in all
// copies or substantial portions of the Software.
//
// THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
// IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
// FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
// AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
// LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
// OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
// SOFTWARE.

/** @typedef {import('../api.js').Appearance} Appearance */

// The values a look can take (the lists of habblaud's shared/appearance.ts).
export const HAIR_STYLES = /** @type {const} */ ([
  'short', 'buzz', 'spiky', 'side_part', 'curly', 'afro', 'bob', 'long', 'ponytail', 'bun', 'pigtails', 'mohawk', 'bald', 'wavy',
]);
export const TOP_STYLES = /** @type {const} */ (['tshirt', 'hoodie', 'shirt_tie', 'sweater', 'jacket', 'blouse', 'polo']);
export const ACCESSORIES = /** @type {const} */ (['none', 'glasses', 'sunglasses', 'headphones', 'cap', 'beanie', 'earrings', 'bow']);
export const FACIAL_HAIR = /** @type {const} */ (['none', 'stubble', 'beard', 'mustache', 'goatee']);
export const BOTTOM_STYLES = /** @type {const} */ (['pants', 'shorts', 'skirt']);

/**
 * A stable key of a look (for the sprite cache).
 * @param {Appearance} a
 * @returns {string}
 */
export function appearanceKey(a) {
  return [
    a.skin, a.hair, a.hairStyle, a.eyes, a.top, a.topAccent, a.topStyle, a.bottom, a.shoes, a.accessory,
    a.accessoryColor, a.lanyard ?? '-', a.look, a.facialHair ?? '-', a.bottomStyle ?? '-',
  ].join('|');
}
