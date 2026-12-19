// @ts-check
// The places' models (package C-6 of the new interface): what the channel panel (SCREEN-12), the Archive panel (SCREEN-13) with its New source view, the
// source panel (SCREEN-14) and the reminders panel (SCREEN-17) are given, built from the service's answers. Pure: no document, no client, no storage;
// every input is an answer as the service gave it (or null while it is not read), the error of its read, what the page may do (`can`) and the page's own
// memory of the panel (a file chosen, a line after a write, a refusal), and every output is the model of one view's `set`. The mount (`mount/places.js`)
// calls these on each draw.
//
// Grounding (D-4 and Q-1 of the interface plan): a part whose read the service lacks draws its view's error or empty form with the one sentence
// NEEDS_NEWER, never invented data. In v1 that means:
//   - the channel panel: GET /projects names the bridge each platform runs under this service (`messaging`), and nothing else of the channel: its
//     details and its senders (G-9, G-40), what leaves (G-10), its senders and widening (G-1) and the interpreter line (G-14) are not read. The view draws
//     no "unknown" form for the senders (an empty list reads "No sender is listed") or the interpreter (a boolean), so the panel draws its failure form
//     with the bridge's state and NEEDS_NEWER, rather than a sentence no read backs;
//   - the Archive: no removed list and no Undo or Restore (G-28); the New source view picks files of this computer only, and Drive, OneDrive and Notion
//     draw an empty picker (G-31);
//   - the source panel: the newest version alone in Versions and no Open (G-29), no "last checked" (G-28: the line says it is not known), what leaves
//     is NEEDS_NEWER (G-10), and Remove from Archive answers NEEDS_NEWER (G-28);
//   - the reminders: the form lists no recipient and says NEEDS_NEWER under the field (G-11), so Set reminder stays off; Not sent holds the missed and
//     dropped reminders of the read and the ones forgotten on this page (the forget's own answer), since the read does not list the cancelled ones (G-12).

/** The one sentence of a part whose read the service lacks (Q-1 of the interface plan): no command. */
export const NEEDS_NEWER = "This needs a newer openhora service.";

/** The sentence of a Restore the service answered with nothing to bring back (`reminder-restore`: only one cancelled in the last 10 minutes comes back). */
export const NOTHING_BACK = "Nothing to bring back: only a reminder forgotten in the last 10 minutes comes back.";

/** What a messaging bridge's exit code means (runtime/service.py, `--messaging`: "4 another bridge serves the platform, 3 ..., 2 usage"). */
export const EXIT_MEANINGS = Object.freeze(/** @type {Record<string, string>} */ ({
  2: "a usage error",
  3: "the messenger is not configured, or another program reads the bot",
  4: "another bridge serves the platform",
}));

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
 *   catalog?: { name?: string, kind?: string, date?: string, original_bytes?: number, warnings?: string[] } | null, status?: string }} SourceEntry
 * @typedef {{ sources?: SourceEntry[], caps?: { original_bytes?: number } }} SourcesAnswer
 */

/**
 * A reminder of `GET /projects/{p}/reminders` (runtime/ops_reminders.py `_shown`), and the answer.
 * @typedef {{ id: number, due: string, zone: string, status: string, platform?: string, for: string, created_by?: string | null, why?: string,
 *   text?: string }} Reminder
 * @typedef {{ now?: string, zone?: string, open?: Reminder[], not_sent?: Reminder[],
 *   limits?: { open?: number, per_chat_per_day?: number, text_characters?: number, late_window_hours?: number } }} RemindersAnswer
 */

/** @param {unknown} value @returns {value is Record<string, unknown>} */
const isObject = (value) => value !== null && typeof value === "object" && !Array.isArray(value);

/**
 * The sentence a read's error draws: NEEDS_NEWER for a route the service does not have (404 with no sentence of its own), else the service's sentence.
 * @param {ReadError} error
 * @returns {string}
 */
export function errorWords(error) {
  if (!error) return "The read failed.";
  if (error.status === 404 && (!error.message || error.message === error.word)) return NEEDS_NEWER;
  return error.message || "The read failed.";
}

/**
 * A date the service wrote (ISO, `2026-10-01T09:00:00Z`) as a day and a short month, "1 Oct", read from the text itself (the service's own clock); "" when
 * it is not a date.
 * @param {string | null | undefined} stamp
 */
export function dayWords(stamp) {
  const found = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(stamp || ""));
  if (!found) return "";
  const month = MONTHS[Number(found[2]) - 1];
  return month ? `${Number(found[3])} ${month}` : "";
}

/**
 * A date the service wrote as a day, a month, a year and a time, "1 Oct 2026 09:00"; "" when it is not a date.
 * @param {string | null | undefined} stamp
 */
export function stampWords(stamp) {
  const found = /^(\d{4})-(\d{2})-(\d{2})(?:[T ](\d{2}):(\d{2}))?/.exec(String(stamp || ""));
  if (!found) return "";
  const day = dayWords(stamp);
  if (!day) return "";
  return found[4] ? `${day} ${found[1]} ${found[4]}:${found[5]}` : `${day} ${found[1]}`;
}

/**
 * A size in bytes as words: "0 bytes", "44 bytes", "84 KiB", "2.1 MiB".
 * @param {number | null | undefined} bytes
 */
export function sizeWords(bytes) {
  const n = typeof bytes === "number" && Number.isFinite(bytes) && bytes > 0 ? bytes : 0;
  if (n < 1024) return `${n} ${n === 1 ? "byte" : "bytes"}`;
  const units = ["KiB", "MiB", "GiB"];
  let value = n / 1024;
  let unit = 0;
  while (value >= 1024 && unit < units.length - 1) { value /= 1024; unit += 1; }
  const shown = value >= 10 ? String(Math.round(value)) : String(Math.round(value * 10) / 10);
  return `${shown} ${units[unit]}`;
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
 * The sentence of a bridge's state: running, stopped with its exit code and what it means, or not started by this service.
 * @param {string} platform
 * @param {ReturnType<typeof bridgeOf>} bridge
 */
export function bridgeWords(platform, bridge) {
  if (!bridge) return `This service started no ${platform} bridge.`;
  if (bridge.state === "running") return `The ${platform} bridge runs under this service.`;
  if (bridge.exit_code === null) return `The ${platform} bridge of this service stopped.`;
  const meaning = EXIT_MEANINGS[String(bridge.exit_code)];
  return `The ${platform} bridge of this service stopped with exit code ${bridge.exit_code}${meaning ? `: ${meaning}` : ""}.`;
}

/**
 * The channel panel of `platform` from the answer of `GET /projects` (null while it is not read) and the error of its read. Null while there is nothing to
 * draw yet (the list not read and no error). See the module's text: v1 draws the failure form with the bridge's state and NEEDS_NEWER.
 * @param {{ platform: string, projects: unknown, error?: ReadError }} input
 * @returns {ChannelModel | null}
 */
export function channelModel({ platform, projects, error = null }) {
  if (!isObject(projects)) {
    if (!error) return null;
    return { state: "error", platform, error: errorWords(error) };
  }
  const bridge = bridgeOf(projects.messaging, platform);
  return { state: "error", platform, error: `${bridgeWords(platform, bridge)} ${NEEDS_NEWER}` };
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

/**
 * The Archive panel from the answer of `GET /projects/{p}/sources` (null while it is not read) and the error of its read. `canWrite` draws New source
 * (the page's permissions allow `source-add`); `added` is the ids just added on this page, for the line "Source added: <ids>." and their marks. Null while
 * there is nothing to draw yet.
 * @param {{ sources: unknown, error?: ReadError, canWrite?: boolean, added?: readonly string[] }} input
 * @returns {ArchiveModel | null}
 */
export function archiveModel({ sources, error = null, canWrite = false, added = [] }) {
  if (!isObject(sources)) {
    if (!error) return null;
    return { state: "error", error: errorWords(error), canWrite: false };
  }
  return {
    state: "ready", canWrite: Boolean(canWrite), sources: sourcesOf(sources).map((s) => sourceRow(s, added)),
    added: added.length ? added.join(", ") : null, removed: null, removedList: [],
  };
}

/**
 * A file the person chose in the New source view, as the page keeps it: its name, its size and the refusal of it, if any.
 * @typedef {{ name: string, size: number, refused?: string | null }} PickedFile
 */

/**
 * The New source view: where the source is, and for this computer the files chosen (each with its offered short name, or its refusal), and for one file
 * the fields of the one source. Drive, OneDrive and Notion draw an empty picker in v1 (G-31). `one` is what the person typed in the one-file fields (kept
 * when a redraw comes), `error` the refusal of the one source.
 * @param {{ place?: NewSourceModel["place"], files?: readonly PickedFile[], one?: { short?: string, description?: string } | null, error?: string | null }} input
 * @returns {NewSourceModel}
 */
export function newSourceModel({ place = null, files = [], one = null, error = null }) {
  if (!place) return { place: null };
  if (place !== "computer") return { place, picker: { state: "ready", crumbs: [], items: [] } };
  /** @type {ChosenFile[]} */
  const chosen = files.map((f) => ({ name: f.name, size: sizeWords(f.size), short: shortNameOf(f.name), refused: f.refused || null }));
  /** @type {NewSourceModel} */
  const model = { place, files: chosen };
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
    if (!refused && typeof cap === "number" && cap > 0 && file.size > cap) refused = `${file.name} is larger than ${sizeWords(cap)}.`;
    if (!refused && !SOURCE_ID.test(short)) refused = `${short || file.name} is not a short name: lowercase letters, digits and hyphens, up to 40.`;
    if (!refused && taken.has(short)) refused = `${file.name} has the short name ${short}, which another file of this add takes.`;
    if (!refused) taken.add(short);
    return { name: file.name, short, description, refused };
  });
}

// --- the source panel (SCREEN-14) ----------------------------------------------------------------------------------------------------------------

/**
 * The page's memory of one source panel: the file chosen for Upload new version and its refusal, the description being written and its refusal, and the
 * line of the last write (the service's reply, or its refusal).
 * @typedef {{ upload?: { open?: boolean, file?: { name: string, size: number } | null, error?: string | null, warning?: string | null } | null,
 *   editing?: boolean, draft?: string | null, line?: string | null }} SourceMemory
 */

/**
 * The source panel of `id` from the answer of `GET /projects/{p}/sources` (null while it is not read) and the error of its read. `canWrite`: the page's
 * permissions allow the source writes; `back`: the panel was opened from the Archive ("Back to Archive"). A source the answer does not hold draws the
 * failure form with the sentence that it is not in the Archive. Null while there is nothing to draw yet.
 * @param {{ id: string, sources: unknown, error?: ReadError, canWrite?: boolean, back?: string | null, memory?: SourceMemory }} input
 * @returns {SourceModel | null}
 */
export function sourceModel({ id, sources, error = null, canWrite = false, back = null, memory = {} }) {
  if (!isObject(sources)) {
    if (!error) return null;
    return { state: "error", id, error: errorWords(error), back };
  }
  const found = sourcesOf(sources).find((s) => s.id === id);
  if (!found) return { state: "error", id, error: `${id} is not in the Archive of this project.`, back };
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
  const versions = newest ? [{ label: `v${version} · ${newest.name} · ${newest.date}`, name: `v${version} ${newest.name}` }] : [];
  const upload = memory.upload || null;
  return {
    state: "ready", id, status, type, versionsCount: count, updated: catalog ? dayWords(catalog.date) : null,
    description: memory.editing && typeof memory.draft === "string" ? memory.draft : (found.description ? String(found.description) : null),
    canWrite: write, canOpen: false, editing: Boolean(memory.editing),
    // the read gives no "last checked" (G-28): the line says it is not known, rather than "Not checked yet"
    lastChecked: type === "file" ? null : `unknown. ${NEEDS_NEWER}`,
    staleLine: memory.line || null,
    // a file changed outside openhora is kept as the next version (`source-refresh` with no body)
    changed: type === "file" && status === "changed" && version !== null ? version + 1 : null,
    upload: upload ? { open: Boolean(upload.open), file: upload.file ? { name: upload.file.name, size: sizeWords(upload.file.size) } : null,
      error: upload.error || null, warning: upload.warning || null } : null,
    origin: String(found.origin || ""), newest, versions, leave: [NEEDS_NEWER], never: [NEEDS_NEWER], command: null, back,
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
 * them, G-12), the refusal of a row's Restore or Forget by its number, the line of the last write and the id just set (drawn "just added").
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
  const by = r.created_by ? ` · made by ${r.created_by}` : "";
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
 * The reminders panel from the answer of `GET /projects/{p}/reminders` (null while it is not read) and the error of its read. `canWrite`: the page's
 * permissions allow `remind` (New reminder, Forget, Restore). Null while there is nothing to draw yet.
 * @param {{ reminders: unknown, error?: ReadError, canWrite?: boolean, memory?: RemindersMemory }} input
 * @returns {RemindersModel | null}
 */
export function remindersModel({ reminders, error = null, canWrite = false, memory = {} }) {
  if (!isObject(reminders)) {
    if (!error) return null;
    return { state: "error", error: errorWords(error), waiting: [], notSent: [], about: [], canWrite: false };
  }
  const answer = /** @type {RemindersAnswer} */ (reminders);
  const errors = memory.rowErrors || {};
  const open = Array.isArray(answer.open) ? answer.open : [];
  const gone = Array.isArray(answer.not_sent) ? answer.not_sent : [];
  const listed = new Set([...open, ...gone].map((r) => r.id));
  // a reminder forgotten on this page is drawn under Not sent until a read lists it (it never does today: the read lists missed and dropped ones only)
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
    state: "ready", canWrite: Boolean(canWrite), saved: memory.saved || null,
    waiting: open.map((r) => waitingRow(r, memory.fresh ?? null, errors)),
    notSent: [...forgotten, ...gone].map((r) => notSentRow(r, errors)),
    about,
  };
}

/**
 * The form of a new reminder. The recipients are not read in v1 (G-11): the list is empty and the field says NEEDS_NEWER, so Set reminder stays off.
 * `sent` is what the person sent and the service refused, with its sentence, so that the form keeps it.
 * @param {{ recipients?: readonly string[] | null, sent?: { time: string, text: string, recipient: string } | null, error?: string | null }} [input]
 * @returns {ReminderFormModel}
 */
export function reminderFormModel({ recipients = null, sent = null, error = null } = {}) {
  /** @type {ReminderFormModel} */
  const form = { recipients: recipients ? [...recipients] : [] };
  if (!recipients) form.recipientError = NEEDS_NEWER;
  if (sent) Object.assign(form, { time: sent.time, text: sent.text, recipient: sent.recipient });
  if (error) form.error = error;
  return form;
}
