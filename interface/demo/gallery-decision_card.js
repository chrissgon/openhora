// The decision card's section of the blocks' gallery (UB-15): its fictional data and every state the canvas's boards draw, built once per state and drawn
// for the dark column and again for the light one. The parts are cut from a whole card, as the boards show each part alone. The frame around the card in
// place (the world, the top bar, the list, the rail, the feed, the phone's icon bar and sheet) is a plain stand-in: those are other blocks.

import { h } from "../js/dom.js";
import { createDecisionCard } from "../js/blocks/decision-card.js";
import { COPY } from "../js/blocks/decision-card-model.js";
import { LOOKS } from "./gallery-data.js";

const BRUNO = { key: "bruno", name: "Bruno", state: "waiting" };
const CLARA = { key: "clara", name: "Clara", state: "idle" };
const ADA = { key: "ada", name: "Ada", state: "working" };
const RECEPTION = { key: "reception", name: "Reception", state: "idle" };
const PROJECT = "Northwind site";
const LONG_PROJECT = "Northwind regional marketing site for the spring launch";
const HASH = "fictional-hash-of-the-content";   // bound to the card, never shown

// The exact content of the publish: the canvas's address is written without its scheme (no gallery file names one).
const PUBLISH = "Telegram · Northwind channel\nThe pricing page is live: three plans, one clear price list. northwind.example/pricing";
const LONG_PUBLISH = `${PUBLISH}\n\nWhat changed: the Starter plan now includes custom domains, Pro adds the analytics export, and Team gets single sign-on and an uptime promise. The old prices stay valid for current customers until the end of their term. Questions go to the help page or to the Northwind channel.\n\n#pricing #launch`;
// A publish with characters nobody can see, written as escapes: a zero-width space, a direction override and a run of tag letters.
const TAGS = [..."read this first"].map((letter) => String.fromCodePoint(0xe0000 + letter.charCodeAt(0))).join("");
const HIDDEN_PUBLISH = `Telegram · Northwind channel\nRead the\u200B guide at northwind.example/\u202Eegap${TAGS}\nThe three plans are live \u{1F468}\u200D\u{1F4BB} \u2764\uFE0F`;
const DELIVERY = "video: launch-teaser.mp4\nlength: 0:42\nformat: 1080 × 1920, H.264\nfor: Telegram · Northwind channel";

const effect = (changes = {}) => ({
  id: 42, kind: "effect", title: "Post the pricing launch on Telegram", hash: HASH, agent: BRUNO, projectName: PROJECT, age: "1 h", actions: ["approved", "rejected"],
  effect: { variant: "publish", text: PUBLISH }, ...changes,
});
const delivery = (changes = {}) => effect({ id: 43, title: "Deliver the launch teaser", age: "5 min", effect: { variant: "deliver", text: DELIVERY }, ...changes });
const question = (changes = {}) => ({
  id: 44, kind: "question", title: "Which layout goes on the pricing page?", hash: HASH, agent: CLARA, projectName: PROJECT, age: "3 min", actions: ["answered"],
  text: "Two drafts are ready: the plans as three cards, or as one comparison table. Which one should the page use?", ...changes,
});
const acceptance = () => ({
  id: 45, kind: "acceptance", title: "Accept the pricing page request", hash: HASH, agent: RECEPTION, projectName: PROJECT, age: "10 min", actions: ["accepted", "rejected"],
  text: "Request #12 is done: the page, its links and its post are ready. Accept it to close the request.",
});
const yourDocument = () => ({
  id: 46, kind: "your_document", title: "The brand colour file", hash: HASH, agent: CLARA, projectName: PROJECT, age: "1 h", actions: [],
  text: "Clara needs the brand colour file to finish the pricing page.",
});
const plan = () => ({
  id: 47, kind: "plan", title: "Add the pricing page", hash: HASH, agent: RECEPTION, projectName: PROJECT, age: "25 min", actions: ["approved", "rejected"],
  plan: {
    rows: [
      { n: "1", title: "Write the plan copy", skill: "write-post", agent: BRUNO, after: "-", milestone: "no", web: "no" },
      { n: "2", title: "Build the pricing page", skill: "build-page", agent: ADA, after: "1", milestone: "yes", web: "no" },
      { n: "3", title: "Check the links", skill: "check-links", agent: ADA, after: "2", milestone: "no", web: "yes" },
    ],
    waits: [{ key: "check-links", task: "Check the links", waitsFor: "Build the pricing page" }],
    limits: "Up to 2 tasks at a time; each run at most 900 s, retried at most 2 times. At least 3 runs.",
    text: "1. Write the plan copy (write-post, Bruno)\n2. Build the pricing page (build-page, Ada), after 1\n3. Check the links (check-links, Ada), after 2",
  },
});
const route = (choosing) => ({
  id: 48, kind: "question", title: "No flow was named for request #14", hash: HASH, agent: RECEPTION, projectName: PROJECT, age: "2 min", actions: [],
  text: "The reception’s reply named no flow for this request.",
  route: { reply: "Request #14 asks for a pricing page and a launch post.", choosing, flows: ["launch-post"], flow: "launch-post" },
});
const review = (drop = "idle") => ({
  id: 49, kind: "review", title: "Review the pricing page draft", hash: HASH, agent: ADA, projectName: PROJECT, age: "2 h", actions: ["released", "answered"],
  text: "The page has three plans, a comparison table and a questions block. Two links still point to the old page.",
  review: { returned: ["site/pricing.html", "site/plans.css"], kept: ["notes/pricing-draft.md"], ending: "Done", taskId: 31, limit: "26.2 MB", maxBytes: 26214400, drop },
});
const delegated = (changes = {}) => question({
  id: 50, title: "Which plan names go on the page?", agent: BRUNO, age: "2 h", actions: ["reopen"],
  resolved: { outcome: "answered", by: { how: "delegation", agent: BRUNO, delegation: "weekly posts" }, left: 0 }, ...changes,
});

/** One card, drawn from a model; `after` may mark a still state on it (a focus ring, a tooltip). */
function card(model, after) {
  const none = () => {};
  const made = createDecisionCard({
    onClose: none, onBack: none, onAnswer: none, onStale: none, agentHref: () => "#", onPlain: none, onCopy: none, onOpenPath: none,
    onChooseFlow: none, onHandFile: none, onVerdict: none, onNext: none, onReopen: none, agentLook: (agent) => LOOKS[agent],
  });
  made.set(model);
  if (after) after(made);
  setTimeout(() => made.measure(), 0);   // once the card is in the page, a cut title or project takes its tooltip
  return made;
}

const focus = (node) => { node.classList.add("is-focus"); return node; };
const body = (made) => made.el.querySelector(".wb-blk-dcd-body").children;

/** The parts of a card, alone at the drawer's 380 px, as the boards' first group draws them. */
function alone(nodes, { head = false, tip = false } = {}) {
  const box = head ? nodes[0] : h("div", { class: "wb-blk-dcd-body wb-gal-dcd-pad" }, ...nodes);
  if (head) box.classList.add("wb-gal-dcd-nb");
  return h("div", { class: tip ? "wb-gal-dcd-alone has-tip" : "wb-gal-dcd-alone" }, box);
}

const headOf = (made) => made.el.querySelector(".wb-blk-dcd-head");

/** A whole card in the 380 px drawer, at the height of the canvas's screen (796 px: 900 - 56 - 3 x 16); the body scrolls inside. */
function drawer(model, after) {
  const made = card(model, after);
  made.el.classList.add("wb-gal-h796");
  return h("div", { class: "wb-gal-w380" }, made.el);
}

/** The card in place on a computer: a stand-in ground, the drawer 88 px from the top and 8 px left of the column at the right edge, 730 px tall. */
function computer() {
  const made = card(effect());
  made.el.classList.add("wb-gal-dcd-placed");
  return h("div", { class: "wb-gal-dcd-stand" }, made.el);
}

/** The card in place on the phone (390 by 760 px): a stand-in icon bar, and the sheet at full 8 px under it. */
function phone(model, after) {
  const made = card({ ...model, phone: true }, after);
  made.el.classList.add("wb-gal-dcd-fill");
  return h("div", { class: "wb-gal-dcd-phone" }, h("div", { class: "wb-gal-dcd-pbar" }), h("div", { class: "wb-gal-dcd-sheet" }, made.el));
}

/** The section of the gallery. `cell` is the gallery's own figure maker: (state, caption, ...content). */
export function drawDecisionCard(col, cell) {
  const parts = [
    ["ub-15/head", "Head: the kind, the agent’s avatar with its state mark, the name as a link to its drawer, the project, the age, and Close. No fill",
      () => alone([headOf(card(effect()))], { head: true })],
    ["ub-15/head-back-agent", "Head of a card opened over the agent’s drawer: “Back to Bruno” above; Esc goes back the same way, then closes the drawer",
      () => alone([headOf(card(effect({ back: "Bruno" })))], { head: true })],
    ["ub-15/head-back-inbox", "Head of a card opened from an inbox row: “Back to the inbox”",
      () => alone([headOf(card(question({ back: "the inbox" })))], { head: true })],
    ["ub-15/head-back-day", "Head of a card opened from the day's decisions: “Back to the day's decisions”",
      () => alone([headOf(card(question({ back: "the day's decisions", agent: ADA, age: "2 h" })))], { head: true })],
    ["ub-15/head-reception", "Head of a reception decision (a plan, the router’s question): the owl’s bust and “Reception”",
      () => alone([headOf(card(plan()))], { head: true })],
    ["ub-15/head-long-project", "Head, long project name: cut with an ellipsis, whole in its tooltip on hover and keyboard focus",
      () => alone([headOf(card(effect({ projectName: LONG_PROJECT }), (made) => {
        made.measure((node) => node.classList.contains("wb-blk-dcd-proj"));
        made.showTip("project", true);
        focus(made.el.querySelector(".wb-blk-dcd-proj"));
      }))], { head: true, tip: true })],
    ["ub-15/exact", "Title and exact content: the title on one line; the exact content is a named tab stop, as it will be sent; the hash is bound to the card in its markup, never shown",
      () => alone([...body(card(effect()))].slice(0, 3))],
    ["ub-15/exact-focus", "Exact content with keyboard focus: Tab reaches it before the buttons",
      () => { const sec = [...body(card(effect()))][1]; focus(sec.querySelector(".wb-blk-dcd-exact")); return alone([sec]); }],
    ["ub-15/plain", "Plain text, beside the title of a question, an acceptance or a review: off, then pressed (the card’s text exactly as it came)",
      () => alone([[...body(card(question()))][0], [...body(card(question({ plain: true })))][0]])],
    ["ub-15/note", "Note field: sent only with Reject", () => alone([card(effect()).el.querySelector(".wb-blk-dcd-fld")])],
    ["ub-15/answer-focus", "Answer field of a question, with its hint; keyboard focus",
      () => { const fld = card(question()).el.querySelector(".wb-blk-dcd-fld"); focus(fld.querySelector("textarea")); return alone([fld]); }],
    ["ub-15/actions-focus", "Action row: one button for each word of the decision’s actions, the first word solid at the right; keyboard focus on it",
      () => { const row = card(effect()).el.querySelector(".wb-blk-dcd-actions"); focus(row.querySelector(".pui-solid")); return alone([row]); }],
    ["ub-15/in-flight", "In flight: the pressed button reads its “-ing” word with the spinner, every button is disabled, “Working...” for a job. Under reduced motion the spinner holds still",
      () => alone([card(effect({ busy: "approved" })).el.querySelector(".wb-blk-dcd-actions")])],
    ["ub-15/failure", "Failure line: above the buttons of the control that sent it; the buttons are enabled again",
      () => { const made = card(effect({ failure: { text: COPY.internal } })); return alone([made.el.querySelector(".wb-blk-note"), made.el.querySelector(".wb-blk-dcd-actions")]); }],
    ["ub-15/withheld-part", "Turned off for the page: no button for the withheld word, the line under the remaining controls",
      () => { const made = card(effect({ withheld: ["approved"] })); return alone([made.el.querySelector(".wb-blk-dcd-actions"), made.el.querySelector(".wb-blk-dcd-withheld")]); }],
    ["ub-15/resolved-part", "Resolved line: the result as text, then “Next decision (n left)”; keyboard focus on it",
      () => { const nodes = [...body(card(effect({ resolved: { outcome: "approved", left: 1 } })))]; focus(nodes[1].querySelector("button")); return alone(nodes); }],
    ["ub-15/resolved-delegation-part", "Resolved by an agent under a delegation: the label, the agent’s avatar and name as a link, and Reopen; keyboard focus on it",
      () => { const nodes = [...body(card(delegated()))]; focus(nodes[1].querySelector("button")); return alone(nodes); }],
  ];
  const kinds = [
    ["ub-15/effect", "Effect (a publish), Bruno: the exact content of the publish, the sentence that nothing is sent before the approval, the note for a rejection, Reject and “Approve this content”", () => drawer(effect())],
    ["ub-15/question", "Question, Clara: the question as the agent wrote it, Plain text, “Your answer” and “Send answer”", () => drawer(question())],
    ["ub-15/acceptance", "Acceptance, the reception: the request’s result, Reject and Accept", () => drawer(acceptance())],
    ["ub-15/your-document", "Your document, Clara: the request as text and the line that the page cannot deliver a document yet; no button", () => drawer(yourDocument())],
    ["ub-15/plan", "Plan, the reception: the tasks as a table (it scrolls sideways inside its box), “Before it starts” with a “Go ahead” check box per waiting task, the limits, “Plan as text”, the note, Reject and “Approve this plan”. The plan’s hash is bound to the card, never shown", () => drawer(plan())],
    ["ub-15/route", "Question for an unrecognised route, the reception: “Show the agent’s reply”, “Cancel the request” and “Choose a flow”", () => drawer(route(false))],
    ["ub-15/route-choose", "The same after “Choose a flow”: the Flow select (a closed native select; its options open as a floating list) and “Route with this flow”", () => drawer(route(true))],
    ["ub-15/review", "Review, Ada: the agent’s summary, Plain text, Returned (each with Open) and Kept, the ending, “Comment”, “Hand a file over” (the fourth drop zone, as UB-18d draws them), “Record a verdict”, then “Send back with a comment” and “Release (stays a draft)”", () => drawer(review())],
    ["ub-15/delivery", "Effect (a delivery), Bruno: the delivery document line by line, what the approval covers; nothing is marked downloadable before it", () => drawer(delivery())],
  ];
  const dropPart = (state) => alone([[...card(review(state)).el.querySelectorAll(".wb-blk-dcd-sec")].find((sec) => sec.querySelector(".wb-blk-dcd-drop"))]);
  const states = [
    ["ub-15/error-write", "Error, a write failed: the failure above the buttons, the typed answer kept, the button enabled again; the card is read again",
      () => drawer(question({ typed: { answer: "Use the table: it compares the plans at a glance." }, failure: { text: COPY.internal } }))],
    ["ub-15/error-elsewhere", "Error, resolved elsewhere: the service’s 409 sentence above the buttons; the next read shows the card resolved, with who resolved it",
      () => drawer(effect({ failure: { text: "pending decision 42 is approved, not open" } }))],
    ["ub-15/drop-over", "Hand a file over, a drop zone like the three of UB-18d (New source, Upload new version, the video recording): idle in the Review card; dragging over: the theme border and a soft theme fill, the text reads “Drop to add”", () => dropPart("over")],
    ["ub-15/drop-refused", "Hand a file over, refused (too large): the red border and the sentence under the box; nothing is kept and the card stays as it was", () => dropPart("refused")],
    ["ub-15/error-stale", "Error, the card no longer matches the decision (the hash bound to it, or its content, changed since it was drawn): refused before any request, nothing sent",
      () => drawer(effect({ failure: { text: COPY.outOfDate } }))],
    ["ub-15/error-config", "Error, the configuration is not accepted: the refusal and the accept command with Copy, above the buttons",
      () => drawer(effect({ failure: { text: COPY.notAccepted, command: "openhora accept-config --project northwind-site" } }))],
    ["ub-15/resolved", "Resolved: the card stays as its resolved line, the result as text, and “Next decision (1 left)” opens the next oldest decision of the project",
      () => drawer(effect({ resolved: { outcome: "approved", left: 1 } }))],
    ["ub-15/resolved-last", "Empty: the last decision is answered, so no “Next decision” button is drawn", () => drawer(question({ resolved: { outcome: "answered", left: 0 } }))],
    ["ub-15/resolved-colleague", "Resolved by a colleague: “answered by agent Ada”, never as your answer; its actions hold no reopen word, so no Reopen",
      () => drawer(question({ title: "Which font goes in the plan names?", age: "2 h", resolved: { outcome: "answered", by: { how: "agent", agent: ADA }, left: 0 } }))],
    ["ub-15/resolved-delegation", "Decided under a delegation: “decided by Bruno under delegation \"weekly posts\"” and Reopen, from the word reopen in its actions",
      () => drawer(delegated({ back: "the day's decisions" }))],
    ["ub-15/resolved-peers", "A review approved between agents: “reviewed by peers” and Reopen",
      () => drawer({ ...review(), title: "Review the plans table", age: "3 h", back: "the day's decisions", actions: ["reopen"], resolved: { outcome: "released", by: { how: "peers" }, left: 0 } })],
    ["ub-15/withheld", "Turned off for the page: the policy withholds approve, so no Approve button is drawn", () => drawer(effect({ withheld: ["approved"] }))],
    ["ub-15/lan", "LAN page: a delivery is never approved over the local network, so Approve is replaced by its sentence; Reject stays", () => drawer(delivery({ lan: true }))],
    ["ub-15/reopened", "Reopened: the agent’s resolution is kept; a new decision of the same kind waits for you and is counted",
      () => drawer(delegated({ resolved: { outcome: "answered", by: { how: "delegation", agent: BRUNO, delegation: "weekly posts" }, reopened: true, left: 1 } }))],
    ["ub-15/reopen-refused", "Reopen refused: the service’s sentence under Reopen (here a run of the task is in progress; the sentence is fictional data)",
      () => drawer(delegated({ failure: { text: "Task 31 is running: reopen this decision after the run ends." } }))],
    ["ub-15/long-title", "Long title: cut with an ellipsis, whole in its tooltip on hover and keyboard focus",
      () => drawer(effect({ title: "Post the pricing launch on Telegram with the three plans and a link to the comparison table" }), (made) => {
        made.measure((node) => node.classList.contains("wb-blk-dcd-title"));
        made.showTip("title", true);
        focus(made.el.querySelector(".wb-blk-dcd-title"));
      })],
    ["ub-15/markup-title", "A title that holds markup is shown as typed, as text", () => drawer(effect({ title: "<img src=x onerror=alert(1)>" }))],
    ["ub-15/long-exact", "Long exact content: the block grows with the text and never scrolls inside the card (the body scrolls inside)",
      () => drawer(effect({ effect: { variant: "publish", text: LONG_PUBLISH } }))],
    ["ub-15/hidden", "Characters nobody can see: each is marked where it stands, a run in one mark with its count, and a sentence above the content says how many; the text is unchanged and the approval is offered. The emoji stay quiet",
      () => drawer(effect({ effect: { variant: "publish", text: HIDDEN_PUBLISH } }))],
  ];
  const place = [
    ["ub-15/computer", "On a computer: Bruno’s card in the right drawer over the building, opened from his raised hand (or the amber count of his row); the world stays drawn beside it, the drawer stands 8 px left of the column at the right edge, which holds the agent rail at its top and the floating world group at its foot and does not move, and the address reads #/p/northwind-site/card/42; the left list stands at the left edge; the feed's closed line stands at the foot with its handle above it, and the group's bottom edge is level with the drawer's (the drawer, the list and the group stop above the handle, 730 px tall)", computer],
    ["ub-15/phone", "On the phone (390 by 760 px): the same card in the bottom sheet at full, which stops 8 px under the icon bar, the same content and buttons; the world under it is inert and paused and the toasts are hidden, and so are the world group and the agent row (the sheet at full); the icon bar and its inbox stay", () => phone(effect())],
    ["ub-15/phone-question", "On the phone: a question in the sheet at full, the answer field with keyboard focus; the controls keep the library’s height",
      () => phone(question({ typed: { answer: "Use the table" } }), (made) => focus(made.el.querySelector("textarea")))],
    ["ub-15/phone-resolved", "On the phone: resolved, the resolved line and “Next decision (1 left)”; the inbox counts one fewer", () => phone(effect({ resolved: { outcome: "approved", left: 1 } }))],
  ];
  for (const [state, caption, draw] of [...parts, ...kinds, ...states, ...place]) col.append(cell(state, caption, draw()));
}
