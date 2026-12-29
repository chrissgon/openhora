// @ts-check
// The mount of SCREEN-5, the decision card (`#/p/<id>/card/<decision>`), and the controller of one decision that the inbox's expanded item shares
// (`createDecision`, used by `mount/inbox.js`). The controller holds the decision's read (`GET …/pending/{id}`, `api.pendingItem`, registered with
// `reads.use`), builds the card's model with `models/card.js` and sends what a word of the card asks, and nothing else.
//
// The approval is bound to what was drawn (decisions REQ-20, the plan's 7.3 path 1): the block binds the hash to the card in its markup when it draws it
// and gives it back at the click (`payload.hash`); this controller sends that hash, never one read at the click, and never reads the decision between the
// click and the request. A plan's or an effect's approval without its hash is never sent (`models/card.js` requestOf). After any answer the card is read
// again, and a job (202) is followed to its end (`reads.follow`).
//
// A deliver effect opened on this computer's own page reads, besides the decision, what that page alone shows (`models/card.js` localReadsOf): the
// credits and sound licences (`api.videoCredits`) and the scan's rows (`api.videoRenderScan`) of its task, each only when the policy allows its
// operation and the delivery holds it; over the local network neither is read. A body is drawn by the page's Markdown renderer (`js/markdown.js`).
//
// "Back to <opener>": the shell keeps no opener for a mount to push (its MountContext has none), so the inbox's rows and the day's list name themselves
// when they open a card (`openCard`); a card opened from a link, a toast or a reload has no opener and shows Close only (the plan's section 2.3).

import { createScreen } from "../../screens/decision_card.js";
import { agentHash, cardHash } from "../routes.js";
import { onLoopback } from "../../cards/deliver.js";
import { cardOf, failureOf, handedLine, hashOf, isJobRequest, isOpen, jobFailureOf, loadingCardOf, localReadsOf, openRows, requestOf } from "../models/card.js";
import { plainFileName } from "../models/upload-name.js";
import { COPY } from "../../blocks/decision-card-model.js";
import { lineText } from "../../permissions.js";
import { failureOf as readFailureOf, goneWords, panelStateOf } from "../models/panel-state.js";
import { notHeld } from "../models/gaps.js";
import { requestLineOf } from "../models/request-name.js";
import { renderMarkdown } from "../../markdown.js";
import { createWaiting } from "../waiting.js";

/**
 * @typedef {import("./index.js").MountContext} MountContext
 * @typedef {import("../reads.js").ReadHandle} ReadHandle
 * @typedef {import("../models/card.js").PendingItem} PendingItem
 * @typedef {import("../models/card.js").CardRequest} CardRequest
 * @typedef {import("../../blocks/decision-card.js").CardModel} CardModel
 * @typedef {import("../../blocks/decision-card.js").CardHandlers} CardHandlers
 * @typedef {import("../../blocks/decision-card.js").AnswerPayload} AnswerPayload
 * @typedef {import("../../blocks/decision-card.js").Failure} Failure
 * @typedef {{ name: string, hash: string }} Opener
 */

/** The card routes opened from a list that names itself (the inbox, the day's decisions), by the card's hash: the card's "Back to <name>". */
const OPENERS = new Map();

/**
 * Open a decision's card, naming the list it was opened from (its "Back to <name>" returns there), or none.
 * @param {MountContext} ctx @param {string} project @param {number} id @param {Opener | null} [opener]
 */
export function openCard(ctx, project, id, opener = null) {
  const hash = cardHash(project, id);
  if (opener) OPENERS.set(hash, opener); else OPENERS.delete(hash);
  ctx.go(hash);
}

/** The host of an address `host:port` as the page was opened on it ("127.0.0.1", "[::1]"), or "". @param {string} address */
export function hostOf(address) {
  const value = typeof address === "string" ? address : "";
  if (value.startsWith("[")) return value.slice(0, value.indexOf("]") + 1);
  return value.split(":")[0] || "";
}

/**
 * The state of an agent of a project as the chrome's list draws it (v1: derived from `status` and `agents`, `models/chrome.js` agentStates), or undefined.
 * @param {MountContext} ctx @param {string} project @param {string} agent
 */
export function agentStateIn(ctx, project, agent) {
  const listed = ctx.chrome && ctx.chrome.list ? ctx.chrome.list.projects || [] : [];
  const found = listed.find((p) => p.id === project);
  const areas = (found && found.areas) || [];
  for (const area of areas) {
    const row = area.agents.find((a) => (a.id || a.name) === agent);
    if (row) return row.state;
  }
  return undefined;
}

/** The base64 of a file's bytes (the body of a hand-over), chunked so that a large file does not overflow the call stack. @param {ArrayBuffer} buffer */
export function base64Of(buffer) {
  const bytes = new Uint8Array(buffer);
  let out = "";
  for (let i = 0; i < bytes.length; i += 0x8000) out += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  return btoa(out);
}

/** Put a text on the clipboard; a refusal leaves it on the screen to select. @param {string} value */
async function copy(value) {
  const nav = typeof navigator === "undefined" ? null : navigator;
  try {
    if (nav && nav.clipboard) await nav.clipboard.writeText(value);
  } catch (e) {
    // the clipboard refused: the text stays on the screen
  }
}

/** @param {unknown} value @returns {value is Record<string, any>} */
const isObject = (value) => value !== null && typeof value === "object" && !Array.isArray(value);

/** The words taken on decisions in this page's life, by the page (its `typed`) and then by project and decision. @type {WeakMap<object, Map<string, string>>} */
const TAKEN = new WeakMap();

/**
 * The controller of one decision: its read, its card's model and the requests of its words. `redraw` is the host's (it builds the model again with
 * `model()` and draws it); `onNext` is what "Next decision (n left)" does there.
 * @param {{ redraw: () => void, onNext: () => void }} host
 */
export function createDecision({ redraw, onNext }) {
  /** @type {MountContext | null} */
  let ctx = null;
  /** @type {string | null} */
  let project = null;
  /** @type {number | null} */
  let id = null;
  /** @type {ReadHandle | null} */
  let handle = null;
  /** @type {ReadHandle | null} */
  let flowsHandle = null;
  /** @type {ReadHandle | null} the credits and sound licences of a delivery, read on this computer's own page only */
  let creditsHandle = null;
  /** @type {ReadHandle | null} the rows the scan of a delivery's finished video read, on this computer's own page only */
  let scanHandle = null;
  /** @type {ReadHandle | null} the project's status, for the request the decision is for */
  let statusHandle = null;
  /** Whether what the person typed on this decision before was given back: once after each aim, never over what is typed next. */
  let restored = false;
  /** The read cache's mark of the answer a write gave (`state.done`): only a read asked after it may take that word back. */
  let answered = 0;
  /** Each aim at a decision, and the dispose, start a new generation: an answer that comes back for an earlier one draws nothing. */
  let generation = 0;
  const state = {
    busy: /** @type {string | null} */ (null), failure: /** @type {Failure | null} */ (null), plain: false, choosing: false,
    done: /** @type {string | null} */ (null), reopened: false, handed: /** @type {string | null} */ (null),
    changes: /** @type {import("../../blocks/decision-card.js").ChangesState} */ ({}),
  };

  function release() {
    if (handle) handle.release();
    if (flowsHandle) flowsHandle.release();
    if (creditsHandle) creditsHandle.release();
    if (scanHandle) scanHandle.release();
    if (statusHandle) statusHandle.release();
    statusHandle = null;
    handle = null;
    flowsHandle = null;
    creditsHandle = null;
    scanHandle = null;
  }

  /**
   * Register the local reads a deliver card asks (`localReadsOf`), once each for the decision held: none over the local network, none the policy
   * withholds, none the delivery does not hold, none a client without the function makes.
   * @param {MountContext} c @param {string} p @param {PendingItem} it @param {boolean} lan
   */
  function localReads(c, p, it, lan) {
    const wanted = localReadsOf(it, lan, can);
    const task = Number(it.task_id);
    if (wanted.credits && !creditsHandle && typeof c.api.videoCredits === "function") {
      creditsHandle = c.reads.use({ project: p, read: "video-credits" }, c.api.videoCredits, p, task);
    }
    if (wanted.scan && !scanHandle && typeof c.api.videoRenderScan === "function") {
      scanHandle = c.reads.use({ project: p, read: "video-render-scan" }, c.api.videoRenderScan, p, task);
    }
  }

  /**
   * Hold the decision `id` of `project` (null: none). The same decision keeps what the person did on it; another starts afresh.
   * @param {MountContext} next @param {string | null} p @param {number | null} d
   */
  function aim(next, p, d) {
    ctx = next;
    if (p === project && d === id) return;
    release();
    generation += 1;
    project = p;
    id = d;
    state.busy = null; state.failure = null; state.plain = false; state.choosing = false; state.done = null; state.reopened = false; state.handed = null; state.changes = {};
    restored = false;
    if (p && d !== null && typeof next.api.status === "function") statusHandle = next.reads.use({ project: p, read: "status" }, next.api.status, p);
    // a client without the read (a stand-in of a test) draws no card, as a decision not read yet
    if (p && d !== null && typeof next.api.pendingItem === "function") handle = next.reads.use({ project: p, read: "pending-item" }, next.api.pendingItem, p, d);
  }

  /** What was taken here on the decision held, kept for as long as the page lives (`ctx.typed` stands for the page), or nothing. */
  const takenHere = () => (ctx && ctx.typed ? TAKEN.get(ctx.typed)?.get(JSON.stringify([project, id])) : undefined);

  /** The decision as it was last read, or null. A read that says it is not there leaves nothing of it, but what was taken here. @returns {PendingItem | null} */
  function item() {
    const read = handle ? handle.state() : null;
    if (read && read.error && notHeld(read.error) && !state.done && !takenHere()) return null;
    const value = read ? read.value : null;
    return isObject(value) && typeof value.id === "number" ? /** @type {PendingItem} */ (value) : null;
  }

  /** The error of the decision's read, or null. */
  function error() {
    return handle ? handle.state().error : null;
  }

  /**
   * Where the text typed on a decision is kept while the page lives (`ctx.typed`, in memory only): by the project, the decision, when it was made
   * and the hash of what was drawn, so that it never reaches another decision or a changed one.
   * @param {PendingItem} it @param {string} [hash]
   */
  const keyOf = (it, hash = hashOf(it)) => JSON.stringify([project, it.id, it.created_at || "", hash]);

  /** What was typed on this decision before the card was taken away, the first time it is drawn again; nothing for a resolved one. @param {PendingItem} it */
  function typedBefore(it) {
    const kept = ctx && ctx.typed;
    if (!kept) return null;
    if (it.status === "resolved") kept.delete(keyOf(it));
    if (restored) return null;
    restored = true;
    const found = kept.get(keyOf(it));
    return found ? { ...found } : null;
  }

  /** @param {string} op @param {string} [kind] */
  const can = (op, kind) => Boolean(ctx && project && ctx.reads.can(project, op, kind));

  /** The flows to route with, once read: their names, the ones that load. @returns {string[] | null} */
  function flows() {
    const s = flowsHandle ? flowsHandle.state() : null;
    if (!s || !s.loaded || !isObject(s.value) || !Array.isArray(s.value.flows)) return null;
    return s.value.flows.filter((f) => isObject(f) && typeof f.flow === "string" && f.flow && !f.error).map((f) => /** @type {string} */ (f.flow));
  }

  /** The decision's row of its project's pending list, as the shell's cache holds it, or null. */
  function row() {
    if (!ctx || !project || id === null) return null;
    const pending = ctx.reads.pending(project);
    return openRows(pending ? pending.value : null).find((r) => r.id === id) || null;
  }

  /**
   * The card's model now: the decision as read; before it is read, its row of the pending list with a loading line (a click never waits for the read
   * to show the card); null when neither is there.
   * @param {{ projectName: string, back?: string | null, left: number, now?: Date }} extra
   * @returns {CardModel | null}
   */
  function model(extra) {
    const it = item();
    if (!it && ctx && project) {
      const c = ctx;
      const p = project;
      const err = error();
      const loading = loadingCardOf(row(), { projectName: extra.projectName, now: extra.now || new Date(), back: extra.back || null,
        stateOf: (agent) => agentStateIn(c, p, agent), // the card's own words for a write are not a read's (models/panel-state.js): the service's sentence is drawn for a 403 only
        failure: err ? { text: readFailureOf(err, goneWords("decision", id || 0), acceptedOf(c, p)).text } : null });
      return loading ? { ...loading, project: p } : null;
    }
    if (!it || !ctx || !project) return null;
    const p = project;
    const c = ctx;
    const listed = flows();
    const flowsFailed = flowsHandle ? flowsHandle.state().error : null;
    const reading = state.choosing && listed === null && !flowsFailed;
    // opened again while its read fails: what was taken here stands, with what the read says
    const unread = error();
    if (!state.done && unread) state.done = takenHere() || null;
    // what was read wins over what the answer of a write said: a read asked after it that shows the decision open draws it open
    if (state.done && isOpen(it) && handle?.since(answered)) {
      state.done = null;
      if (c.typed) TAKEN.get(c.typed)?.delete(JSON.stringify([p, it.id]));
    }
    const lan = !onLoopback(hostOf(c.address));
    localReads(c, p, it, lan);
    const before = typedBefore(it);
    const card = cardOf(it, {
      request: requestLineOf(statusHandle ? statusHandle.state().value : null, it.task_id),
      projectName: extra.projectName, now: extra.now || new Date(), lan, can,
      credits: creditsHandle ? creditsHandle.state().value : null, scan: scanHandle ? scanHandle.state().value : null,
      stateOf: (agent) => agentStateIn(c, p, agent), back: extra.back || null, left: extra.left, busy: reading ? "choose-flow" : state.busy,
      failure: state.failure || (state.choosing && flowsFailed ? failureOf(flowsFailed, "choose-flow") : null)
        || (state.done && unread ? { text: readFailureOf(unread, goneWords("decision", it.id), acceptedOf(c, p)).text } : null), flows: listed, choosing: state.choosing,
      plain: state.plain, done: state.done, reopened: state.reopened, handed: state.handed,
      changes: typeof c.api.changes === "function" ? state.changes : null,
    });
    if (card && before) card.typed = before;
    // two projects can hold a decision of the same id: the card is known by both
    return card ? { ...card, project: p } : null;
  }

  /**
   * Send one request of the card: the client's function the word names, for this decision and nothing else.
   * @param {MountContext} c @param {string} p @param {PendingItem} it @param {CardRequest} request
   * @returns {Promise<unknown>}
   */
  function send(c, p, it, request) {
    const api = c.api;
    if (request.call === "approve") {
      if (request.sha256 === undefined) return api.approve(p, it.id);
      return request.goAhead ? api.approve(p, it.id, request.sha256, { goAhead: request.goAhead }) : api.approve(p, it.id, request.sha256);
    }
    if (request.call === "reject") return api.reject(p, it.id, request.note);
    if (request.call === "answer") return api.answer(p, it.id, request.text);
    if (request.call === "release") return api.release(p, it.id);
    if (request.call === "route") return api.route(p, request.task, { flow: request.flow });
    return api.cancel(p, request.task);
  }

  /**
   * Read the decision again (the card after an answer, a failure or an out-of-date click), then draw. A read that fails or never comes leaves the
   * answer standing, until a later one answers. @param {number} mine
   */
  async function reread(mine) {
    if (handle) await handle.fresh();     // a read asked after the answer: one already on its way was asked before the write and would undo it
    if (mine !== generation) return;
    redraw();
  }

  /**
   * A word of the card: the one request it asks, sent with the hash the block read back from its own markup (`payload.hash`).
   * @param {number} cardId @param {string} word @param {AnswerPayload} payload
   */
  async function answer(cardId, word, payload) {
    const it = item();
    const c = ctx;
    const p = project;
    if (!it || !c || !p || it.id !== cardId || state.busy) return;
    const found = requestOf(it, word, payload, can);
    if (!found) return;
    const mine = generation;
    if ("refusal" in found) {
      state.failure = { text: found.refusal, word };
      redraw();
      if (found.refusal === COPY.outOfDate) await reread(mine);
      return;
    }
    state.busy = word;
    state.failure = null;
    redraw();
    /** @type {Failure | null} */
    let failure = null;
    try {
      const result = await send(c, p, it, found.request);
      let last = isObject(result) ? result : null;
      if (isJobRequest(found.request) && last && last.job !== undefined && last.job !== null) {
        last = await c.reads.follow({ ...last, job: String(last.job), project: p }, { wait: false });     // what the job answered is drawn, not the reload after it
      } else if (last) {
        last = { state: "done", result: last };
      }
      failure = jobFailureOf(last, word);
    } catch (e) {
      failure = failureOf(e, word);
    }
    if (!failure && c.typed) {
      c.typed.delete(JSON.stringify([p, it.id, it.created_at || "", hashOf(it)]));
      const taken = TAKEN.get(c.typed) || new Map();
      TAKEN.set(c.typed, taken.set(JSON.stringify([p, it.id]), word));
    }
    if (mine !== generation) return;
    state.busy = null;
    state.failure = failure;
    if (!failure) { state.done = word; answered = handle ? handle.mark() : 0; }
    redraw();
    await reread(mine);
  }

  /** "Choose a flow": the flows of the project are read once, then the person picks one; the policy may withhold `route`. */
  function chooseFlow() {
    const c = ctx;
    const p = project;
    if (!c || !p || state.busy) return;
    if (!can("route")) {
      state.failure = { text: lineText(["route"]), word: "choose-flow" };
      redraw();
      return;
    }
    state.choosing = true;
    state.failure = null;
    if (!flowsHandle) flowsHandle = c.reads.use({ project: p, read: "flows" }, c.api.flows, p);
    redraw();
  }

  /**
   * A file handed over to a review's task (`POST …/tasks/{id}/files`).
   * @param {number} cardId @param {File} file
   */
  async function handFile(cardId, file) {
    const it = item();
    const c = ctx;
    const p = project;
    if (!it || !c || !p || it.id !== cardId || it.kind !== "review" || state.busy) return;
    if (!can("hand-over")) { state.failure = { text: lineText(["hand-over"]) }; redraw(); return; }
    const mine = generation;
    state.busy = "hand-over";
    state.failure = null;
    state.handed = null;
    redraw();
    /** @type {Failure | null} */
    let failure = null;
    /** @type {string | null} */
    let handed = null;
    try {
      const body = base64Of(await file.arrayBuffer());
      const answer = await c.api.handOver(p, Number(it.task_id), plainFileName(file.name), body);
      handed = handedLine(answer, String(file.name));
    } catch (e) {
      failure = failureOf(e);
    }
    if (mine !== generation) return;
    state.busy = null;
    state.failure = failure;
    state.handed = handed;
    await reread(mine);
  }

  /**
   * A verdict on the review's run (`POST …/runs/{id}/verdict`).
   * @param {number} cardId @param {string} word
   */
  async function verdict(cardId, word) {
    const it = item();
    const c = ctx;
    const p = project;
    if (!it || !c || !p || it.id !== cardId || it.kind !== "review" || state.busy || typeof it.run_id !== "number") return;
    if (!can("verdict")) { state.failure = { text: lineText(["verdict"]) }; redraw(); return; }
    const mine = generation;
    state.busy = "verdict";
    state.failure = null;
    redraw();
    /** @type {Failure | null} */
    let failure = null;
    try {
      await c.api.verdict(p, it.run_id, word);
    } catch (e) {
      failure = failureOf(e);
    }
    if (mine !== generation) return;
    state.busy = null;
    state.failure = failure;
    redraw();
  }

  /**
   * Reopen a decision an agent took (`POST …/pending/{id}/reopen`, G-26): the resolved line then says a new decision waits; a refusal stands under it.
   * @param {number} cardId
   */
  async function reopen(cardId) {
    const it = item();
    const c = ctx;
    const p = project;
    if (!it || !c || !p || it.id !== cardId || state.busy || state.reopened) return;
    if (!can("answer")) { state.failure = { text: lineText(["answer"]), word: "reopen" }; redraw(); return; }
    const mine = generation;
    state.busy = "reopen";
    state.failure = null;
    redraw();
    /** @type {Failure | null} */
    let failure = null;
    try {
      await c.api.reopen(p, it.id);
    } catch (e) {
      failure = failureOf(e, "reopen");
    }
    if (mine !== generation) return;
    state.busy = null;
    state.failure = failure;
    if (!failure) {
      state.reopened = true;
      if (c.typed) TAKEN.get(c.typed)?.delete(JSON.stringify([p, it.id]));
    }
    redraw();
  }

  /**
   * "Show the changes" (`GET …/pending/{id}/changes`), read when it is pressed and kept for as long as the card is held: the change set of a decision
   * never changes. With `path`, the lines of one file of a change that is too long to be read at once.
   * @param {number} cardId @param {string} [path]
   */
  async function showChanges(cardId, path) {
    const it = item();
    const c = ctx;
    const p = project;
    if (!it || !c || !p || it.id !== cardId) return;
    const mine = generation;
    const put = (/** @type {{ busy?: boolean, failure?: Failure | null, diff?: string, found?: Record<string, any> }} */ now) => {
      state.changes = path === undefined ? now : { ...state.changes, parts: { ...state.changes.parts, [path]: now } };
      redraw();
    };
    put({ busy: true });
    try {
      const found = /** @type {Record<string, any>} */ (await (path === undefined ? c.api.changes(p, cardId) : c.api.changes(p, cardId, { file: path })));
      if (mine === generation) put(path === undefined ? { found } : { diff: String(found.diff || "") });
    } catch (e) {
      // an error of the service itself: the words of a read, since nothing was sent (the card's own are for a word it sent)
      const broke = /** @type {{ status?: number }} */ (e || {}).status === 500;
      if (mine === generation) put({ failure: broke ? { text: readFailureOf(/** @type {{ status?: number }} */ (e)).text } : failureOf(e) });
    }
  }

  /** The card's handlers the controller answers (the host adds Close and Back). */
  const handlers = {
    onAnswer: (/** @type {number} */ cardId, /** @type {string} */ word, /** @type {AnswerPayload} */ payload) => { answer(cardId, word, payload); },
    onStale: () => { reread(generation); },
    onTyped: (/** @type {"answer" | "note" | "comment"} */ field, /** @type {string} */ value, /** @type {string} */ hash) => {
      const it = item();
      const kept = ctx && ctx.typed;
      if (!it || !kept) return;
      const key = keyOf(it, hash || "");
      kept.set(key, { ...kept.get(key), [field]: value });
    },
    onChooseFlow: () => chooseFlow(),
    onHandFile: (/** @type {number} */ cardId, /** @type {File} */ file) => { handFile(cardId, file); },
    onVerdict: (/** @type {number} */ cardId, /** @type {string} */ word) => { verdict(cardId, word); },
    onPlain: (/** @type {boolean} */ on) => { state.plain = on; redraw(); },
    onCopy: (/** @type {string} */ value) => { copy(value); },
    // no document viewer in v1 (Q-3): a returned path is text, and its link copies it
    onOpenPath: (/** @type {string} */ path) => { copy(path); },
    onNext: () => onNext(),
    onReopen: (/** @type {number} */ cardId) => { reopen(cardId); },
    onChanges: (/** @type {number} */ cardId, /** @type {string | undefined} */ path) => { showChanges(cardId, path); },
    // a body of a question, an acceptance and a review, and the planning agent's reply, drawn by the page's one renderer (nodes only; raw HTML stays text)
    markdown: (/** @type {string} */ value) => /** @type {HTMLElement} */ (renderMarkdown(value)),
    agentHref: (/** @type {string} */ agent) => (project ? agentHash(project, agent) : "#"),
  };

  return {
    aim, item, error, model, handlers,
    /** Read the decision again. */
    reload() { return handle ? handle.reload() : undefined; },
    /** The decision held: its project and id. */
    target: () => ({ project, id }),
    dispose() {
      generation += 1;
      release();
      ctx = null;
      project = null;
      id = null;
    },
  };
}

/** Whether the projects list says the project's settings are accepted. @param {MountContext} ctx @param {string} project */
function acceptedOf(ctx, project) {
  const entry = /** @type {{ config?: { accepted?: unknown } } | null} */ (/** @type {unknown} */ (ctx.reads.project(project)));
  return Boolean(entry && entry.config && entry.config.accepted === true);
}

/**
 * The open decisions of a project other than `id`, oldest first (the card's "Next decision (n left)").
 * @param {MountContext} ctx @param {string} project @param {number | null} id
 */
export function othersOf(ctx, project, id) {
  const pending = ctx.reads.pending(project);
  return openRows(pending ? pending.value : null).filter((row) => row.id !== id);
}

/** @type {import("./index.js").Mount} */
export function mount(first) {
  /** @type {MountContext} */
  let ctx = first;
  let closing = false;
  /** @type {Opener | null} */
  let opener = null;
  /** @type {string | null} the card's route the opener belongs to */
  let openedAt = null;
  /** Set while "Next decision" moves the card along: the opener stays with it. */
  let moving = false;
  /** @type {string} the card's last model, as text: a redraw that changed nothing in it, with the card still in the page, leaves it as it is */
  let shape = "";

  const decision = createDecision({ redraw: () => draw(), onNext: () => next() });
  const screen = createScreen({
    layout: first.layout, agentLook: first.agentLook, ...(first.frame ? { frame: first.frame } : {}),
    handlers: { card: { ...decision.handlers, agentLook: first.agentLook, onClose: () => close(), onBack: () => back() } },
  });
  // the card's own Escape (Back, or Close) is the card's: the block marks the press it takes (preventDefault), so the shell does not close a second layer
  // for it; a press a typed field of the card keeps is left unmarked, and the shell's field rule (layers.keepsEscape) keeps it too (decisions REQ-19)

  /** The panel of a decision that cannot be drawn. */
  const waiting = first.frame ? createWaiting(first.frame, { onClose: () => close(), onBack: () => back(), onRetry: () => decision.reload() }) : null;

  /** Close the card to its parent route, once. */
  function close() {
    if (closing) return;
    closing = true;
    ctx.close();
  }

  /** "Back to <opener>": the list the card was opened from. */
  function back() {
    if (!opener) { close(); return; }
    closing = true;
    ctx.replace(opener.hash);
  }

  /** "Next decision (n left)": the oldest other open decision of the same project, in place of this one. */
  function next() {
    const { project, id } = decision.target();
    if (!project) return;
    const others = othersOf(ctx, project, id);
    if (!others.length) return;
    moving = true;
    ctx.replace(cardHash(project, others[0].id));
  }

  function draw() {
    const { project, id } = decision.target();
    if (!project || id === null) { shape = ""; screen.set({ card: null }); return; }
    const entry = ctx.reads.project(project);
    const name = entry && typeof entry.name === "string" && entry.name ? entry.name : project;
    const model = decision.model({ projectName: name, back: opener ? opener.name : null, left: othersOf(ctx, project, id).length });
    // a decision not read yet draws its loading card when the list gave its title; anything else that cannot be drawn says why in its place
    const state = !model || ctx.service.problem || (!decision.item() && decision.error())
      ? panelStateOf(ctx.service, [{ value: decision.item(), error: decision.error(), loaded: true }], { gone: goneWords("decision", id) }) : null;
    if (state && waiting) {
      shape = "";
      waiting.show({ of: `${project} decision ${id}`, title: `Decision #${id}`, back: opener ? opener.name : null, state, sheet: { kind: "card" } });
      return;
    }
    const now = model ? JSON.stringify(model) : "";
    if (model && now === shape && screen.card.el.isConnected) return;
    shape = now;
    if (waiting) waiting.give(() => screen.set({ card: model }), `${project} decision ${id}`); else screen.set({ card: model });
  }

  /** @param {MountContext} next */
  function update(next) {
    ctx = next;
    const route = next.route;
    const hash = route.project && route.decision !== null ? cardHash(route.project, route.decision) : null;
    if (hash !== openedAt) {
      // a card opened from a list keeps its opener while Next moves it along the same project; any other link takes the one it was opened with
      const named = hash ? OPENERS.get(hash) : undefined;
      if (hash) OPENERS.delete(hash);
      opener = named || (moving ? opener : null);
      moving = false;
      openedAt = hash;
      closing = false;
    }
    decision.aim(next, route.project, route.decision);
    draw();
  }

  update(first);

  return {
    update,
    dispose() {
      decision.dispose();
      screen.set({ card: null });
      screen.dispose();
      if (waiting) waiting.dispose();
    },
  };
}
