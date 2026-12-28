// @ts-check
// The places' models (package C-6 of the new interface): what the channel panel (SCREEN-12), the Archive panel (SCREEN-13) with its New source view, the
// source panel (SCREEN-14) and the reminders panel (SCREEN-17) are given, built from the service's answers. Pure: no document, no client, no storage;
// every input is an answer as the service gave it (or null while it is not read), the error of its read, what the page may do (`can`) and the page's own
// memory of the panel (a file chosen, a line after a write, a refusal), and every output is the model of one view's `set`. The mount (`mount/places.js`)
// calls these on each draw.
//
// Grounding (D-4 and Q-1 of the interface plan): every part draws what a read gives, never invented data. The parts the gaps G-9 to G-12, G-14 and
// G-28 to G-31 read (the routes the service does not have yet: their client functions answer from the mock world until each goes live, the mock rule
// of `api.js`):
//   - the channel panel: the platform's row of `platforms` (G-9, its `interpreted` G-40), its senders and widening from `config-read` (G-1), what leaves
//     from `what-leaves` (G-10) and whether the interpreter is in force from `interpreter-status` (G-14);
//   - the Archive: the removed sources of `sources` (G-28) with Restore and Undo; the New source view's Drive, OneDrive and Notion pickers from
//     `source-connections` and `source-browse` (G-31), added by `source-add-and-import` (G-30);
//   - the source panel: every version of `source-versions` with Download, "last checked" from the source's `last_checked` (G-28), what leaves (G-10)
//     and Remove from Archive (G-28);
//   - the reminders: the people of `reminder-recipients` and the recently cancelled of `reminders` (G-12) under Not sent.
// A read the service lacks (404 with no sentence of its own, an older service) still draws the one sentence NEEDS_NEWER where its part stands: the
// channel falls back to the bridge's state of `GET /projects`, the source's versions to its newest one, the reminders to one line in place of New reminder.

/** The one sentence of a part whose read the service lacks (Q-1 of the interface plan): no command. */
export const NEEDS_NEWER = "This needs a newer openhora service.";

/** The line that stands where New reminder would, while the service has no read of who may get a reminder. */
export const CANNOT_SET = "New reminders cannot be set here yet.";

/** Why nobody can be chosen: the project lists nobody, or nobody it lists may get a reminder. */
export const NOBODY_LISTED = "This project has nobody to send a reminder to yet. People are added in the project's settings, with the right to get reminders.";
export const NOBODY_ALLOWED = "Nobody in this project may get a reminder yet. That right is given in the project's settings.";

/** How the sentence about a person who left the list begins, here and in the service's own refusal. */
const GONE = "That person can no longer get a reminder from this project.";

/** Said when Set reminder got no answer: the service may have taken it. */
export const MAYBE_SET = "No answer came, so the reminder may have been set. Look under Waiting before you set it again.";

/** The sentence of a Restore the service answered with nothing to bring back (`reminder-restore`: only one cancelled in the last 10 minutes comes back). */
export const NOTHING_BACK = "Nothing to bring back: only a reminder forgotten in the last 10 minutes comes back.";

/** What follows the app's name for each exit code of a messaging app, in the page's words (runtime/service.py, `--messaging`: "4 another bridge serves the platform, 3 ..., 2 usage"). */
export const EXIT_MEANINGS = Object.freeze(/** @type {Record<string, string>} */ ({
  2: "is not connected: it could not start with its current settings.",
  3: "is not connected: it is not set up, or another program reads its messages.",
  4: "is answered by another copy of openhora.",
}));

/** The one sentence of a channel panel a service without the platforms read cannot fill. */
export const REST_NEEDS_NEWER = "The rest of this panel needs a newer version of openhora.";

/** The months' short names, for the dates of the sources. */
const MONTHS = Object.freeze(["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]);

/**
 * @typedef {import("../../blocks/place-channel.js").ChannelModel} ChannelModel
 * @typedef {import("../../blocks/place-archive.js").ArchiveModel} ArchiveModel
 * @typedef {import("../../blocks/place-archive.js").SourceRow} SourceRow
 * @typedef {import("../../blocks/place-source.js").SourceModel} SourceModel
 * @typedef {import("../../blocks/place-new-source.js").NewSourceModel} NewSourceModel
 * @typedef {import("../../blocks/place-new-source.js").ChosenFile} ChosenFile
 * @typedef {import("../../blocks/place-reminders.js").RemindersModel} RemindersModel
 * @typedef {import("../../blocks/place-reminders.js").ReminderRow} ReminderRow
 * @typedef {import("../../blocks/place-reminders.js").ReminderFormModel} ReminderFormModel
 */

/**
 * The error a read left, as the read cache keeps it (`reads.js` ReadError), or null.
 * @typedef {{ status: number, word: string, message: string, next?: string | null } | null} ReadError
 */

/**
 * A source of `GET /projects/{p}/sources` (runtime/sources.py `list_catalog`), as the page reads it.
 * @typedef {{ id: string, type: string, origin?: string, description?: string | null, version?: number | null, versions?: number,
 *   catalog?: { name?: string, kind?: string, date?: string, original_bytes?: number, warnings?: string[] } | null, status?: string,
 *   last_checked?: string | null }} SourceEntry
 * @typedef {{ id: string, origin?: string, description?: string | null, removed_at?: string }} RemovedEntry
 * @typedef {{ sources?: SourceEntry[], caps?: { original_bytes?: number }, removed?: RemovedEntry[] }} SourcesAnswer
 */

/**
 * A reminder of `GET /projects/{p}/reminders` (runtime/ops_reminders.py `_shown`), and the answer.
 * @typedef {{ id: number, due: string, zone: string, status: string, platform?: string, for: string, created_by?: string | null, why?: string,
 *   text?: string }} Reminder
 * @typedef {Reminder & { cancelled_at?: string, restore_until?: string }} Cancelled
 * @typedef {{ now?: string, zone?: string, open?: Reminder[], not_sent?: Reminder[], recently_cancelled?: Cancelled[],
 *   limits?: { open?: number, per_chat_per_day?: number, text_characters?: number, late_window_hours?: number } }} RemindersAnswer
 */

import { byteSize, downloadStopped, olderNotListed, sourceRefusal, READ_FAILED } from "../../format.js";
import { routeMissing } from "./gaps.js";
import { channelName, deliveryWords, openDelivery } from "./delivery.js";

/** @param {unknown} value @returns {value is Record<string, unknown>} */
const isObject = (value) => value !== null && typeof value === "object" && !Array.isArray(value);

/**
 * Whether an error is a route the service does not have (a 404 with no sentence of its own or the service's default one, or a 405 method): an older service, whose part draws NEEDS_NEWER.
 * @param {ReadError} error
 */
export function isMissing(error) {
  return routeMissing(error);
}

/** Whether a read has settled: it answered (`value` is an object) or it failed (`error`). @param {unknown} value @param {ReadError} error */
const settled = (value, error) => isObject(value) || Boolean(error);

/**
 * The sentence a read's error draws: NEEDS_NEWER for a route the service does not have (404 with no sentence of its own), else the service's sentence.
 * @param {ReadError} error
 * @returns {string}
 */
export function errorWords(error) {
  if (!error) return READ_FAILED;
  if (isMissing(error)) return NEEDS_NEWER;
  return error.message || READ_FAILED;
}

/**
 * A date the service wrote (ISO) as [year, month, day, hour, minute]. A stamp with a time is read in the browser's time zone (D10); a date with no time
 * is never moved. `asWritten`: the text's own figures, for a sentence that says UTC.
 * @param {string | null | undefined} stamp @param {boolean} [asWritten]
 * @returns {string[] | null}
 */
function stampParts(stamp, asWritten = false) {
  const found = /^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2}))?/.exec(String(stamp || ""));
  if (!found) return null;
  const when = new Date(String(stamp));
  if (asWritten || !found[4] || !Number.isFinite(when.getTime())) return found.slice(1);
  const two = (/** @type {number} */ n) => String(n).padStart(2, "0");
  return [String(when.getFullYear()), two(when.getMonth() + 1), two(when.getDate()), two(when.getHours()), two(when.getMinutes())];
}

/** @param {string[] | null} parts */
function dayOfParts(parts) {
  const month = parts ? MONTHS[Number(parts[1]) - 1] : undefined;
  return parts && month ? `${Number(parts[2])} ${month}` : "";
}

/** @param {string[] | null} parts */
function stampOfParts(parts) {
  const day = dayOfParts(parts);
  if (!parts || !day) return "";
  return parts[3] ? `${day} ${parts[0]} ${parts[3]}:${parts[4]}` : `${day} ${parts[0]}`;
}

/** A date the service wrote as a day and a short month, "1 Oct"; "" when it is not a date. @param {string | null | undefined} stamp */
export function dayWords(stamp) {
  return dayOfParts(stampParts(stamp));
}

/** A date the service wrote as a day, a month, a year and a time, "1 Oct 2026 09:00"; "" when it is not a date. @param {string | null | undefined} stamp */
export function stampWords(stamp) {
  return stampOfParts(stampParts(stamp));
}

/** `stampWords` with the text's own figures, for the delivery sentences that say UTC and are compared with the runtime's (W2-162). @param {string | null | undefined} stamp */
export function utcStampWords(stamp) {
  return stampOfParts(stampParts(stamp, true));
}

/**
 * A size in bytes as words (`format.js` `byteSize`); a value that is no size is "0 bytes". `limit`: the most that is taken.
 * @param {number | null | undefined} bytes @param {boolean} [limit]
 */
export function sizeWords(bytes, limit = false) {
  return byteSize(typeof bytes === "number" && Number.isFinite(bytes) && bytes > 0 ? bytes : 0, limit);
}

/** The source id rule (runtime/sources.py; the source route's rule of `routes.js`). */
export const SOURCE_ID = /^[a-z0-9][a-z0-9-]{0,39}$/;

/**
 * The short name a file is offered under: its name without the extension, in lowercase letters, digits and hyphens, at most 40 characters ("" when
 * nothing of it is left). The person may change it in the one-file form; the service checks it (`source-add`).
 * @param {string} name
 */
export function shortNameOf(name) {
  const stem = String(name || "").replace(/\.[^.]*$/, "") || String(name || "");
  const plain = stem.normalize("NFKD").replace(/[̀-ͯ]/g, "").toLowerCase();
  return plain.replace(/[^a-z0-9]+/g, "-").replace(/^-+/, "").slice(0, 40).replace(/-+$/, "");
}

// --- the channel panel (SCREEN-12) ---------------------------------------------------------------------------------------------------------------

/**
 * The bridge of `platform` in the `messaging` of `GET /projects`: null without `--messaging`, one object for one platform, a list for several
 * (runtime/service_bridge.py `state`). Null when this service runs no bridge for the platform.
 * @param {unknown} messaging
 * @param {string} platform
 * @returns {{ platform: string, state: string, exit_code: number | null } | null}
 */
export function bridgeOf(messaging, platform) {
  const list = Array.isArray(messaging) ? messaging : (isObject(messaging) ? [messaging] : []);
  const found = list.find((b) => isObject(b) && b.platform === platform);
  if (!found) return null;
  const code = typeof found.exit_code === "number" ? found.exit_code : null;
  return { platform, state: found.state === "running" ? "running" : "stopped", exit_code: code };
}

/**
 * The `undelivered` sentences of a channel's model, from the project list: no key when the app delivers, or when the list was not read.
 * @param {unknown} projects @param {string} platform @returns {{ undelivered?: string[] }}
 */
function undeliveredOf(projects, platform) {
  const rows = isObject(projects) ? openDelivery(projects.messaging, platform) : [];
  return rows.length ? { undelivered: rows.map((e) => deliveryWords(platform, e, utcStampWords(e.since) || e.since)) } : {};
}

/**
 * The first sentence of a channel panel on a service without the platforms read, from what the project list says of the app.
 * @param {string} platform
 * @param {{ state: string, exit_code: number | null } | null} bridge
 */
export function appStateWords(platform, bridge) {
  const app = channelName(platform);
  if (!bridge) return `openhora did not start ${app} here, so this page cannot say whether it is connected.`;
  if (bridge.state === "running") return `${app} is connected.`;
  if (bridge.exit_code === null) return `${app} is not connected: it stopped.`;
  const meaning = EXIT_MEANINGS[String(bridge.exit_code)];
  return `${app} ${meaning || `is not connected: it stopped with exit code ${bridge.exit_code}.`}`;      // the number only when its meaning is not known
}

/** The state words of a channel the block draws, from the platforms read's closed `state` (`not-started` reads "not started"). */
const CHANNEL_STATES = Object.freeze(/** @type {Record<string, "running" | "stopped" | "paused" | "not started">} */ ({
  running: "running", stopped: "stopped", paused: "paused", "not-started": "not started",
}));

/**
 * A command of a read ({label, command}) as the block draws it ({label, text}), or null.
 * @param {unknown} found
 * @returns {{ label: string, text: string } | null}
 */
function commandOf(found) {
  if (!isObject(found) || typeof found.command !== "string" || !found.command) return null;
  return { label: String(found.label || found.command), text: found.command };
}

/**
 * The texts of what leaves and what never leaves for one key of a `what-leaves` table, or the one sentence when the read is missing or failed.
 * @param {unknown} table the `platforms` or `sources` table of the answer
 * @param {string} key
 * @param {ReadError} error
 * @returns {{ leave: string[], never: string[] }}
 */
function leavesOf(table, key, error) {
  if (error) { const words = errorWords(error); return { leave: [words], never: [words] }; }
  const found = isObject(table) ? table[key] : null;
  if (!isObject(found)) return { leave: [], never: [] };
  const list = (/** @type {unknown} */ v) => (Array.isArray(v) ? v.map(String) : []);
  return { leave: list(found.leaves), never: list(found.never) };
}

/**
 * The channel panel of `platform`. With the platforms read (G-9) it draws the platform's row: its state, last activity, notice mode, public address,
 * the command that starts or mends it, its senders and widening (`config-read`, G-1), what leaves (`what-leaves`, G-10) and whether the interpreter
 * reads it (`interpreted`, G-40, while `interpreter-status` says the interpreter is in force, G-14). A service that lacks the platforms read (404 with no
 * sentence) falls back to the bridge's state of `GET /projects` (`messaging`) with REST_NEEDS_NEWER: a neutral line when
 * the app runs, else a failure. Null while there is nothing to draw yet (a read not
 * answered and not failed).
 * @param {{ platform: string, projects: unknown, error?: ReadError, platforms?: unknown, platformsError?: ReadError, config?: unknown, configError?: ReadError,
 *   leaves?: unknown, leavesError?: ReadError, interpreter?: unknown, interpreterError?: ReadError }} input
 * @returns {ChannelModel | null}
 */
export function channelModel(input) {
  const model = channelRead(input);
  return model && { ...model, title: channelName(input.platform) };
}

/** `channelModel` without the panel's title. @param {Parameters<typeof channelModel>[0]} input @returns {ChannelModel | null} */
function channelRead({ platform, projects, error = null, platforms = null, platformsError = null, config = null, configError = null, leaves = null,
  leavesError = null, interpreter = null, interpreterError = null }) {
  if (isMissing(platformsError)) {
    // an older service: the bridge's state of the project list, and the one sentence for the rest
    if (!isObject(projects)) return error ? { state: "error", platform, error: errorWords(error) } : null;
    const bridge = bridgeOf(projects.messaging, platform);
    const line = `${appStateWords(platform, bridge)} ${REST_NEEDS_NEWER}`;
    const kept = undeliveredOf(projects, platform);
    return bridge && bridge.state === "running" ? { state: "older", platform, line, ...kept } : { state: "error", platform, error: line, ...kept };
  }
  if (platformsError) return { state: "error", platform, error: errorWords(platformsError), ...undeliveredOf(projects, platform) };
  if (!isObject(platforms) || !settled(config, configError) || !settled(leaves, leavesError) || !settled(interpreter, interpreterError)) return null;
  if (configError) return { state: "error", platform, error: errorWords(configError), ...undeliveredOf(projects, platform) };
  const list = Array.isArray(platforms.platforms) ? platforms.platforms : [];
  const row = list.find((r) => isObject(r) && r.platform === platform);
  if (!isObject(row)) return { state: "error", platform, error: `The configuration of this project sets up no ${channelName(platform)} channel.`, ...undeliveredOf(projects, platform) };
  const state = CHANNEL_STATES[String(row.state)] || "not started";
  const code = typeof row.exit_code === "number" ? row.exit_code : null;
  const reason = state === "paused" && row.paused_reason ? `Paused: ${row.paused_reason}.`
    : state === "stopped" && code !== null ? `Stopped with exit code ${code}${row.exit_meaning ? `: ${row.exit_meaning}` : ""}.` : null;
  const cfg = /** @type {Record<string, unknown>} */ (config);
  const meanings = isObject(cfg.groups) ? cfg.groups : {};
  const profiles = Array.isArray(cfg.profiles) ? cfg.profiles.filter(isObject) : [];
  const groupsOf = (/** @type {string} */ name) => {
    const found = profiles.find((p) => p.name === name);
    const groups = found && Array.isArray(found.groups) ? found.groups.map(String) : [];
    return /** @type {Array<[string, string]>} */ (groups.map((g) => [g, String(meanings[g] || "")]));
  };
  const senders = (Array.isArray(cfg.senders) ? cfg.senders : []).filter((r) => isObject(r) && r.platform === platform)
    .map((r) => ({ profile: String(r.profile), senders: typeof r.count === "number" ? r.count : 0, groups: groupsOf(String(r.profile)) }));
  const widening = (Array.isArray(cfg.widening) ? cfg.widening : []).filter((w) => isObject(w) && isObject(w.sender) && w.sender.platform === platform)
    .map((w) => ({ group: String(w.group), profile: String(/** @type {Record<string, unknown>} */ (w.sender).profile), meaning: String(w.means || "") }));
  const inForce = !isObject(interpreter) || interpreter.in_force !== false;
  const out = leavesOf(isObject(leaves) ? leaves.platforms : null, platform, leavesError);
  /** @type {ChannelModel} */
  const model = {
    state: "ready", platform, channel: state, lastActivity: stampWords(/** @type {string} */ (row.last_activity_at)) || "None yet",
    pausedSince: state === "paused" ? stampWords(/** @type {string} */ (row.paused_since)) || null : null,
    noticeMode: String(row.notice || ""), publicAddress: row.public_https ? "Yes" : "No", reason,
    leave: out.leave, never: out.never, senders, widening, interpreter: Boolean(row.interpreted) && inForce, ...undeliveredOf(projects, platform),
  };
  const cmd = commandOf(state === "running" || state === "paused" ? row.mend : row.start);
  if (cmd) model.command = cmd;
  return model;
}

// --- the Archive (SCREEN-13) ---------------------------------------------------------------------------------------------------------------------

/** @param {unknown} answer @returns {SourceEntry[]} */
export function sourcesOf(answer) {
  const list = isObject(answer) && Array.isArray(answer.sources) ? answer.sources : [];
  return /** @type {SourceEntry[]} */ (list.filter((s) => isObject(s) && typeof s.id === "string"));
}

/**
 * A source's row of the Archive: its id, type, status, the day of its newest version ("no version yet" before one), its description and file name.
 * @param {SourceEntry} source
 * @param {readonly string[]} fresh the ids just added on this page (drawn "just added")
 * @returns {SourceRow}
 */
export function sourceRow(source, fresh = []) {
  const catalog = isObject(source.catalog) ? source.catalog : null;
  const day = catalog ? dayWords(catalog.date) : "";
  /** @type {SourceRow} */
  const row = { id: source.id, type: String(source.type || "file"), status: String(source.status || "ok"), date: day || "no version yet" };
  if (source.description) row.description = String(source.description);
  const file = catalog && catalog.name ? String(catalog.name) : (source.type === "file" && source.origin ? String(source.origin) : "");
  if (file) row.file = file;
  if (fresh.includes(source.id)) row.isNew = true;
  return row;
}

/** @param {unknown} answer @returns {RemovedEntry[]} */
export function removedOf(answer) {
  const list = isObject(answer) && Array.isArray(answer.removed) ? answer.removed : [];
  return /** @type {RemovedEntry[]} */ (list.filter((s) => isObject(s) && typeof s.id === "string"));
}

/**
 * The Archive panel from the answer of `GET /projects/{p}/sources` (null while it is not read) and the error of its read. `canWrite` draws New source
 * (the page's permissions allow `source-add`); `added` is the ids just added on this page, for the line "Source added: <ids>." and their marks. The
 * removed sources of the read (G-28) are listed under Removed with Restore; `removed` is the id removed on this page a moment ago (the line with Undo,
 * while the read still lists it as removed); `line` the last restore's answer or refusal. Null while there is nothing to draw yet.
 * @param {{ sources: unknown, error?: ReadError, canWrite?: boolean, added?: readonly string[], removed?: string | null, line?: string | null }} input
 * @returns {ArchiveModel | null}
 */
export function archiveModel({ sources, error = null, canWrite = false, added = [], removed = null, line = null }) {
  if (!isObject(sources)) {
    if (!error) return null;
    return { state: "error", error: errorWords(error), canWrite: false };
  }
  const gone = removedOf(sources);
  return {
    state: "ready", canWrite: Boolean(canWrite), sources: sourcesOf(sources).map((s) => sourceRow(s, added)),
    added: added.length ? added.join(", ") : null, removed: removed && gone.some((r) => r.id === removed) ? removed : null,
    removedList: gone.map((r) => ({ id: r.id, date: dayWords(r.removed_at) || "at a time not given" })), line: line || null,
  };
}

/**
 * A file the person chose in the New source view, as the page keeps it: its name, its size and the refusal of it, if any.
 * @typedef {{ name: string, size: number, refused?: string | null }} PickedFile
 */

/** The provider each picker place reads (`source-connections`, `source-browse`, G-31). */
export const PROVIDERS = Object.freeze(/** @type {Record<string, string>} */ ({ drive: "google-drive", onedrive: "onedrive", notion: "notion" }));

/**
 * An item of `source-browse` (G-31): a folder, a file or a page, its size, its date and, when it cannot be added, why.
 * @typedef {{ id: string, name: string, kind: string, bytes?: number | null, date?: string | null, reason?: string | null }} BrowseItem
 */

/** @param {unknown} answer @returns {BrowseItem[]} */
export function browseItems(answer) {
  const list = isObject(answer) && Array.isArray(answer.items) ? answer.items : [];
  return /** @type {BrowseItem[]} */ (list.filter((i) => isObject(i) && typeof i.id === "string" && typeof i.name === "string"));
}

/**
 * Whether the account of a picker's place is connected (`source-connections`, G-31): false when the read says it is not, else true (a listing is read).
 * @param {unknown} connections
 * @param {string} place
 */
export function isConnected(connections, place) {
  const list = isObject(connections) && Array.isArray(connections.connections) ? connections.connections : [];
  const found = list.find((c) => isObject(c) && c.provider === PROVIDERS[place]);
  return !(isObject(found) && found.connected === false);
}

/**
 * The picker of a Drive, OneDrive or Notion place from `source-connections` and `source-browse` (G-31): not connected with the terminal's command, a read
 * that failed, or the listing with the folders to open and the items to pick (checked, or off with the reason the service gives). `crumbs` is the path the
 * person opened (its first the place's root), `query` the search, `picked` the ids checked.
 * @param {{ place: string, connections?: unknown, connectionsError?: ReadError, browse?: unknown, browseError?: ReadError, crumbs?: readonly string[],
 *   query?: string, picked?: readonly string[] }} input
 * @returns {NonNullable<NewSourceModel["picker"]>}
 */
export function pickerModel({ place, connections = null, connectionsError = null, browse = null, browseError = null, crumbs = [], query = "", picked = [] }) {
  if (connectionsError) return { state: "error" };
  const list = isObject(connections) && Array.isArray(connections.connections) ? connections.connections : [];
  const found = list.find((c) => isObject(c) && c.provider === PROVIDERS[place]);
  if (isObject(connections) && isObject(found) && found.connected === false) {
    const cmd = commandOf(found.command);
    return { state: "not-connected", command: cmd ? cmd.text : "" };
  }
  if (browseError) return { state: "error" };
  const items = browseItems(browse).map((item) => {
    const date = dayWords(item.date);
    if (item.kind === "folder") return { kind: /** @type {"folder"} */ ("folder"), name: item.name, date };
    const sub = item.reason ? String(item.reason) : (typeof item.bytes === "number" ? sizeWords(item.bytes) : "");
    /** @type {import("../../blocks/place-new-source.js").PickItem} */
    const row = { kind: "file", name: item.name, date, checked: picked.includes(item.id), disabled: Boolean(item.reason), short: shortNameOf(item.name) };
    if (sub) row.sub = sub;
    if (item.kind === "page") row.glyph = "file-text";
    return row;
  });
  return { state: "ready", crumbs: [...crumbs], query, items };
}

/**
 * The New source view: where the source is, and for this computer the files chosen (each with its offered short name, or its refusal), and for one file
 * the fields of the one source; for Drive, OneDrive and Notion the picker (`pickerModel`, given as `picker`) and, for one item checked, its fields. `one`
 * is what the person typed in the one-source fields (kept when a redraw comes), `error` the refusal of the one source.
 * @param {{ place?: NewSourceModel["place"], files?: readonly PickedFile[], one?: { short?: string, description?: string } | null, error?: string | null,
 *   picker?: NewSourceModel["picker"] | null, pickedNames?: readonly string[], busy?: boolean }} input
 * @returns {NewSourceModel}
 */
export function newSourceModel({ place = null, files = [], one = null, error = null, picker = null, pickedNames = [], busy = false }) {
  if (!place) return { place: null };
  if (place !== "computer") {
    /** @type {NewSourceModel} */
    const model = { place, picker: picker || { state: "ready", crumbs: [], items: [] } };
    if (busy) model.busy = true;
    if (pickedNames.length === 1) {
      model.one = { short: one && typeof one.short === "string" ? one.short : shortNameOf(pickedNames[0]), description: one && one.description ? one.description : "",
        error: error || null };
    }
    return model;
  }
  /** @type {ChosenFile[]} */
  const chosen = files.map((f) => ({ name: f.name, size: sizeWords(f.size), short: shortNameOf(f.name), refused: f.refused || null }));
  /** @type {NewSourceModel} */
  const model = { place, files: chosen };
  if (busy) model.busy = true;
  if (chosen.length === 1) {
    model.one = { short: one && typeof one.short === "string" ? one.short : chosen[0].short || "", description: one && one.description ? one.description : "",
      error: error || chosen[0].refused || null };
  }
  return model;
}

/**
 * What the add of the New source view sends, file by file: the short name each file is registered under and its description, or the refusal that keeps
 * it from being sent (larger than the service's limit, no short name, or a short name another file of the same add takes). Pure: the mount sends.
 * @param {{ files: readonly PickedFile[], one?: { short: string, description: string } | null, cap?: number | null }} input
 * @returns {Array<{ name: string, short: string, description: string, refused: string | null }>}
 */
export function addPlan({ files, one = null, cap = null }) {
  /** @type {Set<string>} */
  const taken = new Set();
  return files.map((file) => {
    const single = files.length === 1 && one;
    const short = single ? String(one.short || "").trim() : shortNameOf(file.name);
    const description = single ? String(one.description || "").trim() : "";
    let refused = file.refused || null;
    if (!refused && typeof cap === "number" && cap > 0 && file.size > cap) refused = `${file.name} is larger than ${sizeWords(cap, true)}.`;
    if (!refused && !SOURCE_ID.test(short)) refused = `${short || file.name} is not a short name: lowercase letters, digits and hyphens, up to 40.`;
    if (!refused && taken.has(short)) refused = `${file.name} has the short name ${short}, which another file of this add takes.`;
    if (!refused) taken.add(short);
    return { name: file.name, short, description, refused };
  });
}

// --- the source panel (SCREEN-14) ----------------------------------------------------------------------------------------------------------------

/**
 * The page's memory of one source panel: the file chosen for Upload new version and its refusal, the description being written and its refusal, and the
 * line of the last write (the service's reply, or its refusal); the version being downloaded, why the last download gave no file, and whether every
 * version was asked to be shown.
 * @typedef {{ upload?: { open?: boolean, file?: { name: string, size: number } | null, error?: string | null, warning?: string | null, busy?: boolean } | null,
 *   editing?: boolean, draft?: string | null, began?: string | null, heldBack?: boolean, line?: string | null, openRefused?: string | null, opening?: number | null, allShown?: boolean }} SourceMemory
 */

/**
 * A version of `source-versions`: its number, file name, type, size, label, date and whether its original file is still held.
 * @typedef {{ version: number, name: string, type?: string, bytes?: number, label?: string, at?: string, kept?: boolean }} VersionEntry
 */

/** @param {unknown} answer @returns {VersionEntry[]} */
export function versionsOf(answer) {
  const list = isObject(answer) && Array.isArray(answer.versions) ? answer.versions : [];
  return /** @type {VersionEntry[]} */ (list.filter((v) => isObject(v) && typeof v.version === "number"));
}

/** The line under the versions: how many older ones the read leaves out, or why they are not listed. @param {unknown} answer @param {ReadError | null} error */
export function versionsNote(answer, error) {
  if (!isObject(answer)) return error ? (isMissing(error) ? NEEDS_NEWER : sourceRefusal(error)) : null;
  const more = (typeof answer.total === "number" ? answer.total : 0) - versionsOf(answer).length;
  return more > 0 ? olderNotListed(more) : null;
}

/** What is said when a file did not arrive: why it was refused, or that the download stopped. @param {unknown} e @param {VersionEntry} v */
export function notSaved(e, v) {
  const found = isObject(e) ? e : {};
  return typeof found.status === "number" && found.status >= 400 ? sourceRefusal(found) : downloadStopped(versionName(v));
}

/** The name a version's row and its Download button carry: "v<n> <file name>". @param {{ version: number, name: string }} v */
export const versionName = (v) => `v${v.version} ${v.name}`;

/** The key `what-leaves` lists a source type under (G-10): a Drive source is `google-drive`. @param {string} type */
const leavesKey = (type) => (type === "drive" ? "google-drive" : type);

/**
 * The source panel of `id` from the answer of `GET /projects/{p}/sources` (null while it is not read) and the error of its read, with the versions read
 * (`source-versions`: every version newest first, each with Download while its file is kept) and what leaves (`what-leaves`, G-10). A service that
 * lacks the versions read draws the newest version alone with no Download; one that lacks `what-leaves` says NEEDS_NEWER there. `canWrite`: the page's
 * permissions allow the source writes; `canRemove`: they allow Remove from Archive (G-28); `back`: the panel was opened from the Archive ("Back to
 * Archive"). A source the answer does not hold draws the failure form with the sentence that it is not in the Archive. Null while there is nothing to
 * draw yet.
 * `canDownload`: the page's permissions give a source's file; `canReadMail`: they give the text of a message, which a mail source's file holds.
 * @param {{ id: string, sources: unknown, error?: ReadError, versions?: unknown, versionsError?: ReadError, leaves?: unknown, leavesError?: ReadError,
 *   canWrite?: boolean, canRemove?: boolean, canDownload?: boolean, canReadMail?: boolean, back?: string | null, memory?: SourceMemory }} input
 * @returns {SourceModel | null}
 */
export function sourceModel({ id, sources, error = null, versions = null, versionsError = null, leaves = null, leavesError = null, canWrite = false,
  canRemove = false, canDownload = true, canReadMail = true, back = null, memory = {} }) {
  if (!isObject(sources)) {
    if (!error) return null;
    return { state: "error", id, error: errorWords(error), back };
  }
  const found = sourcesOf(sources).find((s) => s.id === id);
  if (!found) return { state: "error", id, error: `${id} is not in the Archive of this project.`, back };
  if (!settled(versions, versionsError) || !settled(leaves, leavesError)) return null;
  const catalog = isObject(found.catalog) ? found.catalog : null;
  const type = String(found.type || "file");
  const count = typeof found.versions === "number" ? found.versions : 0;
  const version = typeof found.version === "number" ? found.version : null;
  const status = String(found.status || "ok");
  const write = Boolean(canWrite);
  const warnings = catalog && Array.isArray(catalog.warnings) ? catalog.warnings.map(String) : [];
  const newest = catalog && version !== null ? {
    name: String(catalog.name || ""), fileType: String(catalog.kind || ""), size: sizeWords(catalog.original_bytes), date: stampWords(catalog.date),
    warnings: warnings.length ? warnings.join("; ") : "none",
  } : null;
  // an answer read before stays when a later read fails; with none, nothing is told of the versions but why (a service without the read: the newest alone)
  const listed = isObject(versions);
  const held = versionsOf(versions);
  const rows = !listed
    ? (newest && versionsError && isMissing(versionsError) ? [{ label: `v${version} · ${newest.name} · ${newest.date}`, name: `v${version} ${newest.name}` }] : [])
    : held.map((v) => {
      /** @type {import("../../blocks/place-source.js").VersionRow} */
      const row = { label: `v${v.version} · ${v.name} · ${stampWords(v.at)}`, name: versionName(v) };
      if (v.kept === false) row.gone = true;
      if (memory.opening === v.version) row.busy = true;
      return row;
    });
  const canOpen = canDownload && (type !== "mail" || canReadMail) && held.some((v) => v.kept !== false);
  const first = held.find((v) => v.kept !== false);
  const upload = memory.upload || null;
  // when the source was last checked (G-28); a service that does not give it leaves the line saying it is not known, rather than "Not checked yet"
  const checked = typeof found.last_checked === "string" ? stampWords(found.last_checked) : "";
  const out = leavesOf(isObject(leaves) ? leaves.sources : null, leavesKey(type), leavesError);
  const read = found.description ? String(found.description) : null;
  // text typed and not saved stands in `description`; `saved` is then the one the service holds, and `began` the one it was typed over
  const typed = memory.editing && typeof memory.draft === "string" ? memory.draft : null;
  return {
    state: "ready", id, status, type, versionsCount: count, updated: catalog ? dayWords(catalog.date) : null,
    description: typed ?? read, ...(typed === null ? {} : { saved: read || "", began: memory.began ?? null, ...(memory.heldBack ? { heldBack: true } : {}) }),
    canWrite: write, canRemove: Boolean(canRemove), canOpen, openBusy: Boolean(first && memory.opening === first.version), allShown: Boolean(memory.allShown), editing: Boolean(memory.editing),
    openRefused: memory.openRefused || null, versionsNote: versionsNote(versions, versionsError), opening: typeof memory.opening === "number",
    lastChecked: type === "file" ? null : (checked || ("last_checked" in found ? null : `unknown. ${NEEDS_NEWER}`)),
    staleLine: memory.line || null,
    // a file changed outside openhora is kept as the next version (`source-refresh` with no body)
    changed: type === "file" && status === "changed" && version !== null ? version + 1 : null,
    upload: upload ? { open: Boolean(upload.open), file: upload.file ? { name: upload.file.name, size: sizeWords(upload.file.size) } : null,
      error: upload.error || null, warning: upload.warning || null, busy: Boolean(upload.busy) } : null,
    origin: String(found.origin || ""), newest, versions: rows, leave: out.leave, never: out.never, command: null, back,
  };
}

/**
 * The line a `source-refresh` answer draws: the version it kept, or that nothing changed.
 * @param {unknown} answer
 */
export function refreshWords(answer) {
  const a = isObject(answer) ? answer : {};
  const version = typeof a.version === "number" ? a.version : null;
  if (Array.isArray(a.missing)) return `Files missing from the sources folder: ${a.missing.map(String).join(", ")}.`;
  if (a.imported === true) return version !== null ? `Version ${version} kept.` : "A new version was kept.";
  return version !== null ? `No change since version ${version}.` : "No change.";
}

/**
 * The line a `source-import` answer draws: the version it kept, or that the bytes were the ones already held.
 * @param {unknown} answer
 */
export function importWords(answer) {
  const a = isObject(answer) ? answer : {};
  const version = typeof a.version === "number" ? a.version : null;
  if (a.unchanged === true) return version !== null ? `This file is version ${version} already.` : "This file is held already.";
  return version !== null ? `Version ${version} kept.` : "A new version was kept.";
}

/**
 * The warning of an upload whose file type differs from the newest version's (the upload goes on): the two extensions, or null.
 * @param {string} name the chosen file's name
 * @param {string | null | undefined} newest the newest version's file name
 * @param {number | null | undefined} version the newest version's number
 */
export function typeWarning(name, newest, version) {
  const ext = (/** @type {string | null | undefined} */ n) => { const m = /\.([^.]+)$/.exec(String(n || "")); return m ? m[1].toUpperCase() : ""; };
  const a = ext(name);
  const b = ext(newest);
  if (!a || !b || a === b || typeof version !== "number") return null;
  return `Version ${version + 1} will be a ${a} file; version ${version} is a ${b}. Agents will read the ${a} from now on.`;
}

// --- the reminders panel (SCREEN-17) -------------------------------------------------------------------------------------------------------------

/**
 * The page's memory of the reminders panel: the reminders forgotten on this page (the forget's own answer, drawn under Not sent until the read lists
 * them among its recently cancelled, G-12, or when the service does not list them), the refusal of a row's Restore or Forget by its number, the line of the last write and the id just set (drawn "just added").
 * @typedef {{ forgotten?: readonly Reminder[], rowErrors?: Readonly<Record<string, string>>, saved?: string | null, fresh?: number | null }} RemindersMemory
 */

/**
 * A waiting reminder's row: its time and zone, its text, and the line of its number, status, recipient and maker.
 * @param {Reminder} r
 * @param {number | null} fresh
 * @param {Readonly<Record<string, string>>} errors
 * @returns {ReminderRow}
 */
function waitingRow(r, fresh, errors) {
  const by = r.created_by === "page" || r.created_by === "page-lan" ? " · made on this page" : r.created_by ? ` · made by ${r.created_by}` : "";
  /** @type {ReminderRow} */
  const row = { id: r.id, when: `${r.due} · ${r.zone}`, text: String(r.text || ""), meta: `#${r.id} · ${r.status} · for ${r.for}${by}` };
  if (fresh === r.id) row.isNew = true;
  if (errors[String(r.id)]) row.error = errors[String(r.id)];
  return row;
}

/**
 * A reminder that did not go out: its number and text, and why (missed, dropped with the closed word the service kept, or cancelled on this page).
 * @param {Reminder} r
 * @param {Readonly<Record<string, string>>} errors
 * @returns {ReminderRow}
 */
function notSentRow(r, errors) {
  /** @type {ReminderRow} */
  const row = { id: r.id, text: `#${r.id} · ${String(r.text || "")}`, meta: `${r.status}${r.why ? `: ${r.why}` : ""} · for ${r.for}` };
  if (errors[String(r.id)]) row.error = errors[String(r.id)];
  return row;
}

/**
 * A reminder cancelled a moment ago (G-12): its number and text, and until when its Restore holds.
 * @param {Cancelled} r
 * @param {Readonly<Record<string, string>>} errors
 * @returns {ReminderRow}
 */
function cancelledRow(r, errors) {
  const until = r.restore_until ? ` · Restore until ${r.restore_until}` : "";
  /** @type {ReminderRow} */
  const row = { id: r.id, text: `#${r.id} · ${String(r.text || "")}`, meta: `${r.status}${until} · for ${r.for}` };
  if (errors[String(r.id)]) row.error = errors[String(r.id)];
  return row;
}

/**
 * The reminders panel from the answer of `GET /projects/{p}/reminders` (null while it is not read) and the error of its read. `canWrite`: the page's
 * permissions allow Forget and Restore. `canSet` (as `canWrite` when not given): they allow `remind`, and New reminder is offered; `unsettable`: the
 * service has no read of the recipients, so no reminder can be set here and one line says so. Null while there is nothing to draw yet.
 * @param {{ reminders: unknown, error?: ReadError, canWrite?: boolean, canSet?: boolean, unsettable?: boolean, memory?: RemindersMemory }} input
 * @returns {RemindersModel | null}
 */
export function remindersModel({ reminders, error = null, canWrite = false, canSet = canWrite, unsettable = false, memory = {} }) {
  if (!isObject(reminders)) {
    if (!error) return null;
    return { state: "error", error: errorWords(error), waiting: [], notSent: [], about: [], canWrite: false };
  }
  const answer = /** @type {RemindersAnswer} */ (reminders);
  const errors = memory.rowErrors || {};
  const open = Array.isArray(answer.open) ? answer.open : [];
  const gone = Array.isArray(answer.not_sent) ? answer.not_sent : [];
  const cancelled = Array.isArray(answer.recently_cancelled) ? answer.recently_cancelled : [];
  const listed = new Set([...open, ...gone, ...cancelled].map((r) => r.id));
  // a reminder forgotten on this page is drawn under Not sent until a read lists it among the recently cancelled (G-12; an older service never does)
  const forgotten = (memory.forgotten || []).filter((r) => !listed.has(r.id));
  const limits = isObject(answer.limits) ? answer.limits : {};
  /** @type {Array<[string, string]>} */
  const about = [];
  if (answer.now) about.push(["Clock", String(answer.now)]);
  if (answer.zone) about.push(["Zone", String(answer.zone)]);
  if (typeof limits.open === "number") about.push(["Open at most", `${limits.open} in the project`]);
  if (typeof limits.per_chat_per_day === "number") about.push(["A chat a day", String(limits.per_chat_per_day)]);
  if (typeof limits.text_characters === "number") about.push(["Text", `${limits.text_characters} characters`]);
  if (typeof limits.late_window_hours === "number") about.push(["Late window", `${limits.late_window_hours} h`]);
  return {
    state: "ready", canWrite: Boolean(canWrite), canSet: Boolean(canSet) && !unsettable, setLine: unsettable ? CANNOT_SET : null, saved: memory.saved || null,
    waiting: open.map((r) => waitingRow(r, memory.fresh ?? null, errors)),
    notSent: [...forgotten.map((r) => notSentRow(r, errors)), ...cancelled.map((r) => cancelledRow(r, errors)), ...gone.map((r) => notSentRow(r, errors))],
    about,
  };
}

/**
 * The people of `reminder-recipients` as the form's options: each reference with the short name and, beside it, the profile the project's settings give.
 * @param {unknown} answer
 * @returns {Array<{ value: string, label: string }>}
 */
export function recipientsOf(answer) {
  const list = isObject(answer) && Array.isArray(answer.recipients) ? answer.recipients : [];
  return list.filter((r) => isObject(r) && typeof r.ref === "string").map((r) => ({
    value: String(r.ref), label: `${String(r.shown || "")}${r.profile ? ` (${r.profile})` : ""}`,
  }));
}

/**
 * The form of a new reminder, with the people of `reminder-recipients`. The field says the read's error when it failed (NEEDS_NEWER for a service that lacks
 * it; the service's own words for a 403 only) and why nobody can be chosen when nobody can; with no person chosen Set reminder stays off. `kept` is what was typed and is not set yet (KEEP-TYPED),
 * with the service's sentence in `error`. A person kept who is not in the list any more is left unchosen, never replaced; one person alone is chosen, unless a
 * refusal stands. `onWay`: a press that has no answer yet, so Set reminder stays off.
 * `clock`: the answer of the reminders read, whose zone and time the form names.
 * `before`: the person chosen in this form, by the person or by the page.
 * @param {{ recipients?: unknown, recipientsError?: ReadError, kept?: Record<string, string> | null, before?: string | null, error?: string | null, clock?: unknown, onWay?: boolean }} [input]
 * @returns {ReminderFormModel}
 */
export function reminderFormModel({ recipients = null, recipientsError = null, kept = null, before = null, error = null, clock = null, onWay = false } = {}) {
  const options = recipientsOf(recipients);
  /** @type {ReminderFormModel} */
  const form = { recipients: options };
  if (!recipientsError && !recipients) form.recipientHelp = "Reading who may get a reminder...";
  else if (recipientsError) form.recipientError = isMissing(recipientsError) ? NEEDS_NEWER : (recipientsError.status === 403 && recipientsError.message) || READ_FAILED;
  else if (!isObject(recipients)) form.recipientError = NEEDS_NEWER;
  else if (!options.length) form.recipientError = Number(recipients.listed) > 0 ? NOBODY_ALLOWED : NOBODY_LISTED;
  if (kept) Object.assign(form, { time: kept.time || "", text: kept.text || "" });
  // one person is chosen by itself only where nothing was kept and nobody was chosen: a name in the list may be another person than it was
  const chosen = (kept && kept.recipient) || before;
  if (options.some((o) => o.value === chosen)) form.recipient = String(chosen);
  else form.recipient = !kept && !chosen && !error && options.length === 1 ? options[0].value : "";
  if (chosen && options.length && !form.recipient && !String(error || "").startsWith(GONE)) form.recipientError = `${GONE} Choose the person again.`;
  if (onWay) form.onWay = true;
  if (isObject(clock) && clock.zone && clock.now) form.zoneLine = `Times are in ${/^[+-]/.test(String(clock.zone)) ? "UTC" : ""}${clock.zone}. It was ${String(clock.now).slice(11, 16)} there when this page last looked.`;
  if (error) form.error = error;
  return form;
}
