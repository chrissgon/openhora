// @ts-check
// The world's light layers (WP-9): the light map's canvas, laid over the art, the pieces and the figures with a multiply blend, and the window panes, small
// canvases of the hour's sky laid under the art so that they show through each window's clear glass. New code for the interface: it paints what the office's
// light module (office/lighting.js) and window view (office/art/window-view.js) give it, and reads and sends nothing.

import { h } from "../dom.js";
import { MAP_SCALE, rgbCss } from "../office/lighting.js";
import { windowView } from "../office/art/window-view.js";
import { artCanvas, rescaleArt } from "./pixel-art.js";
import { placeAt } from "./world-marks.js";

/** @typedef {import("../office/lighting.js").LightMap} LightMap */
/** @typedef {{ id: string, x: number, y: number, w: number, h: number, seed: number }} Glass */

/** @type {Map<string, HTMLCanvasElement>} */
const halos = new Map();
/** @type {HTMLCanvasElement | null} */
let vignette = null;

/**
 * A halo for the light map: a radial gradient of the colour, opaque at the centre and clear at the edge, drawn with `lighten`, so that it lightens the map up
 * to the lamp's colour and never darkens what is already lit.
 * @param {readonly [number, number, number]} c
 * @param {number} size
 * @returns {HTMLCanvasElement | null}
 */
function haloSprite(c, size) {
  const key = `${c.join(",")}:${size}`;
  let s = halos.get(key) || null;
  if (s) return s;
  s = document.createElement("canvas");
  s.width = size;
  s.height = size;
  const ctx = s.getContext ? s.getContext("2d") : null;
  if (!ctx) return null;
  const g = ctx.createRadialGradient(size / 2, size / 2, 0, size / 2, size / 2, size / 2);
  const [r, gg, b] = c;
  g.addColorStop(0, `rgba(${r},${gg},${b},1)`);
  g.addColorStop(0.35, `rgba(${r},${gg},${b},0.8)`);
  g.addColorStop(0.7, `rgba(${r},${gg},${b},0.3)`);
  g.addColorStop(1, `rgba(${r},${gg},${b},0)`);
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, size, size);
  halos.set(key, s);
  return s;
}

/** The vignette of a room lit at night, drawn with `multiply`: a neutral centre, corners a little darker and warmer. @returns {HTMLCanvasElement | null} */
function vignetteSprite() {
  if (vignette) return vignette;
  const size = 64;
  const canvas = document.createElement("canvas");
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext ? canvas.getContext("2d") : null;
  if (!ctx) return null;
  const g = ctx.createRadialGradient(size / 2, size * 0.45, 0, size / 2, size * 0.45, size * 0.62);
  g.addColorStop(0, "rgb(255,255,255)");
  g.addColorStop(0.5, "rgb(252,248,242)");
  g.addColorStop(1, "rgb(212,196,176)");
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, size, size);
  vignette = canvas;
  return vignette;
}

/**
 * Draw a light map into a 2D context whose canvas is `ceil(items.w * scale)` by `ceil(items.h * scale)`: the fill, then the rooms' rectangles, the vignettes
 * (multiply) and the halos (lighten), in picture pixels at `scale` (the map's resolution: a half for the building's map). The context ends in its plain state. The
 * building's own light map and the world's light tiles are drawn by this one function, so that they draw alike at every building edge.
 * @param {CanvasRenderingContext2D} ctx
 * @param {{ w: number, h: number, fill: readonly [number, number, number], rects: LightMap["rects"], vignettes: LightMap["vignettes"], halos: LightMap["halos"] }} items
 * @param {number} scale
 */
export function drawLightMap(ctx, items, scale) {
  const w = Math.ceil(items.w * scale);
  const hh = Math.ceil(items.h * scale);
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.globalCompositeOperation = "source-over";
  ctx.globalAlpha = 1;
  ctx.fillStyle = rgbCss(items.fill);
  ctx.fillRect(0, 0, w, hh);
  // from here on, picture pixels
  ctx.setTransform(scale, 0, 0, scale, 0, 0);
  for (const r of items.rects) {
    ctx.fillStyle = rgbCss(r.rgb);
    ctx.fillRect(r.x, r.y, r.w, r.h);
  }
  const v = items.vignettes.length ? vignetteSprite() : null;
  if (v) {
    ctx.globalCompositeOperation = "multiply";
    for (const r of items.vignettes) {
      ctx.globalAlpha = r.alpha;
      ctx.drawImage(v, r.x, r.y, r.w, r.h);
    }
  }
  ctx.globalCompositeOperation = "lighten";
  for (const hl of items.halos) {
    const sprite = haloSprite(hl.rgb, hl.size);
    if (!sprite) continue;
    ctx.globalAlpha = hl.alpha;
    ctx.drawImage(sprite, hl.cx - hl.w / 2, hl.cy - hl.h / 2, hl.w, hl.h);
  }
  ctx.globalAlpha = 1;
  ctx.globalCompositeOperation = "source-over";
  ctx.setTransform(1, 0, 0, 1, 0, 0);
}

/**
 * The two layers: `map`, the light map, and `sky`, one pane of sky for each window's glass. The view puts `sky` first under the art and `map` last over everything
 * but the labels (CSS says which: blocks.css, `.wb-blk-wl-*`).
 */
export function createWorldLight() {
  const canvas = /** @type {HTMLCanvasElement} */ (document.createElement("canvas"));
  canvas.setAttribute("class", "wb-blk-art is-x1");
  const map = h("div", { class: "wb-blk-wl-map", "data-light": "map", "aria-hidden": "true", hidden: true }, canvas);
  const sky = h("div", { class: "wb-blk-wl-sky", "data-light": "sky", "aria-hidden": "true" });
  placeAt(map, 0, 0);
  placeAt(sky, 0, 0);
  let zoom = 1;
  let maps = 0;
  let panes = 0;
  /** @type {{ el: HTMLElement, g: Glass }[]} */
  let current = [];
  let origin = { x: 0, y: 0 };

  /** Put both layers at the camera's whole zoom, the panes unrounded as the pieces are (at the phone's half zoom a rounded pixel would be a pixel off). @param {number} z */
  function place(z) {
    zoom = z;
    rescaleArt(canvas, z);
    placeAt(map, 0, 0);
    for (const { el, g } of current) {
      rescaleArt(/** @type {HTMLCanvasElement} */ (el.children[0]), z);
      placeAt(el, 0, 0);
      el.style.setProperty("--wb-x", `${(origin.x + g.x) * z}px`);
      el.style.setProperty("--wb-y", `${(origin.y + g.y) * z}px`);
    }
  }

  return {
    map,
    sky,
    /** Paint the light map. @param {LightMap} m @param {string} [key] */
    paintMap(m, key) {
      maps += 1;
      if (m.neutral) map.setAttribute("hidden", "");
      else map.removeAttribute("hidden");
      if (key !== undefined) map.setAttribute("data-light-key", key);
      const w = Math.ceil(m.w / MAP_SCALE);
      const hh = Math.ceil(m.h / MAP_SCALE);
      if (m.neutral || w <= 0 || hh <= 0) return;
      if (canvas.width !== w) canvas.setAttribute("width", String(w));
      if (canvas.height !== hh) canvas.setAttribute("height", String(hh));
      const ctx = canvas.getContext ? canvas.getContext("2d") : null;
      if (!ctx) return;
      drawLightMap(ctx, m, 1 / MAP_SCALE);
    },
    /** One pane of the hour's sky for each glass. @param {{ glass: Glass[], hour: number, dress: string | null, origin: { x: number, y: number } }} p */
    setPanes({ glass, hour, dress, origin: at }) {
      origin = at;
      current = glass.map((g) => {
        panes += 1;
        const el = h("div", { class: "wb-blk-wl-pane", "data-glass": g.id }, artCanvas(windowView(g.w, g.h, hour, g.seed, dress), zoom));
        return { el, g };
      });
      sky.replaceChildren(...current.map((c) => c.el));
      place(zoom);
    },
    place,
    /** No world: the panes go and the map is hidden. */
    hide() {
      current = [];
      sky.replaceChildren();
      map.setAttribute("hidden", "");
    },
    /** How many times the map was painted and how many panes were built since the block was made. */
    stats: () => ({ maps, panes }),
  };
}
