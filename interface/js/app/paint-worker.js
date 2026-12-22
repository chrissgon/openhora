// @ts-check
// The paint Worker (CITY-WORLD, 4 and 8.3): the job table of the city's heavy painters. It lives in `app/`, so no `office/` module imports `app/` (R2-m10), and it
// imports only pure painters (`office/art/**`, `office/building/paint.js`, `app/dress.js`'s uncached entry points): a test walks its import graph and fails on a
// DOM name. It keeps no picture buffer (R2-M2, amended by CITY-LOOK 6.5): every job paints again and its picture is the buffer it posts, which is transferred (the Worker holds nothing afterwards); the one thing it keeps is `compose.js`'s memo of each block's decor, plain data capped at 2 MB and dropped when a job of another plan comes.
//
// A job is plain data, `{ kind, ...arguments }`; the answer to a picture job is `{ w, h, data }` (`data` a Uint8ClampedArray over 4 bytes a pixel), the answer to
// `occluders` is `{ pieces }`, each piece the painter's `Occluder` with its `buf` as `{ w, h, data }`. A calendar dress is its id (a Worker job carries no function).
//
//   interior   { dress, plan }                                  the plan's interior, footprint-sized (`paintInteriorFresh`)
//   occluders  { dress, plan }                                  the floor pieces a figure stands behind (`paintOccludersFresh`)
//   facade     { w, seed, floors, lit, entranceX?, m?, dress, x?, y? }  `paintBuildingFacade`, already halved to the mip `m` (R3-M4)
//   ground     { tx, ty, slice, dress, m? }                     `paintGroundTile`, 512 by 512 at 1:1; with `m` 1/2 the tile is 1024 world px square, its four 512 tiles
//                                                               halved (`halve`) into one 512 by 512 picture (3.1); `slice` is the part of the plan the window reads (no decor: the Worker composes it)
//   low        { slice, dress, m, rect }                        `paintCityLow`
//
// Light is not a job: light tiles are painted on the main thread (R2-M3).
import { paintBuildingFacade } from "../office/art/city/facade.js";
import { paintCityLow, paintGroundTile } from "../office/art/city/ground.js";
import { halve } from "../office/art/city/mip.js";
import { PixelBuf } from "../office/art/core/pixbuf.js";
import { paintInteriorFresh, paintOccludersFresh } from "./dress.js";

/** @typedef {Pick<import("../office/art/core/pixbuf.js").PixelBuf, "w" | "h" | "data">} Painted a picture as plain data */
/** @typedef {Painted & { pieces?: any[] }} Answer a picture, or (for `occluders`) an empty picture with the pieces */
/** @typedef {{ kind: string, [key: string]: any }} Job */

/** The kinds of job, in the order of the table above. */
export const KINDS = Object.freeze(["interior", "occluders", "facade", "ground", "low"]);

/** @param {Painted} buf @returns {Painted} */
const picture = ({ w, h, data }) => ({ w, h, data });
/** The picture of nothing: what `occluders` answers beside its pieces. @type {() => Painted} */
const empty = () => picture(new PixelBuf(0, 0));

/** The 1/2 ground tile (1024 world px): its four 1:1 tiles, each halved, side by side. @param {any} job */
function halfGround(job) {
  const out = new PixelBuf(512, 512);
  for (let dy = 0; dy < 2; dy++) {
    for (let dx = 0; dx < 2; dx++) out.draw(halve(paintGroundTile({ tx: job.tx * 2 + dx, ty: job.ty * 2 + dy, slice: job.slice, dress: job.dress ?? null })), dx * 256, dy * 256);
  }
  return out;
}

/** @type {Record<string, (job: any) => Answer>} */
const TABLE = {
  interior: (job) => picture(paintInteriorFresh(job.dress ?? null, job.plan)),
  occluders: (job) => ({ ...empty(), pieces: paintOccludersFresh(job.dress ?? null, job.plan).map((o) => ({ ...o, buf: picture(o.buf) })) }),
  facade: (job) => picture(paintBuildingFacade({ w: job.w, seed: job.seed, floors: job.floors, lit: job.lit || [], entranceX: job.entranceX, m: job.m ?? 1, dress: job.dress ?? null, x: job.x, y: job.y })),
  ground: (job) => (job.m === 0.5 ? picture(halfGround(job)) : picture(paintGroundTile({ tx: job.tx, ty: job.ty, slice: job.slice, dress: job.dress ?? null }))),
  low: (job) => picture(paintCityLow(job.slice, job.dress ?? null, job.m, job.rect)),
};

/**
 * The buffers of an answer, each once (a buffer in the list twice makes the transfer fail).
 * @param {Answer} answer
 * @returns {ArrayBuffer[]}
 */
export function transferOf(answer) {
  /** @type {Set<ArrayBuffer>} */
  const out = new Set();
  if (answer.data && answer.data.byteLength) out.add(/** @type {ArrayBuffer} */ (answer.data.buffer));
  for (const p of answer.pieces || []) if (p.buf.data.byteLength) out.add(p.buf.data.buffer);
  return [...out];
}

/**
 * Runs one job.
 * @param {Job} job
 * @returns {Answer}
 */
export function runJob(job) {
  const paint = job && Object.prototype.hasOwnProperty.call(TABLE, job.kind) ? TABLE[job.kind] : null;
  if (!paint) throw new Error(`unknown paint job: ${job && job.kind}`);
  return paint(job);
}

/**
 * Answers one message of the service, `{ id, job }`, with `{ id, result, ms }` (the transfer list is the answer's buffers) or `{ id, error }` when the painter threw.
 * `ms` is the time the painter took, from `clock` (the Worker's own `performance.now`).
 * @param {{ id: number, job: Job }} message
 * @param {(answer: any, transfer?: ArrayBuffer[]) => void} post
 * @param {() => number} [clock]
 */
export function handle(message, post, clock = () => (typeof performance !== "undefined" ? performance.now() : 0)) {
  const t0 = clock();
  /** @type {Answer} */
  let result;
  try {
    result = runJob(message.job);
  } catch (e) {
    post({ id: message.id, error: e instanceof Error ? e.message : String(e) });
    return;
  }
  post({ id: message.id, result, ms: clock() - t0 }, transferOf(result));
}

// In a Worker: answer the service. Anywhere else (the page's inline service, a test) importing this file starts nothing.
const scope = /** @type {any} */ (globalThis);
if (typeof scope.WorkerGlobalScope !== "undefined" && scope instanceof scope.WorkerGlobalScope) {
  scope.onmessage = (/** @type {MessageEvent} */ e) => handle(e.data, (answer, transfer) => scope.postMessage(answer, transfer || []));
}
