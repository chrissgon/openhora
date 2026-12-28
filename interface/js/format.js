// Display words and numbers: pure functions with no document, so they run under a test.

export const KIND_WORDS = Object.freeze({
  plan: "Plan", question: "Question", review: "Review", effect: "Effect", acceptance: "Acceptance", your_document: "Your document",
});

/** The word a decision kind is shown with; an unknown kind is shown as it came. */
export function kindWord(kind) {
  return KIND_WORDS[kind] || (typeof kind === "string" && kind ? kind : "Decision");
}

/** The planning agent's shown name: the reception (agents REQ-85; `app/models/chrome.js` RECEPTION). */
export const RECEPTION_NAME = "Reception";

/** "marketing" -> "Marketing": the display form of an agent's name (the planning agent, and a decision with no agent, are the Reception). */
export function agentWord(name) {
  if (!name || name === "planning") return RECEPTION_NAME;
  return name.charAt(0).toUpperCase() + name.slice(1);
}

/** An agent's name as a row or a lane shows it: the Reception for the planning agent, else the service's name as it came. @param {string} name */
export function shownAgent(name) {
  return name === "planning" ? RECEPTION_NAME : name;
}

/** The sentence of a read that failed with no reason a person can use: written here alone, so that it is worded again in one line. */
export const READ_FAILED = "This could not be read.";
/** What the page says of an address that names a project the service does not have: over the city and in a panel. */
export const NO_PROJECT = "The service has no such project.";

/** The words of a version's file. */
export const DOWNLOAD = "Download";
export const DOWNLOADING = "Downloading...";
export const FILE_NOT_KEPT = "file no longer kept";
/** @param {number} more how many versions of a source are not listed */
export const olderNotListed = (more) => `${more} older ${more === 1 ? "version is" : "versions are"} not listed.`;
/** @param {string} name the version's row: "v2 plans.csv" */
export const downloadStopped = (name) => `The download of ${name} stopped before its end. Try again.`;
/** The sentences `source-versions` and `source-version-file` refuse with (runtime/ops_sources.py): the only words of a 409 of theirs that the page draws. */
export const SOURCE_REFUSALS = Object.freeze([
  /^That source is not in this project\.$/,
  /^[a-z0-9][a-z0-9-]{0,39} has no version [0-9]{1,9}\.$/,
  /^Version [0-9]{1,9} no longer has its file: only the newest versions keep theirs\.$/,
  /^The file of version [0-9]{1,9} is not the one that was kept, so it was not sent\. Add it again as a new version\.$/,
  /^The folder that holds this project's files could not be read\. Nothing was sent\.$/,
]);
/**
 * What is said of a refused list of versions or a refused file: one of the sentences above, the service's own words for a 403, else that it could not be
 * read. Never other words of the service: they may hold a path of its machine.
 * @param {{ status?: number, message?: string }} error
 */
export function sourceRefusal(error) {
  const said = typeof error.message === "string" ? error.message : "";
  if (error.status === 409 && SOURCE_REFUSALS.some((pattern) => pattern.test(said))) return said;
  return (error.status === 403 && said) || READ_FAILED;
}

/** "$3.82": a dollar amount with two decimals; a value that is not a number is "$0.00". */
export function dollars(value) {
  const n = typeof value === "number" && Number.isFinite(value) ? value : 0;
  return "$" + n.toFixed(2);
}

/** The most a recording may weigh (= `runtime/media.py` MEDIA_MAX_BYTES). */
export const RECORDING_MAX_BYTES = 1073741824;
/** The most a source's file may weigh (= `runtime/sources.py` ORIGINAL_CAP). */
export const SOURCE_MAX_BYTES = 26214400;

/** @type {[string, number][]} */
const SIZES = [["GB", 1e9], ["MB", 1e6], ["KB", 1000]];

/** Python's `round`: a half goes to the even number, so that the page and the runtime say the same tenth. @param {number} x */
function halfEven(x) {
  const low = Math.floor(x);
  return x - low > 0.5 || (x - low === 0.5 && low % 2 === 1) ? low + 1 : low;
}

/**
 * A number of bytes for a person, by the runtime's rule and with its results (`runtime/phrases.py` `size`): `812 bytes`, `3.5 KB`, `12.6 MB`, a KB being 1,000 bytes. With `limit`, the
 * most that is taken: rounded down, so that nobody is told that a larger file fits than is taken. Every size the page says comes from here.
 * @param {number} count @param {boolean} [limit]
 */
export function byteSize(count, limit = false) {
  for (const [word, unit] of SIZES) {
    if (count >= unit || (!limit && count >= unit - Math.floor(unit / 20000))) return `${((limit ? Math.floor((count * 10) / unit) : halfEven((count * 10) / unit)) / 10).toFixed(1)} ${word}`;
  }
  return `${count} bytes`;
}

/** A number for a count; a value that is not a finite number is 0. */
export function count(value) {
  return typeof value === "number" && Number.isFinite(value) ? value : 0;
}

/** The share of `used` in `cap` between 0 and 1 for a meter; 0 when the cap is not a positive number. */
export function share(used, cap) {
  const c = count(cap);
  return c > 0 ? Math.max(0, Math.min(1, count(used) / c)) : 0;
}

/** The age of a stamp as "now", "12 min", "5 h" or "2 d"; the stamp is ISO text, `now` a Date. Unknown is "". */
export function age(stamp, now) {
  const then = Date.parse(typeof stamp === "string" ? stamp : "");
  if (!Number.isFinite(then)) return "";
  const seconds = Math.max(0, Math.floor((now.getTime() - then) / 1000));
  if (seconds < 60) return "now";
  if (seconds < 3600) return `${Math.floor(seconds / 60)} min`;
  if (seconds < 86400) return `${Math.floor(seconds / 3600)} h`;
  return `${Math.floor(seconds / 86400)} d`;
}

/** An age (from `age`) as a phrase: "just now" for "now", else "12 min ago"; an unknown age is "". The one place that words an age with "ago". */
export function agoPhrase(short) {
  if (!short) return "";
  return short === "now" ? "just now" : `${short} ago`;
}

/** How long a task has run, from the start of its last run: "for 12 min", "for 5 h", "for 2 d", "for under a minute"; "" when the stamp is unknown (R-8: how long, not since when). */
export function runningFor(stamp, now) {
  const short = age(stamp, now);
  if (!short) return "";
  return short === "now" ? "for under a minute" : `for ${short}`;
}

/** The age spelled for a screen reader: "2 days", "5 hours", "12 minutes". */
export function ageWords(stamp, now) {
  const short = age(stamp, now);
  if (!short) return "";
  if (short === "now") return "just now";
  const [n, unit] = short.split(" ");
  const word = { min: "minute", h: "hour", d: "day" }[unit];
  return `${n} ${word}${n === "1" ? "" : "s"}`;
}

/** "14:02" in the browser's time zone for an ISO stamp, or "". */
export function clock(stamp) {
  const when = new Date(typeof stamp === "string" ? stamp : "");
  if (!Number.isFinite(when.getTime())) return "";
  return `${String(when.getHours()).padStart(2, "0")}:${String(when.getMinutes()).padStart(2, "0")}`;
}

/** "1 decision" / "5 decisions". */
export function decisions(n) {
  return `${n} decision${n === 1 ? "" : "s"}`;
}

/**
 * The day's metered spend in words, both numbers labelled: "$0.14 recorded · up to $1.50 reserved" (the reserved part only when
 * something is reserved for a run whose cost is not recorded yet), "$0.14 recorded", or "" when both are zero.
 */
export function spendNote(recorded, reserved) {
  const r = count(recorded);
  const q = count(reserved);
  if (q > 0) return `${dollars(r)} recorded · up to ${dollars(q)} reserved`;
  return r > 0 ? `${dollars(r)} recorded` : "";
}

/**
 * The note under a spend meter: the labelled numbers, and "(+n of unknown cost)" when runs of unknown cost exist that nothing is reserved
 * for (when something is reserved the reservation already says so).
 */
export function costNote(spendWords, reserved, unknown) {
  const missing = count(unknown) > 0 && !(count(reserved) > 0) ? `(+${count(unknown)} of unknown cost)` : "";
  return [spendWords, missing].filter(Boolean).join(" ");
}

// The words of the two caps (A-20, A-38), and the sentence that says what each one counts: a cap follows the billing of the credential a run
// used, not which model it is. The runs cap counts runs on a subscription or free credential, the dollar cap the spend of runs on a metered
// one (an API key), so the two never read as one.
export const METER_WORDS = Object.freeze({ runs: "Runs today", spend: "Spend today" });
export const METER_TIPS = Object.freeze({
  runs: "Counted against the cap of runs per day: runs on a subscription or free credential.",
  spend: "Counted against the cap of dollars per day: runs on a metered credential (an API key); a run whose cost is not recorded yet counts at the per-run limit.",
});
/**
 * Which of the two meters mean something for a project: {runs, spend}. The service says it per agent (`caps_in_use` of the `agents` read: whether
 * the project's credentials, or a run of today, have that billing). Only an explicit false hides a meter; an entry without it (an older service)
 * shows both.
 */
export function metersInUse(source) {
  const use = source && typeof source === "object" && source.caps_in_use && typeof source.caps_in_use === "object" ? source.caps_in_use : {};
  return { runs: use.runs !== false, spend: use.spend !== false };
}
