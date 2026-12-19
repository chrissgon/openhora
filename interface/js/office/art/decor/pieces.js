// @ts-check
// Every piece of the world's dress (wireframe canvas UB-22 to UB-31), by a stable id: its size in art pixels, its number of frames and the function that
// paints a frame. A strip's frame 0 is its still frame, the one drawn under reduced motion (`stillFrame`). A costume piece is painted on a look the caller
// gives. Pure: a piece is a PixelBuf, with no DOM.

import { PixelBuf } from '../core/pixbuf.js';
import { figureIn } from './costumes.js';
import * as H from './holidays.js';
import * as S from './seasons.js';
import * as O from './outdoor.js';
import { outside, sampleRoom } from './scenes.js';

/** @typedef {import('../api.js').Appearance} Appearance */
/** @typedef {import('./costumes.js').Costume} Costume */

/**
 * A piece: `w` by `h` art pixels, `frames` frames (1 for a still piece), painted by `paint`; a costume piece needs the look of the figure that wears it.
 * @typedef {object} Piece
 * @property {number} w
 * @property {number} h
 * @property {number} frames
 * @property {Costume} [costume]
 * @property {(frame: number, look?: Appearance) => PixelBuf} paint
 */

/**
 * @param {number} w
 * @param {number} h
 * @param {(frame: number) => PixelBuf} paint
 * @param {number} [frames]
 * @returns {Piece}
 */
const piece = (w, h, paint, frames = 1) => ({ w, h, frames, paint });

/**
 * A figure in a costume item.
 * @param {Costume} costume
 * @returns {Piece}
 */
const costumed = (costume) => ({
  w: costume === 'frevo' ? 30 : 24,
  h: costume === 'frevo' ? 40 : 34,
  frames: 1,
  costume,
  paint: (_frame, look) => {
    if (!look) throw new Error('a costume piece is painted on a look');
    return figureIn(look, costume);
  },
});

/** @type {Readonly<Record<string, Piece>>} */
export const PIECES = Object.freeze({
  // Christmas (UB-22)
  'christmas.rug': piece(96, 64, H.christmasRug),
  'christmas.wall': piece(96, 32, H.christmasWall),
  'christmas.wall-lights': piece(96, 32, H.christmasWallLights, 2),
  'christmas.wreath': piece(24, 29, H.wreath),
  'christmas.elevator': piece(34, 49, H.christmasElevator),
  'christmas.window': piece(24, 15, H.christmasWindow, 3),
  'christmas.tree': piece(48, 64, H.christmasTree),
  'christmas.gifts': piece(32, 19, H.gifts),
  'christmas.gift': piece(17, 15, H.gift),
  'christmas.snow-pile': piece(28, 14, H.snowPile),
  'christmas.plant': piece(27, 40, H.christmasPlant),
  'christmas.santa': costumed('santa'),
  // Halloween (UB-23)
  'halloween.rug': piece(96, 64, H.halloweenRug),
  'halloween.wall': piece(96, 32, H.halloweenWall),
  'halloween.wall-lights': piece(96, 32, H.halloweenWallLights, 2),
  'halloween.elevator': piece(39, 39, H.halloweenElevator),
  'halloween.pumpkin': piece(28, 24, H.pumpkin),
  'halloween.ghost': piece(28, 38, H.ghost, 2),
  'halloween.bat': piece(39, 23, (f) => H.bat(f), 2),
  'halloween.witch': costumed('witch'),
  'halloween.pumpkin-hat': costumed('pumpkin'),
  'halloween.vampire': costumed('vampire'),
  // Carnival (UB-24)
  'carnival.rug': piece(96, 64, H.carnivalRug),
  'carnival.streamers': piece(96, 32, H.streamersWall),
  'carnival.pennants': piece(96, 32, H.pennantsWall),
  'carnival.ribbons': piece(96, 32, H.ribbonWall),
  'carnival.umbrellas': piece(48, 59, H.umbrellasCeiling),
  'carnival.floor-confetti': piece(64, 48, H.floorConfetti),
  'carnival.falling-confetti': piece(48, 40, H.fallingConfetti, 3),
  'carnival.mask': costumed('mask'),
  'carnival.frevo': costumed('frevo'),
  // Festa Junina (UB-25)
  'june.rug': piece(96, 64, H.juneRug),
  'june.flags': piece(96, 32, H.flagsWall),
  'june.lanterns': piece(47, 60, H.lanternsCeiling),
  'june.faceted': piece(19, 36, () => H.facetedLantern(false)),
  'june.faceted-lit': piece(23, 38, () => H.facetedLantern(true)),
  'june.accordion': piece(18, 27, H.accordionLantern),
  'june.bonfire': piece(26, 24, H.bonfire, 3),
  'june.straw-hat': costumed('straw'),
  // the seasons (UB-26 to UB-29)
  'spring.rug': piece(96, 64, S.springRug),
  'spring.wall': piece(96, 32, () => S.wallTint('spring')),
  'spring.window': piece(32, 24, S.springWindow, 3),
  'spring.overlay': piece(27, 40, S.springOverlay),
  'spring.plant': piece(27, 40, () => S.plantWith(S.springOverlay())),
  'spring.prop': piece(31, 18, S.wateringCan),
  'spring.crown': costumed('crown'),
  'summer.rug': piece(96, 64, S.summerRug),
  'summer.wall': piece(96, 32, () => S.wallTint('summer')),
  'summer.window': piece(32, 24, S.summerWindow),
  'summer.overlay': piece(27, 40, S.summerOverlay),
  'summer.plant': piece(27, 40, () => S.plantWith(S.summerOverlay())),
  'summer.prop': piece(39, 33, S.surfboard),
  'summer.sunglasses': costumed('sunglasses'),
  'autumn.rug': piece(96, 64, S.autumnRug),
  'autumn.wall': piece(96, 32, () => S.wallTint('autumn')),
  'autumn.window': piece(32, 24, S.autumnWindow, 3),
  'autumn.overlay': piece(27, 40, S.autumnOverlay),
  'autumn.plant': piece(27, 40, () => S.plantWith(S.autumnOverlay())),
  'autumn.prop': piece(48, 11, S.leafDrift),
  'autumn.beanie': costumed('beanie'),
  'winter.rug': piece(96, 64, S.winterRug),
  'winter.wall': piece(96, 32, () => S.wallTint('winter')),
  'winter.window': piece(32, 24, S.winterWindow, 3),
  'winter.overlay': piece(27, 40, S.winterOverlay),
  'winter.plant': piece(27, 40, () => S.plantWith(S.winterOverlay())),
  'winter.prop': piece(30, 37, S.snowman),
  'winter.snow-pile': piece(28, 14, H.snowPile),
  'winter.scarf': costumed('scarf'),
  // the sample room (2 times), plain and dressed
  'room.plain': piece(192, 160, () => sampleRoom(null)),
  'room.christmas': piece(192, 160, () => sampleRoom('christmas')),
  'room.halloween': piece(192, 160, () => sampleRoom('halloween')),
  'room.carnival': piece(192, 160, () => sampleRoom('carnival')),
  'room.june': piece(192, 160, () => sampleRoom('june')),
  'room.spring': piece(192, 160, () => sampleRoom('spring')),
  'room.summer': piece(192, 160, () => sampleRoom('summer')),
  'room.autumn': piece(192, 160, () => sampleRoom('autumn')),
  'room.winter': piece(192, 160, () => sampleRoom('winter')),
  // the outdoor pieces (UB-30)
  'out.lawn-snow': piece(64, 32, () => O.lawnPatch('snow')),
  'out.tree-snow': piece(36, 48, () => O.treeIn('snow')),
  'out.tree-lights': piece(36, 48, () => O.treeIn('lights')),
  'out.hedge-snow': piece(34, 16, () => O.hedgeIn('snow')),
  'out.snow-bank': piece(96, 20, O.snowBank),
  'out.lamp-lights': piece(10, 36, O.christmasLamp),
  'out.sign-wreath': piece(14, 34, O.signWithWreath),
  'out.path-lantern': piece(23, 17, O.pathLantern),
  'out.tree-cobweb': piece(36, 48, () => O.treeIn('cobweb')),
  'out.bat-small': piece(27, 13, O.smallBat),
  'out.lamp-halloween': piece(20, 34, O.halloweenLamp),
  'out.hedge-cobweb': piece(34, 16, () => O.hedgeIn('cobweb')),
  'out.hedge-pumpkin': piece(9, 9, O.hedgePumpkin),
  'out.tomb-rounded': piece(14, 16, () => O.tombstone('rounded')),
  'out.tomb-cross': piece(14, 16, () => O.tombstone('cross')),
  'out.lawn-dusk': piece(64, 32, () => O.lawnPatch('dusk')),
  'out.lamp-pair': piece(168, 33, () => O.lampPairCarnival()),
  'out.pave-confetti': piece(64, 32, () => O.pavementPatch('confetti')),
  'out.patio-line': piece(168, 37, () => O.patioLine()),
  'out.lawn-flowers': piece(64, 32, () => O.lawnPatch('flowers')),
  'out.tree-blossoms': piece(36, 48, () => O.treeIn('blossoms')),
  'out.lawn-plain': piece(64, 32, () => O.lawnPatch('plain')),
  'out.lawn-summer': piece(64, 32, () => O.lawnPatch('summer')),
  'out.sunflower': piece(9, 15, O.sunflower),
  'out.towel': piece(46, 26, O.beachTowel),
  'out.lawn-leaves': piece(64, 32, () => O.lawnPatch('leaves')),
  'out.tree-orange': piece(36, 48, () => O.treeIn('orange')),
  'out.tree-red': piece(36, 48, () => O.treeIn('red')),
  'out.tree-ochre': piece(36, 48, () => O.treeIn('ochre')),
  'out.tree-brown': piece(36, 48, () => O.treeIn('brown')),
  'out.pine-olive': piece(28, 48, () => O.pineIn('olive')),
  'out.pave-leaves': piece(64, 32, () => O.pavementPatch('leaves')),
  'out.hedge-olive': piece(34, 16, () => O.hedgeIn('olive')),
  'out.hedge-rust': piece(34, 16, () => O.hedgeIn('rust')),
  'out.hedge-ochre': piece(34, 16, () => O.hedgeIn('ochre')),
  'out.bed-dry': piece(30, 14, O.dryBed),
  'out.pine-snow': piece(28, 48, () => O.pineIn('snow')),
  // the outside of the building (UB-31), one picture a date
  'building.christmas': piece(1344, 584, () => outside('christmas')),
  'building.halloween': piece(1344, 584, () => outside('halloween')),
  'building.carnival': piece(1344, 584, () => outside('carnival')),
  'building.june': piece(1344, 584, () => outside('june')),
  'building.spring': piece(1344, 584, () => outside('spring')),
  'building.summer': piece(1344, 584, () => outside('summer')),
  'building.autumn': piece(1344, 584, () => outside('autumn')),
  'building.winter': piece(1344, 584, () => outside('winter')),
});

/**
 * The frame of a strip that is drawn: frame 0, the still frame, under reduced motion; otherwise the frame `n` wrapped round the strip.
 * @param {Piece} p
 * @param {number} n
 * @param {boolean} reduced
 */
export function stillFrame(p, n, reduced) {
  if (reduced || p.frames <= 1) return 0;
  return ((Math.floor(n) % p.frames) + p.frames) % p.frames;
}

/**
 * Paints a piece's frame: a buffer exactly `w` by `h` (a piece drawn smaller is centred in it).
 * @param {string} id
 * @param {number} [frame]
 * @param {Appearance} [look]
 * @returns {PixelBuf}
 */
export function paintPiece(id, frame = 0, look) {
  const p = PIECES[id];
  if (!p) throw new Error(`no piece ${id}`);
  const drawn = p.paint(stillFrame(p, frame, false), look);
  if (drawn.w === p.w && drawn.h === p.h) return drawn;
  const out = new PixelBuf(p.w, p.h);
  out.draw(drawn, Math.floor((p.w - drawn.w) / 2), Math.floor((p.h - drawn.h) / 2));
  return out;
}

