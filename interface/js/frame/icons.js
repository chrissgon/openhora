// Icons: a span drawn with a CSS mask from a file of interface/icons/ (css/base.css has one rule per name). Decorative: the
// control or text beside it carries the name.

import { h } from "../dom.js";

export const ICONS = Object.freeze([
  "activity", "arrow-left-right", "ban", "building-2", "check", "chevron-down", "chevron-left", "chevron-right", "chevron-up", "circle-alert", "circle-dollar-sign", "circle-help",
  "clock", "copy", "credit-card", "file-text", "folder-minus", "folder-plus", "inbox", "info", "key-round", "list", "log-out", "maximize", "message-square",
  "minus", "monitor", "moon", "pencil", "plus", "send", "server", "settings", "smartphone", "sun", "triangle-alert", "x", "zoom-in", "zoom-out",
  "archive", "bell", "layout-dashboard", "lock", "repeat", "sliders-horizontal", "video",   // UB-04 left list (its arrow-left, search and users are listed below)
  "circle-x",
  "book-open", "circle-pause", "layers",   // UB-08 (its arrow-right, circle, circle-check, circle-x, eye, pause, play, trash-2 and users are listed elsewhere)
  "circle-check", "eye", "message-circle", "search",
  "trash-2",   // UB-09 (its search is listed above)
  "calendar", "circle", "power",   // UB-10 (its circle-check, circle-x and search are listed above)
  "pause", "play", "radio", "skip-back", "skip-forward", "users",
  "arrow-left", "arrow-right", "rotate-ccw", "upload",
  "compass",   // UB-13 (its arrow-right is listed above)
  "grid-3x3", "redo-2", "rotate-cw", "undo-2",   // UB-14 (its arrow-left, search and trash-2 are listed above)
  "undo",   // UB-16 (its arrow-left and circle-x are listed above)
  "file", "octagon-square", "route",   // UB-17 (its arrow-left and play are listed above)
  "check-mark",   // the checked box's tick (pui-checkbox), the library's own mark moved to a file the page's policy allows
  "cloud", "external-link", "folder", "hard-drive", "mail", "notebook", "pin", "refresh-cw", "sparkles",   // UB-18 (its arrow-left, arrow-right, search, trash-2, upload, users and video are listed above)
]);

/** An icon of `name` at `size` pixels (12, 14, 16 or 18). */
export function icon(name, size = 16) {
  return h("span", { class: `wb-icon wb-icon-${name} wb-i${size}`, "aria-hidden": "true" });
}
