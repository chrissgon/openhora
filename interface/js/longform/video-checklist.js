// The recording checklist (package VQ-P10c), a part of the Videos section: the advice to read before recording a video, as a folded block above the upload. The service
// writes the sentences in the project's language (the operation `video-checklist`); this draws them as text. It is advice: nothing is checked or refused, and the block
// never stands in the way of the upload. The page stores nothing: whether the block is open is the section's decision (js/longform/lobby-videos.js), for as long as the page lives.
// No network, no storage and no policy here.

import { h } from "../dom.js";

/** Returns {el, draw(answer), open(value)}: `answer` is the service's {version, title, items, advice} or null (the block is hidden); `value` is whether the block is open. */
export function createChecklist() {
  const summary = h("summary", { class: "wb-summary" });
  const list = h("ol", { class: "wb-vd-checklist-items" });
  const advice = h("p", { class: "wb-steps-note" });
  const el = h("details", { class: "wb-disclosure wb-vd-checklist", hidden: true }, summary, list, advice);
  return {
    el,
    draw(answer) {
      const items = answer && Array.isArray(answer.items) ? answer.items.filter((item) => typeof item === "string") : [];
      if (!answer || typeof answer.title !== "string" || !items.length) {
        el.hidden = true;
        return;
      }
      summary.textContent = answer.title;
      list.replaceChildren(...items.map((item) => h("li", { text: item })));
      advice.textContent = typeof answer.advice === "string" ? answer.advice : "";
      el.dataset.version = String(answer.version);
      el.hidden = false;
    },
    open(value) {
      el.open = Boolean(value);
    },
  };
}
