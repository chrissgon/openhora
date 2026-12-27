// @ts-check
// What a panel says when it cannot draw what it is for (PAGE-STATES): one answer for every panel, from the state of the service for the route's project
// and from the reads the panel cannot draw without. The mounts draw it with `app/waiting.js`; a panel that is part of another one draws its text.

import { WAITS_ACCEPTANCE } from "../../blocks/left-list-model.js";
import { notHeld, routeMissing } from "./gaps.js";
import { READ_FAILED } from "../../format.js";

/**
 * `kind`: "loading" (no answer yet), "closed" (the project cannot be read, or its settings wait to be accepted), "gone" (the thing is not there), "newer"
 * (the service does not have this read yet), "refused" (the service says no) or "failed". `retry`: whether asking again may help.
 * @typedef {{ kind: "loading" | "closed" | "gone" | "newer" | "refused" | "failed", text: string, retry: boolean }} PanelState
 * @typedef {{ status?: number, word?: string, message?: string }} ReadError
 * @typedef {{ value?: unknown, error?: ReadError | null, loaded?: boolean }} ReadState
 */

/** What the page says of a project the service cannot read when the service gives no sentence of it. */
export const CANNOT_BE_READ = "This project cannot be read now.";
/** The one sentence of a part whose read the service does not have yet. */
export const NEWER = "This needs a newer openhora service.";
export const LOADING = "Loading...";

/** The sentence of what the project does not have. @param {"task" | "request" | "decision"} kind @param {number | null} id */
export const goneWords = (kind, id) => `There is no ${kind} #${id} in this project.`;

/** Whether a read holds something to draw: a later failure keeps the last answer, but for a 404 (it is gone). @param {ReadState} read */
const answered = (read) => Boolean(read.loaded) && read.value !== undefined && read.value !== null && !(read.error && read.error.status === 404);

/**
 * The state of a read that failed. A refusal of the settings (412) carries a path and a command and a failure of the service (5xx) carries the service's
 * own words: neither is drawn. `gone`: the sentence of the thing that is not there.
 * @param {ReadError} error @param {string} [gone]
 * @returns {PanelState}
 */
export function failureOf(error, gone = "") {
  const status = error.status || 0;
  const said = typeof error.message === "string" ? error.message : "";
  if (status === 412) return { kind: "closed", text: WAITS_ACCEPTANCE, retry: false };
  if (routeMissing(error)) return { kind: "newer", text: NEWER, retry: false };
  if (notHeld(error)) return { kind: "gone", text: gone || said, retry: false };
  if (status >= 400 && status < 500 && said) return { kind: "refused", text: said, retry: status !== 403 };
  return { kind: "failed", text: READ_FAILED, retry: true };
}

/**
 * The state of a panel, or null when it can draw. `reads` are the ones it cannot draw without. A project the service cannot read closes the panel whatever
 * was read before; settings that wait to be accepted close it only while nothing was read.
 * @param {{ state?: string, problem?: boolean, message?: string | null }} service @param {ReadState[]} reads @param {{ gone?: string }} [options]
 * @returns {PanelState | null}
 */
export function panelStateOf(service, reads, { gone = "" } = {}) {
  if (service.problem) return { kind: "closed", text: service.message || CANNOT_BE_READ, retry: false };
  const open = reads.filter((read) => !answered(read));
  if (!open.length) return null;
  if (service.state === "not-accepted") return { kind: "closed", text: WAITS_ACCEPTANCE, retry: false };
  const failed = open.find((read) => read.error);
  if (failed && failed.error) return failureOf(failed.error, gone);
  return { kind: "loading", text: LOADING, retry: false };
}
