// @ts-check
// Ported from habblaud (the repository marmottajr/habblaud on GitHub), commit faa1a01, client/src/art/api.ts (the character, furniture and surface parts). MIT License, Copyright (c) 2026 Márcio Junior. // validate: allow english-only -- the copyright holder's name
// Changes: TypeScript types moved into JSDoc, comments translated to English; the character types, the furniture and surface types (Rect, SpriteRectName, FurnitureKind, FurnitureDef, FURNITURE, FloorKind, WallPattern, WallStyle, Doorway, RoomTheme) are kept; Sprite, FurnitureSprites, ScreenMode, IconName and ArtModule are not.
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
// - In habblaud this file belongs to a module whose consumers are the office's world and the user interface. Here the character parts
//   of it are ported (the tile size, the directions, the poses, the held items, the hair styles and the look), and the furniture, floor, wall
//   and room-theme parts. Screens, icons and the rest of that contract are not ported.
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
 * - envelope: the hand-over's envelope (WP-4), held in both hands in front
 * @typedef {'none' | 'coffee' | 'water' | 'papers' | 'laptop' | 'book' | 'box' | 'paddle' | 'popcorn' | 'controller' | 'rock' | 'paper'
 *   | 'scissors' | 'phone' | 'lipstick' | 'comb' | 'envelope'} HeldItem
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

/**
 * @typedef {object} Rect
 * @property {number} x
 * @property {number} y
 * @property {number} w
 * @property {number} h
 */

/**
 * Dynamic regions inside a sprite (in sprite px, relative to the top left corner).
 * 'screen2' is the 2nd monitor or laptop of the `desk`, when it exists: the sprite already carries fixed, darkened content (a spreadsheet, an
 * editor or a dashboard); the world MAY draw over it (for example drawScreen 'off' when the room turns off, or another mode when the owner
 * works). Ignoring it works too.
 * @typedef {'screen' | 'board' | 'glass' | 'face' | 'tv' | 'sign' | 'art' | 'glow' | 'screen2'} SpriteRectName
 */

/**
 * The kinds of furniture. What each one is:
 * - office: desk (2x1, a monitor facing SOUTH so the camera sees the screen, a keyboard and a mug; rects.screen = the screen); desk_back (2x1,
 *   the desk seen from the other side: the BACK of the monitor, the person sits NORTH of it facing down, for islands of desks face to face;
 *   same variants as desk); office_chair_front (1x1 seat facing DOWN, the backrest to the north, drawn BEFORE the character, no front; the
 *   pair of desk_back); office_chair (1x1 seat, the backrest to the south, the character sits facing up with the back to the camera;
 *   front = the backrest); bookshelf (2x1 against the north wall); filing_cabinet (1x1); printer (1x1 on a low cabinet); trash_bin (1x1,
 *   may be much smaller than the tile); plant_small (1x1; variants fern, succulent, flower); plant_tall (1x1, up to about 2 tiles tall;
 *   variants palm, ficus, monstera, bonsai); glass_partition (1x1 segment of a glass partition on a white base; variants h runs east-west,
 *   v runs north-south, end); binder_shelf (1x1 tall, narrow shelf with coloured folders and boxes); meeting_table (3x2); stool (1x1,
 *   the character may sit in any direction); floor_lamp (1x1; rects.glow = the centre of the light); water_cooler (1x1 with a blue jug,
 *   used from the SOUTH, facing up).
 * - mounted on the north wall (mount 'wall'): whiteboard (3 tiles; rects.board = where the render draws the notes); window (2 tiles;
 *   rects.glass = the glass); clock (1 tile; rects.face = the dial); poster (1 tile; variants code, coffee, rocket, cat, bug, ship_it);
 *   painting (2 tiles; rects.art = the painting's area); tv (2 tiles; rects.tv = the screen); light_switch (1 tile; variants on, off);
 *   elevator (2 tiles; state 0..4 = door closed .. fully open); door_frame (2 tiles, drawn over the opening on the north wall's face);
 *   sign (3 tiles; rects.sign = the text area, the render writes the name); mirror (1 tile; rects.glass = the reflective area);
 *   shelf_wall (2 tiles).
 * - pantry: counter (1x1; variants plain, drawers); counter_sink (1x1); coffee_machine (1x1 on a counter, used from the SOUTH, facing up;
 *   state 0 = idle, 1 = brewing); microwave (1x1); fridge (1x1 tall); vending_machine (1x1 tall and lit); cafe_table (1x1, round);
 *   cafe_chair (1x1 seat; the variant is the direction the sitter looks: up, down, left, right; front when up).
 * - lounge: sofa (3x1 seat; variant down faces the camera, up has its back to it, front = the backrest); armchair (1x1 seat, variants as
 *   cafe_chair); coffee_table (2x1); pingpong_table (3x2, the net vertical in the middle, players at the west and east ends); beanbag
 *   (1x1 seat; colour variants red, blue, yellow, green); arcade (1x1 arcade machine used from the south facing up; rects.screen = the
 *   screen).
 * - restroom: toilet_stall (2x2 stall; the character enters by the door on the SOUTH side and vanishes; front = the partition and door;
 *   state 0 = free, the door ajar; 1 = taken, the door closed and a red indicator); sink (1x1 with a cabinet, against the north wall).
 * - reception: reception_desk (3x1); bench (2x1 waiting bench, a seat facing down).
 * @typedef {'desk' | 'desk_back' | 'office_chair_front' | 'office_chair' | 'bookshelf' | 'filing_cabinet' | 'printer' | 'trash_bin'
 *   | 'plant_small' | 'plant_tall' | 'glass_partition' | 'binder_shelf' | 'meeting_table' | 'stool' | 'floor_lamp' | 'water_cooler'
 *   | 'whiteboard' | 'window' | 'clock' | 'poster' | 'painting' | 'tv' | 'light_switch' | 'elevator' | 'door_frame' | 'sign' | 'mirror'
 *   | 'shelf_wall' | 'counter' | 'counter_sink' | 'coffee_machine' | 'microwave' | 'fridge' | 'vending_machine' | 'cafe_table' | 'cafe_chair'
 *   | 'sofa' | 'armchair' | 'coffee_table' | 'pingpong_table' | 'beanbag' | 'arcade' | 'toilet_stall' | 'sink' | 'reception_desk' | 'bench'} FurnitureKind
 */

/**
 * @typedef {object} FurnitureDef
 * @property {'floor' | 'wall'} mount
 * @property {{ w: number; h: number }} footprint Floor: the tiles taken on the floor (w x h). Wall: the width in tiles on the wall's face (h ignored).
 * @property {boolean} blocks Floor: whether the tiles block the way. Seats do not block (the character "enters" them).
 * @property {boolean} [seat] It is a seat (a character may sit on it).
 * @property {readonly string[]} [variants]
 * @property {number} [states] The number of visual states (for example elevator 5, toilet_stall 2).
 */

/**
 * The catalogue of furniture. Anchoring (ax, ay) of the furniture sprites:
 * - mount 'floor': (ax, ay) is the BOTTOM CENTRE point of the footprint in the world, that is, (x0 + w*TILE/2, y0 + h*TILE) where (x0, y0) is
 *   the top left corner of the footprint. The sprite may extend upward (height) and a little to the sides.
 * - mount 'wall': (ax, ay) is the BOTTOM CENTRE point of the wall stretch, that is, on the baseboard line (the base of the wall's face).
 *   The sprite "floats" at the right height by itself.
 * Depth order: by the y of the anchor in the world (a larger y is drawn later).
 * @type {Readonly<Record<FurnitureKind, FurnitureDef>>}
 */
export const FURNITURE = {
  desk: { mount: 'floor', footprint: { w: 2, h: 1 }, blocks: true, variants: ['wood', 'white', 'dark'] },
  desk_back: { mount: 'floor', footprint: { w: 2, h: 1 }, blocks: true, variants: ['wood', 'white', 'dark'] },
  office_chair_front: { mount: 'floor', footprint: { w: 1, h: 1 }, blocks: false, seat: true, variants: ['black', 'blue', 'red', 'green', 'gray'] },
  office_chair: { mount: 'floor', footprint: { w: 1, h: 1 }, blocks: false, seat: true, variants: ['black', 'blue', 'red', 'green', 'gray'] },
  bookshelf: { mount: 'floor', footprint: { w: 2, h: 1 }, blocks: true },
  filing_cabinet: { mount: 'floor', footprint: { w: 1, h: 1 }, blocks: true },
  printer: { mount: 'floor', footprint: { w: 1, h: 1 }, blocks: true },
  trash_bin: { mount: 'floor', footprint: { w: 1, h: 1 }, blocks: true },
  plant_small: { mount: 'floor', footprint: { w: 1, h: 1 }, blocks: true, variants: ['fern', 'succulent', 'flower'] },
  plant_tall: { mount: 'floor', footprint: { w: 1, h: 1 }, blocks: true, variants: ['palm', 'ficus', 'monstera', 'bonsai'] },
  glass_partition: { mount: 'floor', footprint: { w: 1, h: 1 }, blocks: true, variants: ['h', 'v', 'end'] },
  binder_shelf: { mount: 'floor', footprint: { w: 1, h: 1 }, blocks: true },
  meeting_table: { mount: 'floor', footprint: { w: 3, h: 2 }, blocks: true },
  stool: { mount: 'floor', footprint: { w: 1, h: 1 }, blocks: false, seat: true },
  floor_lamp: { mount: 'floor', footprint: { w: 1, h: 1 }, blocks: true },
  water_cooler: { mount: 'floor', footprint: { w: 1, h: 1 }, blocks: true },
  whiteboard: { mount: 'wall', footprint: { w: 3, h: 0 }, blocks: false },
  window: { mount: 'wall', footprint: { w: 2, h: 0 }, blocks: false },
  clock: { mount: 'wall', footprint: { w: 1, h: 0 }, blocks: false },
  poster: { mount: 'wall', footprint: { w: 1, h: 0 }, blocks: false, variants: ['code', 'coffee', 'rocket', 'cat', 'bug', 'ship_it'] },
  painting: { mount: 'wall', footprint: { w: 2, h: 0 }, blocks: false },
  tv: { mount: 'wall', footprint: { w: 2, h: 0 }, blocks: false },
  light_switch: { mount: 'wall', footprint: { w: 1, h: 0 }, blocks: false, variants: ['on', 'off'] },
  elevator: { mount: 'wall', footprint: { w: 2, h: 0 }, blocks: false, states: 5 },
  door_frame: { mount: 'wall', footprint: { w: 2, h: 0 }, blocks: false },
  sign: { mount: 'wall', footprint: { w: 3, h: 0 }, blocks: false },
  mirror: { mount: 'wall', footprint: { w: 1, h: 0 }, blocks: false },
  shelf_wall: { mount: 'wall', footprint: { w: 2, h: 0 }, blocks: false },
  counter: { mount: 'floor', footprint: { w: 1, h: 1 }, blocks: true, variants: ['plain', 'drawers'] },
  counter_sink: { mount: 'floor', footprint: { w: 1, h: 1 }, blocks: true },
  coffee_machine: { mount: 'floor', footprint: { w: 1, h: 1 }, blocks: true, states: 2 },
  microwave: { mount: 'floor', footprint: { w: 1, h: 1 }, blocks: true },
  fridge: { mount: 'floor', footprint: { w: 1, h: 1 }, blocks: true },
  vending_machine: { mount: 'floor', footprint: { w: 1, h: 1 }, blocks: true },
  cafe_table: { mount: 'floor', footprint: { w: 1, h: 1 }, blocks: true },
  cafe_chair: { mount: 'floor', footprint: { w: 1, h: 1 }, blocks: false, seat: true, variants: ['up', 'down', 'left', 'right'] },
  sofa: { mount: 'floor', footprint: { w: 3, h: 1 }, blocks: false, seat: true, variants: ['down', 'up'] },
  armchair: { mount: 'floor', footprint: { w: 1, h: 1 }, blocks: false, seat: true, variants: ['up', 'down', 'left', 'right'] },
  coffee_table: { mount: 'floor', footprint: { w: 2, h: 1 }, blocks: true },
  pingpong_table: { mount: 'floor', footprint: { w: 3, h: 2 }, blocks: true },
  beanbag: { mount: 'floor', footprint: { w: 1, h: 1 }, blocks: false, seat: true, variants: ['red', 'blue', 'yellow', 'green'] },
  arcade: { mount: 'floor', footprint: { w: 1, h: 1 }, blocks: true },
  toilet_stall: { mount: 'floor', footprint: { w: 2, h: 2 }, blocks: true, states: 2 },
  sink: { mount: 'floor', footprint: { w: 1, h: 1 }, blocks: true },
  reception_desk: { mount: 'floor', footprint: { w: 3, h: 1 }, blocks: true },
  bench: { mount: 'floor', footprint: { w: 2, h: 1 }, blocks: false, seat: true },
};

/**
 * The floors: carpet (project rooms; uses the tint and tint2 of the room's theme), wood (the lounge), tile_check (the pantry, a checkerboard),
 * tile_white (the restroom), concrete (the corridor, polished concrete), marble (the reception), grass (outdoors), sidewalk (the outdoor
 * pavement) and street (the outdoor road; the render may draw the lane markings).
 * @typedef {'carpet' | 'wood' | 'tile_check' | 'tile_white' | 'concrete' | 'marble' | 'grass' | 'sidewalk' | 'street'} FloorKind
 */

/** @typedef {'plain' | 'stripes' | 'tiles' | 'wood_panel' | 'brick' | 'glass' | 'marble'} WallPattern */

/**
 * @typedef {object} WallStyle
 * @property {string} base The base colour of the wall's face.
 * @property {string} [trim] The colour of the details (the baseboard and the band).
 * @property {WallPattern} [pattern]
 * @property {boolean} [exterior] An outer wall of the building (a more sober tone, may have a brick or concrete texture).
 */

/**
 * @typedef {object} Doorway
 * @property {number} x The start of the opening in world px (absolute).
 * @property {number} w The width of the opening in px.
 */

/**
 * @typedef {object} RoomTheme
 * @property {string} carpet
 * @property {string} carpet2
 * @property {WallStyle} wall
 * @property {string} accent
 * @property {string} deskVariant
 * @property {string} chairVariant
 */
