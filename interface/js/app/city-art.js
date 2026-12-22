// @ts-check
// The city's painter (SCREEN-2): what the city screen is given to draw its ground and its buildings. It paints the office's art of the city
// (office/art/city/) once for each (building, floors, side, dress, lit) and each (layout, lot count, dress) and keeps the pictures, so nothing is painted
// per frame. It holds no colour literal: the art's own modules do (the app modules' rule, stated beside dress.js's accessories).
import { facadeHeight, facadeSpec, paintFacade } from "../office/art/city/facade.js";
import { CITY, GROUND_LOTS_MAX, lotOf, paintGround } from "../office/art/city/ground.js";
import { cityDressOf } from "../office/art/city/dresses.js";
import { rowOf } from "../office/dress/calendar.js";
import { hash32 } from "../office/art/core/rng.js";

/**
 * @typedef {import("../screens/city_view.js").CityPainter} CityPainter
 * @typedef {import("../screens/city_view.js").Pixels} Pixels
 * @typedef {import("../screens/city_view.js").CityProject} CityProject
 */

/** The building pictures kept at most (the oldest goes first). */
const BUILDINGS_KEPT = 48;
/** The ground pictures kept at most (the oldest goes first). */
const GROUNDS_KEPT = 2;

/** @type {Map<string, Pixels>} */
const buildings = new Map();
/** @type {Map<string, Pixels>} */
const grounds = new Map();

/** The calendar row's art for a dress id, or null (an unknown id paints the plain city). @param {string | null} dress */
function artOf(dress) {
  const row = dress ? rowOf(dress) : null;
  return row ? row.art : null;
}

/** @param {string | null} dress */
function outsideOf(dress) {
  return (artOf(dress) || {}).outside || {};
}

/** @param {string | null} dress */
function decorOf(dress) {
  return (cityDressOf(artOf(dress)) || {}).facade || null;
}

/** Keeps a picture, letting the oldest one go past `limit`. @param {Map<string, Pixels>} map @param {string} key @param {Pixels} pixels @param {number} limit */
function keep(map, key, pixels, limit) {
  if (map.size >= limit) map.delete(/** @type {string} */ (map.keys().next().value));
  map.set(key, pixels);
}

/** Empties both caches (for tests). */
export function clearCityArt() {
  buildings.clear();
  grounds.clear();
}

/**
 * The painter of a layout: the scale it draws at, the box of each lot in CSS px, and the pictures of a building and of the ground.
 * @param {"desk" | "phone"} layout
 * @returns {CityPainter}
 */
export function cityPainter(layout) {
  const scale = CITY[layout].scale;
  return {
    scale,
    lot(i, project) {
      const l = lotOf(layout, i, project.floors || 1);
      return { x: l.x * scale, y: l.y * scale, w: l.w * scale, h: l.h * scale };
    },
    building(i, project, dress, lit = 0) {
      const floors = project.floors || 1;
      const side = i % 2 === 0 ? "front" : "back";
      const key = `${dress || "plain"}|${project.id}|${facadeHeight(floors)}|${side}|${lit}`;
      let pixels = buildings.get(key);
      if (!pixels) {
        pixels = /** @type {Pixels} */ (paintFacade(facadeSpec({ floors, lit }, side, hash32(project.id)), decorOf(dress)));
        keep(buildings, key, pixels, BUILDINGS_KEPT);
      }
      return pixels;
    },
    ground(count, dress) {
      const key = `${dress || "plain"}|${layout}|${Math.min(count, GROUND_LOTS_MAX)}`;
      let pixels = grounds.get(key);
      if (!pixels) {
        pixels = /** @type {Pixels} */ (paintGround(layout, count, outsideOf(dress), cityDressOf(artOf(dress))));
        keep(grounds, key, pixels, GROUNDS_KEPT);
      }
      return pixels;
    },
  };
}
