// @ts-check
// The park, garden, wing and square templates of the city (CITY-LOOK 3.3 to 3.5) and the furniture of a project's patio (CL2c) as plain data, and the closed-form choices a block makes among them. New code,
// not ported. Pure: no clock, no random, no DOM, no import. Coordinates are lot-local px: x from the lot's west edge, y from the block's north edge.
/** A rect `[x, y, w, h]`, or an ellipse `[cx, cy, rx, ry]`. @typedef {[number, number, number, number]} Four */
/**
 * One template. `paths` and `rounds` (round plazas): gravel; a path that touches the block's edge makes a mouth. `paving`, `lawns`, `stripes`, `decks`, `beds`:
 * ground rects. `treebeds`: 48 by 48 beds, one tree each. `meadows`: lists of ellipses. `lake`: at most one, its shape is the block's. `rows`: `[x0, x1, y, step]`,
 * trees centred in the span (step 72). `hedges`: `[x0, x1, y]`, inner hedges. `copses`: trees on a staggered lattice inside an ellipse. `clusters`: `[cx, cy, n]`.
 * `items`, `singles`, `fill`: `[kind, x, y]` furniture and lamps, single trees, low fill. `spots`: the lawn spots for a dress.
 * @typedef {{ paths?: Four[], rounds?: Four[], paving?: Four[], lawns?: Four[], stripes?: Four[], decks?: Four[], beds?: Four[], treebeds?: [number, number][], meadows?: Four[][],
 *   lake?: { x: number, y: number, size: "large" | "medium" | "small" }, rows?: [number, number, number, number?][], copses?: Four[], clusters?: [number, number, number][], singles?: [string, number, number][],
 *   hedges?: [number, number, number][], items?: [string, number, number][], fill?: [string, number, number][], spots: Four[] }} Template
 */
export const PARK_W = 3456;
const C = 1728;
const mod = (/** @type {number} */ a, /** @type {number} */ n) => ((a % n) + n) % n;

/** The offsets of a cluster of trees: a template takes the first n of them. */
export const CLUSTER = Object.freeze(/** @type {[number, number][]} */ ([[0, 0], [-30, 16], [30, 12], [-4, 30], [26, -18]]));
/** The steps of a copse's lattice: along a row and between rows (odd rows are shifted by half a step). */
const COPSE_DX = 46;
const COPSE_DY = 26;
/**
 * The places of a copse of radii (rx, ry) about its centre, row by row: every place of the lattice that may be in the ellipse, with `inside` saying whether it is.
 * @param {number} rx @param {number} ry
 * @returns {{ x: number, y: number, inside: boolean }[]}
 */
export function copseLattice(rx, ry) {
  const out = [];
  for (let j = -Math.ceil(ry / COPSE_DY); j <= ry / COPSE_DY; j++) {
    for (let k = -Math.ceil(rx / COPSE_DX) - 1; k <= rx / COPSE_DX + 1; k++) {
      const x = k * COPSE_DX + (j & 1 ? COPSE_DX / 2 : 0);
      const y = j * COPSE_DY;
      out.push({ x, y, inside: (x / rx) ** 2 + (y / ry) ** 2 <= 1 });
    }
  }
  return out;
}

/** Half sizes of a lake's box: the least and the span the seed adds. */
export const LAKE_SIZE = Object.freeze({ large: Object.freeze([330, 80, 100, 14]), medium: Object.freeze([150, 40, 80, 14]), small: Object.freeze([96, 24, 52, 8]) });
/** The verge between the water and the walk, and the walk's width. */
export const VERGE = 30;
export const WALK = 24;

/** Five outlines of water, as ellipses in a unit box. @type {readonly (readonly Four[])[]} */
const FORMS = [
  [[-0.42, 0.12, 0.58, 0.66], [0.44, 0.16, 0.56, 0.62], [0, 0.42, 0.5, 0.5]],                       // kidney: a bay on the north side
  [[-0.52, -0.14, 0.46, 0.7], [0.52, 0.16, 0.46, 0.7], [0, 0, 0.34, 0.3]],                          // twin basins with a narrow waist
  [[-0.68, 0.34, 0.32, 0.5], [-0.24, -0.02, 0.4, 0.5], [0.24, 0.08, 0.4, 0.46], [0.68, -0.34, 0.32, 0.5]], // a long water that winds
  [[-0.3, 0, 0.66, 0.92], [0.5, -0.3, 0.46, 0.5]],                                                  // a round basin with a tail
  [[0, 0, 0.94, 0.78], [-0.5, 0.36, 0.42, 0.52], [0.46, -0.36, 0.46, 0.52]],                        // a broad lake (with an island when it is large)
];

/** The signature of a block's lake: 25 values, injective on any 5 by 5 window of blocks, and never the same five rows down a column, where the park template repeats. @param {{ x: number, y: number }} b */
export const lakeSig = (b) => mod(5 * b.x + b.y, 25);
/** The outline of a signature in the unit box: a form, and a cove at one of five places. @param {number} sig @returns {Four[]} */
export function lakeShape(sig) {
  const turn = Math.floor(sig / 5);
  const form = mod((sig % 5) + 2 * turn, 5);
  const a = ((18 + 72 * turn) * Math.PI) / 180;
  /** @type {Four[]} */
  const raw = [...FORMS[form].map((p) => /** @type {Four} */ ([...p])), [Math.cos(a) * 0.8, Math.sin(a) * 0.8, 0.34, 0.42]];
  const x0 = Math.min(...raw.map((p) => p[0] - p[2]));
  const x1 = Math.max(...raw.map((p) => p[0] + p[2]));
  const y0 = Math.min(...raw.map((p) => p[1] - p[3]));
  const y1 = Math.max(...raw.map((p) => p[1] + p[3]));
  return raw.map(([x, y, rx, ry]) => [(2 * (x - x0)) / (x1 - x0) - 1, (2 * (y - y0)) / (y1 - y0) - 1, (2 * rx) / (x1 - x0), (2 * ry) / (y1 - y0)]);
}
/** Whether a signature's lake is the broad form, which has an island when it is large. */
export const islandOf = (/** @type {number} */ sig) => mod((sig % 5) + 2 * Math.floor(sig / 5), 5) === 4;

const belts = (/** @type {number} */ W) => /** @type {[number, number, number][]} */ ([[0, W, 96], [0, W, 544]]);

/** @type {Record<string, Template>} */
export const PARKS = {
  promenade: {
    paths: [[0, 280, PARK_W, 32], [1140, 0, 24, 592], [2292, 0, 24, 592]],
    rounds: [[1152, 296, 84, 62], [2304, 296, 84, 62]],
    beds: [[180, 158, 224, 40], [764, 158, 224, 40], [1376, 412, 224, 40], [1856, 412, 224, 40], [2468, 158, 224, 40], [3052, 158, 224, 40]],
    rows: [...belts(PARK_W), [24, 1044, 268], [1278, 2178, 268], [2412, 3432, 268], [24, 1044, 364], [1278, 2178, 364], [2412, 3432, 364]],
    copses: [[584, 178, 120, 40], [2872, 178, 120, 40], [300, 446, 170, 44], [860, 446, 150, 44], [2590, 446, 150, 44], [3160, 446, 170, 44], [1420, 168, 130, 44], [2036, 168, 130, 44]],
    items: [...[1152, 2304].flatMap((x) => /** @type {[string, number, number][]} */ ([["bench", x - 58, 230], ["bench", x + 58, 230], ["bench", x - 58, 368], ["bench", x + 58, 368], ["planter", x - 84, 254], ["planter", x + 84, 254], ["planter", x - 84, 350], ["planter", x + 84, 350], ["lamp", x - 26, 226], ["lamp", x + 26, 226], ["lamp", x - 26, 396], ["lamp", x + 26, 396]])),
      ...[318, 894, 1476, 1980, 2562, 3138].map((x) => /** @type {[string, number, number]} */ (["lamp", x, 348])), ["bench", 1692, 270], ["bench", 1764, 270], ["bench", 606, 270], ["bench", 2850, 270]],
    spots: [[1648, 110, 160, 96], [500, 400, 160, 84], [2796, 400, 160, 84]],
  },
  lake: {
    lake: { x: 1152, y: 282, size: "large" },
    // the two paths that meet at the lake stop short of its middle (under the water, where nothing shows), so the island's pieces can stand
    paths: [[0, 284, 1070, 24], [1254, 284, PARK_W - 1254, 24], [1140, 330, 24, 262], [2292, 0, 24, 592]],
    rows: belts(PARK_W),
    copses: [[330, 196, 210, 60], [300, 410, 190, 62], [1760, 200, 180, 58], [2060, 420, 150, 58], [2600, 190, 190, 58], [3060, 420, 220, 62], [3140, 180, 170, 46]],
    clusters: [[640, 180, 5], [600, 440, 4], [1640, 430, 4], [2480, 440, 5], [2830, 230, 4]],
    items: [["bench", 1100, 474], ["bench", 1204, 474], ["bench", 1010, 474], ["bench", 1294, 474], ["bench", 1980, 274], ["bench", 2700, 274], ["bench", 440, 274], ["lamp", 668, 276], ["lamp", 1636, 276], ["lamp", 2278, 274], ["lamp", 2330, 346], ["lamp", 3000, 276], ["lamp", 220, 276], ["lamp", 1126, 490], ["lamp", 1178, 490]],
    fill: [["flowers", 2262, 200], ["flowers", 2346, 200], ["bush", 2090, 230], ["bush", 2700, 360], ["rock", 2730, 366], ["bush", 100, 250], ["bush", 1860, 360], ["rock", 1838, 364]],
    spots: [[1700, 350, 160, 96], [2680, 380, 160, 96]],
  },
  garden: {
    paths: [[0, 280, PARK_W, 32], [C - 16, 0, 32, 592], [852, 0, 24, 592], [2580, 0, 24, 592]],
    rounds: [[C, 296, 92, 70]],
    beds: [[C - 40, 266, 80, 60], ...[180, 420, 660].flatMap((d) => [-1, 1].flatMap((s) => [170, 366].map((y) => /** @type {Four} */ ([C + s * d - 80, y, 160, 56]))))],
    rows: [[0, 836, 96], [2620, PARK_W, 96], [0, 836, 544], [2620, PARK_W, 544], [900, 1700, 92, 96], [1756, 2560, 92, 96], [900, 1700, 548, 96], [1756, 2560, 548, 96], [24, 840, 268], [2616, 3432, 268], [24, 840, 364], [2616, 3432, 364]],
    hedges: [[892, 1700, 146], [1756, 2564, 146], [892, 1700, 460], [1756, 2564, 460], [912, 1616, 262], [1840, 2544, 262], [912, 1616, 336], [1840, 2544, 336]],
    copses: [[200, 176, 150, 40], [640, 450, 150, 40], [2816, 450, 150, 40], [3250, 176, 150, 40]],
    items: [...[-1, 1].flatMap((s) => /** @type {[string, number, number][]} */ ([["bench", C + s * 60, 222], ["bench", C + s * 60, 384], ["lamp", C + s * 30, 216], ["lamp", C + s * 30, 420], ["planter", C + s * 300, 206], ["planter", C + s * 540, 206], ["planter", C + s * 300, 402], ["planter", C + s * 540, 402], ["planter", C + s * 770, 206], ["planter", C + s * 770, 402], ["lamp", C + s * 840, 276], ["lamp", C + s * 902, 276], ["bench", C + s * 1332, 270]]))],
    spots: [[560, 116, 160, 96], [2736, 116, 160, 96], [140, 380, 160, 96], [3156, 380, 160, 96]],
  },
  grove: {
    paths: [[0, 284, PARK_W, 24], [1716, 0, 24, 592]],
    rounds: [[C, 296, 84, 64]],
    stripes: [[960, 112, 640, 160], [960, 320, 640, 160], [1856, 112, 640, 160], [1856, 320, 640, 160]],
    rows: [...belts(PARK_W), ...[[964, 1600], [1856, 2492]].flatMap(([a, b]) => [168, 240, 392, 464].map((y) => /** @type {[number, number, number]} */ ([a, b, y])))],
    copses: [[330, 190, 280, 74], [780, 176, 130, 56], [250, 420, 220, 66], [690, 420, 180, 62], [2700, 180, 170, 60], [3120, 190, 280, 74], [2760, 420, 220, 66], [3220, 420, 190, 62]],
    items: [["bench", 1660, 230], ["bench", 1796, 230], ["bench", 1660, 380], ["bench", 1796, 380], ["lamp", 1700, 222], ["lamp", 1756, 222], ["lamp", 1700, 410], ["lamp", 1756, 410], ["lamp", 480, 276], ["lamp", 912, 276], ["lamp", 2544, 276], ["lamp", 2976, 276], ["bench", 700, 274], ["bench", 2760, 274]],
    fill: [["bush", 560, 262], ["bush", 88, 262], ["rock", 112, 264], ["bush", 2620, 340], ["bush", 3380, 340], ["rock", 478, 336]],
    spots: [[460, 340, 128, 72], [2920, 330, 128, 72], [1600, 110, 100, 60], [1756, 110, 100, 60]],
  },
  meadow: {
    lake: { x: 2496, y: 228, size: "medium" },
    paths: [[0, 380, PARK_W, 24], [948, 236, 24, 356], [2484, 260, 24, 332]],
    decks: [[800, 150, 320, 112]],
    meadows: [[[340, 220, 230, 66], [500, 268, 150, 50]], [[1560, 210, 220, 60], [1390, 262, 150, 48]], [[3120, 240, 200, 66], [3000, 290, 150, 44]], [[1800, 462, 260, 34]]],
    rows: belts(PARK_W),
    copses: [[250, 456, 180, 36], [640, 190, 90, 60], [1960, 190, 150, 60], [1330, 460, 170, 34], [3180, 458, 180, 34], [2880, 160, 90, 40]],
    clusters: [[1220, 250, 4], [660, 460, 4], [2230, 450, 4], [2850, 340, 3], [170, 300, 3], [1760, 330, 4], [3340, 330, 4]],
    items: [...[-108, -36, 36, 108].flatMap((d, i) => /** @type {[string, number, number][]} */ ([["table", 960 + d, i % 2 ? 196 : 200], ["table", 960 + d, i % 2 ? 252 : 248]])), ["planter", 780, 180], ["planter", 780, 252], ["planter", 1140, 180], ["planter", 1140, 252], ["lamp", 936, 372], ["lamp", 984, 372], ["lamp", 2470, 470], ["lamp", 2522, 470], ["lamp", 480, 372], ["lamp", 1536, 372], ["lamp", 2016, 372], ["lamp", 3024, 372], ["bench", 1080, 370], ["bench", 840, 370], ["bench", 1650, 370], ["bench", 380, 370], ["bench", 2436, 456], ["bench", 2556, 456], ["bench", 3120, 370]],
    fill: [["bush", 560, 330], ["bush", 1500, 330], ["rock", 1524, 334], ["bush", 2990, 340], ["rock", 2110, 330], ["bush", 2084, 320]],
    spots: [[430, 420, 150, 64], [2680, 420, 150, 64], [2090, 420, 100, 64]],
  },
};
export const PARK_TEMPLATES = Object.freeze(["promenade", "lake", "garden", "grove", "meadow"]);
/** A park block's template. Blocks that share an edge differ. */
export const parkTemplate = (/** @type {{ x: number, y: number }} */ b) => PARK_TEMPLATES[mod(2 * b.x + 3 * b.y + 1, 5)];
export const GARDEN_TEMPLATES = Object.freeze(["pondGarden", "flowerGarden", "grove", "cafe"]);
/**
 * A side garden's template (`side` 0 west, 1 east): the two of a block differ. Project rows repeat every 4 rows of blocks, and 3 * 4 is 0 modulo 4, so every second
 * group of 4 rows swaps the two sides: a project and the one 4 rows away have different gardens. One repeat within 4 rows remains: a project's lower row and the
 * next upper one, 3 rows down across the parks, may both take the grove or both the pond garden; the two lakes still differ in shape.
 * @param {{ x: number, y: number }} b @param {number} side
 */
export const gardenTemplate = (b, side) => GARDEN_TEMPLATES[mod((mod(Math.floor(b.y / 4), 2) ? 1 - side : side) + 2 * b.x + 3 * b.y + 2, 4)];

/**
 * The walk of a garden from the sidewalk on its street side (`side` 0 west, 1 east) to `short` px before its far end, where a plaza or a bed stands, so that it
 * starts at a mouth and ends somewhere.
 * @param {number} W @param {number} side @param {number} short @returns {{ path: Four, end: number }}
 */
const walkIn = (W, side, short) => {
  const end = side === 0 ? W - short : short;
  return { path: side === 0 ? [0, 284, end, 24] : [end, 284, W - end, 24], end };
};
/** The four garden templates of a lawn W wide (640 to 1280), about the axis `c` (the middle, on the sidewalk's 96 px grid), on the block's `side`. @type {Record<string, (W: number, c: number, side: number) => Template>} */
export const GARDENS = {
  pondGarden: (W, c) => ({
    lake: { x: c, y: 284, size: "medium" },
    paths: [[c - 12, 284, 24, 308]],
    rows: belts(W),
    copses: [[(c - 230) / 2, 200, (c - 230) / 2 - 24, 54], [W - (W - c - 230) / 2, 200, (W - c - 230) / 2 - 24, 54]],
    clusters: W < 1100 ? [] : [[c - 250, 430, 4], [c + 250, 430, 4]],
    items: [["bench", c - 40, 446], ["bench", c + 40, 446], ["lamp", c - 26, 490], ["lamp", c + 26, 490], ["planter", c - 74, 462], ["planter", c + 74, 462]],
    fill: [["flowers", c - 56, 482], ["flowers", c + 56, 482], ["bush", c - 270, 330], ["bush", c + 262, 330], ["rock", c + 284, 334]],
    spots: W < 1100 ? [[c - 254, 452, 128, 72], [c + 126, 452, 128, 72]] : [[Math.round(c * 0.22), 340, 128, 84], [W - Math.round((W - c) * 0.22) - 128, 340, 128, 84]],
  }),
  flowerGarden: (W, c, side) => {
    const walk = walkIn(W, side, 150);
    const n = Math.max(1, Math.floor((Math.min(c, W - c) - 60) / 180));
    const xs = Array.from({ length: n }, (_, i) => 110 + 180 * i).flatMap((d) => [c - d, c + d]);
    return {
      paths: [walk.path, [c - 12, 284, 24, 308]],
      rounds: [[c, 296, 64, 50]],
      beds: [[c - 28, 276, 56, 40], [walk.end - 28, 276, 56, 40], ...xs.flatMap((x) => [172, 388].map((y) => /** @type {Four} */ ([x - 64, y, 128, 48])))],
      rows: belts(W),
      hedges: [[c - 90 - 180 * n, c + 90 + 180 * n, 150], [c - 90 - 180 * n, c - 20, 462], [c + 20, c + 90 + 180 * n, 462]],
      items: [["bench", c - 46, 236], ["bench", c + 46, 236], ["lamp", c - 78, 278], ["lamp", c + 78, 278], ["lamp", c - 26, 382], ["lamp", c + 26, 382], ...xs.slice(0, 2 * n - 2).flatMap((x) => [220, 436].map((y) => /** @type {[string, number, number]} */ (["planter", x + (x < c ? -90 : 90), y])))],
      singles: xs.map((x) => /** @type {[string, number, number]} */ (["tree", x, 368])),
      spots: [[8, 330, 96, 84], [W - 104, 330, 96, 84]],
    };
  },
  grove: (W, c, side) => ({
    paths: [walkIn(W, side, 80).path, [c - 12, 296, 24, 296]],
    rounds: [[walkIn(W, side, 80).end, 296, 52, 40]],
    stripes: [[24, 112, W - 48, 160]],
    rows: [...belts(W), [24, W - 24, 176], [60, c - 90, 248], [c + 90, W - 60, 248]],
    copses: [[c / 2 - 30, 430, c / 2 - 70, 56], [W - (W - c) / 2 + 30, 430, (W - c) / 2 - 70, 56]],
    items: [["bench", c - 60, 274], ["bench", c + 60, 274], ["lamp", c - 26, 276], ["lamp", c + 26, 276], ["lamp", side === 0 ? 40 : 14, 276], ["lamp", side === 0 ? W - 14 : W - 40, 276], ["lamp", c - 26, 470], ["lamp", c + 26, 470]],
    fill: [["bush", c - 50, 400], ["bush", c + 50, 400], ["flowers", c - 40, 430], ["flowers", c + 40, 430]],
    spots: [[c - 190, 320, 128, 72], [c + 62, 320, 128, 72]],
  }),
  cafe: (W, c) => ({
    paths: [[c - 12, 326, 24, 266]],
    decks: [[c - 144, 200, 288, 124]],
    rows: belts(W),
    copses: [[(c - 170) / 2, 210, (c - 170) / 2 - 24, 60], [W - (W - c - 170) / 2, 210, (W - c - 170) / 2 - 24, 60]],
    clusters: [[c - 170, 440, 4], [c + 170, 440, 4]],
    items: [...[-96, -32, 32, 96].flatMap((d) => /** @type {[string, number, number][]} */ ([["table", c + d, 248], ["table", c + d, 306]])), ["planter", c - 162, 232], ["planter", c - 162, 318], ["planter", c + 162, 232], ["planter", c + 162, 318], ["lamp", c - 26, 372], ["lamp", c + 26, 372], ["bench", c - 40, 400], ["bench", c + 40, 400], ["lamp", c - 26, 490], ["lamp", c + 26, 490]],
    fill: [["flowers", c - 34, 440], ["flowers", c + 34, 440]],
    spots: [[Math.round(c * 0.2), 360, 128, 84], [W - Math.round((W - c) * 0.2) - 128, 360, 128, 84]],
  }),
};
/** The first look of a small lawn, about the axis `c`. @param {number} W @param {number} c @returns {Template} */
const westLawn = (W, c) => ({
  paths: [[c - 12, 262, 24, 330]],
  rounds: [[c, 262, 56, 42]],
  rows: belts(W),
  beds: [[c - 84, 440, 60, 36], [c + 24, 440, 60, 36]],
  copses: [[(c - 60) / 2, 190, (c - 60) / 2 - 12, 48], [W - (W - c - 60) / 2, 190, (W - c - 60) / 2 - 12, 48]],
  clusters: [[c > W / 2 ? c + 84 : c - 84, 340, 3], ...(W - c > 230 ? [/** @type {[number, number, number]} */ ([W - 70, 400, 4])] : []), ...(c > 230 ? [/** @type {[number, number, number]} */ ([70, 400, 4])] : [])],
  items: [["bench", c - 26, 214], ["bench", c + 26, 214], ["lamp", c - 26, 344], ["lamp", c + 26, 344]],
  spots: [[c > W / 2 ? c - 146 : c + 18, 344, 128, 72]],
});
/**
 * The third look: a walk ends in a cross walk with a small round plaza at each end and one bed north of it, behind a small orchard: trees in two staggered rows.
 * Its arms keep 36 px from the lot's edges at every axis.
 * @param {number} W @param {number} c @returns {Template}
 */
const crossLawn = (W, c) => {
  const half = Math.min(96, c - 36, W - c - 36);
  const trees = Math.floor((W - 80) / 56) + 1;
  const first = Math.round((W - (trees - 1) * 56) / 2);
  return {
    paths: [[c - 12, 372, 24, 220], [c - half, 360, 2 * half, 24]],
    rounds: [[c - half, 372, 30, 24], [c + half, 372, 30, 24]],
    rows: belts(W),
    beds: [[c - 48, 296, 96, 36]],
    singles: Array.from({ length: trees }, (_, k) => /** @type {[string, number, number]} */ (["tree", first + 56 * k, k % 2 ? 252 : 196])),
    clusters: [...(W - c > 230 ? [/** @type {[number, number, number]} */ ([W - 70, 470, 4])] : []), ...(c > 230 ? [/** @type {[number, number, number]} */ ([70, 470, 4])] : [])],
    items: [["lamp", c - 66, 344], ["lamp", c + 66, 344], ["bench", c - half, 430], ["bench", c + half, 430]],
    spots: [[c > W / 2 ? c - 146 : c + 18, 440, 128, 72]],
  };
};
/**
 * A garden under 640 px of lawn, about the axis `c`, in one of three looks (`lawnLook` chooses): a walk to a round plaza with a small bed on each side of the way
 * (0), a walk that ends at one long bed (1), or a cross walk between two small plazas (2).
 * @param {number} W @param {number} c @param {number} look @returns {Template}
 */
export const SIDE_LAWN = (W, c, look) => {
  if (look === 2) return crossLawn(W, c);
  const west = westLawn(W, c);
  if (look === 0) return west;
  return {
    ...west,
    paths: [[c - 12, 290, 24, 302]],
    rounds: [],
    beds: [[c - 56, 256, 112, 40]],
    items: [["bench", c - 46, 330], ["bench", c + 46, 330], ["lamp", c - 26, 440], ["lamp", c + 26, 440]],
    fill: [["flowers", c - 46, 470], ["flowers", c + 46, 470]],
  };
};
/**
 * The look of every `SIDE_LAWN`, by block and side (0 west, 1 east; the lawn beside a patio is the east side). Along a row the gardens are the sequence 2x + side,
 * so the two of a block, two that face each other across a street and the same side of the next block differ; down a column the two rows of a pair, a lower row and
 * the next upper one (3 rows down) and projects 4 rows apart differ too.
 * @param {{ x: number, y: number }} b @param {number} side
 */
export const lawnLook = (b, side) => mod(2 * b.x + side + b.y + Math.floor(b.y / 4), 3);
/**
 * Which of two looks the lawn of an east garden with a patio and under 640 px in all takes (9 and 10 columns: the patio stands in the lawn). Project rows repeat
 * every 4 rows of blocks, so the row's group of 4 is part of the choice. It differs from the next block's along a row, in the other row of a pair and 4 rows away.
 * Two looks cannot do all of it: a project's lower row and the next upper one, 3 rows down, always take the same one, as do projects 8 rows apart.
 * @param {{ x: number, y: number }} b
 */
export const eastLawn = (b) => mod(b.x + b.y + Math.floor(b.y / 4), 2);
/** The way in to a patio, from the deck's front opening to the sidewalk: 24 px wide on the opening's centre, in the patio lot's px (the lot's `y` is the block's). */
export const PATIO_WAY = /** @type {Four} */ ([118, 493, 24, 99]);
/**
 * A garden of 320 to 640 px that holds the patio (260 px at its west edge), in one of two looks: trees behind the patio and, where there is room, beside it (0), or
 * two groves about a clearing with a long bed behind the deck (1).
 * @param {number} W @param {number} look @returns {Template}
 */
export const PATIO_LAWN = (W, look) => {
  if (!look) {
    return {
      rows: belts(W),
      copses: [[W / 2, 180, W / 2 - 20, 52]],
      clusters: W >= 400 ? [[(W + 260) / 2, 340, 5], [(W + 260) / 2 + 30, 440, 4]] : [[W - 56, 380, 4]],
      spots: [[W / 2 - 64, 252, 128, 64]],
    };
  }
  const rx = Math.round(W * 0.17) - 8;
  return {
    rows: belts(W),
    copses: [[rx + 12, 190, rx, 56], [W - rx - 12, 190, rx, 56]],
    beds: [[W / 2 - 56, 244, 112, 36]],   // it ends north of June's flag line, whose picture starts at local y 294
    clusters: W >= 400 ? [[(W + 260) / 2, 420, 5]] : [[W - 56, 450, 4]],
    spots: [[W / 2 - 64, 160, 128, 64]],
  };
};
/** A lawn under 256 px. */
export const STRIP = (/** @type {number} */ W) => /** @type {Template} */ ({ rows: belts(W), spots: [] });
/** What stands on the plaza lot besides the fountain, its benches and its corners. @type {Template} */
export const PLAZA = {
  treebeds: [288, 416, 736, 864].flatMap((x) => /** @type {[number, number][]} */ ([[x, 168], [x, 432]])),
  items: [352, 800].flatMap((x) => /** @type {[string, number, number][]} */ ([["bench", x, 174], ["bench", x, 438]])).concat([["planter", 440, 262], ["planter", 712, 262], ["planter", 440, 346], ["planter", 712, 346]]),
  spots: [],
};
/** A wing of the square (1152 wide). @type {Template} */
export const WING = {
  paving: [[0, 0, 1152, 592]],
  paths: [],
  lawns: [[96, 80, 432, 144], [624, 80, 432, 144], [96, 372, 432, 144], [624, 372, 432, 144]],
  beds: [[232, 132, 160, 40], [760, 132, 160, 40], [232, 424, 160, 40], [760, 424, 160, 40]],
  treebeds: [192, 384, 576, 768, 960].flatMap((x) => /** @type {[number, number][]} */ ([[x, 256], [x, 340]])),
  hedges: [[100, 524, 98], [628, 1052, 98], [100, 524, 514], [628, 1052, 514]],
  singles: [[124, 188], [500, 188], [652, 188], [1028, 188], [124, 480], [500, 480], [652, 480], [1028, 480]].map(([x, y]) => /** @type {[string, number, number]} */ (["tree", x, y])),
  items: [288, 480, 672, 864].flatMap((x) => /** @type {[string, number, number][]} */ ([["bench", x, 262], ["bench", x, 346]])).concat([["lamp", 80, 60], ["lamp", 576, 60], ["lamp", 1072, 60], ["lamp", 80, 560], ["lamp", 576, 560], ["lamp", 1072, 560], ["planter", 76, 250], ["planter", 76, 346], ["planter", 1076, 250], ["planter", 1076, 346]]),
  spots: [[372, 470, 96, 16], [900, 470, 96, 16]],
};
/** What stands on a project's patio (260 by 170), as `[kind, x, foot y]` from its north-west corner. The dress's pieces keep their places: June's bonfire
 * (115 to 141, 50 to 74) between the two pairs of tables, summer's towel (80 to 126, 118 to 144) beside the west umbrella; the front is open from x 90 to 170. */
export const TERRACE = /** @type {[string, number, number][]} */ ([
  ...[26, 52, 78, 104, 130, 156, 182, 208, 234].map((x) => ["planter", x, 24]),
  ...[36, 80, 180, 224].map((x) => ["table", x, 72]),
  ["parasol", 60, 130], ["parasol", 190, 130], ["bench", 29, 134], ["bench", 221, 134],
  ...[26, 52, 78, 182, 208, 234].map((x) => ["planter", x, 163]),
]);
/** The two lamp posts of a patio, as `[x, foot y]` from the deck's north-west corner: one on the inner side of each umbrella, facing the way in. */
export const PATIO_LAMPS = /** @type {[number, number][]} */ ([[88, 113], [162, 113]]);
