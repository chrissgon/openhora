// @ts-check
// The page's one entry to the world's dress: which dress a day has (the calendar's rule on the clock's local day, the project's language or the default region,
// and the hemisphere of the clock's time zone), the outside of the building painted for it, the art of its rooms, and the costumes its figures wear. The
// building, the phone and the city all read it. Pure: no page object, no clock of its own, no storage; the clock, the language and the preferences come from the caller.

import { DEFAULT_REGION, rowOf, rowOn } from "../office/dress/calendar.js";
import { outsideGeo, outsideWith } from "../office/art/decor/scenes.js";
import { glassOf, keepGlass, paintInterior, paintOccluders } from "../office/building/paint.js";
import { fnv1a32 } from "../office/hash.js";

/**
 * @typedef {import("../office/art/decor/scenes.js").RoomArt} RoomArt
 * @typedef {import("../screens/building_view.js").Pixels} Pixels
 * @typedef {import("../screens/building_view.js").BuildingWorld} BuildingWorld
 * @typedef {{ now?: string, offset_minutes?: number, zone?: string | null }} DressClock
 * @typedef {{ accessory?: import("../office/art/api.js").Accessory, accessoryColor?: string }} CostumeLook
 */

/**
 * The time zones of the southern hemisphere (the equatorial ones where this list puts them; every Brazilian zone counts as south). An entry that ends in a
 * slash is a prefix.
 */
export const SOUTH_ZONES = Object.freeze([
  "America/Sao_Paulo", "America/Bahia", "America/Fortaleza", "America/Recife", "America/Maceio", "America/Belem", "America/Araguaina", "America/Cuiaba",
  "America/Campo_Grande", "America/Porto_Velho", "America/Rio_Branco", "America/Manaus", "America/Eirunepe", "America/Noronha", "America/Santarem",
  "America/Boa_Vista", "Brazil/", "America/Argentina/", "America/Santiago", "America/Punta_Arenas", "America/Montevideo", "America/Asuncion", "America/La_Paz",
  "America/Lima", "Pacific/Easter", "Pacific/Auckland", "Pacific/Chatham", "Pacific/Fiji", "Australia/", "Africa/Johannesburg", "Africa/Maputo",
  "Africa/Harare", "Africa/Lusaka", "Africa/Windhoek", "Africa/Gaborone", "Africa/Maseru", "Africa/Mbabane", "Africa/Luanda", "Africa/Lubumbashi",
  "Africa/Dar_es_Salaam", "Indian/Antananarivo", "Indian/Mauritius", "Indian/Reunion", "Asia/Jakarta", "Asia/Makassar", "Asia/Jayapura", "Asia/Dili",
  "Antarctica/", "Africa/Blantyre", "Africa/Kinshasa", "Africa/Kigali", "Africa/Bujumbura", "Pacific/Port_Moresby", "Pacific/Noumea", "Pacific/Tongatapu",
  "Pacific/Apia", "Pacific/Efate", "Pacific/Tahiti", "Pacific/Rarotonga", "Pacific/Norfolk", "Indian/Mayotte", "Indian/Comoro", "Atlantic/St_Helena",
  "Atlantic/South_Georgia", "Atlantic/Stanley",
]);

const NORTH_AREAS = ["Europe/", "Asia/", "America/", "Africa/", "Atlantic/", "Arctic/", "Pacific/", "Indian/"];

/**
 * The hemisphere of an IANA time zone: south when the list holds it, north when it is a zone of a named area the list does not hold, else null (UTC, Etc/...).
 * @param {string | null | undefined} zone
 * @returns {'north' | 'south' | null}
 */
export function hemisphereOfZone(zone) {
  if (typeof zone !== "string" || !zone) return null;
  if (SOUTH_ZONES.some((entry) => (entry.endsWith("/") ? zone.startsWith(entry) : zone === entry))) return "south";
  return NORTH_AREAS.some((area) => zone.startsWith(area)) ? "north" : null;
}

/**
 * The dress of the clock's local day: the id of the calendar's row, or null when seasons are off, the clock gives no day, or no row holds the day. A missing
 * language gives the default region's festivities and the season. `hemisphere` is an override for tests; the page passes none.
 * @param {{ clock?: DressClock | null, language?: string | null, seasons?: boolean, hemisphere?: 'north' | 'south' | 'auto', region?: string }} input
 * @returns {string | null}
 */
export function dressFor({ clock = null, language = null, seasons = true, hemisphere = "auto", region = DEFAULT_REGION }) {
  if (!seasons || !clock || typeof clock.now !== "string") return null;
  const at = Date.parse(clock.now);
  if (!Number.isFinite(at)) return null;
  const local = new Date(at + (typeof clock.offset_minutes === "number" ? clock.offset_minutes : 0) * 60000);
  const date = { y: local.getUTCFullYear(), m: local.getUTCMonth() + 1, d: local.getUTCDate() };
  const hemi = hemisphere === "north" || hemisphere === "south" ? hemisphere : hemisphereOfZone(clock.zone);
  const lang = typeof language === "string" && language !== "" ? language : null;
  const row = rowOn(date, { lang, hemisphere: hemi, region });
  return row ? row.id : null;
}

/** @type {Map<string, Pixels>} */
const painted = new Map();

/**
 * The outside of the building plain (no id, or an id the calendar lacks) or dressed for a row, painted once for the page and kept.
 * @param {string | null} id
 * @returns {Pixels}
 */
export function paintDress(id) {
  const key = id || "plain";
  let pixels = painted.get(key);
  if (!pixels) {
    const row = rowOf(id);
    pixels = /** @type {Pixels} */ (outsideWith(row ? row.art : null));
    painted.set(key, pixels);
  }
  return pixels;
}

/** @type {Map<string, Pixels>} */
const paintedPlans = new Map();
/** The building pictures kept at most (the oldest goes first). */
const PLANS_KEPT = 8;

/**
 * The building of a plan dressed for a row (null: plain): the outside around the interior, painted once for an id and a plan and kept.
 * @param {string | null} id
 * @param {import("../office/building/plan.js").Plan} [plan] with none, the plain stand-in building of `paintDress`
 * @returns {Pixels}
 */
export function paintPlan(id, plan) {
  if (!plan) return paintDress(id);
  const key = `${id || "plain"}|${plan.key}`;
  let pixels = paintedPlans.get(key);
  if (!pixels) {
    const row = rowOf(id);
    const geo = outsideGeo(plan.w, plan.h);
    const out = outsideWith(row ? row.art : null, geo);
    const interior = paintInterior(plan, row && row.art.room ? row.art.room : null);
    out.draw(interior, geo.BUILDING.x, geo.BUILDING.y);
    // the glass of each window stays clear: `draw` blended, and the outside's stand-in would show through the hole
    keepGlass(out, interior, glassOf(plan), geo.BUILDING.x, geo.BUILDING.y);
    pixels = /** @type {Pixels} */ (out);
    if (paintedPlans.size >= PLANS_KEPT) paintedPlans.delete(/** @type {string} */ (paintedPlans.keys().next().value));
    paintedPlans.set(key, pixels);
  }
  return pixels;
}

/** @type {Map<string, Pixels>} */
const paintedInteriors = new Map();

/**
 * The interior of a plan alone, footprint-sized (`plan.w` by `plan.h`, no outside around it and no under-fill beneath it), dressed for a row (null: plain), painted
 * once for an id and a plan and kept. The glass of each window stays clear: the interior's own pixels are kept there, as `paintPlan` keeps them over the outside.
 * The world's interiors are made of it; the building view's picture is `paintPlan`.
 * @param {string | null} id
 * @param {import("../office/building/plan.js").Plan} plan
 * @returns {Pixels}
 */
function interiorOf(id, plan) {
  const key = `${id || "plain"}|${plan.key}`;
  let pixels = paintedInteriors.get(key);
  if (!pixels) {
    const interior = paintInterior(plan, roomArtOf(id));
    keepGlass(interior, interior, glassOf(plan), 0, 0);
    pixels = /** @type {Pixels} */ (interior);
    if (paintedInteriors.size >= PLANS_KEPT) paintedInteriors.delete(/** @type {string} */ (paintedInteriors.keys().next().value));
    paintedInteriors.set(key, pixels);
  }
  return pixels;
}
paintPlan.interior = interiorOf;

/** @type {Map<string, import("../office/building/paint.js").Occluder[]>} */
const occluded = new Map();

/**
 * The day and night setting of a world: the mode ("automatic", "day" or "night": the settings block's words) and the zone's offset in minutes from UTC, the
 * first numeric `offset_minutes` of the runtime's clock read (G-6), then of the browser's own clock (per field: a read that answered with no offset falls
 * back to the browser's), else null.
 * @param {string} daylight
 * @param {DressClock | null | undefined} read the runtime's clock read, or null
 * @param {DressClock | null | undefined} fallback the browser's own clock
 * @returns {{ mode: "auto" | "day" | "night", offset: number | null }}
 */
export function lightOf(daylight, read, fallback) {
  const num = (/** @type {DressClock | null | undefined} */ c) => (c && typeof c.offset_minutes === "number" && Number.isFinite(c.offset_minutes) ? c.offset_minutes : null);
  const offset = num(read) !== null ? num(read) : num(fallback);
  return { mode: daylight === "day" || daylight === "night" ? daylight : "auto", offset };
}

/**
 * The pieces of a plan's floor a figure can stand behind, each as a picture of its own (`paintOccluders`), for a row (null: plain), painted once for an id and
 * a plan and kept (the pictures kept are those of `paintPlan`).
 * @param {string | null} id
 * @param {import("../office/building/plan.js").Plan} plan
 * @returns {import("../office/building/paint.js").Occluder[]}
 */
export function occludersOf(id, plan) {
  const key = `${id || "plain"}|${plan.key}`;
  let list = occluded.get(key);
  if (!list) {
    list = paintOccluders(plan, roomArtOf(id));
    if (occluded.size >= PLANS_KEPT) occluded.delete(/** @type {string} */ (occluded.keys().next().value));
    occluded.set(key, list);
  }
  return list;
}
paintPlan.occluders = occludersOf;
/**
 * Each window's glass of a plan, in building pixels (the same for every dress): where the view lays the sky of the hour.
 * @param {string | null} id
 * @param {import("../office/building/plan.js").Plan} plan
 * @returns {import("../office/building/paint.js").Glass[]}
 */
paintPlan.glass = (id, plan) => glassOf(plan);

/**
 * The painter of the world's interiors: `createInterior`'s `paint`, in the order of `paintPlan` (the dress first), with the pieces and the glass of the same plan. The interior is
 * `plan.w` by `plan.h` with no outside around it.
 */
export const interiorPainter = Object.assign((/** @type {string | null} */ id, /** @type {import("../office/building/plan.js").Plan} */ plan) => interiorOf(id, plan), { occluders: occludersOf, glass: paintPlan.glass });

/**
 * Where the dress's decor stands in each area room: the box of the room's first floor prop as it is placed (off the furniture, `occludersOf`), by the room's key,
 * in building pixels, with its foot line. Empty with no dress, and for a room whose prop no figure can stand behind. The idle life looks at it (`idleSpotsOf`).
 * @param {string | null} id
 * @param {import("../office/building/plan.js").Plan} plan
 * @returns {Map<string, { x: number, y: number, w: number, h: number, foot: number }>}
 */
export function decorOf(id, plan) {
  /** @type {Map<string, { x: number, y: number, w: number, h: number, foot: number }>} */
  const out = new Map();
  if (!roomArtOf(id)) return out;
  const list = occludersOf(id, plan);
  plan.rooms.forEach((room, ri) => {
    if (room.role !== "area" || room.key === null) return;
    const piece = list.find((o) => o.id === `prop:${ri}:0`);
    if (piece) out.set(room.key, { x: piece.x, y: piece.y, w: piece.buf.w, h: piece.buf.h, foot: piece.ay });
  });
  return out;
}

/**
 * The art of a dress's rooms (the room generator draws it), or null.
 * @param {string | null} id
 * @returns {RoomArt | null}
 */
export function roomArtOf(id) {
  const row = rowOf(id);
  return row && row.art.room ? row.art.room : null;
}

/** The accessories a costume word puts on a live figure (the colours the gallery's costumes use, split so that no module of the page holds a colour literal). */
/** @type {Readonly<Record<"sunglasses" | "beanie", CostumeLook>>} */
const ACCESSORIES = Object.freeze({
  sunglasses: { accessory: "sunglasses", accessoryColor: "#" + "15161c" },
  beanie: { accessory: "beanie", accessoryColor: "#" + "e07b2e" },
});
/** The costume words the renderer draws on every pose. */
const RENDERED = Object.freeze(["santa", "witch", "pumpkin", "vampire"]);

/**
 * What a dress puts on one agent: the row's costume at the agent's hash, as the renderer's costume (drawn on every pose) or as an accessory of the look.
 * The costumes the decor draws over a still figure only (mask, frevo, straw hat, crown, scarf) are none here.
 * @param {string | null} id
 * @param {string} agent
 * @returns {{ costume: string | null, look: CostumeLook | null }}
 */
export function costumeFor(id, agent) {
  const row = rowOf(id);
  const list = row && row.art.costumes ? row.art.costumes : [];
  if (!list.length) return { costume: null, look: null };
  const word = list[fnv1a32(agent) % list.length];
  if (RENDERED.includes(word)) return { costume: word, look: null };
  if (word === "sunglasses" || word === "beanie") return { costume: null, look: { ...ACCESSORIES[word] } };
  return { costume: null, look: null };
}

/**
 * The world with each figure that has a look wearing its costume. A new object; the input is not changed. With no id the world is returned as it is.
 * @template {BuildingWorld | null} W
 * @param {W} world
 * @param {string | null} id
 * @returns {W}
 */
export function dressWorld(world, id) {
  if (!world || !id || !rowOf(id)) return world;
  const figures = world.figures.map((figure) => {
    if (!figure.look) return figure;
    const { costume, look } = costumeFor(id, figure.name);
    if (!costume && !look) return figure;
    /** @type {import("../screens/building_view.js").WorldFigure} */
    const dressed = { ...figure, look: { ...figure.look, ...(look || {}) } };
    if (costume) dressed.costume = costume;
    return dressed;
  });
  return /** @type {W} */ ({ ...world, figures });
}

// ------------------------------------------------------------------ the entry points of the paint Worker (CITY-WORLD, 4 and 8.3; R2-M2)
// The Worker keeps no cache: a buffer it posts is transferred, so it must never be one it still holds. These paint again on every call and return the picture
// itself; the caches above stay on the main thread, where `paintPlan` and `occludersOf` use them. They read only the id and the plan, plain data.

/**
 * The interior of a plan alone, footprint-sized (`plan.w` by `plan.h`, no outside around it), dressed for a row (null: plain), painted again on every call. The
 * glass of each window stays clear, as `paintPlan` keeps it. Not cached, for the Worker.
 * @param {string | null} id
 * @param {import("../office/building/plan.js").Plan} plan
 * @returns {Pixels}
 */
export function paintInteriorFresh(id, plan) {
  const interior = paintInterior(plan, roomArtOf(id));
  keepGlass(interior, interior, glassOf(plan), 0, 0);
  return /** @type {Pixels} */ (interior);
}

/**
 * The pieces of a plan's floor a figure can stand behind, painted again on every call. Not cached, for the Worker.
 * @param {string | null} id
 * @param {import("../office/building/plan.js").Plan} plan
 * @returns {import("../office/building/paint.js").Occluder[]}
 */
export function paintOccludersFresh(id, plan) {
  return paintOccluders(plan, roomArtOf(id));
}
