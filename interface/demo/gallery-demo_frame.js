// The gallery's section of the demo copy frame (UB-20): the ribbon alone, the autopilot's states in place on a computer and on the phone, and the two
// errors. The screens inside the frame are other blocks' boards; here they are ground stand-ins with a label, never redrawn. Fictional data only.

import { h } from "../js/dom.js";
import { icon } from "../js/frame/icons.js";
import { createRibbon, createRibbonFrame, failureNote } from "../js/blocks/ribbon-frame.js";

// The ribbon's words, verbatim from the board, handed to the block (no module under js/ names the demo).
export const RIBBON_WORDS = { label: "This is a demo with fictional data", badge: "Demo · fictional data", next: "Next step", startOver: "Start over" };

// The words of the stand-ins: the demo's 409 sentences (js/mocks/util.js notInDemo, as js/mocks/world.js words them), the card's own refusal sentence and the
// card's parts around the note (UB-15's words, unchanged).
export const DEMO_FRAME_DATA = {
  notInDemo: "Handing a file to a task is not part of the demo: nothing runs here, and nothing leaves this page.",
  longest: "Going ahead on a task that waits for another request is not part of the demo: nothing runs here, and nothing leaves this page.",
  outOfDate: "This card is out of date. Nothing was sent; it was loaded again.",
  handOver: "Hand a file over",
  choose: "Choose a file",
  hint: "To task #31. At most 26.2 MB.",
  reject: "Reject",
  approve: "Approve this content",
  building: "The building of Northwind site (UB-15), unchanged",
  phoneShell: "The phone shell of UB-19, unchanged: the sheet collapsed, the world filling the rest",
  iconBar: "Icon bar (UB-19)",
  brunoCard: "Bruno's card (UB-15), in the right drawer",
  adaCard: "Ada's review card (UB-15), in the right drawer",
  brunoSheet: "Bruno's card (UB-15), in the sheet at full",
  adaSheet: "Ada's review card (UB-15), in the sheet at full, shown at its end",
};

// The board's captions, verbatim, by state.
export const DEMO_FRAME_CAPTIONS = {
  "ub-20/ribbon": "On a computer, while the autopilot plays and after the visitor took over: the badge “Demo · fictional data” and Start over, centred on the strip. The page shows neither the step nor a timer (each step’s caption is a key the website shows beside the frame)",
  "ub-20/ribbon-reduced": "Under reduced motion: Next step stands between the badge and Start over; it plays the next step at once, as the website’s play does",
  "ub-20/ribbon-focus": "Keyboard focus on Start over: Tab reaches the strip first, before the top bar; Enter brings the fictional data back to their start and plays from step 1 (under reduced motion it shows step 1 and waits)",
  "ub-20/phone-ribbon": "On the phone (390 px): the same strip, the same parts, centred",
  "ub-20/phone-ribbon-reduced": "On the phone under reduced motion: the three parts fit on the one line",
  "ub-20/phone-ribbon-focus": "Keyboard focus on Next step: the library’s ring (2 px, offset 2 px), inside the strip",
  "ub-20/playing": "Playing, on a computer: step 1 of 9, the office overview, at #/p/northwind-site. The autopilot presses the page’s own buttons where a person would and moves on after each step’s time (nine steps within 60 seconds); nothing on the page marks that it plays. The agent rail stands in the column at the right edge and the full left list at the left edge, as UB-21 draws them, with the closed feed at the foot (flows SCREEN-27 holds the redesigned screens; the bottom feed is one of the floating panels at 900 px and more)",
  "ub-20/taken-over": "Taken over: the visitor pressed Bruno’s raised hand while the autopilot played, so it stopped where it was and told the website (took-over); the page answers from the fictional world as it stands, and Bruno’s card opens in the right drawer (UB-15’s card, unchanged). The ribbon does not change",
  "ub-20/reduced": "Reduced motion: the autopilot does not advance by itself. The page waits on the step it shows (here step 1, after one Next step); Next step shows the next step at once, and the website’s goto shows the step it names. After the last step, Next step starts again from step 1",
  "ub-20/phone-playing": "Playing, on the phone: the strip at the top and UB-19’s shell under it, its icon bar 8 px under the strip; the sheet collapsed, the world filling the rest, the agents’ row left of the zoom buttons",
  "ub-20/phone-taken-over": "Taken over on the phone: the visitor tapped Bruno’s raised hand; the autopilot stopped and his card opens in the sheet at full, 8 px under the icon bar (UB-15’s phone frame). The strip stays above the icon bar",
  "ub-20/phone-reduced": "Reduced motion on the phone: Next step between the badge and Start over; the page waits on the step it shows",
  "ub-20/error-write": "Error, a write the demo does not do: the service’s 409 sentence above the control that sent it, here Choose a file of Hand a file over; nothing is sent",
  "ub-20/error-long": "Long text: the longest of the demo’s sentences (going ahead on a task that waits) wraps whole in the note, never cut",
  "ub-20/error-write-computer": "On a computer: the visitor chose a file to hand over on Ada’s review card, in the right drawer; the demo answered 409 and the sentence stands above Choose a file. The body scrolls inside",
  "ub-20/error-hash-computer": "On a computer: Bruno’s effect card sent with a hash that is not the decision’s: refused, “This card no longer matches the decision.” above Reject and Approve, nothing sent; the card is read again and the count stays 4",
  "ub-20/error-hash": "Error, a hash that is not the decision’s: refused, with the card’s own sentence above its buttons; it names the card, never a hash",
  "ub-20/error-write-phone": "On the phone: Ada’s review card in the sheet at full, its body a live scroll shown at its end (scrolling up reaches the top of the card), the 409 sentence above Choose a file",
  "ub-20/error-hash-phone": "On the phone: Bruno’s card at full, the refusal above its buttons; the decision stays waiting",
};

const D = DEMO_FRAME_DATA;
const none = () => {};

function cell(state, ...content) {
  return h("figure", { class: "wb-gal-cell", "data-state": state }, h("div", { class: "wb-blk" }, ...content), h("figcaption", { text: DEMO_FRAME_CAPTIONS[state] }));
}

/** One ribbon; `focus` marks the button of that text with the still focus ring. */
function ribbon({ reduced = false, focus = null } = {}) {
  const strip = createRibbon({ words: RIBBON_WORDS, onNextStep: none, onStartOver: none });
  strip.set({ reduced });
  if (focus === "next") strip.next.classList.add("is-focus");
  if (focus === "startOver") strip.startOver.classList.add("is-focus");
  return strip.el;
}

/** The ribbon alone, at the width of its place, on a band of the page's ground. */
function alone(width, options) {
  return h("div", { class: `wb-gal-dm-alone ${width}` }, ribbon(options));
}

/** The hand-over section of the review card around the 409 note. */
function handOver(sentence) {
  return h("div", { class: "wb-gal-dm-sec" },
    h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: D.handOver }),
    failureNote(sentence),
    h("div", { class: "wb-gal-dm-row" }, h("button", { class: "pui-btn pui-outline pui-surface", type: "button" }, icon("file-text", 16), D.choose)),
    h("span", { class: "wb-blk-t-small wb-blk-t-muted", text: D.hint }));
}

/** The refusal of a hash that is not the decision's, above the effect card's buttons. */
function refusal() {
  return h("div", { class: "wb-gal-dm-sec" },
    failureNote(D.outOfDate),
    h("div", { class: "wb-blk-actions" },
      h("button", { class: "pui-btn pui-outline pui-surface", type: "button", text: D.reject }),
      h("button", { class: "pui-btn pui-solid pui-theme", type: "button", text: D.approve })));
}

/** A card body drawn alone, 380 px wide. */
function body(...content) {
  return h("div", { class: "wb-blk-panel wb-gal-dm-body" }, ...content);
}

/** The frame on a computer at 900 px: the strip, then the building's stand-in in the 640 px it leaves; `drawer` holds a card stand-in at the right. */
function computer({ reduced = false, drawer = null } = {}) {
  const page = h("div", { class: "wb-gal-dm-world" }, h("p", { class: "wb-gal-dm-label", text: D.building }), drawer);
  const frame = createRibbonFrame({ ribbon: ribbon({ reduced }), page });
  frame.el.classList.add("wb-gal-dm-comp");
  return frame.el;
}

/** The frame on the phone, 390 by 760 px: the strip, then the phone shell's stand-in with its icon bar 8 px under the strip; `sheet` at full. */
function phone({ reduced = false, sheet = null } = {}) {
  const page = h("div", { class: "wb-gal-dm-world" },
    h("div", { class: "wb-gal-dm-pbar", text: D.iconBar }),
    sheet || h("p", { class: "wb-gal-dm-label wb-gal-dm-under", text: D.phoneShell }));
  const frame = createRibbonFrame({ ribbon: ribbon({ reduced }), page, phone: true });
  frame.el.classList.add("wb-gal-dm-phone");
  return frame.el;
}

function drawer(label, ...content) {
  return h("div", { class: "wb-gal-dm-drawer" }, h("p", { class: "wb-gal-dm-label wb-gal-dm-static", text: label }), ...content);
}

/** The sheet at full: a live scroll that opens at its end (a reversed column holding one child). */
function sheet(label, ...content) {
  return h("div", { class: "wb-gal-dm-sheet" }, h("div", { class: "wb-gal-dm-end" }, h("div", { class: "wb-gal-dm-sec" }, h("p", { class: "wb-gal-dm-label wb-gal-dm-static", text: label }), ...content)));
}

function ub20(col) {
  col.append(
    cell("ub-20/ribbon", alone("wb-gal-dm-w900")),
    cell("ub-20/ribbon-reduced", alone("wb-gal-dm-w900", { reduced: true })),
    cell("ub-20/ribbon-focus", alone("wb-gal-dm-w900", { focus: "startOver" })),
    cell("ub-20/phone-ribbon", alone("wb-gal-dm-w390")),
    cell("ub-20/phone-ribbon-reduced", alone("wb-gal-dm-w390", { reduced: true })),
    cell("ub-20/phone-ribbon-focus", alone("wb-gal-dm-w390", { reduced: true, focus: "next" })),
    cell("ub-20/playing", computer()),
    cell("ub-20/taken-over", computer({ drawer: drawer(D.brunoCard) })),
    cell("ub-20/reduced", computer({ reduced: true })),
    cell("ub-20/phone-playing", phone()),
    cell("ub-20/phone-taken-over", phone({ sheet: sheet(D.brunoSheet) })),
    cell("ub-20/phone-reduced", phone({ reduced: true })),
    cell("ub-20/error-write", body(handOver(D.notInDemo))),
    cell("ub-20/error-long", body(failureNote(D.longest))),
    cell("ub-20/error-write-computer", computer({ drawer: drawer(D.adaCard, handOver(D.notInDemo)) })),
    cell("ub-20/error-hash-computer", computer({ drawer: drawer(D.brunoCard, refusal()) })),
    cell("ub-20/error-hash", body(refusal())),
    cell("ub-20/error-write-phone", phone({ sheet: sheet(D.adaSheet, handOver(D.notInDemo)) })),
    cell("ub-20/error-hash-phone", phone({ sheet: sheet(D.brunoSheet, refusal()) })),
  );
}

/** The gallery's entry of the block. */
export const UB20 = { id: "ub-20", title: "UB-20 · Demo copy frame", draw: ub20 };
