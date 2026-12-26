// The gallery's section of UB-16, the task detail and the day's decisions: its fictional data and every state its two boards draw, each built once as a
// function and drawn in the dark column and again in the light one. gallery.js imports `ub16` and lists it in its blocks.

import { h } from "../js/dom.js";
import { createTaskDetail, taskHead, runBlock, heldBlock, retryButton } from "../js/blocks/task-detail.js";
import { createRequestDetail, stepList, requestLinks, requestState } from "../js/blocks/request-detail.js";
import { createDayDecisions, createDecidedCard, dayRow } from "../js/blocks/day-decisions.js";
import { section, createHead, title, errorNote, withheldLine } from "../js/blocks/task-detail-parts.js";
import { WORDS, FEED_SHOWN } from "../js/blocks/task-detail-model.js";
import { LOOKS } from "./gallery-data.js";

const none = () => {};
const lookOf = (agent) => LOOKS[agent];
const SKILL = "build-page 1.2.0";
const RETRY = "openhora retry --task t-0415 --timeout 60m --project northwind-site";

// --- the fictional data of the boards: Ada's task "Build the preview" (t-0415) failed on its run #88 ---

const RUN = {
  done: { number: 77, skill: SKILL, state: "done", time: "08:40", ending: "Done", duration: "3 h 30 min", cost: 1.26 },
  running: { number: 90, skill: SKILL, state: "running", time: "10:38", ending: null, duration: "for 4 min", cost: null },
  cancelled: { number: 70, skill: SKILL, state: "cancelled", time: "07:10", ending: null, duration: "1 min", cost: 0.01 },
  timedOut: { number: 88, skill: SKILL, state: "failed", time: "10:05", failure: "Timed out", duration: "30 min", cost: 0.42,
    sentence: "The run passed its time limit of 30 minutes.", command: RETRY },
  adapter: { number: 81, skill: SKILL, state: "failed", time: "09:20", failure: "The adapter failed", duration: "2 min", cost: 0.03,
    sentence: "adapter-a stopped with exit code 1 before its first answer." },
  refused: { number: 79, skill: SKILL, state: "failed", time: "09:02", failure: "Credential refused", duration: "1 min", cost: 0,
    sentence: "The provider refused main-key." },
  blocked: { number: 84, skill: SKILL, state: "done", time: "08:15", ending: "Blocked, an input is missing", duration: "6 min", cost: 0.09 },
};

const HELD = { reason: "The next task waits because dispatch is off.", commands: [{ label: "Run the next task from the terminal", command: "openhora run-next --project northwind-site" }] };

const TASK = {
  preview: { id: "t-0415", title: "Build the preview", state: "failed", runs: [RUN.timedOut] },
  previewBoth: { id: "t-0415", title: "Build the preview", state: "failed", runs: [RUN.adapter, RUN.timedOut] },
  previewReady: { id: "t-0415", title: "Build the preview", state: "ready", runs: [RUN.adapter, RUN.timedOut] },
  held: { id: "t-0416", title: "Add the questions to the pricing page", state: "ready", held: HELD, runs: [RUN.refused] },
  done: { id: "t-0412", title: "Build the pricing page", state: "done", runs: [RUN.done] },
  cancelled: { id: "t-0402", title: "Rename the logo files", state: "cancelled", runs: [RUN.cancelled] },
  blocked: { id: "t-0409", title: "Update the sitemap", state: "blocked", runs: [RUN.blocked] },
  running: { id: "t-0417", title: "Write the pricing page", state: "running", runs: [RUN.running] },
  long: { id: "t-0420", title: "Add the frequently asked questions, the plans comparison and the annual discount note to the pricing page", state: "ready", runs: [] },
};

const REQUEST = {
  number: 12, title: "Add the pricing page", state: "running", done: 2, total: 5, room: "Engineering", waiting: 1,
  steps: [
    { n: 1, title: "Write the pricing copy", agent: "Bruno", agentState: "waiting for you", state: "done", taskId: "t-0410" },
    { n: 2, title: "Design the pricing cards", agent: "Clara", agentState: "idle", state: "done", taskId: "t-0411" },
    { n: 3, title: "Build the pricing page", agent: "Ada", agentState: "working", state: "running", taskId: "t-0412" },
    { n: 4, title: "Post the pricing launch on Telegram", agent: "Bruno", agentState: "waiting for you", state: "waiting for you", taskId: "t-0413" },
    { n: 5, title: "Check the live page", agent: "Ada", agentState: "working", state: "ready", taskId: "t-0414" },
  ],
};

const DAY = "2026-11-29";
const REVIEWS = [
  { id: 41, kind: "review", title: "Review the pricing page copy", task: "#12 · Build the pricing page", time: "11:40" },
  { id: 42, kind: "review", title: "Review the launch post", task: "#13 · Write the launch post", time: "15:05" },
];
const DELEGATED = [
  { id: 51, kind: "question", title: "Which plan is the default on the pricing page?", agent: "Ada", agentState: "working", delegation: "pricing-reviews", time: "16:20" },
  { id: 52, kind: "question", title: "May the annual discount show on the plans table?", agent: "Ada", agentState: "working", delegation: "pricing-reviews", time: "17:45" },
];
const LONG_ITEM = { id: 53, kind: "question", title: "May the annual discount, the student price and the yearly plan all show on the plans table at launch?", agent: "Ada",
  agentState: "working", delegation: "pricing-reviews", time: "17:52" };
const DECIDED = { kind: "question", asker: "Bruno", askerState: "waiting for you", project: "Northwind site", age: "2 h", title: "Which plan is the default on the pricing page?",
  outcome: "answered", agent: "Ada", agentState: "working", delegation: "pricing-reviews" };

// --- the builders ---

function cell(state, caption, ...content) {
  return h("figure", { class: "wb-gal-cell", "data-state": `ub-16/${state}` }, h("div", { class: "wb-blk" }, ...content), h("figcaption", { text: caption }));
}

/** A part drawn alone, on the raised ground of a drawer, 380 px wide. */
function alone(...content) {
  return h("div", { class: "wb-blk wb-blk-tk wb-gal-tk-alone" }, ...content);
}

/** A head drawn alone, in its drawer's card. */
function headAlone(name, head) {
  return h("section", { class: "wb-blk wb-blk-tk pui-card wb-blk-drawer", role: "region", "aria-label": name }, head);
}

function focus(node, selector) {
  node.querySelector(selector).classList.add("is-focus");
  return node;
}

function task(model, handlers = {}) {
  const detail = createTaskDetail({ onClose: none, onBack: none, onRetry: none, onCopy: none, ...handlers });
  detail.set({ state: "ready", ...model });
  detail.el.classList.add("wb-gal-h796");
  return detail.el;
}

function request(model, tall = false) {
  const detail = createRequestDetail({ onClose: none, onBack: none, stepHref: () => "#", decisionsHref: "#", messagesHref: "#", lookOf });
  detail.set({ state: "ready", request: REQUEST, ...model });
  if (tall) detail.el.classList.add("wb-gal-h796");
  return detail.el;
}

function day(model, size = null) {
  const list = createDayDecisions({ onClose: none, onOpenItem: none, lookOf, onGrip: none, size });
  list.set({ day: DAY, ...model });
  return list.el;
}

const FULL_DAY = { state: "ready", reviews: REVIEWS, delegated: DELEGATED, delegatedTotal: 12 };

function decided(reopen, refusal = "", focusOn = null) {
  const card = createDecidedCard({ onBack: none, onClose: none, onReopen: none, agentHref: () => "#", lookOf });
  card.set({ card: DECIDED, reopen, refusal });
  if (focusOn) focus(card.el, focusOn);
  return card.el;
}

/** The computer at 868 px: the stand-ins of the other blocks (the top bar, the list, the rail column, the feed's closed line) and the real drawer in its place. */
function computer(drawer) {
  drawer.classList.add("wb-gal-tk-placed");
  return h("div", { class: "wb-gal-tk-screen" },
    h("div", { class: "wb-gal-tk-standin wb-gal-tk-sbar", text: "top bar" }),
    h("div", { class: "wb-gal-tk-standin wb-gal-tk-slist", text: "list, 300 px" }),
    h("div", { class: "wb-gal-tk-standin wb-gal-tk-srail", text: "rail" }),
    h("div", { class: "wb-gal-tk-standin wb-gal-tk-sfeed", text: "feed, closed" }),
    drawer);
}

/** The phone at 390 px: the stand-ins of the icon bar and the agent row over the world, and the real sheet at half. */
function phone(sheet) {
  sheet.classList.add("wb-gal-tk-half");
  return h("div", { class: "wb-gal-tk-phone" },
    h("div", { class: "wb-gal-tk-standin wb-gal-tk-pbar", text: "icon bar" }),
    h("div", { class: "wb-gal-tk-standin wb-gal-tk-prow", text: "agent row" }),
    sheet);
}

// --- the states, in the boards' order ---

function parts(col) {
  const back = (opener, t, focused = false) => {
    const head = taskHead({ task: t, back: opener });
    return headAlone("Task head", focused ? focus(head, ".wb-blk-tk-back") : head);
  };
  const retryAlone = (status, refusal = null) => {
    const b = retryButton("t-0415", status);
    return h("div", { class: "wb-blk-tk-actions" }, b, refusal ? errorNote(refusal) : null);
  };
  const copyFocus = runBlock(RUN.timedOut, none);
  focus(copyFocus, ".wb-blk-tk-copy");
  col.append(
    cell("head-feed", "Head, opened from a feed line or a lane notch's \"Open task\": the task's title whole, Close, and the state word under it, as the soft badge in the state's colour",
      headAlone("Task head", taskHead({ task: TASK.preview }))),
    cell("head-back", "Head, opened from another drawer content: \"Back to <opener>\" on the first line, the link-style button of \"Back to the city\", with Close at the right; here opened from Ada's drawer, Tasks (world-layout REQ-19)",
      back("Ada", TASK.preview)),
    cell("head-room", "Head, opened from a room board's row: \"Back to Engineering\", the board's own title", back("Engineering", TASK.done)),
    cell("head-long", "Head, a long title: shown whole on as many lines as it needs, never cut (activity EDGE-3); Close stays on the first line",
      headAlone("Task head", taskHead({ task: TASK.long }))),
    cell("head-back-focus", "Head, keyboard focus on \"Back to Ada\": the library's ring (2 px, offset 2 px); Enter returns to Ada's drawer, as Escape does", back("Ada", TASK.preview, true)),
    cell("open-16", "Open question, a labelled placeholder: the task's agent and its request (activity OPEN-16, a NEEDS-USER question); nothing else is drawn for it",
      alone(h("p", { class: "wb-blk-t-small wb-blk-tk-needs", text: "OPEN-16 (NEEDS-USER): a line for the task's agent and its request, not decided" }))),
    cell("run-done", "Run, done: its number and skill, the state word, the start time at the right; then its ending (today's ending words), its duration and its cost", alone(runBlock(RUN.done, none))),
    cell("run-running", "Run, running: the duration so far, and a cost the runtime has not recorded yet reads \"unknown\", never a number", alone(runBlock(RUN.running, none))),
    cell("run-cancelled", "Run, cancelled: the muted state word; no ending", alone(runBlock(RUN.cancelled, none))),
    cell("read-failed", "Error: the task read failed", alone(errorNote(WORDS.readFailed))),
    cell("run-failed", "Run, failed: the failure word from the runtime's closed list with the circle-x mark, in the error ink; the runtime's sentence for it as text; and the command the read gives, with Copy (activity REQ-46)",
      alone(runBlock(RUN.timedOut, none))),
    cell("run-failed-no-command", "Run, failed, with no command in the read: the failure word and the sentence only; the page builds no command", alone(runBlock(RUN.adapter, none))),
    cell("copy-focus", "Copy of the run's command, keyboard focus", alone(copyFocus)),
    cell("retry", "Retry, on a failed or blocked task: the library's outline button, one control high, named \"Retry task t-0415\"",
      alone(h("p", { class: "wb-blk-t-micro wb-blk-t-muted", text: "Default" }), retryAlone("idle"),
        h("p", { class: "wb-blk-t-micro wb-blk-t-muted", text: "Keyboard focus" }), focus(retryAlone("idle"), ".wb-blk-tk-retry"))),
    cell("retry-sending", "Retry, sent: \"Retrying...\" with the scale's spinner, the button disabled until the answer; under reduced motion the spinner holds still. No consent and no card is asked (activity REQ-50)",
      alone(retryAlone("sending"))),
    cell("retry-refused", "Retry, refused: the service's sentence beside it, in the soft error note, and Retry stays for another try",
      alone(retryAlone("refused", "The task is already ready: it was retried from the terminal."))),
    cell("retry-withheld", "Retry, withheld: the page's permissions do not allow retry, so no button is drawn and the line stands in its place",
      alone(h("div", { class: "wb-blk-tk-actions" }, withheldLine(WORDS.retryWithheld)))),
    cell("held", "Held: the runtime's reason, then each command that gets past it, with Copy", alone(heldBlock(HELD, none))),
  );
}

function states(col) {
  col.append(
    cell("failed", "Failed (the default): opened from the feed's task line. Retry, then the task's one run (as SCREEN-8 draws it): it timed out and the read gives a command; the run that ended when the adapter failed is drawn in \"Run, failed, with no command in the read\"",
      task({ task: TASK.preview })),
    cell("held-drawer", "Held: a ready task the dispatcher does not start; the runtime's reason and its command, then its earlier run. No Retry: the task is not failed or blocked", task({ task: TASK.held })),
    cell("done", "Done: one run with its ending; no Retry", task({ task: TASK.done })),
    cell("error", "Error: the read failed. The head names the task by the id in its route, since the read gave no title", task({ state: "error", task: { id: "t-0415" } })),
    cell("cancelled", "Cancelled: one cancelled run; no Retry", task({ task: TASK.cancelled })),
    cell("withheld", "The same failed task opened from Ada's drawer, on a page whose permissions withhold retry: \"Back to Ada\" at the head, the withheld line in Retry's place",
      task({ task: TASK.previewBoth, back: "Ada", retry: { permitted: false } })),
    cell("blocked", "Blocked: the last run ended with \"Blocked, an input is missing\", so the task offers Retry", task({ task: TASK.blocked })),
    cell("after-retry", "After Retry: the next read gives the task as ready; Retry is gone and the failed runs stay in place (activity REQ-62)", task({ task: TASK.previewReady })),
    cell("running", "Running: the run in progress, its duration so far and its cost unknown; no Retry", task({ task: TASK.running })),
  );
}

function requests(col) {
  const backHead = createHead(none, none);
  backHead.set({ heading: title("#12 · Add the pricing page"), opener: "Team", state: requestState(REQUEST) });
  const hoverFocus = stepList({ ...REQUEST, steps: REQUEST.steps.slice(1, 4) }, () => "#", lookOf);
  hoverFocus.querySelectorAll(".wb-blk-tk-step")[0].classList.add("is-hover");
  hoverFocus.querySelectorAll(".wb-blk-tk-step")[1].classList.add("is-focus");
  const links = (n) => {
    const box = requestLinks(REQUEST.waiting, "#", "#");
    box.querySelectorAll(".wb-blk-tk-link")[n].classList.add("is-focus");
    return box;
  };
  col.append(
    cell("request", "Request detail, the default (the request \"#12 · Add the pricing page\", opened from a team-channel request line or a feed line): the head holds the title whole and the state badge with \"2 of 5 steps done · now in Engineering\"; the body holds \"Steps\" with its count and one row for each task, then the link \"Decisions of this request\" with the count waiting for you (opens the decision, s5) and \"Messages between agents\" (opens the chain, s9). Route #/p/northwind-site/request/12",
      request({}, true)),
    cell("request-chosen", "Request detail with what was chosen for it: under the state line, one muted line names the model and the language; only what was chosen is named",
      request({ state: "ready", request: { ...REQUEST, chosen: "Model: auto \u00b7 Language: en" } })),
    cell("request-head-back", "Head, opened from another drawer content (here the team channel's request line): \"Back to Team\" on the first line, with Close at the right, then the title whole and the state line",
      headAlone("Request head", backHead.el)),
    cell("steps", "Steps alone: the rows by state, each the step's number (a check mark once done), the task's title whole, and under it the agent (the avatar with its state mark, the name) and the task's state word, \"done\", \"running\", \"ready\" or \"waiting for you\"; a row is one link that opens the task's detail (SCREEN-8, a task's own half)",
      alone(stepList(REQUEST, () => "#", lookOf))),
    cell("steps-hover-focus", "Step, hover: the sunken fill; keyboard focus: the ring inside the row (offset -2 px); the arrow keys move through the rows and Enter opens the task's detail",
      alone(hoverFocus)),
    cell("links-focus", "Links, keyboard focus: the ring on the decision link, then on the messages link (Tab order: Close, the steps, the decision link, the messages link)",
      alone(links(0), links(1))),
    cell("request-error", "Error: the request read failed; the head names the request by its number, \"Request #12\", since the read gave no title",
      request({ state: "error", request: { number: 12 } })),
  );
}

function inPlace(col) {
  const drawer = createTaskDetail({ onClose: none, onRetry: none, onCopy: none });
  drawer.set({ state: "ready", task: TASK.previewBoth });
  const sheet = createTaskDetail({ onClose: none, onRetry: none, onCopy: none, onGrip: none, size: "half" });
  sheet.set({ state: "ready", task: TASK.previewBoth });
  col.append(
    cell("in-place-computer", "On a computer (868 px, the narrowest the layout serves): the detail opened from the feed's task line, in the 380 px drawer over the world, 8 px left of the column at the right edge that holds the agent rail and the floating world group, with the list at the left edge; the feed's closed line stands at the foot of the screen with its handle above it, and the group's bottom edge is level with the drawer's (the drawer, the list and the group stop above the handle, 730 px tall). Escape closes the drawer",
      computer(drawer.el)),
    cell("in-place-phone", "On the phone (390 px): the same detail in the bottom sheet at half, its handle on top (\"Panel size, half\"); the body scrolls inside. The agent row stands at the foot of the world, on the line where the zoom buttons stand (this frame draws no zoom group, so the row stands 16 px from the right edge, 16 px above the sheet).",
      phone(sheet.el)),
  );
}

function dayParts(col) {
  const row = (item, mark = null) => {
    const li = dayRow(item, none, lookOf);
    if (mark) li.querySelector(".wb-blk-tk-row").classList.add(mark);
    return h("ul", { class: "pui-list pui-hoverable wb-blk-tk-list" }, li);
  };
  const long = row(LONG_ITEM, "is-focus");
  long.querySelector(".wb-blk-tk-tip").hidden = false;
  const sectionHead = section(WORDS.reviews, 2);
  col.append(
    cell("day-lead", "Lead line: one muted line says what the list holds (block rule 29)", alone(h("p", { class: "wb-blk-t-small wb-blk-t-muted", text: WORDS.dayLead }))),
    cell("day-section-head", "Section head with its count right after the title (the Drawer section row)", alone(sectionHead.querySelector(".wb-blk-tk-sect-h"))),
    cell("day-item-review", "Item, a review approved between agents: the kind badge, the review's title and under it its task, \"#<request number> · <task title>\", the time it was approved and a chevron; the whole row is one button that opens the card",
      alone(row(REVIEWS[0]))),
    cell("day-item-delegated", "Item, a decision taken under a delegation: under its title the resolving agent (the avatar with its state mark, then the name, with the link look inside the row) and the delegation",
      alone(row(DELEGATED[0]))),
    cell("day-item-hover", "Item, hover: the sunken fill; the avatar's mark takes the sunken ring", alone(row(DELEGATED[0], "is-hover"))),
    cell("day-item-focus", "Item, keyboard focus: the ring inside the row (offset -2 px); the arrow keys move through the list, Enter opens the card (FLOW-34)", alone(row(REVIEWS[0], "is-focus"))),
    cell("day-item-long", "Item, a long title: cut with an ellipsis and shown whole in the one tooltip, on hover and on keyboard focus, dismissible with Escape",
      h("div", { class: "wb-blk wb-blk-tk wb-gal-tk-alone wb-gal-tk-tipspace" }, long)),
    cell("card-reopen-refused", "Reopen refused: the service's sentence under Reopen (here a run of the task is in progress)",
      decided("refused", "A run of this task is in progress. Reopen it after the run ends.")),
    cell("day-past-ten", "The count past the 10: a muted line under the section's head, from the read's total (12) and the 10 lines the feed shows",
      alone(h("p", { class: "wb-blk-t-small wb-blk-t-muted wb-blk-tk-note", text: `12 decided under a delegation this day; the first ${FEED_SHOWN} are also in the feed.` }))),
    cell("card-head", "The card's head, opened from an item: \"Back to the day's decisions\" on its own line, then block 15's head (the kind, the agent who asked with the project, the age, Close) and its resolved line \"decided by <agent> under delegation \"<delegation>\"\" with Reopen. The card itself is block 15's: only its head and its resolved line are drawn here",
      decided("offer")),
    cell("card-back-focus", "Keyboard focus on \"Back to the day's decisions\": Enter, or Escape, returns to the list at its route", decided("offer", "", ".wb-blk-tk-back")),
    cell("card-reopen-focus", "Resolved line and Reopen, keyboard focus on Reopen. Reopen adds a reversal record and opens a new decision for you with the same body (decisions REQ-46)",
      decided("offer", "", ".wb-blk-tk-reopen")),
    cell("card-reopened", "Reopened: the agent's resolution keeps its resolved line, Reopen is gone, and the line of the reversal record stands under it (decisions REQ-56); the new question waits in the inbox",
      decided("reopened")),
    cell("card-reopen-withheld", "Reopen withheld: the page's policy does not allow it, so no button and the line in its place (FLOW-34)", decided("withheld")),
  );
}

function dayStates(col) {
  const tall = (el) => { el.classList.add("wb-gal-h796"); return el; };
  col.append(
    cell("day-list", "The list (the default): the lead line, then the two sections with their counts", tall(day(FULL_DAY))),
    cell("day-loading", "Loading: the scale's spinner and one line; under reduced motion the spinner holds still", tall(day({ state: "loading" }))),
    cell("day-empty", "Empty: no decision taken by an agent on that day (a copied link or Back to a quiet day)", tall(day({ state: "ready" }))),
    cell("day-error", "Error: the summary read failed", tall(day({ state: "error" }))),
  );
}

function dayInPlace(col) {
  col.append(
    cell("day-in-place-computer", "On a computer (868 px): the list in the 380 px drawer over the world, 8 px left of the column at the right edge that holds the agent rail and the floating world group, with the list of agents at the left edge; the feed's closed line stands at the foot with its handle above it, and the group's bottom edge is level with the drawer's (the drawer, the list and the group stop above the handle, 730 px tall). Escape closes it",
      computer(day(FULL_DAY))),
    cell("day-in-place-phone", "On the phone (390 px): the same list in the bottom sheet at half, its handle on top; the body scrolls inside. The agent row stands at the foot of the world, on the line where the zoom buttons stand (this frame draws no zoom group, so the row stands 16 px from the right edge, 16 px above the sheet).",
      phone(day(FULL_DAY, "half"))),
  );
}

/** UB-16's section of the gallery: the parts alone, the task drawer in each state, the request, in place; then UB-16b's parts, states and in place. */
export function ub16(col) {
  parts(col);
  states(col);
  requests(col);
  inPlace(col);
  dayParts(col);
  dayStates(col);
  dayInPlace(col);
}

// the section list of gallery.js reads this entry
export const UB16 = { id: "ub-16", title: "UB-16 · Task detail and the day's decisions", draw: ub16 };
