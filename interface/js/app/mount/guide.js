// @ts-check
// The mount of SCREEN-24, the setup guide (`#/p/<id>/guide`, FLOW-31), opened from the top bar's help tool (the icon bar's on the phone) and from the
// reception's drawer. It stands in the base's frame (D-2): the drawer's place on a computer, the bottom sheet at half on the phone. What it draws is the
// model's (`models/guide.js`): it registers the project's setup read (`GET /projects/{p}/setup`, G-7, `api.setup`) with the read cache and draws its
// parts and the lane; while the read is not answered, its loading state; a read that failed (an older service's 404 among them), its error state with
// Try again, which asks the page's reads again.
// Its controls, as the block gives them: Copy puts a command on the clipboard; a part's link opens the panel that does the step (onboarding REQ-36);
// an agent's name opens its drawer; "Tour this part" starts the tour of that part (`mount/tour.js`), and when the tour ends, the route comes back to the
// guide and the guide opens at that part with the focus on its tour button (REQ-48). Close, Escape in the guide and the sheet going down close the route to the building. The guide
// sends no write and stores nothing (onboarding REQ-9, REQ-13).

import * as routes from "../routes.js";
import { shows } from "../../screens/frame.js";
import { createScreen } from "../../screens/setup_guide.js";
import { agentOf, guideOf, linkHash } from "../models/guide.js";
import { pictureOf } from "../models/guide-pictures.js";
import { stepsOf } from "../models/tour.js";
import { startTour } from "./tour.js";
import { keepFieldEscape } from "./detail.js";
import { openChat } from "../open-chat.js";

/**
 * @typedef {import("./index.js").MountContext} MountContext
 * @typedef {import("./index.js").Mounted} Mounted
 * @typedef {import("../models/guide.js").GuideData} GuideData
 */

/** @param {string} text */
async function copy(text) {
  try {
    const nav = typeof navigator === "undefined" ? null : navigator;
    if (nav && nav.clipboard) await nav.clipboard.writeText(text);
  } catch (e) {
    // the clipboard refused: the command stays on the screen to select
  }
}

/** The part whose tour ended, kept from the guide that started it to the guide the route comes back to: used once, in memory only (onboarding REQ-9). @type {string | null} */
let returnTo = null;

/** @type {import("./index.js").Mount} */
export function mount(first) {
  /** @type {MountContext} */
  let ctx = first;
  /** @type {string | null} the part a tour started from: the guide opens on its tab, at it */
  let at = returnTo;
  let focus = returnTo !== null;
  returnTo = null;
  let closing = false;
  /** while a tour of a part runs over the guide, the guide leaves the frame's place to it */
  let touring = false;

  const project = () => ctx.route.project || "";
  /** @type {GuideData} */
  let data = guideOf(null);
  /** @type {import("../reads.js").ReadHandle | null} the setup read of the held project */
  let handle = null;
  /** @type {string | null} */
  let held = null;

  /** Hold the setup read of the route's project (one registration per project; a client without the read registers none). */
  function hold() {
    const id = ctx.route.project || null;
    if (id === held) return;
    if (handle) handle.release();
    handle = null;
    held = id;
    if (id && ctx.reads && typeof ctx.api.setup === "function") handle = ctx.reads.use({ project: id, read: "setup" }, ctx.api.setup, id);
  }

  /** The guide closed by its own hand (Close, Escape in it, the sheet going down): the route goes back to the building. */
  function onClose() {
    if (closing) return;
    closing = true;
    ctx.close();
  }

  /** A part's tour button: the tour of that part, over the guide; when it ends, the guide at that part. @param {string} part */
  function onTour(part) {
    const steps = stepsOf(part);
    if (!steps) return;
    returnTo = null;
    touring = startTour({ part, steps, agent: agentOf(agentsOf("profiles")), onEnd: (ended) => { touring = false; returnTo = ended; } });
  }

  const handlers = {
    guide: {
      onCopy: (/** @type {string} */ command) => { copy(command); },
      onLink: (/** @type {string} */ id) => {
        const hash = linkHash(project(), id, agentsOf(id));
        if (!hash) return;
        if (id === "chat") openChat(ctx, hash); else ctx.go(hash);
      },
      onTour,
      pictureOf: (/** @type {string} */ id) => pictureOf(id),
      onRetry: () => ctx.reload(),
      onClose,
      agentHref: (/** @type {string} */ agent) => (routes.NAME.test(agent) ? routes.agentHash(project(), agent) : "#"),
      agentLook: (/** @type {string} */ agent) => (ctx.agentLook ? ctx.agentLook(agent) : undefined),
    },
  };

  /** What the page already holds for how to start: whether the project has a Reception, and its open decisions. */
  function heldOf() {
    const id = project();
    const listed = ((ctx.chrome && ctx.chrome.list && ctx.chrome.list.projects) || []).find((p) => p.id === id);
    const entry = (ctx.projects || []).find((p) => p.id === id);
    const pending = ctx.reads && typeof ctx.reads.pending === "function" ? ctx.reads.pending(id) : null;
    const rows = pending && pending.value ? /** @type {{ pending?: unknown[] }} */ (pending.value).pending : null;
    const waiting = Array.isArray(rows) ? rows.length : (entry && entry.open_pending) || 0;
    const refused = (entry && entry.config && entry.config.accepted === false) || ctx.service.state === "not-accepted"
      || Boolean(ctx.chrome && ctx.chrome.list && ctx.chrome.list.state === "failed");   // its agents could not be read: no answer is on the way
    /** @type {boolean | null | undefined} */
    const reception = listed && listed.areas ? listed.areas.some((a) => a.agents.some((r) => r.reception)) : refused ? null : undefined;
    return { reception, waiting, say: ctx.can("say") };
  }

  /** The agents the profile part lists, from the guide's data. @param {string} id */
  function agentsOf(id) {
    const part = (data.parts || []).find((p) => p.id === id);
    return part && part.agents ? part.agents : null;
  }

  const frame = first.frame;
  const screen = frame ? createScreen({ frame, handlers }) : null;
  // Escape in the guide is closed by the block (its own `onClose`): this press closes nothing more in the shell
  if (screen) {
    keepFieldEscape(screen.guide.el);   // a focused field with typed text keeps Escape: the press stops before the guide closes
    screen.guide.el.addEventListener("keydown", (/** @type {KeyboardEvent} */ event) => { if (event.key === "Escape") event.preventDefault(); });
  }

  /** @type {string} what the guide drew last, so that a draw of the page that changes nothing of it leaves it (and the focus in it) alone */
  let drawn = "";

  function draw() {
    if (!screen || !frame || closing || touring) return;
    hold();
    data = guideOf(handle ? handle.state() : null, at, undefined, heldOf(), ctx.service);
    const key = JSON.stringify(data);
    if (key === drawn && !focus && shows(frame, screen.guide.el)) return;
    drawn = key;
    screen.set({ guide: data, focus });
    // the focus request is kept until the parts are drawn: a guide reopened while its read loads has no tour button to focus yet
    if (data.state === "ready") focus = false;
  }

  /** @type {Mounted} */
  const mounted = {
    update(next) {
      ctx = next;
      draw();
    },
    dispose() {
      closing = true;
      if (handle) handle.release();
      handle = null;
      if (screen) screen.set({ guide: null });
    },
  };
  return mounted;
}
