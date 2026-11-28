// @ts-check
// Ported from habblaud (the repository marmottajr/habblaud on GitHub), commit faa1a01, client/src/art/api.ts (the character parts only). MIT License, Copyright (c) 2026 Márcio Junior. // validate: allow english-only -- the copyright holder's name
// Changes: TypeScript types moved into JSDoc, comments translated to English; only the types the characters need are kept.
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

// THE CONTRACT of the art module (procedural pixel art).
//
// - In habblaud this file belongs to a module whose consumers are the office's world and the user interface. Here only the character parts
//   of it are ported (the tile size, the directions, the poses, the held items, the hair styles and the look). Furniture, floors, walls,
//   screens, icons and the rest of that contract are not ported.
// - Rule of the source: changes here must be ADDITIVE. Do not rename or remove types, kinds or functions.
//
// General conventions
// - The world is measured in "world pixels"; 1 tile = TILE px. Everything is pixel art at 1x, enlarged by the camera
//   with imageSmoothingEnabled = false.
// - Perspective: top-down 3/4, as in modern office pixel-art tilesets. See the ART DIRECTION below. We see the top and the FRONT
//   (the south face) of objects. North walls show their face (2 tiles tall); side and south walls appear
//   only as a thin "cap" so as not to hide the inside of the rooms.
// - Light comes from above and the left: tops are lighter, front faces darker, with a soft shadow underneath.
// - Sprites are cached canvases (generate once, reuse always).

// ART DIRECTION (top-down 3/4 pixel art of a modern office, bright and detailed)
// - A bright, clean office: light porcelain tile with subtle grout, warm wood in the lounge, light walls,
//   bluish glass partitions, shelves with coloured folders, potted plants, pictures, a sign with the name.
// - Islands of desks with 1-2 monitors with a bright blue screen, keyboard, mouse, mug, papers; graphite chairs.
// - A pantry with a light counter and a marble backsplash, a steel sink, a coffee machine, a fridge; a water cooler with a blue jug.
// - A lounge with a blue and grey-blue sofa and orange cushions, a rug, a coffee table, a bonsai, a large printer.
// - A light palette (cool neutrals + warm wood + saturated accents on the objects); a 1px dark blue-grey outline
//   (not black); 3-4 tones per material; specular highlights; contact shadows; many small details.

export const TILE = 16;

/** @typedef {'down' | 'up' | 'left' | 'right'} Dir */

/**
 * The poses of the character. In parentheses: the number of frames expected.
 * The "seated" poses (sit, type, sleep) assume the character is on a seat: the legs
 * are hidden or folded and the body sits about 4px lower than when standing.
 * - stand: standing still, a subtle breath (2)
 * - walk: walking (4)
 * - run: running, wider steps and a leaning body (4)
 * - sit: seated and still (2)
 * - type: seated typing, normally with dir 'up', back to the camera, the arms alternating (4)
 * - sleep: seated and dozing: the head down (2)
 * - drink: standing, bringing a cup to the mouth (2); use with held 'coffee' or 'water'
 * - use: standing and operating a machine: an arm stretched forward (2)
 * - raise_hand: an arm raised and waving, asking for attention (2); works standing and seated (opts.seated)
 * - talk: standing and talking, gesturing (2)
 * - stretch: standing and stretching, the arms up (2)
 * - read: standing or seated holding a book or papers in front (2)
 * - play: ping-pong: a paddle in the hand, the arm alternating (2)
 * - wait: seated waiting for something to finish (for example a shell command), leaning back (2). With held 'popcorn':
 *   the bucket's hand to the mouth, eating popcorn; without an item: arms crossed, fingers and foot tapping
 * - cheer: celebrating: both arms up, fists clenched, mouth open, a little jump in frame 1 (2). Standing or seated (opts.seated)
 * - laugh: guffawing: eyes closed in an arc, mouth open, one hand on the belly, the body shaking 1px (2). Standing or seated
 * - game: playing a video game: a controller (held 'controller') in both hands in front of the chest, thumbs moving, the body leaning
 *   toward the screen (2). Standing or seated
 * - rps: rock-paper-scissors. held 'none': a closed fist going up (frame 0) and down (1) on the "jo-ken-po" count; held
 *   'rock', 'paper' or 'scissors': the arm stretched forward showing the gesture (2). Standing (seated works too)
 * - groom: in front of the mirror (normally dir 'up', back to the camera): one hand near the face or hair going back and forth,
 *   lipstick, a comb, fixing the hair (2). Optional held 'lipstick' or 'comb'. Standing
 * - sulk: upset (lost the bet or the match): drooping shoulders, a lowered head, half-closed eyes, hanging arms (2). Standing or seated
 * @typedef {'stand' | 'walk' | 'run' | 'sit' | 'type' | 'sleep' | 'drink' | 'use' | 'raise_hand' | 'talk' | 'stretch' | 'read' | 'play'
 *   | 'wait' | 'cheer' | 'laugh' | 'game' | 'rps' | 'groom' | 'sulk'} Pose
 */

/**
 * What a character may hold.
 * - controller: a video game controller (pose 'game'; standing or walking, in one hand)
 * - rock: pose 'rps': a closed hand (rock)
 * - paper: pose 'rps': an open hand, the palm down (paper)
 * - scissors: pose 'rps': the index and middle fingers in a V (scissors)
 * - phone: a phone (with 'read' or 'sit': looking at the screen, the thumb scrolling; a bluish lit screen)
 * - lipstick: a lipstick (pose 'groom')
 * - comb: a comb (pose 'groom')
 * @typedef {'none' | 'coffee' | 'water' | 'papers' | 'laptop' | 'book' | 'box' | 'paddle' | 'popcorn' | 'controller' | 'rock' | 'paper'
 *   | 'scissors' | 'phone' | 'lipstick' | 'comb'} HeldItem
 */

/**
 * @typedef {'short' | 'buzz' | 'spiky' | 'side_part' | 'curly' | 'afro' | 'bob' | 'long' | 'ponytail' | 'bun' | 'pigtails'
 *   | 'mohawk' | 'bald' | 'wavy'} HairStyle
 */

/** @typedef {'tshirt' | 'hoodie' | 'shirt_tie' | 'sweater' | 'jacket' | 'blouse' | 'polo'} TopStyle */

/** @typedef {'none' | 'glasses' | 'sunglasses' | 'headphones' | 'cap' | 'beanie' | 'earrings' | 'bow'} Accessory */

/** @typedef {'none' | 'stubble' | 'beard' | 'mustache' | 'goatee'} FacialHair */

/** @typedef {'pants' | 'shorts' | 'skirt'} BottomStyle */

/**
 * The look of a character: every colour is a CSS colour text ('#rrggbb' in the ported lists).
 * @typedef {object} Appearance
 * @property {string} skin
 * @property {string} hair
 * @property {HairStyle} hairStyle
 * @property {string} eyes
 * @property {string} top
 * @property {string} topAccent
 * @property {TopStyle} topStyle
 * @property {string} bottom
 * @property {string} shoes
 * @property {Accessory} accessory
 * @property {string} accessoryColor
 * @property {string | null} lanyard A badge or lanyard round the neck (used in habblaud to tell sub-agents apart). null = no badge.
 * @property {'f' | 'm'} look
 * @property {FacialHair} [facialHair] (Optional, additive) Beard or moustache; only drawn for look 'm'. Absent = no facial hair.
 * @property {BottomStyle} [bottomStyle] (Optional, additive) The lower garment. Absent = trousers.
 */

/**
 * One frame of a character.
 * @typedef {object} CharacterFrameRequest
 * @property {Appearance} appearance
 * @property {Dir} dir
 * @property {Pose} pose
 * @property {number} frame
 * @property {HeldItem} [held]
 * @property {boolean} [seated] For the poses that may be standing or seated (raise_hand, read, talk).
 * @property {'santa' | 'witch' | 'pumpkin' | 'vampire'} [costume] A seasonal accessory; absent keeps the original look.
 */
