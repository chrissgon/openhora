// @ts-check
// The mount of SCREEN-9, the audit view of one chain (`#/p/<id>/chain/<n>`, FLOW-15), in the base's frame (its drawer on a computer, its sheet at full
// on a phone; D-2). The service has no read of a chain yet (G-33, G-34): the view draws its error state with the one sentence of a part whose read the
// service lacks and no command (`models/chain.js`, the plan's Q-1), and registers no read. When those reads land, their page switch gives this mount the
// read and `models/chain.js` the chain. It sends nothing. Close, Escape and the sheet put down close the view to its parent route.

import { createScreen } from "../../screens/chain_audit.js";
import { agentHash } from "../routes.js";
import { NOT_AVAILABLE, chainView } from "../models/chain.js";
import { keepEscape } from "./detail.js";

/** @typedef {import("./index.js").MountContext} MountContext */

/**
 * Word a block's error state as a part whose read the service lacks (the plan's Q-1): its note says NOT_AVAILABLE, and its Try again is taken away,
 * since reading again cannot help. The blocks draw that state with "The read failed." and Try again; nothing else of the view is touched.
 * @param {HTMLElement} root
 */
export function sayNotAvailable(root) {
  for (const failed of Array.from(root.querySelectorAll(".wb-blk-tfail"))) {
    for (const note of Array.from(failed.querySelectorAll(".wb-blk-note-text"))) note.textContent = NOT_AVAILABLE;
    for (const button of Array.from(failed.querySelectorAll("button"))) /** @type {HTMLElement} */ (button).hidden = true;
  }
}

/** @type {import("./index.js").Mount} */
export function mount(first) {
  /** @type {MountContext} */
  let ctx = first;
  let alive = true;
  /** @type {{ project: string, screen: ReturnType<typeof createScreen> } | null} */
  let built = null;

  /** Close the view to its parent route, once, while the route still names a chain. */
  function onClose() {
    if (!alive) return;
    if (ctx.route.name === "chain") ctx.close();
  }

  /** The screen of the route's project (its agents' links name the project). @param {string} project */
  function screenFor(project) {
    if (built && built.project === project) return built.screen;
    if (built) built.screen.set({ open: false, auditHref: "#" });
    built = null;
    if (!ctx.frame) return null;
    const screen = createScreen({
      frame: ctx.frame, agentLook: ctx.agentLook,
      handlers: { chain: { onClose, onBack: onClose, onRetry: () => {}, agentHref: (agent) => agentHash(project, agent), pathHref: () => "#" } },
    });
    keepEscape(screen.view.el);
    built = { project, screen };
    return screen;
  }

  function draw() {
    if (!alive) return;
    const { route } = ctx;
    if (route.name !== "chain" || !route.project || route.chain === null) return;
    const screen = screenFor(route.project);
    if (!screen) return;
    screen.set(chainView({ project: route.project, chain: route.chain }));
    sayNotAvailable(screen.view.el);
  }

  return {
    update(next) {
      ctx = next;
      draw();
    },
    dispose() {
      alive = false;
      if (built) built.screen.set({ open: false, auditHref: "#" });
      built = null;
    },
  };
}
