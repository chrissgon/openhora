"""Tests of the interface blocks' shared rules and the scale (UB-00): the namespace, the page tokens, the type roles, the focus ring, the
spinner and the loading line, the gallery page. Offline: Node for the modules, text for the stylesheets. The helpers at the top are shared with
test_interface_blocks_topbar.py and test_interface_blocks_inbox.py.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_blocks.py
"""
from __future__ import annotations

import importlib.util
import json
import re
import shutil
import subprocess
import sys
import types
from pathlib import Path

import pytest

import standin_tree as st
from interface_css import css_paths
from interface_kit import FAKE_DOM

INTERFACE = st.REPO / "interface"
BLOCKS = INTERFACE / "js" / "blocks"
CSS = INTERFACE / "css" / "blocks.css"
DEMO = INTERFACE / "demo"
NODE = shutil.which("node")
needs_node = pytest.mark.skipif(NODE is None, reason="node is not installed")

# the shared fake document, plus a style object that records the custom properties a block writes
BLOCKS_DOM = FAKE_DOM + r"""
const makeElement = document.createElement;
document.createElement = (tag) => { const n = makeElement(tag); n.style = { props: {}, setProperty(k, v) { this.props[k] = String(v); } }; return n; };
// The fake document has no focus semantics, so a node that a test must see kept counts its detachments in `dropped`: a real browser drops the focus of a node taken out of the page, or moved.
{
  const proto = FakeNode.prototype, remove = proto.remove, replaceChildren = proto.replaceChildren, append = proto.append;
  const drop = (n) => { n.dropped = (n.dropped || 0) + 1; };
  proto.remove = function () { if (this.parent) drop(this); remove.call(this); };
  proto.replaceChildren = function (...items) { this.children.forEach(drop); replaceChildren.apply(this, items); };
  proto.append = function (...items) { items.forEach((n) => { if (n && n.parent) drop(n); }); append.apply(this, items); };
  proto.insertBefore = function (node, ref) {
    if (node.parent) { node.parent.children = node.parent.children.filter((c) => c !== node); drop(node); }
    node.parent = this;
    const at = ref ? this.children.indexOf(ref) : -1;
    if (at < 0) this.children.push(node); else this.children.splice(at, 0, node);
  };
}
"""

# The states of the gallery, in block order (UB-00 to UB-22), each once per mode; each block extends the list.
EXPECTED_STATES = ["ub-00/type", "ub-00/colour", "ub-00/space", "ub-00/motion", "ub-00/focus"]
EXPECTED_STATES += [
    "ub-01/default", "ub-01/spend-open", "ub-01/one-project", "ub-01/long-name", "ub-01/nothing-waits", "ub-01/inbox-loading", "ub-01/inbox-one", "ub-01/inbox-open",
    "ub-01/spend-warn", "ub-01/spend-error", "ub-01/spend-unknown", "ub-01/spend-reserved", "ub-01/list-open", "ub-01/focus-swap", "ub-01/narrow",
    "ub-01/settings-default", "ub-01/settings-refused", "ub-01/settings-lan", "ub-01/settings-disabled",
    "ub-02/default", "ub-02/empty", "ub-02/loading", "ub-02/error",
    "ub-03/default", "ub-03/focus-zoom-in", "ub-03/no-layout-write", "ub-03/drawer-open", "ub-03/drawer-focus", "ub-03/drawer-edit-tip",
]
EXPECTED_STATES += [  # UB-04 left list
    "ub-04/rooms", "ub-04/places", "ub-04/no-match", "ub-04/long-name", "ub-04/focus-back", "ub-04/link-places", "ub-04/focus-tab", "ub-04/loading", "ub-04/focus-row",
    "ub-04/link-rooms", "ub-04/no-match-places", "ub-04/world-open", "ub-04/world-hidden",
    "ub-04/part-counters", "ub-04/part-toggles", "ub-04/part-area", "ub-04/part-row-waiting", "ub-04/part-row-idle", "ub-04/part-row-hover", "ub-04/part-row-gone",
    "ub-04/part-back", "ub-04/part-search", "ub-04/part-project", "ub-04/part-place", "ub-04/part-row-selected", "ub-04/part-status", "ub-04/part-tabs", "ub-04/part-handles",
]
EXPECTED_STATES += [   # UB-05 the feed (test_interface_blocks_feed.py holds its captions)
    "ub-05/open-feed", "ub-05/closed", "ub-05/hidden", "ub-05/no-match", "ub-05/loading", "ub-05/empty-day", "ub-05/filtered", "ub-05/older-day", "ub-05/not-accepted",
    "ub-05/read-failed", "ub-05/part-tabs", "ub-05/part-pill", "ub-05/part-tools", "ub-05/part-handles", "ub-05/part-line-doing", "ub-05/part-line-messages",
    "ub-05/part-name-link", "ub-05/part-avatar-mark", "ub-05/open-team", "ub-05/team-empty", "ub-05/team-erased", "ub-05/team-not-sent", "ub-05/team-too-long",
    "ub-05/team-refused", "ub-05/team-service-refused", "ub-05/team-queue-full", "ub-05/team-unmatched", "ub-05/team-composer-hidden",
]
EXPECTED_STATES += [
    "ub-06/one", "ub-06/three", "ub-06/more", "ub-06/drawer", "ub-06/motion", "ub-06/part-toast", "ub-06/part-more",
    "ub-06/terminal-accept", "ub-06/terminal-unreachable", "ub-06/terminal-stack", "ub-06/terminal-drawer", "ub-06/terminal-copied", "ub-06/part-terminal",
]
EXPECTED_STATES += [   # UB-07, the follow bar
    "ub-07/default", "ub-07/several", "ub-07/long", "ub-07/focus-room", "ub-07/focus-title",
    "ub-07/menu-open", "ub-07/menu-failed", "ub-07/menu-focus-step", "ub-07/menu-long-step", "ub-07/menu-empty",
    "ub-07/part-chip", "ub-07/part-chip-steps", "ub-07/part-room", "ub-07/part-more", "ub-07/part-menu",
]
# UB-08, the agent drawer (test_interface_blocks_agent_drawer.py)
EXPECTED_STATES += [
    "ub-08/now", "ub-08/profile", "ub-08/long", "ub-08/chat-empty", "ub-08/chat", "ub-08/focus-tab", "ub-08/focus-pause", "ub-08/profile-no-memory",
    "ub-08/settings", "ub-08/paused", "ub-08/waiting", "ub-08/loading", "ub-08/tabs-now", "ub-08/head-focus-pause", "ub-08/needs-none", "ub-08/needs-row",
    "ub-08/now-working", "ub-08/now-held", "ub-08/now-waiting-off", "ub-08/chat-none", "ub-08/composer-grown", "ub-08/composer-route", "ub-08/stats",
    "ub-08/mode-autonomous", "ub-08/mode-stopped", "ub-08/mode-ended-open", "ub-08/profile-proposal", "ub-08/dialog-erase-chat", "ub-08/tabs-settings",
    "ub-08/head-paused", "ub-08/head-reception", "ub-08/needs-two", "ub-08/run-row", "ub-08/chat-part", "ub-08/composer-focus-field", "ub-08/tasks",
    "ub-08/task-rows", "ub-08/model-consent", "ub-08/profile-part", "ub-08/memory-filter", "ub-08/memory-edit", "ub-08/dialog-erase-memory", "ub-08/autonomy",
    "ub-08/command", "ub-08/tabs-focus", "ub-08/head", "ub-08/composer-empty", "ub-08/composer-max", "ub-08/composer-focus-send", "ub-08/lane-not-measured",
    "ub-08/lane-off", "ub-08/timeline", "ub-08/timeline-entry-long", "ub-08/model", "ub-08/model-auto", "ub-08/memory", "ub-08/memory-none",
    "ub-08/dialog-erase-all", "ub-08/autonomy-no-estimate", "ub-08/autonomy-auto", "ub-08/profile-save-refused", "ub-08/memory-edit-refused",
    "ub-08/proposal-refused", "ub-08/not-in-config",
]
EXPECTED_STATES += [   # UB-09 forms and dialogs (its own list: test_interface_blocks_forms_dialogs.py)
    "ub-09/token-field", "ub-09/check-radio", "ub-09/pairing-fields", "ub-09/date-search", "ub-09/textarea", "ub-09/select", "ub-09/entry-gate",
    "ub-09/copy-states", "ub-09/copy-wrap-fail", "ub-09/copy-list",
    "ub-09/dialog-open", "ub-09/dialog-closed", "ub-09/confirm-discard", "ub-09/erase-chat", "ub-09/erase-channel", "ub-09/erase-memory", "ub-09/erase-in-flight",
    "ub-09/erase-all", "ub-09/erase-failed", "ub-09/erase-chat-checked",
    "ub-09/pair-live", "ub-09/pair-off", "ub-09/consent-refused", "ub-09/pair-expired", "ub-09/pair-used", "ub-09/pair-cancelled", "ub-09/pair-full",
    "ub-09/consent", "ub-09/consent-auto", "ub-09/phone-sheet", "ub-09/phone-sheet-refused", "ub-09/phone-dialog",
    "ub-09/token-macos", "ub-09/token-macos-copied", "ub-09/token-other-systems", "ub-09/token-lan", "ub-09/token-steps",
]
EXPECTED_STATES += [f"ub-10/{s}" for s in (  # UB-10: board 10, then board 10b
    "costs", "cell-kinds", "loading", "empty", "refused-range", "read-failed", "no-first-load", "live-missing", "tip-hover", "tip-focus", "hover-focus",
    "pager-first", "pager-middle", "pager-last", "per-page-focus", "per-page-open", "pager-focus", "pager-busy",
    "tip-above-short", "tip-above-long", "tip-below-long", "tip-below-short", "tip-ground", "dates-default", "dates-range", "dates-focus", "dates-disabled", "dates-refused",
    "cal-start", "cal-one-row", "cal-rows", "cal-single", "cal-november", "cal-december", "cal-preset-hover", "phone-costs", "phone-holders", "phone-timeline",
    "skills", "senders", "proof-checks", "skills-empty", "interpreter-off", "skills-error", "holders", "phones-empty", "connections-error",
    "steps", "timeline-states", "markers", "waits-on", "entries", "line", "head-line", "body-lines")]
# UB-11 world pieces: its own list is test_interface_blocks_world_pieces.STATES
EXPECTED_STATES += [
    "ub-11/fig-working", "ub-11/fig-type-frames", "ub-11/fig-wait-stages", "ub-11/fig-failed", "ub-11/fig-walk-frames", "ub-11/fig-owl-wing", "ub-11/fig-waiting",
    "ub-11/fig-hand-frames", "ub-11/fig-queued", "ub-11/fig-idle-wander", "ub-11/fig-idle-seat", "ub-11/fig-off", "ub-11/fig-held", "ub-11/fig-not-accepted",
    "ub-11/fig-raised-over", "ub-11/fig-reception",
    "ub-11/label-working", "ub-11/label-reception", "ub-11/label-waiting", "ub-11/label-held", "ub-11/label-not-accepted", "ub-11/label-long",
    "ub-11/bubble-held", "ub-11/bubble-writing", "ub-11/bubble-command", "ub-11/bubble-no-target", "ub-11/bubble-reading", "ub-11/bubble-redacted",
    "ub-11/bubble-looking-up", "ub-11/bubble-reviewing", "ub-11/bubble-generic", "ub-11/bubble-asking",
    "ub-11/setting-all", "ub-11/setting-none", "ub-11/setting-important", "ub-11/figure-hover", "ub-11/figure-click", "ub-11/figure-focus",
    "ub-11/room-lit", "ub-11/tab-selected", "ub-11/room-empty", "ub-11/break-room", "ub-11/tab-hover", "ub-11/room-focus",
    "ub-11/tab-alone", "ub-11/tab-selected-alone", "ub-11/tab-long", "ub-11/tab-dot", "ub-11/tab-hover-alone", "ub-11/tab-reception", "ub-11/tab-empty",
    "ub-11/city-default", "ub-11/city-hover", "ub-11/city-focus", "ub-11/blabel-alone", "ub-11/blabel-selected", "ub-11/blabel-long",
    "ub-11/part-clara", "ub-11/part-ada", "ub-11/part-bruno", "ub-11/part-not-accepted", "ub-11/part-brackets", "ub-11/part-marker", "ub-11/part-empty-card",
    "ub-11/part-owl", "ub-11/part-twin-rows", "ub-11/part-twin-list",
    "ub-11/city-no-project", "ub-11/city-one-building", "ub-11/city-no-canvas", "ub-11/building-no-area-agent", "ub-11/building-not-accepted",
    "ub-11/office-no-canvas", "ub-11/more-than-24", "ub-11/reception-no-channel", "ub-11/archive-no-source",
]
EXPECTED_STATES += ["ub-12/play", "ub-12/pause", "ub-12/play-again", "ub-12/play-disabled", "ub-12/previous", "ub-12/next", "ub-12/next-disabled", "ub-12/day-today", "ub-12/day-yesterday", "ub-12/day-focus", "ub-12/speed-60", "ub-12/speed-180", "ub-12/speed-600", "ub-12/speed-focus", "ub-12/speed-disabled", "ub-12/back", "ub-12/tab-selected", "ub-12/tab-focus", "ub-12/head-live", "ub-12/head-replay", "ub-12/mini", "ub-12/mini-focus", "ub-12/progress", "ub-12/badge", "ub-12/tint", "ub-12/track-today", "ub-12/track-gap", "ub-12/track-rest", "ub-12/track-no-record", "ub-12/track-drag", "ub-12/track-loading", "ub-12/track-focus", "ub-12/open-playing", "ub-12/open-paused", "ub-12/open-drag", "ub-12/open-gap", "ub-12/open-no-record", "ub-12/open-end", "ub-12/open-loading", "ub-12/open-reduced", "ub-12/open-focus-tab", "ub-12/open-focus-day", "ub-12/open-focus-speed", "ub-12/open-focus-bar", "ub-12/phone-closed", "ub-12/phone-loading", "ub-12/phone-open", "ub-12/phone-closed-reduced", "ub-12/phone-gap", "ub-12/phone-closed-end", "ub-12/phone-reduced", "ub-12/closed-playing", "ub-12/closed-paused", "ub-12/closed-reduced", "ub-12/closed-end", "ub-12/task-hover", "ub-12/task-focus", "ub-12/task-clicked", "ub-12/task-gap", "ub-12/filter-tab", "ub-12/filter-closed", "ub-12/filter-open-5", "ub-12/filter-focus", "ub-12/filter-open-4", "ub-12/filter-row-focus"]   # UB-12
EXPECTED_STATES += [  # UB-13
    "ub-13/tour-button",
    "ub-13/picture",
    "ub-13/link",
    "ub-13/tabs",
    "ub-13/state-pill",
    "ub-13/command",
    "ub-13/head",
    "ub-13/first-run",
    "ub-13/required-done",
    "ub-13/skipped",
    "ub-13/phone-first-run",
    "ub-13/phone-required-done",
    "ub-13/bubble",
    "ub-13/bubble-last",
    "ub-13/spotlight",
    "ub-13/bubble-first",
    "ub-13/bubble-keyboard",
    "ub-13/bubble-above",
    "ub-13/bubble-left",
    "ub-13/step-1",
    "ub-13/step-2",
    "ub-13/step-3",
    "ub-13/step-4",
    "ub-13/step-5",
    "ub-13/guide-basics",
    "ub-13/part-to-do",
    "ub-13/part-not-available",
    "ub-13/part-no-text",
    "ub-13/part-done",
    "ub-13/lane-off",
    "ub-13/guide-connections",
    "ub-13/part-no-command",
    "ub-13/part-not-read",
    "ub-13/error",
    "ub-13/guide-work",
    "ub-13/lane-answering",
    "ub-13/lane-not-measured",
    "ub-13/loading",
    "ub-13/phone-step-2",
    "ub-13/phone-step-3",
    "ub-13/phone-step-4",
    "ub-13/phone-step-5",
    "ub-13/end-skipped",
    "ub-13/end-finished",
]
EXPECTED_STATES += ["ub-14/" + s for s in (  # UB-14 editor tools, in the order of its boards (test_interface_blocks_editor_tools.py holds their captions)
    "tab-focus", "bar-clean", "bar-saved", "entry", "bar-edited", "bar-saving", "head", "bar-undone", "save-focus",
    "search", "item-placing", "category", "item-wall", "search-none", "catalog", "item", "item-focus", "item-wide", "search-focus", "search-text", "category-focus",
    "item-tall", "item-missing", "catalog-filtered", "selected-none", "selected-functional", "placing-cut-off", "selected", "placing", "selected-rotated", "placing-taken",
    "room", "room-paint", "room-size-error", "world", "world-taken", "world-selected", "world-rotated", "world-painting", "world-valid", "world-cut-off", "world-moving",
    "world-removed", "notice-changed", "notice-config", "notice-base", "notice-check", "notice-unreadable", "mark-grid", "mark-refused", "dialog", "mark-brush",
    "mark-valid", "mark-selected", "in-place", "in-place-placing", "in-place-taken", "in-place-selected", "in-place-painting", "in-place-leave", "in-place-saving",
    "in-place-refused", "in-place-card", "phone")]
# UB-15, the decision card (its states are listed in test_interface_blocks_decision_card.py too)
EXPECTED_STATES += [
    "ub-15/head", "ub-15/head-back-agent", "ub-15/head-back-inbox", "ub-15/head-back-day", "ub-15/head-reception", "ub-15/head-long-project",
    "ub-15/exact", "ub-15/exact-focus", "ub-15/plain", "ub-15/note", "ub-15/answer-focus", "ub-15/actions-focus", "ub-15/in-flight", "ub-15/failure",
    "ub-15/withheld-part", "ub-15/resolved-part", "ub-15/resolved-delegation-part",
    "ub-15/effect", "ub-15/question", "ub-15/acceptance", "ub-15/your-document", "ub-15/plan", "ub-15/route", "ub-15/route-choose", "ub-15/review", "ub-15/delivery",
    "ub-15/error-write", "ub-15/error-elsewhere", "ub-15/drop-over", "ub-15/drop-refused", "ub-15/error-stale", "ub-15/error-config", "ub-15/resolved",
    "ub-15/resolved-last", "ub-15/resolved-colleague", "ub-15/resolved-delegation", "ub-15/resolved-peers", "ub-15/withheld", "ub-15/lan", "ub-15/reopened",
    "ub-15/reopen-refused", "ub-15/long-title", "ub-15/markup-title", "ub-15/long-exact", "ub-15/hidden",
    "ub-15/computer", "ub-15/phone", "ub-15/phone-question", "ub-15/phone-resolved",
]
EXPECTED_STATES += [  # UB-16 task detail and the day's decisions, drawn after UB-15
    *(f"ub-16/{s}" for s in ("head-feed", "head-back", "head-room", "head-long", "head-back-focus", "open-16", "run-done", "run-running", "run-cancelled", "read-failed", "run-failed", "run-failed-no-command", "copy-focus", "retry", "retry-sending", "retry-refused", "retry-withheld", "held", "failed", "held-drawer", "done", "cancelled", "withheld", "blocked", "after-retry", "running", "request", "request-chosen", "request-head-back", "steps", "steps-hover-focus", "links-focus", "in-place-computer", "in-place-phone", "day-lead", "day-section-head", "day-item-review", "day-item-delegated", "day-item-hover", "day-item-focus", "day-item-long", "card-reopen-refused", "day-past-ten", "card-head", "card-back-focus", "card-reopen-focus", "card-reopened", "card-reopen-withheld", "day-list", "day-loading", "day-empty", "day-error", "day-in-place-computer", "day-in-place-phone")),
]
EXPECTED_STATES += [  # UB-17 audit (test_interface_blocks_audit.py)
    "ub-17/chain-head", "ub-17/chain-back", "ub-17/chain-head-focus", "ub-17/chain-figures", "ub-17/msg-answered", "ub-17/msg-delivery",
    "ub-17/msg-delegated", "ub-17/msg-waiting", "ub-17/msg-external", "ub-17/msg-gone", "ub-17/msg-long", "ub-17/stop-lines",
    "ub-17/msg-focus", "ub-17/chain-default", "ub-17/chain-external-waiting", "ub-17/chain-stopped", "ub-17/chain-error", "ub-17/chain-phone",
    "ub-17/chain-phone-back", "ub-17/filter-buttons", "ub-17/filter-agent-open", "ub-17/filter-kind-open", "ub-17/show-older", "ub-17/filter-chain-open",
    "ub-17/filter-provenance-open", "ub-17/filter-resolution-open", "ub-17/filter-day-open", "ub-17/filter-level-focus", "ub-17/audit-loading", "ub-17/audit-empty",
    "ub-17/audit-error", "ub-17/delegation-copied", "ub-17/delegations", "ub-17/rows", "ub-17/row-tip", "ub-17/audit-default",
    "ub-17/audit-filtered", "ub-17/audit-phone", "ub-17/audit-phone-menu", "ub-17/audit-phone-loading",
]
# UB-18, the place panels: its states are listed in runtime/tests/test_interface_blocks_place_panels.py too, in the boards' order
EXPECTED_STATES += [
    "ub-18/head", "ub-18/head-back", "ub-18/long-title", "ub-18/focus-close", "ub-18/section", "ub-18/leaves", "ub-18/command", "ub-18/read-failed",
    "ub-18/withheld", "ub-18/phone-sheet", "ub-18/in-place-channel", "ub-18/in-place-archive", "ub-18/in-place-phone-half", "ub-18/in-place-phone-full",
    "ub-18/channel-running", "ub-18/channel-long-focus", "ub-18/channel-stopped", "ub-18/channel-paused", "ub-18/channel-not-started", "ub-18/channel-not-by-service",
    "ub-18/channel-empty", "ub-18/channel-error", "ub-18/channel-undelivered", "ub-18/channel-undelivered-older-service", "ub-18/archive-default", "ub-18/archive-empty", "ub-18/archive-no-new-source", "ub-18/archive-search",
    "ub-18/archive-no-match", "ub-18/archive-added", "ub-18/archive-more-than-24", "ub-18/archive-removed-open", "ub-18/archive-after-remove", "ub-18/archive-all-removed",
    "ub-18/new-source-where", "ub-18/new-source-files", "ub-18/new-source-one-file", "ub-18/new-source-refused", "ub-18/new-source-phone", "ub-18/drive-two",
    "ub-18/drive-one", "ub-18/drive-not-connected", "ub-18/drive-read-failed", "ub-18/drive-phone", "ub-18/onedrive-two", "ub-18/onedrive-not-connected",
    "ub-18/notion", "ub-18/notion-not-connected", "ub-18/new-source-already", "ub-18/board-default", "ub-18/board-focus", "ub-18/board-held", "ub-18/board-error",
    "ub-18/board-empty", "ub-18/board-reception", "ub-18/instructions", "ub-18/held-files", "ub-18/routines-empty", "ub-18/instructions-error", "ub-18/videos",
    "ub-18/routines-withheld", "ub-18/held-files-empty", "ub-18/videos-lan", "ub-18/routines-default", "ub-18/source-ok", "ub-18/source-edit", "ub-18/source-error",
    "ub-18/source-empty", "ub-18/source-changed", "ub-18/source-upload-open", "ub-18/source-upload-type", "ub-18/source-upload-refused", "ub-18/source-notion",
    "ub-18/source-stale", "ub-18/source-missing", "ub-18/source-version-gone", "ub-18/source-open-refused", "ub-18/source-withheld", "ub-18/drop-idle",
    "ub-18/drop-over", "ub-18/drop-chosen", "ub-18/drop-too-large", "ub-18/drop-type", "ub-18/drop-recording", "ub-18/drop-several", "ub-18/reminders-default",
    "ub-18/reminders-empty", "ub-18/reminders-refused", "ub-18/reminders-focus-forget", "ub-18/reminders-restore-error", "ub-18/reminders-withheld",
    "ub-18/reminders-after-save", "ub-18/reminders-not-sent", "ub-18/reminders-about-open", "ub-18/reminders-form",
]
# UB-19 (the phone shell) extends the list.
EXPECTED_STATES += [
    "ub-19/bar", "ub-19/bar-nothing-waits", "ub-19/bar-inbox-loading", "ub-19/bar-focus-list", "ub-19/bar-one-project", "ub-19/spend-warn",
    "ub-19/spend-ok", "ub-19/spend-limit", "ub-19/follow", "ub-19/toast", "ub-19/line", "ub-19/line-still", "ub-19/line-focus", "ub-19/zoom",
    "ub-19/narrow", "ub-19/collapsed", "ub-19/inbox-full", "ub-19/list", "ub-19/dragging", "ub-19/card-full", "ub-19/meters-half", "ub-19/feed-half",
    "ub-19/agent-half", "ub-19/city", "ub-19/projects", "ub-19/next", "ub-19/tracked", "ub-19/lan-card", "ub-19/inbox-empty", "ub-19/gate-ended",
    "ub-19/unreachable", "ub-19/keyboard", "ub-19/inbox-loading", "ub-19/not-accepted", "ub-19/replay", "ub-19/gate", "ub-19/landscape",
    "ub-19/inbox-hosted",
]
EXPECTED_STATES += [  # UB-20, the demo copy frame (runtime/tests/test_interface_blocks_demo_frame.py)
    "ub-20/ribbon", "ub-20/ribbon-reduced", "ub-20/ribbon-focus", "ub-20/phone-ribbon", "ub-20/phone-ribbon-reduced", "ub-20/phone-ribbon-focus",
    "ub-20/playing", "ub-20/taken-over", "ub-20/reduced", "ub-20/phone-playing", "ub-20/phone-taken-over", "ub-20/phone-reduced",
    "ub-20/error-write", "ub-20/error-long", "ub-20/error-write-computer", "ub-20/error-hash-computer", "ub-20/error-hash", "ub-20/error-write-phone", "ub-20/error-hash-phone",
]
EXPECTED_STATES += [  # UB-21 agent rail (runtime/tests/test_interface_blocks_agent_rail.py)
    "ub-21/default", "ub-21/not-accepted", "ub-21/states-not-read", "ub-21/max", "ub-21/max-live", "ub-21/phone-row", "ub-21/phone-row-max",
    "ub-21/avatar-default", "ub-21/avatar-working", "ub-21/avatar-hover", "ub-21/avatar-waiting", "ub-21/avatar-focus", "ub-21/avatar-held", "ub-21/avatar-selected",
    "ub-21/avatar-queued", "ub-21/avatar-selected-focus", "ub-21/avatar-idle", "ub-21/avatar-selected-hover", "ub-21/avatar-off", "ub-21/avatar-touch",
    "ub-21/avatar-not-accepted", "ub-21/avatar-not-read",
    "ub-21/card-ada", "ub-21/card-long", "ub-21/card-bruno", "ub-21/card-keyboard", "ub-21/card-flipped", "ub-21/card-idle", "ub-21/card-tab",
    "ub-21/place-default", "ub-21/place-hover", "ub-21/place-keyboard", "ub-21/place-drawer", "ub-21/place-many",
    "ub-21/phone-default", "ub-21/phone-many", "ub-21/phone-tap", "ub-21/phone-full", "ub-21/phone-list",
]
EXPECTED_STATES += ["ub-22/christmas", "ub-23/halloween", "ub-24/carnival", "ub-25/festa-junina", "ub-26/spring", "ub-27/summer", "ub-28/autumn", "ub-29/winter",
                    "ub-30/outdoor-pieces", "ub-31/outdoor-building"]   # UB-22: the world's dress, one state for each board
EXPECTED_STATES += [  # UB-32 the city world's art (CITY-WORLD CW2a)
    "ub-32/facade-side-by-side", "ub-32/facade-3-columns", "ub-32/facade-5-columns", "ub-32/facade-8-and-13", "ub-32/facade-mips-day", "ub-32/facade-mips-night", "ub-32/facade-styles", "ub-32/facade-top", "ub-32/facade-kinds", "ub-32/decor-sizes", "ub-32/piece-sources", "ub-32/no-overlap", "ub-32/plaza-and-fountain", "ub-32/ground-tile", "ub-32/park-templates", "ub-32/gardens-square", "ub-32/ponds", "ub-32/patio", "ub-32/mip-chain", "ub-32/dress-pieces", "ub-32/dress-facades",
]


def run_node(tmp_path: Path, body: str, dom: str = BLOCKS_DOM) -> dict:
    """Run `body` (an ES module that prints one JSON line) with Node and return what it printed. @JS@ is interface/js, @FAKE@ the fake document."""
    script = tmp_path / "check.mjs"
    (tmp_path / "fake-dom.mjs").write_text(dom, encoding="utf-8")
    script.write_text(body.replace("@JS@", (INTERFACE / "js").as_uri()).replace("@FAKE@", (tmp_path / "fake-dom.mjs").as_uri()), encoding="utf-8")
    done = subprocess.run([NODE, str(script)], capture_output=True, text=True, timeout=90)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout.strip().splitlines()[-1])


def rule(selector: str, css: str | None = None) -> dict:
    """The declarations of the one-line rule whose selector is exactly `selector`, as {property: value}."""
    text = css if css is not None else CSS.read_text(encoding="utf-8")
    found = re.findall(r"(?m)^" + re.escape(selector) + r" \{ (.*) \}$", text)
    assert len(found) == 1, f"exactly one one-line rule for {selector!r}, found {len(found)}"
    return {k.strip(): v.strip() for k, v in (d.split(":", 1) for d in found[0].split(";") if d.strip())}


def declarations(text: str) -> dict:
    """`a: b; c: d;` as {a: b, c: d}."""
    return {k.strip(): v.strip() for k, v in (d.split(":", 1) for d in text.split(";") if d.strip())}


def strip_comments(css: str) -> str:
    return re.sub(r"/\*.*?\*/", "", css, flags=re.S)


# --- the namespace and the tokens ------------------------------------------------------------------------------------------------


def test_the_blocks_stylesheet_is_linked_last_before_the_screens():
    assert [p.name for p in css_paths()][-2:] == ["blocks.css", "screens.css"]
    html = (INTERFACE / "index.html").read_text(encoding="utf-8")
    assert html.index('href="./css/longform.css"') < html.index('href="./css/blocks.css"') < html.index('href="./css/screens.css"')


def test_every_selector_of_the_blocks_stylesheet_is_in_the_namespace():
    css = strip_comments(CSS.read_text(encoding="utf-8"))
    keyframes = re.findall(r"@keyframes ([\w-]+)", css)
    assert keyframes and all(name.startswith("wb-blk-") for name in keyframes)
    css = re.sub(r"@keyframes [\w-]+ \{ to \{[^}]*\} \}", "", css)
    selectors = []
    for line in css.splitlines():
        line = line.strip()
        if not line:
            continue
        line = re.sub(r"^@media[^{]*\{\s*", "", line)
        line = re.sub(r"^@container[^{]*\{\s*", "", line)   # UB-05: the feed column's container query, one rule per line like @media
        selector = line.split(" {", 1)[0]
        selectors.extend(part.strip() for part in selector.split(","))
    assert selectors
    for selector in selectors:
        assert ".wb-blk" in selector, f"{selector!r} is not in the wb-blk namespace"


def test_no_other_file_names_a_block_class():
    for path in (INTERFACE / "css").glob("*.css"):
        if path.name != "blocks.css":
            text = path.read_text(encoding="utf-8")
            if path.name == "screens.css":   # the screens' frame sets the custom properties a block reads for its placing (--wb-blk-rail-top...), and no class
                text = re.sub(r"--wb-blk-[a-z-]+", "", text)
            assert "wb-blk" not in text, path.name
    for path in (INTERFACE / "js").rglob("*.js"):
        if BLOCKS not in path.parents:
            assert "wb-blk" not in path.read_text(encoding="utf-8"), str(path)


CLOSED = {
    "--wb-link": 'light-dark(#1A56C4, #A8C7FA)',
    "--wb-kind-doing": 'light-dark(#0092CD, #07B6F0)',
    "--wb-select": "#1D3FA0",
    "--wb-select-halo": "#FFFFFF",
}


def test_the_page_tokens_hold_no_hex_but_the_closed_list():
    found = []
    for name in ("base.css", "blocks.css"):
        for line in (INTERFACE / "css" / name).read_text(encoding="utf-8").splitlines():
            if re.search(r"--wb-[a-z-]+:[^;]*#[0-9A-Fa-f]{3,8}", line):
                assert "openhora only" in line, line
                found.append(re.match(r"\s*(--wb-[a-z-]+): ([^;]*);", line).groups())
    assert dict(found) == CLOSED and len(found) == 4


def test_the_tokens_the_blocks_need_are_on_root_and_ink_success_is_not():
    base = (INTERFACE / "css" / "base.css").read_text(encoding="utf-8")
    root = re.search(r"^:root \{\n(.*?)^\}", base, re.S | re.M).group(1)
    lines = [
        '--wb-font-title: "Pixelify Sans", var(--wb-font-system);',
        "--wb-list-w: 300px;",
        "--wb-link: light-dark(#1A56C4, #A8C7FA);",
        "--wb-kind-doing: light-dark(#0092CD, #07B6F0);",
    ]
    stripped = [re.sub(r"\s*/\*.*", "", ln).strip() for ln in root.splitlines()]
    for line in lines:
        assert line in stripped, line
    assert not any("--wb-ink-success:" in p.read_text(encoding="utf-8") for p in (INTERFACE / "css").glob("*.css"))


TYPE_RULES = {
    ".wb-blk": "font-family: var(--wb-font-system); font-size: 14px; line-height: 1.5; color: var(--pui-text); --pui-font-size: 0.875rem;",
    ".wb-blk-t-title": "font-family: var(--wb-font-title); font-size: 16px; line-height: 1.5; font-weight: 600; margin: 0;",
    ".wb-blk-t-wordmark": "font-family: var(--wb-font-brand); font-size: 1.25rem; line-height: 1.25; font-weight: 500; letter-spacing: -0.02em;",
    ".wb-blk-t-section": "font-size: 15px; line-height: 1.5; font-weight: 600;",
    ".wb-blk-t-fig": "font-size: 17px; line-height: 1.15; font-weight: 600; font-variant-numeric: tabular-nums;",
    ".wb-blk-t-name": "font-size: 13px; line-height: 1.5; font-weight: 600;",
    ".wb-blk-t-small": "font-size: 12px; line-height: 1.5; font-weight: 400;",
    ".wb-blk-t-micro": "font-size: 11px; line-height: 1.3; font-weight: 400;",
    ".wb-blk-t-code": "font-family: var(--wb-font-mono); font-size: 12px; line-height: 1.5; font-weight: 400;",
    ".wb-blk-t-reading": "font-size: 13px; line-height: 1.5; font-weight: 400;",
    ".wb-blk-t-world-label": "font-size: 12px; line-height: 1.2; font-weight: 400;",
    ".wb-blk-t-world-title": "font-family: var(--wb-font-title); font-size: 12px; line-height: 1.2; font-weight: 600;",
    ".wb-blk-t-muted": "color: var(--pui-text-muted);",
}


def test_the_type_roles_are_the_scales():
    assert len(TYPE_RULES) == 13
    for selector, text in TYPE_RULES.items():
        assert rule(selector) == declarations(text), selector


def test_the_focus_ring_of_a_block_is_the_theme_ring():
    assert rule(".wb-blk :focus-visible, .wb-blk:focus-visible") == {"outline": "2px solid var(--pui-theme)", "outline-offset": "2px"}
    assert rule(".wb-blk .wb-blk-inset-focus:focus-visible") == {"outline-offset": "-2px"}


def test_the_panel_and_the_loading_line_rules():
    assert rule(".wb-blk-panel") == declarations("background: var(--wb-raised); border: 1px solid var(--pui-border); border-radius: var(--pui-radius); box-shadow: var(--wb-elev);")
    assert rule(".wb-blk-loading") == declarations("display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 12px; padding: 48px 12px; text-align: center; color: var(--pui-text-muted); font-size: 14px; line-height: 1.5; visibility: hidden; animation: wb-blk-late 0s 300ms forwards !important;")
    # the line waits 300 ms before it shows or is told, so that a quick read shows none; with reduced motion too
    css = CSS.read_text(encoding="utf-8")
    assert "@keyframes wb-blk-late { to { visibility: visible; } }" in css


def test_the_spinner_turns_in_0_9_s_and_stands_still_under_reduced_motion():
    assert rule(".wb-blk-spin") == declarations("display: inline-block; box-sizing: border-box; width: 16px; height: 16px; flex: none; border-radius: 9999px; border: 2px solid color-mix(in oklab, var(--pui-theme) 25%, transparent); border-top-color: var(--pui-theme); animation: wb-blk-spin 0.9s linear infinite;")
    assert rule(".wb-blk-spin-12") == {"width": "12px", "height": "12px"}
    assert rule(".wb-blk-spin.is-static") == {"animation": "none"}
    css = CSS.read_text(encoding="utf-8")
    assert "@keyframes wb-blk-spin { to { transform: rotate(360deg); } }" in css
    assert "@media (prefers-reduced-motion: reduce) { .wb-blk-spin { animation: none; } }" in css
    base = (INTERFACE / "css" / "base.css").read_text(encoding="utf-8")
    assert re.search(r"prefers-reduced-motion: reduce\) \{.*?animation: none !important;", base, re.S)


@needs_node
def test_the_spinner_and_the_loading_line(tmp_path):
    out = run_node(tmp_path, r"""
import "@FAKE@";
import { spinner, loadingLine } from "@JS@/blocks/spinner.js";
const d = (n) => ({ tag: n.tagName, cls: n.attrs.class, hidden: n.attrs["aria-hidden"], role: n.attrs.role });
let threw = false;
try { spinner(13); } catch (e) { threw = e.message; }
const line = loadingLine("Loading the projects...");
console.log(JSON.stringify({ a: d(spinner()), b: d(spinner(12)), threw, line: d(line), kids: line.children.map((c) => [c.tagName, c.attrs.class || "", c.textContent]) }));
""")
    assert out["a"] == {"tag": "SPAN", "cls": "wb-blk-spin", "hidden": "true"}
    assert out["b"]["cls"] == "wb-blk-spin wb-blk-spin-12"
    assert out["threw"] == "a spinner is 16 or 12 px"
    assert out["line"]["tag"] == "DIV" and out["line"]["cls"] == "wb-blk-loading" and out["line"]["role"] == "status"
    assert out["kids"] == [["SPAN", "wb-blk-spin", ""], ["SPAN", "", "Loading the projects..."]]


# ../office/carried.js: the owl's and the envelope's pixels (WP-6), pure: it imports only the art buffer and the canvas modules.
# ../office/overlay.js: the heads' placement and the emoji of a line (WP-CHAT, ported from Habblaud), pure: no DOM, no timer, no clock of its own.
# ../office/lighting.js and ../office/art/window-view.js: the light map's data and the window's sky (WP-9), pure: world-light.js paints what they give.
ALLOWED_IMPORTS = {"../dom.js", "../format.js", "../frame/icons.js", "../frame/arrows.js", "../office/art/character/render.js", "../office/art/core/color.js",
                   "../office/carried.js", "../office/overlay.js", "../office/lighting.js", "../office/art/window-view.js"}
FORBIDDEN_WORDS = ("fetch(", "XMLHttpRequest", "api.js", "transport.js", "token.js", "localStorage", "sessionStorage", "document.cookie")


def test_a_block_imports_nothing_that_reaches_the_service():
    files = sorted(BLOCKS.glob("*.js"))
    assert files
    for path in files:
        text = path.read_text(encoding="utf-8")
        for target in re.findall(r"""from\s+["']([^"']+)["']""", text):
            assert target in ALLOWED_IMPORTS or re.fullmatch(r"\./[a-z-]+\.js", target), f"{path.name} imports {target}"
        for word in FORBIDDEN_WORDS:
            assert word not in text, f"{path.name} holds {word}"


def test_every_block_module_is_type_checked():
    for path in sorted(BLOCKS.glob("*.js")):
        assert path.read_text(encoding="utf-8").startswith("// @ts-check"), path.name
    config = json.loads((st.REPO / "scripts" / "typecheck" / "tsconfig.json").read_text(encoding="utf-8"))
    assert "../../interface/js/blocks/**/*.js" in config["include"]


# --- the gallery ---------------------------------------------------------------------------------------------------------------


def test_the_gallery_page_obeys_the_policy_and_loads_only_its_files():
    html = (DEMO / "gallery.html").read_text(encoding="utf-8")
    assert """<meta http-equiv="Content-Security-Policy" content="default-src 'self'; img-src 'self' blob:">""" in html
    assert html.index("Content-Security-Policy") > html.index("<meta charset")
    assert re.findall(r'<link rel="stylesheet" href="([^"]+)"', html) == ["../vendor/perfectui/perfectui.css", "../css/base.css", "../css/blocks.css", "./gallery.css"]
    assert html.count("<script") == 1 and '<script type="module" src="./gallery.js"></script>' in html
    assert "<style" not in html and "style=" not in html and not re.search(r" on[a-z]+=", html)
    assert "main.js" not in html and "boot.js" not in html


def load_script(name: str):
    spec = importlib.util.spec_from_file_location(f"{name}_under_blocks_test", st.REPO / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_the_gallery_is_served_by_the_demo_build_and_not_by_the_service(tmp_path):
    service = st.load("service")
    held = types.SimpleNamespace(interface_dir=str(INTERFACE))
    assert service._static(held, "GET", "/demo/gallery.html")[0] == 404
    out = tmp_path / "site"
    load_script("build_demo").build(out)
    for name in ("demo/gallery.html", "demo/gallery.js", "demo/gallery-data.js", "demo/gallery.css", "css/blocks.css"):
        assert (out / name).is_file(), name


#: the parts of the city's art (`CITY_WORLD_ART_PARTS`, each a function of its own) and the states each draws, in the gallery's order
ART_PARTS = {
    "facadeSideBySide": ["facade-side-by-side"], "facadeOptions": ["facade-3-columns", "facade-5-columns", "facade-8-and-13"], "facadeMips": ["facade-mips-day", "facade-mips-night"],
    "facadeStyles": ["facade-styles"], "facadeTop": ["facade-top"], "facadeKinds": ["facade-kinds"], "decorSizes": ["decor-sizes"], "pieceSources": ["piece-sources"],
    "noOverlap": ["no-overlap"], "plazaAndGround": ["plaza-and-fountain", "ground-tile"], "parkRow": ["park-templates"], "gardenRow": ["gardens-square"], "pondRow": ["ponds"],
    "patioRow": ["patio"], "chains": ["mip-chain"], "dresses": ["dress-pieces", "dress-facades"],
}
#: the city's art paints for most of a minute, so it is drawn in groups: the slow parts by themselves, then all the others
ART_GROUPS = [["parkRow"], ["noOverlap", "gardenRow"], [n for n in ART_PARTS if n not in ("parkRow", "noOverlap", "gardenRow")]]

GALLERY = r"""
import "@FAKE@";
import { BLOCK_IDS, buildGallery } from "@DEMO@/gallery.js";
import { CITY_WORLD_ART_PARTS } from "@DEMO@/gallery-world_pieces.js";
const main = document.createElement("main");
buildGallery(main, BLOCK_IDS.filter((id) => id !== "ub-32"));
const states = (cls) => [...main.querySelectorAll(`.${cls} .wb-gal-cell`)].map((c) => c.attrs["data-state"]);
const labels = [...main.querySelectorAll(".wb-gal-col-label")].map((c) => c.textContent);
console.log(JSON.stringify({ dark: states("wb-gal-dark"), light: states("wb-gal-light"), labels, last: BLOCK_IDS[BLOCK_IDS.length - 1], parts: CITY_WORLD_ART_PARTS.map((f) => f.name) }));
"""


@needs_node
def test_the_gallery_draws_every_state_once_per_mode(tmp_path):
    """Every block but the city's art, which the test below draws in groups."""
    out = run_node(tmp_path, GALLERY.replace("@DEMO@", (INTERFACE / "demo").as_uri()))
    assert out["last"] == "ub-32" and out["parts"] == list(ART_PARTS), "the block left out here is the one drawn by its parts"
    rest = [s for s in EXPECTED_STATES if not s.startswith("ub-32/")]
    assert out["dark"] == rest and out["light"] == rest
    assert rest + [f"ub-32/{s}" for states in ART_PARTS.values() for s in states] == EXPECTED_STATES
    labels = out["labels"]
    assert labels[0::2] == ["Dark · the default"] * len(labels[0::2]) and labels[1::2] == ["Light"] * len(labels[1::2])


ART = r"""
import "@FAKE@";
import { CITY_WORLD_ART_PARTS } from "@DEMO@/gallery-world_pieces.js";
const mode = () => {
  const col = document.createElement("div");
  for (const part of CITY_WORLD_ART_PARTS.filter((f) => @NAMES@.includes(f.name))) part(col);
  return [...col.querySelectorAll(".wb-gal-cell")].map((c) => c.attrs["data-state"]);
};
console.log(JSON.stringify({ dark: mode(), light: mode() }));
"""


@needs_node
@pytest.mark.parametrize("names", ART_GROUPS, ids=["parks", "gardens", "rest"])
def test_the_gallery_draws_the_citys_art_once_per_mode(tmp_path, names):
    out = run_node(tmp_path, ART.replace("@DEMO@", (INTERFACE / "demo").as_uri()).replace("@NAMES@", json.dumps(names)))
    states = [f"ub-32/{s}" for n in names for s in ART_PARTS[n]]
    assert out["dark"] == states and out["light"] == states


ALLOWED_NAMES = {"Northwind", "Harbor", "Atlas", "Ada", "Bruno", "Clara", "Dana"}
COMMON = {"Post", "Which", "Review", "Move", "The", "Telegram", "Spend", "Pricing", "Loading", "Nothing", "Waiting", "Now", "Reception", "Exact", "Approve", "Reject",
          "Settings", "Dark", "Light", "System", "Colour", "Bubbles", "Day", "Sound", "Seasons", "Pair", "Top", "Spring", "Live", "Add", "Leave", "Close", "Open", "Done",
          "Pixelify", "Sans", "Space", "Grotesk", "Inter", "Mono"}  # the fonts of the type table are names too


def test_the_gallery_data_is_fictional():
    text = (DEMO / "gallery-data.js").read_text(encoding="utf-8")
    assert "https://" not in text and "http://" not in text and "@" not in text
    for domain in set(re.findall(r"\b(?:[a-z0-9-]+\.)+(?:com|org|net|io|dev|app|ai|co|example|test)\b", text)):
        assert domain == "northwind.example", domain
    strings = re.findall(r'"([^"\n]*)"', text)
    for value in strings:
        for word in re.findall(r"\b[A-Z][a-z]+\b", value):
            assert word in ALLOWED_NAMES | COMMON or value.split()[0] == word, f"{word!r} in {value!r} is not a known fictional name"


# A browser's querySelectorAll returns a NodeList and .children an HTMLCollection: neither has find, map, filter, some, every or reduce
# (an HTMLCollection has no forEach either), while the fake DOM returns arrays, so a direct call passes the tests and throws in a browser.
LIST_CALL = r"\s*\.\s*(find|findIndex|findLast|map|filter|some|every|reduce|reduceRight|flatMap|includes|indexOf|slice|at|{extra})\s*\("
SELECTED = re.compile(r"querySelectorAll\((?:[^()]|\([^()]*\))*\)" + LIST_CALL.format(extra="__none__"))
CHILDREN = re.compile(r"\.children" + LIST_CALL.format(extra="forEach"))


def test_no_array_method_is_called_on_a_node_list():
    found = []
    for path in sorted([*(INTERFACE / "js").rglob("*.js"), *DEMO.rglob("*.js")]):
        text = path.read_text(encoding="utf-8")
        for rule in (SELECTED, CHILDREN):
            for match in rule.finditer(text):
                found.append(f"{path.relative_to(INTERFACE)}:{text.count(chr(10), 0, match.start()) + 1}: {match.group(0)}")
    assert not found, "spread the list or use Array.from before an array method:\n" + "\n".join(found)
