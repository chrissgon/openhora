// The demo's start, loaded before js/app/main.js by the built copy of the page: a token held in memory (so the entry gate never shows), SCREEN-27's
// ribbon frame around the page (blocks/ribbon-frame.js: the strip "Demo · fictional data" at the very top, in the page's flow, and the page in the
// height it leaves), the autopilot and the bridge to the page that frames it. The visitor's own input (a press, the wheel, a key, a touch) stops the
// autopilot: from then on the page answers the visitor from the world as it stands.

import { setToken } from "../js/token.js";
import { createRibbon, createRibbonFrame } from "../js/blocks/ribbon-frame.js";
import { createBridge } from "./bridge.js";
import { createAutopilot, STEPS } from "./scenario.js";
import { world } from "../js/mocks/instance.js";

// The activity driver stays off in the demo until the maintainer decides (WP-12): the autopilot's story is the demo's motion.
world.setActivity(false);

// A string of the shape of the service's token (32 to 512 printable characters). It opens nothing: the demo has no service.
const DEMO_TOKEN = "demo-token-not-a-secret-fictional-0000";   // security-scan: allow secret-assignment -- a fictional string of the right shape; the demo has no service to open
const TAKE_OVER_EVENTS = ["pointerdown", "wheel", "keydown", "touchstart"];
// The ribbon's words, verbatim from the board (UB-20); the block names nothing of the demo, so they come from here.
export const RIBBON_WORDS = Object.freeze({ label: "This is a demo with fictional data", badge: "Demo · fictional data", next: "Next step", startOver: "Start over" });
// The page's phone layout (js/app/main.js PHONE_QUERY, D-13): the ribbon's badge takes the phone's size there.
const PHONE_QUERY = "(max-width: 899px)";
const media = (query) => (typeof window.matchMedia === "function" ? window.matchMedia(query) : null);
const reduced = Boolean(media("(prefers-reduced-motion: reduce)") && media("(prefers-reduced-motion: reduce)").matches);

setToken(DEMO_TOKEN);

function find(action) {
  const all = Array.from(document.querySelectorAll(action.selector));
  const shown = action.label ? all.filter((el) => (el.textContent || "").trim().startsWith(action.label)) : all;
  return shown.find((el) => !el.disabled && el.getClientRects().length) || null;
}

/** What a person does on the page, done through the page's own controls; false when the control is not there (the story then makes the change itself). */
function perform(action) {
  const el = find(action);
  if (!el) return false;
  if (action.do === "type") {
    const setter = Object.getOwnPropertyDescriptor(Object.getPrototypeOf(el), "value");
    if (setter && setter.set) setter.set.call(el, action.text);
    else el.value = action.text;
    el.dispatchEvent(new Event("input", { bubbles: true }));
  } else if (action.do === "submit") {
    if (typeof el.requestSubmit === "function") el.requestSubmit();
    else el.dispatchEvent(new Event("submit", { bubbles: true, cancelable: true }));
  } else if (action.do === "click") {
    el.click();
  } else {
    return false;
  }
  return true;
}

const autopilot = createAutopilot({
  world,
  setRoute: (hash) => { if (window.location.hash !== hash) window.location.hash = hash; },
  perform,
  schedule: (fn, ms) => window.setTimeout(fn, ms),
  cancel: (id) => window.clearTimeout(id),
  post: (message) => bridge.post(message),
  reduced,
});
const bridge = createBridge({ win: window, parent: window.parent, origin: window.location.origin, autopilot });

/** The ribbon frame around the page's own element: the strip first, so Tab reaches it before the top bar, then #app in the height it leaves. */
function frame() {
  const ribbon = createRibbon({ words: RIBBON_WORDS, onNextStep: () => { autopilot.play(); }, onStartOver: () => { autopilot.replay(); } });
  ribbon.set({ reduced });
  const phone = media(PHONE_QUERY);
  const app = document.getElementById("app");
  if (!app) return null;
  const framed = createRibbonFrame({ ribbon: ribbon.el, page: app, phone: Boolean(phone && phone.matches) });
  if (phone && typeof phone.addEventListener === "function") phone.addEventListener("change", () => { framed.el.classList.toggle("is-phone", Boolean(phone.matches)); });
  document.body.prepend(framed.el);
  return framed;
}

/** The page drew its base screen (the computer frame or the phone frame), not the entry gate. */
function drawn() {
  const app = document.getElementById("app");
  return Boolean(app && app.querySelector(".wb-scr-desk, .wb-scr-phone"));
}

function begin() {
  frame();
  for (const type of TAKE_OVER_EVENTS) {
    window.addEventListener(type, (event) => {
      if (!event.isTrusted) return;    // the autopilot's own clicks and keystrokes are not the visitor's
      if (autopilot.takeOver()) bridge.post({ type: "took-over", step: autopilot.index, id: STEPS[autopilot.index].id });
    }, { capture: true, passive: true });
  }
  const waiting = window.setInterval(() => {
    if (!drawn()) return;
    window.clearInterval(waiting);
    bridge.post({ type: "ready", steps: STEPS.length });
    if (!reduced && !bridge.heard && autopilot.status === "idle") autopilot.play();
  }, 100);
}

if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", begin);
else begin();
