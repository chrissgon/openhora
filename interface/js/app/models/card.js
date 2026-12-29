// @ts-check
// The decision card's model (SCREEN-5, the block `blocks/decision-card.js`), built from the service's answer of one decision (`GET …/pending/{id}`,
// `api.pendingItem`), and the one request each of its words sends. Pure: no document, no client, no storage; the mounts (`mount/card.js` for the card's
// route, `mount/inbox.js` for the inbox's expanded decision) call it on every draw and send what `requestOf` says.
//
// The hash a card approves (decisions REQ-20, the plan's section 4 row 5 and 7.3 path 1, R3-04), by kind: a plan's is `payload.plan_sha256`; an
// effect's is `payload_sha256`; an acceptance, a question, a review and an unrecognised route carry none. Each is taken from its own field only, never
// from the other one, and only when it is a whole sha256 (64 lower-case hex). A plan or an effect whose hash is empty or missing draws no approve word:
// `runtime/ops.py` approves a plan unchecked when no sha256 is sent, so the page never sends an approval without the hash it drew. At the click the
// mount sends the hash the block read back from its own markup, and `requestOf` refuses a plan's or an effect's approval whose hash is empty.
// Every word, title and text of the model is the service's; the fixed sentences are the card's own (`decision-card-model.js` COPY) or the old card's
// (`floor/cards.js`, `floor/widgets.js`), copied here since those files go with the old page. Nothing is invented: a value the answer lacks is left out.
//
// A deliver effect on this computer's own page carries what that page alone shows (contracts/runtime.md: the scan's lines "are shown on this computer's page
// alone", the delivery card "draws them as text"; the old card's creditsBlock, soundsBlock and scanBlock): the pictures' credits and source pages and the
// sounds' licence lines with the sha256 of their rows (`GET …/videos/{task}/media/credits`, op `video-credits`), and the rows the scan of the finished video
// read (`GET …/videos/{task}/render-scan`, op `video-render-scan`). `localReadsOf` says which of the two reads the mount makes: none over the local
// network, none the policy withholds, none the delivery does not hold (`payload.effect.assets`, `.audio`, `.scan`).

import * as format from "../../format.js";
import { can as permitted, lineText } from "../../permissions.js";
import { languageLine, limitsLine, payloadOf, planText, taskRows } from "../../cards/plan-rows.js";
import { COPY, OPS } from "../../blocks/decision-card-model.js";
import { PLANNING, shownName } from "./chrome.js";

/**
 * @typedef {import("../../blocks/decision-card.js").CardModel} CardModel
 * @typedef {import("../../blocks/decision-card.js").EffectContent} EffectContent
 * @typedef {import("../../blocks/decision-card.js").PlanContent} PlanContent
 * @typedef {import("../../blocks/decision-card.js").PlanRow} PlanRow
 * @typedef {import("../../blocks/decision-card.js").PlanWait} PlanWait
 * @typedef {import("../../blocks/decision-card.js").ReviewContent} ReviewContent
 * @typedef {import("../../blocks/decision-card.js").RouteContent} RouteContent
 * @typedef {import("../../blocks/decision-card.js").Failure} Failure
 * @typedef {import("../../blocks/decision-card.js").AnswerPayload} AnswerPayload
 * @typedef {import("../../blocks/decision-card-model.js").CardAgent} CardAgent
 * @typedef {import("../../blocks/decision-card-model.js").AgentState} CardAgentState
 */

/**
 * One decision as `GET …/pending/{id}` answers it (`runtime/ops.py` pending_item; the fixtures `fixtures/pending-<kind>.json` written from it). Every field is
 * optional: an older or a newer service may leave one out, and a missing field reads as nothing.
 * @typedef {{ id: number, task_id?: number | null, run_id?: number | null, kind?: string, title?: string, body?: string, payload?: Record<string, any> | null,
 *   payload_sha256?: string | null, status?: string, resolution?: string | null, resolved_by?: string | null, created_at?: string, agent?: string | null,
 *   actions?: string[],
 *   effect_word?: string | null }} PendingItem
 */

/**
 * What a card is drawn with besides the decision: the project's name, the time now, whether the page is on the local network (not this computer's own
 * address: a delivery is not approved there), the page's policy for the decision's project, the asking agent's state, the opener's name ("Back to <name>"),
 * how many other decisions stay open, the word in flight, the failure to draw, the flows to route with (null until read) and whether the person is
 * choosing one, the plain-text choice, the word that resolved an unrecognised route (its result words are its own), and for a delivery on this computer's
 * own page the answers of its two local reads (`credits`: `GET …/videos/{task}/media/credits`; `scan`: `GET …/videos/{task}/render-scan`), null until read, and the line after a file
 * was handed over (`handed`).
 * @typedef {{ projectName: string, now: Date, lan?: boolean, can?: (op: string, kind?: string) => boolean, stateOf?: (agent: string) => string | undefined,
 *   back?: string | null, left?: number, busy?: string | null, failure?: Failure | null, flows?: string[] | null, choosing?: boolean, plain?: boolean,
 *   done?: string | null, reopened?: boolean, changes?: import("../../blocks/decision-card.js").ChangesState | null, credits?: unknown, scan?: unknown, handed?: string | null, request?: string | null }} CardOptions
 */

/**
 * The one request a word sends: the client's function and its arguments, the project and the decision aside (the mount adds them).
 * @typedef {{ call: "approve", sha256?: string, goAhead?: string[] } | { call: "reject", note?: string } | { call: "answer", text: string }
 *   | { call: "release" } | { call: "route", task: number, flow: string } | { call: "cancel", task: number }} CardRequest
 */

/** A whole sha256 as the service writes one. */
export const SHA256 = /^[0-9a-f]{64}$/;

/** The kinds whose approval is bound to a hash: a plan (`payload.plan_sha256`) and an effect (`payload_sha256`). */
export const HASHED_KINDS = Object.freeze(["plan", "effect"]);

/** The most a file handed over to a task may weigh (`runtime/drop.py` MAX_BYTES; `runtime/service.py` UPLOAD_BYTES), and its words. */
export const HAND_OVER = Object.freeze({ maxBytes: 25 * 1024 * 1024, limit: format.byteSize(25 * 1024 * 1024, true) });

/**
 * The line under the drop zone after a file was handed over (`POST …/tasks/{id}/files`): the name the service kept it under, when it is not the
 * chosen file's own (the page sends a plain name, `models/upload-name.js`), and the note of a task whose skill uses the web (`runtime/drop.py`
 * WEB_LINE, "for the page to show"); null when there is neither.
 * @param {unknown} answer the answer of `hand-over`: {task, path, bytes, sha256, web?, note?}
 * @param {string} chosen the chosen file's own name
 * @returns {string | null}
 */
export function handedLine(answer, chosen) {
  const a = isObject(answer) ? answer : {};
  const saved = typeof a.path === "string" ? a.path.split("/").pop() || "" : "";
  const parts = [];
  if (saved && saved !== chosen) parts.push(`Handed over as ${saved}.`);
  if (a.web === true && typeof a.note === "string" && a.note) parts.push(`Note: ${a.note}.`);
  return parts.length ? parts.join(" ") : null;
}

/** The sentences of a failure, as the old card said them (`floor/widgets.js` errorText, `cards/plan-rows.js` BUSY_TEXT). */
export const FAILURES = Object.freeze({
  unreachable: "The service could not be reached. Is it still running?",
  busy: "A model run is already going for this project. Nothing was started; try again when it ends.",
  gone: "That item is not there any more.",
  stopping: "The service is stopping.",
  failed: "The request failed.",
  jobFailed: "The job failed.",
});

/** @param {unknown} value @returns {value is Record<string, any>} */
const isObject = (value) => value !== null && typeof value === "object" && !Array.isArray(value);

/** @param {unknown} value @returns {string} */
const text = (value) => (typeof value === "string" ? value : "");

/** @param {unknown} value @returns {any[]} */
const listOf = (value) => (Array.isArray(value) ? value : []);

/** @param {unknown} value @returns {string} a whole sha256, or "" */
const hashText = (value) => (typeof value === "string" && SHA256.test(value) ? value : "");

/**
 * The hash a decision's approval carries, by kind, from its own field only: a plan's `payload.plan_sha256`, an effect's `payload_sha256`, "" for every
 * other kind and for a hash that is empty, missing or not a whole sha256.
 * @param {PendingItem | null | undefined} item
 * @returns {string}
 */
export function hashOf(item) {
  if (!item) return "";
  if (item.kind === "plan") return hashText(payloadOf(item).plan_sha256);
  if (item.kind === "effect") return hashText(item.payload_sha256);
  return "";
}

/**
 * Whether a decision is the question of a reply that named no route (the unrecognised route, A-25): a question whose payload's `actions` are the two
 * words of the runtime, `choose-flow` and `cancel` (`floor/cards.js` isUnrecognised).
 * @param {PendingItem | null | undefined} item
 */
export function isUnrecognised(item) {
  const words = item && item.kind === "question" && isObject(item.payload) ? listOf(item.payload.actions) : [];
  return words.includes("choose-flow") && words.includes("cancel");
}

/** Whether a decision is still open (no `status`, from an older service, reads as open). @param {PendingItem} item */
export function isOpen(item) {
  return !item.status || item.status === "open";
}

/**
 * The operation of the page's policy a word asks (`js/permissions.js`), with its kind for an approval: an effect is covered by its word (POL-1,
 * `approve:effect:<word>`), a plan and an acceptance by their kind; the choice of a flow asks `route`. Cancelling a request is a brake: it asks nothing.
 * @param {PendingItem} item @param {string} word
 * @returns {[string, string | undefined] | null}
 */
export function askOf(item, word) {
  if (word === "approved" || word === "accepted") {
    const kind = item.kind === "effect" && text(item.effect_word) ? `effect:${item.effect_word}` : text(item.kind);
    return ["approve", kind || undefined];
  }
  if (word === "route" || word === "choose-flow") return ["route", undefined];
  if (word === "cancel-request") return null;
  const op = /** @type {Record<string, string>} */ (OPS)[word];
  return op ? [op, undefined] : null;
}

/**
 * The words of `actions` the card may draw: a plan's or an effect's approval only with its hash; nothing once the decision is resolved (Reopen is the
 * resolved line's, `resolvedOf`).
 * @param {PendingItem} item
 * @returns {string[]}
 */
export function actionsOf(item) {
  if (!isOpen(item)) return [];
  const words = listOf(item.actions).filter((w) => typeof w === "string" && w);
  if (HASHED_KINDS.includes(text(item.kind)) && !hashOf(item)) return words.filter((w) => w !== "approved");
  return words;
}

/** The agent that took a resolved decision (`resolved_by` "agent:<name>"), or null: the person, a rule or an older service. @param {PendingItem} item */
export function resolverOf(item) {
  const by = text(item.resolved_by);
  return by.startsWith("agent:") && by.length > "agent:".length ? by.slice("agent:".length) : null;
}

/**
 * The words of `actions` the page's policy withholds: drawn as no button and named in the line under the others (decisions REQ-23).
 * @param {PendingItem} item @param {string[]} actions @param {(op: string, kind?: string) => boolean} can
 * @returns {string[]}
 */
export function withheldOf(item, actions, can) {
  return actions.filter((word) => {
    const ask = askOf(item, word);
    return ask !== null && !can(ask[0], ask[1]);
  });
}

/** The asking agent of a decision as the card shows it: the reception for none. @param {PendingItem} item @param {string | undefined} state @returns {CardAgent} */
export function agentOf(item, state) {
  const key = text(item.agent) || PLANNING;
  /** @type {CardAgentState} */
  const shown = state === "working" ? "working" : state === "waiting" ? "waiting" : "idle";
  return { key, name: shownName(key), state: shown };
}

/**
 * The tasks a plan will wait for and that the person may tell to go ahead: one entry per task that waits for another task (`payload.waits` with a
 * `task_id`), in the order of the tasks, with the runtime's reasons as its words (the rule of `cards/plan-waits.js` waitGroups, which goes with the old
 * page). A wait for a request the person set themselves has no box and is left out.
 * @param {Record<string, any>} payload
 * @returns {PlanWait[]}
 */
export function planWaits(payload) {
  const tasks = listOf(payload.tasks).filter(isObject);
  const titles = new Map(tasks.map((t) => [t.key, text(t.title) || t.key]));
  const order = tasks.map((t) => t.key);
  /** @type {Map<string, { key: string, task: string, reasons: string[], derived: boolean }>} */
  const groups = new Map();
  for (const w of listOf(payload.waits)) {
    if (!isObject(w) || !text(w.task_key) || !text(w.reason)) continue;
    if (!groups.has(w.task_key)) groups.set(w.task_key, { key: w.task_key, task: titles.get(w.task_key) || w.task_key, reasons: [], derived: false });
    const group = /** @type {{ key: string, task: string, reasons: string[], derived: boolean }} */ (groups.get(w.task_key));
    group.reasons.push(w.reason);
    if (w.task_id !== null && w.task_id !== undefined) group.derived = true;
  }
  return [...groups.values()].filter((g) => g.derived).sort((a, b) => order.indexOf(a.key) - order.indexOf(b.key))
    .map((g) => ({ key: g.key, task: g.task, waitsFor: g.reasons.join("; ") }));
}

/**
 * The files a task of the plan needs and that do not exist (`payload.missing`): one row for each task and file, the task by its title and the file by
 * its name.
 * @param {Record<string, any>} payload
 * @returns {{ task: string, file: string }[]}
 */
export function planMissing(payload) {
  const titles = new Map(listOf(payload.tasks).filter(isObject).map((t) => [t.key, text(t.title) || t.key]));
  /** @type {Map<string, { task: string, file: string }>} */
  const rows = new Map();
  for (const m of listOf(payload.missing)) {
    if (!isObject(m) || !text(m.task_key) || !text(m.path)) continue;
    const file = text(m.path).split("/").filter(Boolean).pop() || text(m.path);
    rows.set(`${m.task_key}\n${m.path}`, { task: titles.get(m.task_key) || m.task_key, file });
  }
  return [...rows.values()];
}

/**
 * A plan's content: the table from `payload.tasks`, the waits, the limits line with the plan's language line at its end (the language is part of what
 * the plan's hash covers, `cards/plan-rows.js` languageLine; the plan's section 4 row 5, R3-10), and the stored text whole.
 * @param {PendingItem} item @param {(agent: string) => CardAgentState} stateOf @param {boolean} goAhead whether the policy lets the person tick Go ahead
 * @returns {PlanContent}
 */
export function planOf(item, stateOf, goAhead) {
  /** @type {PlanRow[]} */
  const rows = taskRows(item).map((/** @type {Record<string, string>} */ row) => ({
    n: row.n, title: row.task, skill: row.skill, after: row.after, milestone: row.milestone, web: row.web,
    agent: row.agent && row.agent !== "-" ? { key: row.agent, name: shownName(row.agent), state: stateOf(row.agent) } : null,
  }));
  const limits = [limitsLine(item), languageLine(item)].filter(Boolean).join(" ");
  const payload = payloadOf(item);
  return { rows, waits: goAhead ? planWaits(payload) : [], missing: planMissing(payload), cycles: listOf(payload.cycles).length > 0, limits, text: planText(item) };
}

/**
 * A review's content: the paths it returned and kept, its ending, its task and the limit of a file handed over to that task.
 * @param {PendingItem} item
 * @returns {ReviewContent}
 */
export function reviewOf(item) {
  const payload = payloadOf(item);
  const paths = (/** @type {unknown} */ list) => listOf(list).filter(isObject).map((p) => text(p.path)).filter(Boolean);
  return { returned: paths(payload.returned), kept: paths(payload.kept), ending: text(payload.ending), taskId: Number(item.task_id) || 0,
    limit: HAND_OVER.limit, maxBytes: HAND_OVER.maxBytes };
}

/** The delivery document's facts of a deliver effect (`payload.effect`), or an empty object. @param {PendingItem} item @returns {Record<string, any>} */
function deliveryOf(item) {
  const payload = isObject(item.payload) ? item.payload : {};
  return isObject(payload.effect) ? payload.effect : {};
}

/**
 * The local reads a deliver card makes, on this computer's own page only: `credits` (`video-credits`: the pictures' credits, when the delivery holds
 * pictures that need one, and the sounds' licence lines, when it holds sounds) and `scan` (`video-render-scan`: when it holds a scan of the finished
 * video). None over the local network, none the policy withholds, none for a decision that is not an open deliver effect with its task.
 * @param {PendingItem | null | undefined} item @param {boolean} lan @param {(op: string, kind?: string) => boolean} can
 * @returns {{ credits: boolean, scan: boolean }}
 */
export function localReadsOf(item, lan, can) {
  if (lan || !isObject(item) || item.kind !== "effect" || text(item.effect_word) !== "deliver" || !isOpen(item) || !Number.isInteger(item.task_id)) {
    return { credits: false, scan: false };
  }
  const effect = deliveryOf(item);
  return { credits: Boolean(effect.assets || effect.audio) && can("video-credits"), scan: Boolean(effect.scan) && can("video-render-scan") };
}

/** The line the service writes on each card that holds changed files (`runtime/operations.py` SEE_CHANGES): how a terminal shows them. The page has a button. */
const SEE_CHANGES = /^See the changed lines: python3 runtime\/cli\.py changes [^\n]*$\n?/m;

/**
 * Whether an open decision holds changed files whose lines can be shown (SHOW-CHANGES-2): the review of a code job and a pull request.
 * @param {PendingItem | null | undefined} item
 * @returns {boolean}
 */
export function holdsChanges(item) {
  return isObject(item) && isOpen(item) && ["effect", "review", "question"].includes(text(item.kind)) && SEE_CHANGES.test(text(item.body));
}

/** The body of a review or a question as the card draws it: without the line for a terminal, when the button stands in its place. @param {PendingItem} item @param {boolean} shows */
const bodyOf = (item, shows) => (shows ? text(item.body).replace(SEE_CHANGES, "") : text(item.body));

/** The strings of a list, the rest left out. @param {unknown} value @returns {string[]} */
const linesOf = (value) => listOf(value).filter((line) => typeof line === "string" && line !== "");

/**
 * What the local reads of a deliver card give its body, each line as the service wrote it: the credits (the library's own lines, the credit lines and a
 * "Source page:" line per web page) when the delivery holds pictures, the sounds' licence lines and the sha256 of their rows when it holds sounds, and
 * the scan's rows when it holds a scan. A list with no line is left out.
 * @param {PendingItem} item @param {{ credits: boolean, scan: boolean }} wanted @param {unknown} credits @param {unknown} scan
 * @returns {{ credits?: string[], sounds?: string[], soundsSha256?: string, scan?: string[] }}
 */
export function deliverLinesOf(item, wanted, credits, scan) {
  const effect = deliveryOf(item);
  /** @type {{ credits?: string[], sounds?: string[], soundsSha256?: string, scan?: string[] }} */
  const out = {};
  const got = isObject(credits) ? credits : {};
  if (wanted.credits && effect.assets) {
    const web = listOf(got.web).filter(isObject).map((w) => text(w.page)).filter(Boolean).map((page) => `Source page: ${page}`);
    const lines = [...linesOf(got.provided), ...linesOf(got.credits), ...web];
    if (lines.length) out.credits = lines;
  }
  if (wanted.credits && effect.audio) {
    const lines = linesOf(got.sounds);
    if (lines.length) {
      out.sounds = lines;
      if (hashText(got.sounds_sha256)) out.soundsSha256 = hashText(got.sounds_sha256);
    }
  }
  if (wanted.scan && effect.scan) {
    const rows = linesOf(isObject(scan) ? scan.rows : null);
    if (rows.length) out.scan = rows;
  }
  return out;
}

/**
 * The card's model for a decision as the service answered it, or null when the answer is not a decision.
 * @param {PendingItem | null | undefined} item
 * @param {CardOptions} options
 * @returns {CardModel | null}
 */
export function cardOf(item, options) {
  if (!isObject(item) || typeof item.id !== "number") return null;
  const can = options.can || (() => true);
  const states = options.stateOf || (() => undefined);
  /** @param {string} name @returns {CardAgentState} */
  const stateOf = (name) => agentOf({ id: 0, agent: name }, states(name)).state;
  const kind = text(item.kind);
  const route = isUnrecognised(item);
  const resolver = isOpen(item) ? null : resolverOf(item);
  // a decision an agent took offers Reopen (the service's reopen, G-26) until the person reopened it on this card
  // the service took the word pressed, and the decision is not read again yet: the card says so from that answer
  const taken = isOpen(item) && options.done ? options.done : "";
  const actions = route || taken ? [] : resolver ? (options.reopened ? [] : ["reopen"]) : actionsOf(item);
  /** @type {CardModel} */
  const model = {
    id: item.id, kind, title: text(item.title), hash: hashOf(item), agent: agentOf(item, states(text(item.agent) || PLANNING)),
    projectName: options.projectName, age: format.age(text(item.created_at), options.now), actions,
    withheld: withheldOf(item, actions, can), lan: Boolean(options.lan), plain: Boolean(options.plain), back: options.back || null,
    busy: options.busy || null, failure: options.failure || null,
  };
  if (options.request) model.request = options.request;
  const shows = Boolean(options.changes) && holdsChanges(item) && can("changes");
  if (shows) model.changes = options.changes;
  if (kind === "effect") {
    /** @type {EffectContent} */
    const effect = { variant: text(item.effect_word) === "deliver" ? "deliver" : "publish", text: text(item.body) };
    // the lines of a delivery read on this computer's own page; never over the local network, where none is read
    if (effect.variant === "deliver") Object.assign(effect, deliverLinesOf(item, localReadsOf(item, Boolean(options.lan), can), options.credits, options.scan));
    model.effect = effect;
  }
  else if (kind === "plan") model.plan = planOf(item, stateOf, can("approve", "go-ahead"));
  else if (kind === "review") { const review = reviewOf(item); if (options.handed) review.handed = options.handed; model.review = review; model.text = bodyOf(item, shows); }
  else if (route) model.route = { reply: text(item.body), choosing: Boolean(options.choosing && options.flows), flows: options.flows || [] };
  else model.text = bodyOf(item, shows);
  if (taken || !isOpen(item)) {
    const outcome = route && options.done === "route" ? "routed" : route && options.done === "cancel-request" ? "cancelled"
      : text(item.resolution) || taken || text(item.status);
    model.resolved = { outcome, left: Math.max(0, options.left || 0) };
    if (resolver) model.resolved.by = { how: "agent", agent: agentOf({ id: 0, agent: resolver }, states(resolver)) };
    if (options.reopened) model.resolved.reopened = true;
  }
  return model;
}

/**
 * The card of a decision not read yet, from its row of the project's pending list (`GET …/pending`: id, kind, title, agent, created_at): the head and the
 * title at once, a loading line in place of the content, no word to press and no hash (`loading`). `failure`: the read failed, said in place of the
 * loading line. Null when the row is not a decision.
 * @param {unknown} row
 * @param {{ projectName: string, now: Date, back?: string | null, stateOf?: (agent: string) => string | undefined, failure?: Failure | null }} options
 * @returns {CardModel | null}
 */
export function loadingCardOf(row, options) {
  if (!isObject(row) || typeof row.id !== "number") return null;
  const states = options.stateOf || (() => undefined);
  const item = /** @type {PendingItem} */ (row);
  return {
    id: row.id, kind: text(row.kind), title: text(row.title), hash: "", agent: agentOf(item, states(text(row.agent) || PLANNING)),
    projectName: options.projectName, age: format.age(text(row.created_at), options.now), actions: [], withheld: [], back: options.back || null,
    busy: null, failure: options.failure || null, loading: true,
  };
}

/**
 * The one request a word of the card sends, from the decision as it was drawn and what the block gives at the click (`payload.hash`, the hash it read
 * back from its own markup). Null when the word sends nothing (an unknown word, a resolved decision, an empty answer); a refusal when the page must not
 * send it: an approval of a plan or an effect without its hash (never sent without `sha256`), or a word the policy withholds.
 * @param {PendingItem} item @param {string} word @param {AnswerPayload} payload @param {(op: string, kind?: string) => boolean} [can]
 * @returns {{ request: CardRequest } | { refusal: string } | null}
 */
export function requestOf(item, word, payload, can = () => true) {
  if (!isObject(item) || !isOpen(item)) return null;
  const kind = text(item.kind);
  const route = isUnrecognised(item);
  const words = route ? ["route", "cancel-request"] : actionsOf(item);
  if (!words.includes(word) && !(word === "approved" && HASHED_KINDS.includes(kind))) return null;
  const ask = askOf(item, word);
  if (ask && !can(ask[0], ask[1])) return { refusal: lineText([ask[0]]) };
  const task = Number(item.task_id);
  if (word === "route") return text(payload.flow) && Number.isInteger(task) ? { request: { call: "route", task, flow: text(payload.flow) } } : null;
  if (word === "cancel-request") return Number.isInteger(task) ? { request: { call: "cancel", task } } : null;
  if (word === "approved" && HASHED_KINDS.includes(kind)) {
    const sha256 = hashText(payload.hash);
    // the hash the card drew, and the decision as last read still carries it (the block checks the same before it calls)
    if (!sha256 || sha256 !== hashOf(item) || !words.includes("approved")) return { refusal: COPY.outOfDate };
    if (kind === "plan" && Array.isArray(payload.goAhead) && payload.goAhead.length) return { request: { call: "approve", sha256, goAhead: [...payload.goAhead] } };
    return { request: { call: "approve", sha256 } };
  }
  if (word === "accepted") return { request: { call: "approve" } };
  if (word === "rejected") return { request: kind === "acceptance" || !text(payload.note).trim() ? { call: "reject" } : { call: "reject", note: text(payload.note) } };
  if (word === "released") return { request: { call: "release" } };
  if (word === "answered") {
    const typed = kind === "review" ? text(payload.comment) : text(payload.answer);
    return typed.trim() ? { request: { call: "answer", text: typed } } : null;
  }
  return null;
}

/** The words whose request is a job of the service (202): the mount follows it to its end. @param {CardRequest} request */
export function isJobRequest(request) {
  return request.call === "approve" || request.call === "release" || request.call === "route";
}

/**
 * The failure a refused or failed request draws above the control that sent it: the service's own sentence, with the sentences the card gives a lost
 * connection, a busy project, a decision gone, an internal error and a service stopping; a 412 carries the accept command to copy.
 * @param {unknown} error an `ApiError` (`api.js`) or any error
 * @param {string} [word] the word whose request failed
 * @returns {Failure}
 */
export function failureOf(error, word) {
  const e = /** @type {{ name?: string, status?: number, word?: string, message?: string, next?: string | null }} */ (isObject(error) ? error : {});
  /** @type {Failure} */
  let failure;
  if (e.status === 412) failure = e.next ? { text: COPY.notAccepted, command: e.next } : { text: COPY.notAccepted };
  else if (e.status === 0) failure = { text: FAILURES.unreachable };
  else if (e.status === 409 && e.word === "busy") failure = { text: FAILURES.busy };
  else if (e.status === 404) failure = { text: FAILURES.gone };
  else if (e.status === 500) failure = { text: COPY.internal };
  else if (e.status === 503) failure = { text: FAILURES.stopping };
  else failure = { text: text(e.message) || FAILURES.failed };
  return word ? { ...failure, word } : failure;
}

/**
 * The failure of a job that ended `failed` (its error's message), or of an unrecognised route the router could not plan; null when it went well.
 * @param {{ state?: string, error?: unknown, result?: unknown } | null | undefined} job @param {string} word
 * @returns {Failure | null}
 */
export function jobFailureOf(job, word) {
  if (!job) return null;
  if (job.state === "failed") {
    const error = isObject(job.error) ? job.error : {};
    return { text: text(error.message) || FAILURES.jobFailed, word };
  }
  const result = isObject(job.result) ? job.result : null;
  if (word === "route" && result && result.routed === false) {
    const reason = isObject(result.failure) ? text(result.failure.reason) : "";
    return { text: reason ? `The router could not run: ${reason}.` : "The request could not be planned.", word };
  }
  return null;
}

/**
 * The open decisions of a project's `pending` answer in the inbox's order (oldest first, then by id), for "Next decision (n left)".
 * @param {unknown} answer
 * @returns {{ id: number, created_at?: string }[]}
 */
export function openRows(answer) {
  const rows = isObject(answer) ? listOf(answer.pending).filter((r) => isObject(r) && typeof r.id === "number") : [];
  return rows.sort((a, b) => (text(a.created_at) < text(b.created_at) ? -1 : text(a.created_at) > text(b.created_at) ? 1 : a.id - b.id));
}

/** The policy of a project's entry of `GET /projects` as a `can`. @param {unknown} entry @returns {(op: string, kind?: string) => boolean} */
export function canOf(entry) {
  return (op, kind) => Boolean(entry && permitted(entry, op, kind));
}
