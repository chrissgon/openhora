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
// What stays real: the read of the token file (`api.tokenFile`, never in this table) and the token check: `versions`, the read the page makes
// every second, first sends the real request to the service and answers from the world only when the service took the token; a 401 there is the
// page's 401, so the entry gate comes back exactly as with the real reads.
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
  const got = /** @type {{ status: number, body: unknown, raw?: { text: string, type: string } }} */ (await world.handle(method, path, new URLSearchParams(text), body));
  if (got.raw) return new Response(got.raw.text, { status: got.status, headers: { "Content-Type": got.raw.type } });
  return json(got.status, got.body);
}

/** @type {Answerer} */
export const WORLD = Object.freeze({ answer: fromWorld, checks: false });
/** @type {Answerer} */
export const CHECKED = Object.freeze({ answer: fromWorld, checks: true });

/**
 * The mock of each function of `api.js`, by the function's name. Delete a line and that function calls the service. (Not frozen: a test deletes
 * an entry to prove the real request.)
 * @type {Record<string, Answerer>}
 */
export const MOCKS = {
  // --- the routes the service has (the shapes of fixtures/*.json) ---
  projects: WORLD,
  version: WORLD,
  versions: CHECKED,              // the token check: the real request first, then the world's numbers
  status: WORLD,
  pending: WORLD,
  pendingItem: WORLD,
  answer: WORLD,
  release: WORLD,
  approve: WORLD,
  reject: WORLD,
  flows: WORLD,
  flowCheck: WORLD,
  flowSave: WORLD,
  routines: WORLD,
  routineCreate: WORLD,
  routineChange: WORLD,
  routineApprove: WORLD,
  routinePause: WORLD,
  routineResume: WORLD,
  routineCancel: WORLD,
  instructions: WORLD,
  instructionsSet: WORLD,
  instructionsAdd: WORLD,
  profile: WORLD,
  profileSet: WORLD,
  profileAccept: WORLD,
  profileReject: WORLD,
  sources: WORLD,
  sourceAdd: WORLD,
  sourceImport: WORLD,
  sourceRefresh: WORLD,
  sourceDescribe: WORLD,
  attachments: WORLD,
  attachmentAdd: WORLD,
  attachmentDiscard: WORLD,
  reminders: WORLD,
  remind: WORLD,
  reminderForget: WORLD,
  reminderRestore: WORLD,
  request: WORLD,
  route: WORLD,
  stageFile: WORLD,
  cancel: WORLD,
  stopTask: WORLD,
  task: WORLD,
  retry: WORLD,
  goAhead: WORLD,
  handOver: WORLD,
  verdict: WORLD,
  setMode: WORLD,
  setModel: WORLD,
  giveConsent: WORLD,
  progress: WORLD,
  agents: WORLD,
  conversation: WORLD,
  skills: WORLD,
  costs: WORLD,
  connections: WORLD,
  artifacts: WORLD,
  artifact: WORLD,
  artifactRaw: WORLD,
  mediaList: WORLD,
  mediaIn: WORLD,
  videoNew: WORLD,
  videoRun: WORLD,
  captionsRead: WORLD,
  captionsEdit: WORLD,
  videoDownload: WORLD,
  videoStill: WORLD,
  videoCatalogue: WORLD,
  videoChecklist: WORLD,
  videoLookStills: WORLD,
  videoLookStillFile: WORLD,
  videoStoryboard: WORLD,
  videoStoryboardFile: WORLD,
  videoWatch: WORLD,
  videoMediaFind: WORLD,
  videoMediaFetchPicks: WORLD,
  videoMediaApprove: WORLD,
  videoMediaWebsearch: WORLD,
  videoMediaScanExplain: WORLD,
  videoDirect: WORLD,
  videoMediaApproveAsset: WORLD,
  videoMediaFile: WORLD,
  videoCredits: WORLD,
  videoRenderScan: WORLD,
  audioList: WORLD,
  audioRemove: WORLD,
  audioFind: WORLD,
  audioFetch: WORLD,
  audioKeep: WORLD,
  audioRole: WORLD,
  audioStarter: WORLD,
  audioListenFile: WORLD,
  videoAudioApprove: WORLD,
  videoDraftApprove: WORLD,
  commands: WORLD,
  say: WORLD,
  sync: WORLD,
  dispatch: WORLD,
  job: WORLD,
  // --- the routes the service does not have yet (the shapes their designs name; world-gaps.js) ---
  configRead: WORLD,              // G-1
  standingList: WORLD,            // G-2
  clock: WORLD,                   // G-6
  setup: WORLD,                   // G-7
  emptyPlaces: WORLD,             // G-8
  platforms: WORLD,               // G-9, G-40
  whatLeaves: WORLD,              // G-10
  reminderRecipients: WORLD,      // G-11
  importedSkills: WORLD,          // G-13
  interpreterStatus: WORLD,       // G-14
  feedDay: WORLD,                 // G-15
  feedSearch: WORLD,              // G-16
  requestLines: WORLD,            // G-17
  runs: WORLD,                    // G-18
  live: WORLD,                    // G-19
  credentials: WORLD,             // G-20
  agentStates: WORLD,             // G-21
  taskHistory: WORLD,             // G-22
  timeline: WORLD,                // G-23
  doingNow: WORLD,                // G-24
  activitySummary: WORLD,         // G-25
  reopen: WORLD,                  // G-26
  layout: WORLD,                  // G-27
  layoutSet: WORLD,               // G-27
  sourceRemove: WORLD,            // G-28
  sourceRestore: WORLD,           // G-28
  sourceVersions: WORLD,          // G-29
  sourceVersionText: WORLD,       // G-29
  sourceVersionFile: WORLD,       // G-29
  sourceAddAndImport: WORLD,      // G-30
  sourceConnections: WORLD,       // G-31
  sourceBrowse: WORLD,            // G-31
  agentMessages: WORLD,           // G-33
  chain: WORLD,                   // G-34
  chainHolding: WORLD,            // G-34
  autonomousWork: WORLD,          // G-35
  delegations: WORLD,             // G-36
  memories: WORLD,                // G-37
  memoryEdit: WORLD,              // G-37
  memoryErase: WORLD,             // G-37
  memoryEraseAll: WORLD,          // G-37
  threadErase: WORLD,             // G-37
  teamErase: WORLD,               // G-37
  pairCode: WORLD,                // G-38
  phoneAccess: WORLD,             // G-38
  devices: WORLD,                 // G-38
  pairingCheck: WORLD,            // G-38
  pairing: WORLD,                 // G-38
};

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
