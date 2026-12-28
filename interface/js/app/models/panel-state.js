// @ts-check
// What a panel says when it cannot draw what it is for (PAGE-STATES): one answer for every panel, from the state of the service for the route's project
// and from the reads the panel cannot draw without. The mounts draw it with `app/waiting.js`; a panel that is part of another one draws its text.
// It also holds the state word of a task or a request row, which the models of the task detail, the drawer and the follow bar share.

import { WAITS_ACCEPTANCE } from "../../blocks/left-list-model.js";
import { notHeld, routeMissing } from "./gaps.js";
import { NO_PROJECT, READ_FAILED } from "../../format.js";

/**
 * `kind`: "loading" (no answer yet), "closed" (the project cannot be read, or its settings wait to be accepted), "gone" (the thing is not there), "newer"
 * (the service does not have this read yet), "refused" (the service says no) or "failed". `retry`: whether asking again may help.
 * @typedef {{ kind: "loading" | "closed" | "gone" | "newer" | "refused" | "failed", text: string, retry: boolean }} PanelState
 * @typedef {{ status?: number, word?: string, message?: string, next?: string | null }} ReadError
 * @typedef {{ value?: unknown, error?: ReadError | null, loaded?: boolean }} ReadState
 */

/** The page's words for a task, a step or a request that ended "nothing to do" (a `cancelled` row with a `nothing_code`). */
export const NOTHING_WORD = "nothing to do";

/**
 * The state word of a task or a request row: NOTHING_WORD for one that ended with nothing to do, else its `state` as it came.
 * @param {{ state?: unknown, nothing_code?: unknown } | null | undefined} row @returns {string}
 */
export function rowState(row) {
  if (row && row.state === "cancelled" && row.nothing_code) return NOTHING_WORD;
  return String((row && row.state) || "");
}

/** What the page says of a project the service cannot read when the service gives no sentence of it. */
export const CANNOT_BE_READ = "This project cannot be read now.";
/** The one sentence of a part whose read the service does not have yet. */
export const NEWER = "This needs a newer openhora service.";
export const LOADING = "Loading...";

/** The sentence of what the project does not have. @param {"task" | "request" | "decision" | "chain"} kind @param {number | null} id */
export const goneWords = (kind, id) => `There is no ${kind} #${id} in this project.`;

/** Whether a read holds something to draw: a later failure keeps the last answer, but for a 404 (it is gone). @param {ReadState} read */
const answered = (read) => Boolean(read.loaded) && read.value !== undefined && read.value !== null && !(read.error && read.error.status === 404);

/**
 * Whether a failed read says that the project's settings wait to be accepted: a 412, unless the project is listed as `accepted` and the refusal gives no
 * command to accept them.
 * @param {{ status?: number, next?: string | null }} error @param {boolean} [accepted]
 */
export const waitsAcceptance = (error, accepted = false) => error.status === 412 && (!accepted || Boolean(error.next));

/**
 * The state of a read that failed. The service's own sentence is drawn for a 403 only: every other one may carry a path or a command of the machine.
 * `gone`: the sentence of the
 * thing that is not there; without one, a thing not there is a read that failed.
 * @param {ReadError} error @param {string} [gone] @param {boolean} [accepted]
 * @returns {PanelState}
 */
export function failureOf(error, gone = "", accepted = false) {
  const status = error.status || 0;
  if (waitsAcceptance(error, accepted)) return { kind: "closed", text: WAITS_ACCEPTANCE, retry: false };
  if (routeMissing(error)) return { kind: "newer", text: NEWER, retry: false };
  if (gone && notHeld(error)) return { kind: "gone", text: gone, retry: false };
  if (status === 403 && typeof error.message === "string" && error.message) return { kind: "refused", text: error.message, retry: false };
  return { kind: "failed", text: READ_FAILED, retry: true };
}

/**
 * The state of a panel, or null when it can draw. `reads` are the ones it cannot draw without. A project the service cannot read closes the panel whatever
 * was read before; settings that wait to be accepted close it only while nothing was read.
 * @param {{ state?: string, problem?: boolean, accepted?: boolean, message?: string | null }} service @param {ReadState[]} reads @param {{ gone?: string }} [options]
 * @returns {PanelState | null}
 */
export function panelStateOf(service, reads, { gone = "" } = {}) {
  if (service.problem) return { kind: "closed", text: service.message || CANNOT_BE_READ, retry: false };
  if (service.state === "unknown-project") return { kind: "gone", text: NO_PROJECT, retry: false };
  const open = reads.filter((read) => !answered(read));
  if (!open.length) return null;
  if (service.state === "not-accepted" && !service.accepted) return { kind: "closed", text: WAITS_ACCEPTANCE, retry: false };
  const failed = open.find((read) => read.error);
  if (failed && failed.error) return failureOf(failed.error, gone, service.state !== "not-accepted" || Boolean(service.accepted));   // any other state: the project is accepted
  return { kind: "loading", text: LOADING, retry: false };
}
