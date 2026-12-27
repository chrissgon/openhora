// @ts-check
// The inbox's model (SCREEN-29, the block `blocks/inbox.js` through the screen `screens/inbox.js`): everything that waits for the person over every
// accepted project, from each project's `GET …/pending` (the read the shell's cache keeps for every accepted project, `reads.pending`). Pure: no
// document, no client. The mount (`mount/inbox.js`) builds it on every draw.
//
// Decision ids are numbered per project, so two projects may each hold a decision 1. The block names a row by one number, so this model gives each row
// a number of its own for the drawing (`id`, from 1 in the drawn order) and keeps the decision it stands for in `keys` ({project, id}); the mount
// turns a row's number back into its decision before it opens or answers anything. The collapsed rows carry no content and so no action word: the
// expanded decision is the decision card block the mount hosts in its place (decisions REQ-48, the plan's 7.3 path 2).

import { inboxGroups } from "../../blocks/inbox-model.js";
import { WAITS_ACCEPTANCE } from "../../blocks/left-list-model.js";
import { isAccepted } from "./chrome.js";
import { CANNOT_BE_READ, failureOf, waitsAcceptance } from "./panel-state.js";
import { requestLineOf } from "./request-name.js";

/**
 * @typedef {import("../../blocks/inbox-model.js").InboxItem} InboxItem
 * @typedef {import("./chrome.js").ProjectEntry} ProjectEntry
 * @typedef {import("../reads.js").ReadState} ReadState
 * @typedef {{ project: string, id: number }} DecisionKey a decision across projects
 * @typedef {{ project: string, projectName: string, id: number, kind: string, title: string, agent: string, createdAt: string, taskId?: number | null }} InboxRow
 *   one open decision as the inbox lists it, with its own project's id
 * `notes`: the projects whose decisions are not known, each with the sentence that says why; `failed`: reading again may help one of them.
 * @typedef {{ state: "ready" | "loading" | "error", rows: InboxRow[], notes?: { projectName: string, text: string }[], failed?: boolean }} InboxRows
 * @typedef {{ state: "ready" | "loading" | "error", items: InboxItem[], chosen: string | null, now: Date, expandedId?: number | null, notes?: InboxRows["notes"], failed?: boolean }} InboxBlockModel
 */

/** @param {unknown} value @returns {value is Record<string, any>} */
const isObject = (value) => value !== null && typeof value === "object" && !Array.isArray(value);

/** @param {unknown} value @returns {string} */
const text = (value) => (typeof value === "string" ? value : "");

/** What the drawer says, as one project's note too, of decisions whose read failed. */
const DECISIONS_FAILED = "The decisions could not be read.";

/** Two keys name the same decision. @param {DecisionKey | null | undefined} a @param {DecisionKey | null | undefined} b */
export function sameKey(a, b) {
  return Boolean(a && b && a.project === b.project && a.id === b.id);
}

/**
 * The open decisions of every accepted project, in the projects list's order, and the drawer's state: `loading` while the project list or an accepted
 * project's pending decisions are not read yet; `error` when the list could not be read; `ready` otherwise, with a note for each project that could not be
 * asked: marked, not accepted, or its read refused or failed.
 * @param {ProjectEntry[] | null} projects the projects of the list, or null while the list has not answered; `failed` when it could not be read
 * @param {(project: string) => ReadState | null} pendingOf
 * @param {{ failed?: boolean }} [options]
 * @returns {InboxRows}
 */
export function inboxRowsOf(projects, pendingOf, { failed = false } = {}) {
  if (!projects) return { state: failed ? "error" : "loading", rows: [] };
  /** @type {InboxRow[]} */
  const rows = [];
  let loading = false;
  /** @type {NonNullable<InboxRows["notes"]>} */
  const notes = [];
  let again = false;
  for (const entry of projects) {
    if (!isObject(entry) || typeof entry.id !== "string") continue;
    const read = pendingOf(entry.id);
    const listed = Boolean(entry.config && entry.config.accepted === true);
    const notAccepted = Boolean(read && read.error && waitsAcceptance(read.error, listed));
    const projectName = text(entry.name) || entry.id;
    if (!isAccepted(entry, { notAccepted })) {
      notes.push({ projectName, text: entry.problem ? entry.message || CANNOT_BE_READ : WAITS_ACCEPTANCE });
      continue;
    }
    if (!read || (!read.loaded && !read.error)) { loading = true; continue; }
    const value = isObject(read.value) && Array.isArray(read.value.pending) ? read.value.pending : null;
    if (!value) {
      const said = read.error ? failureOf(read.error, "", listed) : null;
      if (said) notes.push({ projectName, text: said.kind === "failed" ? DECISIONS_FAILED : said.text }); else loading = true;
      if (said && said.retry) again = true;
      continue;
    }
    for (const d of value) {
      if (!isObject(d) || typeof d.id !== "number") continue;
      rows.push({ project: entry.id, projectName, id: d.id, kind: text(d.kind), title: text(d.title), agent: text(d.agent) || "planning",
        createdAt: text(d.created_at), taskId: typeof d.task_id === "number" ? d.task_id : null });
    }
  }
  return { state: loading ? "loading" : "ready", rows, notes, failed: again };
}

/**
 * The rows in the drawer's order (the block's own rule, `inbox-model.js` inboxGroups: the chosen project's group first, then the others by their oldest
 * decision; inside a group oldest first, then by id).
 * @param {InboxRow[]} rows @param {string | null} chosen
 * @returns {InboxRow[]}
 */
export function orderOf(rows, chosen) {
  const items = rows.map((row, i) => ({ id: i, project: row.project, projectName: row.projectName, kind: row.kind, title: row.title, agent: row.agent,
    createdAt: row.createdAt }));
  return inboxGroups(items, chosen).flatMap((g) => g.items.map((item) => rows[item.id]));
}

/**
 * The block's model: the rows numbered for the drawing, the decision each number stands for, and the expanded one's number (null when none is).
 * @param {InboxRows} read @param {{ chosen: string | null, now: Date, expanded: DecisionKey | null, statusOf?: (project: string) => unknown }} options
 *   `statusOf`: a project's status as read, or null; a row whose request it holds names it
 * @returns {{ model: InboxBlockModel, keys: Map<number, DecisionKey> }}
 */
export function inboxModelOf(read, { chosen, now, expanded, statusOf = () => null }) {
  /** @type {Map<number, DecisionKey>} */
  const keys = new Map();
  /** @type {InboxItem[]} */
  const items = [];
  let expandedId = /** @type {number | null} */ (null);
  if (read.state === "ready") {
    orderOf(read.rows, chosen).forEach((row, i) => {
      const id = i + 1;
      keys.set(id, { project: row.project, id: row.id });
      if (sameKey(expanded, row)) expandedId = id;
      const request = requestLineOf(statusOf(row.project), row.taskId);
      items.push({ id, key: `${row.project}/${row.id}`, project: row.project, projectName: row.projectName, kind: row.kind, title: row.title, agent: row.agent, createdAt: row.createdAt,
        ...(request ? { request } : {}) });
    });
  }
  return { model: { state: read.state, items, chosen, now, expandedId, notes: read.notes || [], failed: Boolean(read.failed) }, keys };
}

/**
 * The decision the drawer expands: the one already expanded while it is still listed (or kept, `kept`), else the first of the drawer's order; null when
 * nothing waits.
 * @param {InboxRow[]} rows @param {string | null} chosen @param {DecisionKey | null} current @param {boolean} kept
 * @returns {DecisionKey | null}
 */
export function expandedOf(rows, chosen, current, kept) {
  if (current && (kept || rows.some((row) => sameKey(current, row)))) return current;
  const first = orderOf(rows, chosen)[0];
  return first ? { project: first.project, id: first.id } : null;
}

/**
 * The decision after `current` in the drawer's order ("Next decision (n left)"), skipping `current`; null when none is left.
 * @param {InboxRow[]} rows @param {string | null} chosen @param {DecisionKey | null} current
 * @returns {DecisionKey | null}
 */
export function nextOf(rows, chosen, current) {
  const others = orderOf(rows, chosen).filter((row) => !sameKey(current, row));
  return others.length ? { project: others[0].project, id: others[0].id } : null;
}
