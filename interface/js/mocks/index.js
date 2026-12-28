// @ts-check
// The mock table of the page's client (the maintainer's direction of 2026-12-19: "prepare the functions that will make the calls, but have them return
// the mocks; then it is only removing the mock and returning the real value of the calls").
//
// THE MOCK RULE. Every function of `js/api.js` that reads or writes is written `return mocked("<name>", () => send(...))`: the real request is written
// out in full, and `mocked` sends it to the answerer this table holds under `<name>` instead of the network. Going live for one function is deleting
// its one line below: `mocked` then finds no entry and the request goes to the service through `js/transport.js`. Going live for every function at
// once is emptying the table. Nothing else changes, in `api.js` or in a screen.
//
// The answerer is the mock world (`world.js`, one fictional dataset: the screens' Northwind site, Harbor app and Atlas docs, with Ada, Bruno and
// Clara), which answers a request with the status and the JSON the service would give, in the real operations' shapes (`fixtures/`, written from
// the real operations by scripts/demo_fixtures.py) or, for a route the service does not have yet, in the shape its design names (`world-gaps.js`).
// A request still goes through `send` whole: the bearer header, the JSON body, the refusal as an ApiError, the reload after a write. A write
// changes the world, so a flow runs end to end, and an approval is checked against the hash of the exact content as the service checks it.
//
// What stays real: the read of the token file (`api.tokenFile`, never in this table), and since API-B1 every read, `versions` included, and every gap:
// they send their real request; a 401 is the page's 401, so the entry gate comes back as with any real read.
// Since API-B1 every read and every gap answers from the service; the lines left are the writes (D-api's batches B2..B6 delete them).
// Since API-B2 the writes that change one local file or row with no model (instructions, profiles, a source's description, a verdict, forgetting
// and restoring a reminder, pausing and cancelling a routine, saving a flow) go to the service too.
// Since API-B3 the writes that bring a file in (adding, importing and refreshing a source, adding and discarding a held file, handing a file to a
// request or a task) go to the service too; the page sends a chosen file under a plain name (`js/app/models/upload-name.js`).
// Since API-B4a the stops go to the service too: rejecting a decision, cancelling a request and stopping a running task (the two last are brakes,
// never withheld from the page).
// Since API-B4b the decisions go to the service too: answering, releasing and approving a decision
// (the approval with the hash of the exact content the card drew), retrying a task, ending its waits, a request and its route, and the planning
// agent's conversation (`say`); the team's and the other agents' threads stay closed until the service has G-32 (`api.threadsOpen`).
// Since API-B5a the settings that narrow or wait go to the service too: narrowing an agent's mode (Pause included), fixing an agent's model (a model
// id leaves the configuration not accepted until accept-config in the terminal) and creating a routine as a draft (it fires nothing until approved).
// Since API-B5b the consents and the schedules go to the service too: an agent's consent and a routine's (each with the sha256 of the warning text
// the page drew), a routine's approval (with the hash of the content its preview drew) and its resume.
// Since API-B6a a video's local work goes to the service too (a recording sent, started and run, its captions saved, the looks and the storyboard drawn),
// and so do a new reminder and the three writes of the audio library no control sends today. `sync` and `dispatch`
// are no longer functions of the client: each comes back with a control of its own.
// Since API-B6b the rest of a video's writes go to the service too (the searches and the downloads, the director, the web search and the explanation,
// which spend model money, and the four approvals by hash). The table is EMPTY: every request of the page reaches the service, and the world answers
// only the demo, the gallery and the tests, so no press on a real project can be answered with example data.
//
// Every mock off at once: a test sets OPENHORA_MOCKS=off in its process's environment (or the global OPENHORA_MOCKS to "off") before it imports
// `api.js`; the runtime's tests do, so the tests of the real routes keep proving the real requests. Nothing a page, a URL or a stored value holds
// can turn the mocks on or off.

import { world } from "./instance.js";

/**
 * An answerer: the request the client built, answered with a Response. `checks` marks the one that first asks the real service (the token check).
 * @typedef {{ answer: (url: string, init: RequestInit) => Promise<Response>, checks: boolean }} Answerer
 */

const json = (/** @type {number} */ status, /** @type {unknown} */ body) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store" } });

/** The world's answer to one request of the client: the path and its query, the method, and the JSON body of a POST. */
async function fromWorld(/** @type {string} */ url, /** @type {RequestInit} */ init) {
  if (init.signal && init.signal.aborted) throw new DOMException("aborted", "AbortError");
  const method = String(init.method || "GET").toUpperCase();
  const [path, text = ""] = String(url).split("?");
  /** @type {Record<string, unknown>} */
  let body = {};
  if (method === "POST" && typeof init.body === "string" && init.body) {
    try {
      body = JSON.parse(init.body);
    } catch (e) {
      return json(400, { error: "usage", message: "the request body is not JSON" });
    }
  }
  const got = /** @type {{ status: number, body: unknown, raw?: { text: string, type: string, name?: string } }} */ (await world.handle(method, path, new URLSearchParams(text), body));
  if (got.raw) return new Response(got.raw.text, { status: got.status, headers: { "Content-Type": got.raw.type, ...(got.raw.name ? { "Content-Disposition": `attachment; filename="${got.raw.name}"` } : {}) } });
  return json(got.status, got.body);
}

/** @type {Answerer} */
export const WORLD = Object.freeze({ answer: fromWorld, checks: false });
/**
 * Used by no line since API-B1 (`versions` is live); the tests use it to put the token check back.
 * @type {Answerer}
 */
export const CHECKED = Object.freeze({ answer: fromWorld, checks: true });

/**
 * The mock of each function of `api.js`, by the function's name. Delete a line and that function calls the service. (Not frozen: a test deletes
 * an entry to prove the real request.)
 * @type {Record<string, Answerer>}
 */
export const MOCKS = {};

/** True when a test turned every mock off (OPENHORA_MOCKS=off in the environment, or on globalThis). */
export function mocksOff() {
  const held = /** @type {{ OPENHORA_MOCKS?: unknown, process?: { env?: Record<string, string | undefined> } }} */ (globalThis);
  if (held.OPENHORA_MOCKS === "off") return true;
  return Boolean(held.process && held.process.env && held.process.env.OPENHORA_MOCKS === "off");
}

/**
 * The answerer of a function of the client, or null when it has none (its line was deleted, or every mock is off): the request then goes to the service.
 * @param {string} name
 * @returns {Answerer | null}
 */
export function mockOf(name) {
  if (mocksOff()) return null;
  return Object.prototype.hasOwnProperty.call(MOCKS, name) ? MOCKS[name] : null;
}
