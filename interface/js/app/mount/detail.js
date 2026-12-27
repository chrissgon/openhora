// @ts-check
// The mount of SCREEN-8, the detail of a request or a task (`#/p/<id>/request/<n>`, `#/p/<id>/task/<n>`), in the base's frame (its drawer on a
// computer, its sheet at half on a phone; D-2). It holds the reads the detail needs through the read cache (`reads.use`): the task read for a task, the
// project's `status` for a task's held record and for a request with its steps, and `agents` for the steps' rooms and states; builds the screen's model
// with `models/detail.js`; and wires the handlers. The one write it sends is Retry, `retry` (activity REQ-50), with no body, only on a failed or
// blocked task and only while the page's permissions allow `retry`; its refusal is drawn under the button (REQ-62). A step's link opens that task's
// detail; "Decisions of this request" opens the project's inbox and "Messages between agents" the audit screen filtered on the request. Close, Escape
// and the sheet put down close the detail to its parent route.
// The request's links are given to the screen when it is built (`createRequestDetail` keeps them), so the screen is built again for another project or
// another request. The block's own Escape is marked handled by the block (`task-detail-parts.js` `panel`), so the shell closes no second layer with it.

import { createScreen } from "../../screens/task_detail.js";
import { auditHash, inboxHash, taskHash } from "../routes.js";
import { requestView, taskView } from "../models/detail.js";
import { goneWords, panelStateOf } from "../models/panel-state.js";
import { createWaiting } from "../waiting.js";
import { keepsEscape } from "../layers.js";

/**
 * @typedef {import("./index.js").MountContext} MountContext
 * @typedef {import("./index.js").Mounted} Mounted
 * @typedef {import("../reads.js").ReadHandle} ReadHandle
 * @typedef {import("../models/detail.js").RetryState} RetryState
 * @typedef {import("../models/detail.js").TaskAnswer} TaskAnswer
 * @typedef {import("../models/board.js").StatusAnswer} StatusAnswer
 * @typedef {import("../models/board.js").AgentsAnswer} AgentsAnswer
 * @typedef {{ name: string, hash: string }} Opener
 */

/** The task routes opened from another drawer content that names itself (an agent's drawer, a room's board), by the task's hash: its "Back to <name>". */
const OPENERS = new Map();

/**
 * Open a task's detail, naming the content it was opened from (its "Back to <name>" and Escape return there), or none (Close only; the plan's
 * section 2.3). A detail opened from a link, a step of a request or a reload has none.
 * @param {MountContext} ctx @param {string} project @param {number} id @param {Opener | null} [opener]
 */
export function openTask(ctx, project, id, opener = null) {
  const hash = taskHash(project, id);
  if (opener) OPENERS.set(hash, opener); else OPENERS.delete(hash);
  ctx.go(hash);
}

/**
 * Copy a command with the page's clipboard; false when there is none or it refused (the command stays on the screen to select).
 * @param {string} text
 * @returns {Promise<boolean>}
 */
export async function copyText(text) {
  try {
    const clip = typeof navigator !== "undefined" ? navigator.clipboard : undefined;
    if (!clip) return false;
    await clip.writeText(text);
    return true;
  } catch {
    return false;
  }
}

/**
 * Mark an Escape the screen's own block took (it closed its view and told the mount) as handled, so that the shell's key handler does not close a second
 * layer with the same press: the listener stands after the block's on the same element.
 * @param {HTMLElement} el
 */
export function keepEscape(el) {
  el.addEventListener("keydown", (/** @type {{ key?: string, preventDefault?: () => void }} */ event) => {
    if (event && event.key === "Escape" && typeof event.preventDefault === "function") event.preventDefault();
  });
}

/**
 * A focused field that holds typed text keeps Escape (`layers.keepsEscape`, the plan's section 2.3, world-layout REQ-19): the press stops at `el` in the
 * capture phase, before the block inside closes its view, so a draft is never thrown away by the key. The shell's own Escape would leave it alone too.
 * Returns the function that takes the listener away.
 * @param {HTMLElement} el the block's element
 */
export function keepFieldEscape(el) {
  /** @param {{ key?: string, target?: unknown, stopPropagation?: () => void }} event */
  const guard = (event) => {
    if (event && event.key === "Escape" && keepsEscape(/** @type {any} */ (event.target)) && typeof event.stopPropagation === "function") event.stopPropagation();
  };
  el.addEventListener("keydown", guard, true);
  return () => el.removeEventListener("keydown", guard, true);
}

/**
 * The reads a mount holds for one draw: a handle per name and arguments, registered once, released when a draw no longer names it.
 * @param {() => MountContext} context
 */
export function createHolds(context) {
  /** @type {Map<string, ReadHandle>} */
  const held = new Map();
  /** @type {Set<string>} */
  let wanted = new Set();
  return {
    /** Start a draw: the reads named after it are the ones kept. */
    begin() { wanted = new Set(); },
    /**
     * The handle of a read of `project` (null: a read of the service, not of one project), registered on its first use.
     * @param {string | null} project @param {string} read @param {import("../reads.js").ReadFunction} fn @param {...unknown} args
     * @returns {ReadHandle}
     */
    use(project, read, fn, ...args) {
      const id = JSON.stringify([project, read, args]);
      wanted.add(id);
      let handle = held.get(id);
      if (!handle) {
        // a client with no function for the read (an older page's client, a test's stand-in) draws what a route the service lacks draws
        handle = typeof fn === "function" ? context().reads.use({ project, read }, fn, ...args) : missingHandle();
        held.set(id, handle);
      }
      return handle;
    },
    /** End a draw: the reads it did not name are released. */
    end() {
      for (const [id, handle] of [...held]) if (!wanted.has(id)) { handle.release(); held.delete(id); }
    },
    /** Release every read. */
    release() {
      for (const handle of held.values()) handle.release();
      held.clear();
    },
  };
}

/** The handle of a read the client has no function for: loaded, with the 404 of a route the service does not have, and nothing to release. @returns {ReadHandle} */
function missingHandle() {
  const state = { value: undefined, error: { status: 404, word: "not_found", message: "", next: null }, loaded: true };
  return /** @type {ReadHandle} */ (/** @type {unknown} */ ({ id: "", project: null, read: "", value: undefined, state: () => state, reload: async () => true, release() {}, ready: Promise.resolve(true) }));
}

/** The value of a read that answered, else null. @param {ReadHandle} handle */
export function valueOf(handle) {
  const state = handle.state();
  return state.loaded && state.value ? state.value : null;
}

/** The sentence of a refused write: the service's, else a plain one. @param {unknown} error */
function refusalOf(error) {
  const message = error && typeof error === "object" && "message" in error ? String(/** @type {{ message: unknown }} */ (error).message || "") : "";
  return message || "The service refused it.";
}

/** @type {import("./index.js").Mount} */
export function mount(first) {
  /** @type {MountContext} */
  let ctx = first;
  let alive = true;
  /** @type {{ key: string, screen: ReturnType<typeof createScreen> } | null} */
  let built = null;
  /** @type {Map<string, RetryState>} the Retry sent for each task, by "<project>/<task>" */
  const retries = new Map();
  const holds = createHolds(() => ctx);
  /** @type {ReturnType<typeof createWaiting> | null} the panel of a detail that cannot be drawn */
  let waiting = null;
  /** What Try again reads again. */
  let again = () => {};

  /** @type {Opener | null} the content the route's task was opened from ("Back to <name>"), or null */
  let opener = null;
  /** @type {string | null} the task's route the opener belongs to */
  let openedAt = null;

  /** Close the detail to its parent route, once, while the route still names it. */
  function onClose() {
    if (!alive) return;
    const name = ctx.route.name;
    if (name === "task" || name === "request") ctx.close();
  }

  /** "Back to <opener>": the content the task was opened from, else the close. */
  function onBack() {
    if (!alive) return;
    if (opener && ctx.route.name === "task") ctx.replace(opener.hash);
    else onClose();
  }

  /** The opener of the route's task: named when the route was opened over another content, kept while the route stays. */
  function aim() {
    const route = ctx.route;
    const hash = route.name === "task" && route.project && route.task !== null ? taskHash(route.project, route.task) : null;
    if (hash === openedAt) return;
    opener = hash ? OPENERS.get(hash) || null : null;
    if (hash) OPENERS.delete(hash);
    openedAt = hash;
  }

  /** Send Retry for the route's task: only a task the page may retry, once at a time. @param {string} id */
  async function onRetry(id) {
    const project = ctx.route.project;
    const task = ctx.route.task;
    if (!alive || !project || task === null || String(task) !== String(id) || !ctx.can("retry")) return;
    const key = `${project}/${task}`;
    const now = retries.get(key);
    if (now && now.status === "sending") return;
    retries.set(key, { status: "sending" });
    draw();
    try {
      const out = /** @type {unknown} */ (await ctx.api.retry(project, task));
      if (out && typeof out === "object" && typeof (/** @type {{ job?: unknown }} */ (out)).job === "string") {
        await ctx.reads.follow(/** @type {import("../reads.js").Job} */ (out));
      }
      retries.delete(key);
    } catch (error) {
      retries.set(key, { status: "refused", refusal: refusalOf(error) });
    }
    if (!alive) return;
    draw();
    ctx.reload();
  }

  /**
   * The screen for the route (built again when the project or the request changes: the request's links are given to the block when it is made).
   * @param {string} project @param {number | null} request the route's request, or null on a task's route
   */
  function screenFor(project, request) {
    const key = `${project}/${request === null ? "" : request}`;
    if (built && built.key === key) return built.screen;
    if (built) built.screen.set({ detail: null });
    if (!ctx.frame) return null;
    const screen = createScreen({
      frame: ctx.frame, agentLook: ctx.agentLook,
      handlers: {
        detail: {
          onClose, onBack, onRetry: (id) => { onRetry(id); }, onCopy: (command) => { copyText(command); },
          stepHref: (taskId) => taskHash(project, Number(taskId)), decisionsHref: inboxHash(project),
          messagesHref: request === null ? auditHash(project, {}) : auditHash(project, { chain: `request:${request}` }),
        },
      },
    });
    built = { key, screen };
    return screen;
  }

  function draw() {
    if (!alive) return;
    const { route } = ctx;
    const project = route.project;
    holds.begin();
    if (!project || (route.name !== "task" && route.name !== "request")) { holds.end(); return; }
    const api = ctx.api;
    const status = holds.use(project, "status", api.status, project);
    const statusAnswer = /** @type {StatusAnswer | null} */ (valueOf(status));
    /** @type {import("../../screens/task_detail.js").TaskDetailModel["detail"]} */
    let detail = null;
    /** @type {import("../models/panel-state.js").PanelState | null} */
    let state = null;
    if (route.name === "task" && route.task !== null) {
      const task = holds.use(project, "task", api.task, project, route.task);
      again = () => { task.reload(); };
      state = panelStateOf(ctx.service, [task.state()], { gone: goneWords("task", route.task) });
      detail = taskView({
        answer: /** @type {TaskAnswer | null} */ (valueOf(task)), status: statusAnswer,
        permitted: ctx.can("retry"), retry: retries.get(`${project}/${route.task}`) || null, now: new Date(),
      });
      if (detail && opener) detail = { ...detail, back: opener.name };
    } else if (route.name === "request" && route.request !== null) {
      const agents = holds.use(project, "agents", api.agents, project);
      const live = typeof api.agentStates === "function" ? holds.use(project, "agent-states", api.agentStates, project) : null;
      again = () => { status.reload(); };
      detail = requestView({
        id: route.request, status: statusAnswer, agents: /** @type {AgentsAnswer | null} */ (valueOf(agents)),
        accepted: ctx.service.state !== "not-accepted",
        liveStates: live ? /** @type {import("../models/chrome.js").AgentStatesAnswer | null} */ (valueOf(live)) : null,
      });
      state = panelStateOf(ctx.service, [status.state()]) || (detail ? null : { kind: "gone", text: goneWords("request", route.request), retry: false });
    }
    holds.end();
    if (!ctx.frame) return;
    if (!waiting) waiting = createWaiting(ctx.frame, { onClose, onBack, onRetry: () => again() });
    if (state || !detail) {
      const task = route.name === "task";
      if (state) waiting.show({ title: task ? `Task ${route.task}` : `Request #${route.request}`, back: task && opener ? opener.name : null, state,
        sheet: { kind: "panel", view: `task_detail-${route.name}` } });
      return;
    }
    const own = detail;
    waiting.give(() => { const screen = screenFor(project, route.name === "request" ? route.request : null); if (screen) screen.set({ detail: own }); });
  }

  return {
    update(next) {
      ctx = next;
      aim();
      draw();
    },
    dispose() {
      alive = false;
      holds.release();
      if (built) built.screen.set({ detail: null });
      built = null;
      if (waiting) waiting.dispose();
    },
  };
}
