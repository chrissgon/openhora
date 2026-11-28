// @ts-check
// The office's canvas: floor, walls, desks, the board and one figure for each agent (the art's characters), drawn in whole device pixels (the zoom is an integer number of
// device pixels for each art pixel, so the art never blurs). It draws only when something asked for a frame, through the render scheduler of the
// other scenes (../scene/loop.js), and nothing here reads the service: the view gives it the room, the agents and the figures.

import { createLoop } from "../scene/loop.js";
import { appearanceKey } from "./art/character/appearance.js";
import { createSprites, ANCHOR_X, ANCHOR_Y, SPRITE_H, SPRITE_W } from "./sprites.js";
import { TILE } from "./room.js";

/**
 * @typedef {import("./room.js").Room} Room
 * @typedef {import("./room.js").Tile} Tile
 * @typedef {import("./office-model.js").OfficeAgent} OfficeAgent
 * @typedef {ReturnType<typeof import("./walk.js").createWalkers>} Walkers
 * @typedef {{left: number, top: number, right: number, bottom: number}} Rect
 * @typedef {{css: number, device: number, left: number, top: number, cssW: number, cssH: number, dpr: number}} View
 */

const HAIR_ROW = 5;            // the row of the figure's sheet where the hair starts: a label sits over the head, not over the empty rows above it
const BOARD_ROWS = 8;          // art pixels the board is tall, on the wall

/**
 * The zoom that fits the room in the host: `device` device pixels for each art pixel (a whole number when the room fits at 1 or more, else the fraction
 * that makes the whole room fit), `css` the same in CSS pixels,
 * and the room's top left corner in CSS pixels (the room is centred). A little room is left under the room for the figures' feet.
 * @param {{cssW: number, cssH: number, dpr: number, roomW: number, roomH: number}} size
 * @returns {{device: number, css: number, left: number, top: number}}
 */
export function fitScale({ cssW, cssH, dpr, roomW, roomH }) {
  const fit = Math.min((cssW * dpr) / (roomW * TILE), (cssH * dpr) / (roomH * TILE + 8));
  const k = fit >= 1 ? Math.floor(fit) : fit;     // below one device pixel for each art pixel the whole room still shows, at the fractional fit (smoothing stays off)
  const css = k / dpr;
  return { device: k, css, left: (cssW - roomW * TILE * css) / 2, top: (cssH - roomH * TILE * css) / 2 };
}

/**
 * Make the scene in `host`, or null when the browser gives no 2D context (the view then says so and lists every agent).
 * options: {context(canvas), raf, caf, hidden(), reduced(), onPick(name|null), onFrame(timestamp), onDraw(), dpr()}.
 * @param {HTMLElement} host
 * @param {{context: (canvas: HTMLCanvasElement) => any, raf: (fn: (timestamp: number) => void) => any, caf: (handle: any) => void, hidden: () => boolean,
 *   reduced: () => boolean, onPick?: (name: string | null) => void, onFrame?: (timestamp: number) => void, onDraw?: () => void, dpr?: () => number}} options
 */
export function createOfficeScene(host, { context, raf, caf, hidden, reduced, onPick, onFrame, onDraw, dpr = () => (typeof window !== "undefined" && window.devicePixelRatio) || 1 }) {
  const canvas = document.createElement("canvas");
  canvas.setAttribute("class", "wb-office-canvas");
  canvas.setAttribute("aria-hidden", "true");
  const ctx = context(canvas);
  if (!ctx) return null;
  host.append(canvas);

  /** @type {Room | null} */
  let room = null;
  /** @type {OfficeAgent[]} */
  let agents = [];
  /** @type {Walkers | null} */
  let walkers = null;
  let signature = "";
  let tones = { floor: "", wall: "", board: "", warn: "" };
  let tonesKey = "";
  /** @type {{scale: View | null, list: {name: string, rect: Rect}[]}} */
  let drawn = { scale: null, list: [] };
  const sprites = createSprites({
    surface: (width, height) => {
      const surface = document.createElement("canvas");
      surface.width = width;
      surface.height = height;
      return { canvas: surface, ctx: context(surface) };
    },
  });

  const loop = createLoop({ raf, caf, render, hidden, reduced });

  /** Read the page's tokens again; true when one changed. */
  function readTones() {
    const probe = document.createElement("span");
    probe.setAttribute("class", "wb-probe");
    host.append(probe);
    const read = (/** @type {string} */ token) => {
      probe.style.setProperty("color", `var(${token})`);
      return typeof getComputedStyle === "function" ? getComputedStyle(probe).color : "";
    };
    const next = { floor: read("--wb-ground"), wall: read("--wb-sunken"), board: read("--pui-theme"), warn: read("--pui-warn") };
    probe.remove();
    const key = Object.values(next).join("|");
    const changed = key !== tonesKey;
    tonesKey = key;
    tones = next;
    return changed;
  }

  function size() {
    return { cssW: canvas.clientWidth || host.clientWidth || 640, cssH: canvas.clientHeight || host.clientHeight || 480 };
  }

  /**
   * @param {Room} inRoom
   * @returns {View}
   */
  function layout(inRoom) {
    const { cssW, cssH } = size();
    return { cssW, cssH, dpr: dpr(), ...fitScale({ cssW, cssH, dpr: dpr(), roomW: inRoom.w, roomH: inRoom.h }) };
  }

  /**
   * The CSS point of the top of the head of the figure standing at `tile` (fractional tiles allowed), relative to the host. A figure is placed by its
   * anchor, the centre of its feet, at the foot of the tile.
   * @param {Room} inRoom
   * @param {Tile} tile
   */
  function screenOf(inRoom, tile) {
    const view = layout(inRoom);
    const px = TILE * view.css;
    return { x: view.left + (tile.x + 0.5) * px, y: view.top + (tile.y + 1) * px - (ANCHOR_Y - HAIR_ROW) * view.css };
  }

  /**
   * The CSS rectangle of the figure standing at `tile`, for picking.
   * @param {Tile} tile
   * @param {View} view
   * @returns {Rect}
   */
  function rectOf(tile, view) {
    const px = TILE * view.css;
    const left = view.left + (tile.x + 0.5) * px - ANCHOR_X * view.css;
    const top = view.top + (tile.y + 1) * px - ANCHOR_Y * view.css;
    return { left, top, right: left + SPRITE_W * view.css, bottom: top + SPRITE_H * view.css };
  }

  // A frame is drawn only when what it shows changed: a figure moved, took another pose or frame, or something asked for it (new data, a size, the tokens).
  // The loop may run at 30 frames a second while a figure types for hours, but the typing frame changes every 120 ms.
  let force = true;
  let lastSignature = "";

  function ask() {
    force = true;
    loop.requestRender();
  }

  /** @param {number} timestamp */
  function render(timestamp) {
    if (onFrame) onFrame(timestamp);
    if (!room || !walkers) return;
    const view = layout(room);
    const figuresNow = walkers.positions();
    const signature = `${view.cssW}|${view.cssH}|${view.dpr}|${figuresNow.map((f) => `${f.name},${f.x},${f.y},${f.pose},${f.frame},${f.dir}`).join(";")}`;
    if (!force && signature === lastSignature) return;
    force = false;
    lastSignature = signature;
    const width = Math.round(view.cssW * view.dpr);
    const height = Math.round(view.cssH * view.dpr);
    if (canvas.width !== width) canvas.width = width;
    if (canvas.height !== height) canvas.height = height;
    ctx.imageSmoothingEnabled = false;
    ctx.clearRect(0, 0, width, height);
    const k = view.device;
    const ox = Math.round(view.left * view.dpr);
    const oy = Math.round(view.top * view.dpr);
    const t = TILE * k;
    // floor, then the walls (the border), the board on the top wall and the desks with their chairs
    ctx.fillStyle = tones.floor;
    ctx.fillRect(ox, oy, room.w * t, room.h * t);
    ctx.fillStyle = tones.wall;
    ctx.fillRect(ox, oy, room.w * t, t);
    ctx.fillRect(ox, oy + (room.h - 1) * t, room.w * t, t);
    ctx.fillRect(ox, oy, t, room.h * t);
    ctx.fillRect(ox + (room.w - 1) * t, oy, t, room.h * t);
    ctx.fillStyle = tones.board;
    ctx.fillRect(ox + 2 * t, oy + 4 * k, (room.w - 4) * t, BOARD_ROWS * k);
    ctx.fillStyle = tones.wall;
    for (const seat of room.seats) {
      ctx.fillRect(ox + seat.desk.x * t, oy + seat.desk.y * t, 2 * t, t);
      ctx.fillRect(ox + seat.seat.x * t + 4 * k, oy + seat.seat.y * t + 6 * k, 8 * k, 8 * k);
    }
    // the figures, back to front
    const byName = new Map(agents.map((a) => [a.name, a]));
    const figures = figuresNow.filter((f) => byName.has(f.name)).sort((a, b) => a.y - b.y);
    drawn = { scale: view, list: [] };
    for (const figure of figures) {
      const agent = byName.get(figure.name);
      if (!agent) continue;
      const { image } = sprites.get(agent.look, figure.pose, figure.frame, figure.dir);
      // the anchor (the centre of the feet) lands at the centre of the tile's foot, in whole device pixels
      const sx = Math.round(ox + figure.x * t + t / 2 - ANCHOR_X * k);
      const sy = Math.round(oy + (figure.y + 1) * t - ANCHOR_Y * k);
      ctx.drawImage(image, sx, sy, SPRITE_W * k, SPRITE_H * k);
      if (agent.decisions > 0) {
        ctx.fillStyle = tones.warn;
        ctx.fillRect(sx + 18 * k, sy + 4 * k, 3 * k, 3 * k);
      }
      drawn.list.push({ name: figure.name, rect: rectOf(figure, view) });
    }
    if (onDraw) onDraw();
  }

  // The colours come from the page's tokens, so they are read again when the system's scheme or the person's choice of light or dark changes.
  const query = typeof window !== "undefined" && window.matchMedia ? window.matchMedia("(prefers-color-scheme: dark)") : null;
  const onScheme = () => {
    if (readTones()) ask();
  };
  if (query && query.addEventListener) query.addEventListener("change", onScheme);
  const observer = typeof MutationObserver === "function" && typeof document !== "undefined" && document.documentElement ? new MutationObserver(onScheme) : null;
  if (observer) observer.observe(document.documentElement, { attributes: true, attributeFilter: ["data-pui-mode"] });
  const sizer = typeof ResizeObserver === "function" ? new ResizeObserver(() => ask()) : null;
  if (sizer) sizer.observe(canvas);
  readTones();

  function onClick(/** @type {{clientX: number, clientY: number}} */ event) {
    const box = canvas.getBoundingClientRect ? canvas.getBoundingClientRect() : { left: 0, top: 0 };
    if (onPick) onPick(scene.pick(event.clientX - box.left, event.clientY - box.top));
  }
  canvas.addEventListener("click", onClick);
  // the pointer cursor is for a figure: a class on the canvas while the pointer is over one
  function onMove(/** @type {{clientX: number, clientY: number}} */ event) {
    const box = canvas.getBoundingClientRect ? canvas.getBoundingClientRect() : { left: 0, top: 0 };
    canvas.classList.toggle("is-pointer", scene.pick(event.clientX - box.left, event.clientY - box.top) !== null);
  }
  function onLeave() {
    canvas.classList.remove("is-pointer");
  }
  canvas.addEventListener("pointermove", onMove);
  canvas.addEventListener("pointerleave", onLeave);

  const scene = {
    /**
     * Give the scene what to draw: the room, the drawn agents ([{name, look, decisions, ...}]), and the figures. A frame is asked for only when something changed.
     * @param {Room} nextRoom
     * @param {OfficeAgent[]} nextAgents
     * @param {Walkers} nextWalkers
     */
    setModel(nextRoom, nextAgents, nextWalkers) {
      const key = nextAgents.map((a) => `${a.name}|${a.state}|${a.decisions}|${appearanceKey(a.look)}`).join(";");
      const changed = nextRoom !== room || nextWalkers !== walkers || key !== signature;
      room = nextRoom;
      agents = nextAgents;
      walkers = nextWalkers;
      signature = key;
      if (readTones() || changed) ask();
    },
    requestRender() {
      ask();
    },
    /** Start the figures' animation (walking, typing, waving; ambient: held to the scheduler's rate); false under reduced motion, where one frame is drawn instead. */
    startWalk() {
      return loop.start("walk", { ambient: true });
    },
    stopWalk() {
      loop.stop("walk");
    },
    /**
     * The CSS point (relative to the host) of the top of the hair of the figure standing at `tile`.
     * @param {Tile} tile
     */
    screenOf(tile) {
      return room ? screenOf(room, tile) : { x: 0, y: 0 };
    },
    /**
     * The name of the figure under a CSS point of the canvas (the one in front when two overlap), or null.
     * @param {number} x
     * @param {number} y
     * @returns {string | null}
     */
    pick(x, y) {
      for (let i = drawn.list.length - 1; i >= 0; i--) {
        const r = drawn.list[i].rect;
        if (x >= r.left && x <= r.right && y >= r.top && y <= r.bottom) return drawn.list[i].name;
      }
      return null;
    },
    /** @param {boolean} value */
    setHidden(value) {
      loop.setHidden(value);
    },
    resize() {
      ask();
    },
    stats() {
      return loop.stats();
    },
    dispose() {
      loop.dispose();
      canvas.removeEventListener("click", onClick);
      canvas.removeEventListener("pointermove", onMove);
      canvas.removeEventListener("pointerleave", onLeave);
      if (query && query.removeEventListener) query.removeEventListener("change", onScheme);
      if (observer) observer.disconnect();
      if (sizer) sizer.disconnect();
      canvas.remove();
    },
  };
  return scene;
}
