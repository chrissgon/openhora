"""Tests of the top bar block (UB-01): the spend figures, the spend button and popover, the project switcher, the inbox button, the settings
popover, the bar, its rules and its icons. Offline: Node and the shared fake document, and the stylesheet's text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_blocks_topbar.py
"""
from __future__ import annotations

import re

from test_interface_blocks import CSS, INTERFACE, declarations, needs_node, rule, run_node

# Every rule of the four tables of T-ub-1, in the order of the tables: (selector, declarations).
RULES = [
    ('.wb-blk-bar', 'position: relative; box-sizing: border-box; height: var(--wb-bar-h); display: flex; align-items: center; gap: 8px; padding: 0 10px; color: var(--pui-text);'),
    ('.wb-blk-bar .pui-btn', 'height: var(--wb-control-h); box-sizing: border-box;'),
    ('.wb-blk-wordmark', 'flex: none; padding: 0 4px;'),
    ('.wb-blk-grow', 'flex: 1 1 auto; min-width: 0;'),
    ('.wb-blk-icon-btn', 'width: var(--wb-control-h); height: var(--wb-control-h); box-sizing: border-box; padding: 0; justify-content: center;'),
    ('.wb-blk .wb-blk-icon-btn[aria-expanded="true"]', 'background-color: var(--wb-tint-selected);'),
    ('.wb-blk-switcher', 'position: relative; display: flex; min-width: 0;'),
    ('.wb-blk-name-btn', 'box-sizing: border-box; height: var(--wb-control-h); min-width: 0; max-width: 18rem; padding: 0 8px 0 12px;'),
    ('.wb-blk .wb-blk-name-btn[aria-expanded="true"]', 'background-color: var(--wb-tint-selected);'),
    ('.wb-blk-name-text', 'min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;'),
    ('.wb-blk-plist', 'position: absolute; top: calc(var(--wb-control-h) + (var(--wb-bar-h) - var(--wb-control-h)) / 2 + 4px); left: 0; z-index: 6; box-sizing: border-box; width: max-content; min-width: 220px; padding: 4px; display: flex; flex-direction: column; gap: 2px; font-size: 14px;'),
    ('.wb-blk-plist [role="listbox"]', 'display: flex; flex-direction: column; gap: 2px; outline: none;'),
    ('.wb-blk-opt', 'display: flex; align-items: center; gap: 8px; box-sizing: border-box; min-height: var(--wb-control-h); padding: 4px 8px; border-radius: var(--pui-radius); cursor: pointer;'),
    ('.wb-blk-opt:hover', 'background-color: var(--wb-sunken);'),
    ('.wb-blk-opt[aria-selected="true"]', 'background-color: var(--wb-sunken); font-weight: 600;'),
    ('.wb-blk-opt.is-active', 'outline: 2px solid var(--pui-theme); outline-offset: -2px;'),
    ('.wb-blk-opt-gap', 'display: inline-block; width: 12px; flex: none;'),
    ('.wb-blk-plist-foot', 'display: flex; flex-direction: column; gap: 2px; margin-top: 4px; padding-top: 4px; border-top: 1px solid var(--pui-border);'),  # decided by the maintainer on 2026-12-17: one full-width row for each action
    ('.wb-blk-foot-row', 'box-sizing: border-box; width: 100%; border: 0; background: transparent; color: var(--pui-text); font: inherit; text-align: left;'),
    ('.wb-blk-spend', 'position: relative; display: flex; flex: none;'),
    ('.wb-blk-spend-btn', 'position: relative; overflow: hidden; box-sizing: border-box; height: var(--wb-control-h); gap: 6px; padding: 0 8px 0 12px; border: 0; border-radius: var(--pui-radius); font-variant-numeric: tabular-nums;'),
    ('.wb-blk-spend-btn[aria-expanded="true"]', 'background-color: var(--wb-tint-selected);'),
    ('.wb-blk-spend-bar', 'position: absolute; left: 0; right: 0; bottom: 0; height: 3px; background-color: var(--pui-bg-emphasis);'),
    ('.wb-blk-spend-bar.is-unknown', 'box-sizing: border-box; background-color: transparent; border-top: 1px dashed var(--pui-muted);'),
    ('.wb-blk-fill', 'position: absolute; left: 0; top: 0; bottom: 0; width: var(--wb-share, 0%); border-radius: 9999px;'),
    ('.wb-blk-tone-ok', 'background-color: var(--pui-success);'),
    ('.wb-blk-tone-warn', 'background-color: var(--pui-warn);'),
    ('.wb-blk-tone-error', 'background-color: var(--pui-error);'),
    ('.wb-blk-tone-reserved', 'background-color: var(--wb-tint-reserved);'),
    ('.wb-blk-spend-pop', 'position: absolute; top: calc(var(--wb-control-h) + (var(--wb-bar-h) - var(--wb-control-h)) / 2 + 4px); left: 0; z-index: 6; box-sizing: border-box; width: 320px; padding: 12px; display: flex; flex-direction: column; gap: 10px; color: var(--pui-text);'),
    ('.wb-blk-pop-head', 'display: flex; align-items: baseline; gap: 8px;'),
    ('.wb-blk-meters', 'display: flex; flex-direction: column;'),
    ('.wb-blk-meter-row', 'display: flex; flex-direction: column; gap: 4px; padding: 6px 4px; border-top: 1px solid var(--pui-border); color: var(--pui-text); text-decoration: none;'),
    ('.wb-blk-meter-row:first-child', 'border-top: 0;'),
    ('.wb-blk-meter-row:hover', 'background-color: var(--wb-sunken);'),
    ('.wb-blk-meter-line', 'display: flex; justify-content: space-between; align-items: baseline; gap: 8px;'),
    ('.wb-blk-meter-row .wb-blk-t-name', 'min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;'),
    ('.wb-blk-meter-val', 'flex: none; white-space: nowrap; font-size: 13px; line-height: 1.5; font-weight: 600; font-variant-numeric: tabular-nums;'),
    ('.wb-blk-meter-track', 'position: relative; display: block; height: 4px; border-radius: 9999px; background-color: var(--pui-bg-emphasis); overflow: hidden;'),
    ('.wb-blk-meter-track.is-unknown', 'box-sizing: border-box; background-color: transparent; border: 1px dashed var(--pui-muted);'),
    ('.wb-blk-meter-sub', 'font-size: 12px; line-height: 1.5; color: var(--pui-text-muted); font-variant-numeric: tabular-nums;'),
    ('.wb-blk-meter-sub > span:first-child', 'display: inline-flex; align-items: center; gap: 4px; flex-wrap: wrap; min-width: 0;'),
    ('.wb-blk-meter-pct', 'flex: none; white-space: nowrap;'),
    ('.wb-blk-key', 'display: inline-block; width: 8px; height: 8px; border-radius: 2px; flex: none;'),
    ('.wb-blk-meter-err', 'color: var(--wb-ink-error);'),
    ('.wb-blk-live-row', 'display: flex; align-items: center; justify-content: space-between; gap: 10px; padding: 6px 4px 0; border-top: 1px solid var(--pui-border);'),
    ('.wb-blk-live', 'display: flex; flex-direction: column; justify-content: center; line-height: 1.3; white-space: nowrap; flex: none;'),
    ('.wb-blk-gauge', 'width: 24px; height: 4px; border-radius: 9999px; background: repeating-linear-gradient(-45deg, var(--pui-muted) 0 2px, transparent 2px 4px);'),
    ('.wb-blk-inbox', '--wb-blk-inb-bg: var(--wb-raised); position: relative; box-sizing: border-box; width: var(--wb-control-h); height: var(--wb-control-h); padding: 0; justify-content: center;'),
    ('.wb-blk-inbox[aria-expanded="true"]', '--wb-blk-inb-bg: var(--wb-tint-selected); background-color: var(--wb-tint-selected);'),
    ('.wb-blk-inbox-i', 'position: relative; display: inline-flex;'),
    ('.wb-blk-inbox-count', 'position: absolute; top: -8px; right: -10px; box-sizing: border-box; min-width: 16px; height: 16px; padding: 0 4px; border-radius: 8px; display: grid; place-items: center; font: 600 10px/16px var(--wb-font-system); color: var(--pui-bg); background-color: var(--pui-theme); font-variant-numeric: tabular-nums; box-shadow: 0 0 0 2px var(--wb-blk-inb-bg);'),
    ('.wb-blk-inbox-ring', 'position: absolute; top: -3px; right: -4px; width: 8px; height: 8px; border-radius: 50%; background-color: var(--pui-theme);'),
    ('.wb-blk-inbox-ring::before', 'content: ""; position: absolute; inset: -4px; border-radius: 9999px; border: 2px solid color-mix(in oklab, var(--pui-theme) 22%, transparent); border-top-color: var(--pui-theme); border-right-color: var(--pui-theme); animation: wb-blk-spin 0.9s linear infinite;'),
    ('.wb-blk-settings', 'position: absolute; top: calc(100% + 4px); right: 0; z-index: 6; box-sizing: border-box; width: 320px; padding: 12px; display: flex; flex-direction: column; gap: 12px; color: var(--pui-text);'),
    ('.wb-blk-fld', 'min-width: 0;'),
    ('.wb-blk-fld > span', 'line-height: 1.5;'),
    ('.wb-blk-seg', 'display: flex; width: 100%;'),
    ('.wb-blk-seg > .wb-blk-seg-b', 'flex: 1 1 0; min-width: 0; gap: 6px; padding-left: 8px; padding-right: 8px; justify-content: center;'),
    ('.wb-blk-sw', 'display: flex; flex-direction: row; align-items: center; justify-content: space-between; gap: 12px;'),
    ('.wb-blk-sw > label', 'flex: 1 1 auto; margin: 0;'),
    ('.wb-blk-sw > .pui-switch:hover', 'filter: brightness(0.9);'),
    ('.wb-blk-note', 'box-sizing: border-box; display: flex; align-items: flex-start; gap: 8px; padding: 8px 10px; border-radius: var(--pui-radius); font-size: 13px; line-height: 1.5; color: var(--pui-text);'),
    ('.wb-blk-note > .wb-icon', 'margin-top: 3px; color: var(--wb-ink-warn);'),
    ('.wb-blk-note.pui-error > .wb-icon', 'color: var(--wb-ink-error);'),
    ('.wb-blk-note-text', 'min-width: 0; overflow-wrap: anywhere;'),
    ('.wb-blk-link-row', 'box-sizing: border-box; display: flex; justify-content: flex-start; align-items: center; gap: 8px; width: 100%; padding: 0; min-width: 0; text-align: left; color: var(--wb-link); text-decoration: underline; text-decoration-thickness: 1px; text-underline-offset: 2px;'),
    ('.wb-blk-link-row:hover', 'text-decoration-thickness: 2px;'),
    ('.wb-blk-link-row > span', 'min-width: 0; white-space: normal; overflow-wrap: anywhere;'),
]


def test_the_bar_rules():
    css = CSS.read_text(encoding="utf-8")
    assert len({s for s, _ in RULES}) == len(RULES)
    for selector, text in RULES:
        assert rule(selector, css) == declarations(text), selector
    assert "@media (prefers-reduced-motion: reduce) { .wb-blk-inbox-ring::before { animation: none; } }" in css
    assert rule(".wb-blk-forget") == declarations("box-sizing: border-box; display: flex; justify-content: flex-start; align-items: center; gap: 8px; width: 100%; padding: 0; min-width: 0; text-align: left;")
    assert "/* --- UB-01 the top bar --- */" in css and css.index("UB-00 the scale") < css.index("UB-01 the top bar")


ICONS = {
    "circle-dollar-sign": '<circle cx="12" cy="12" r="10"/><path d="M16 8h-6a2 2 0 1 0 0 4h4a2 2 0 1 1 0 4H8"/><path d="M12 18V6"/></svg>',
    "circle-help": '<circle cx="12" cy="12" r="10"/><path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3"/><path d="M12 17h.01"/></svg>',
    "log-out": '<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><polyline points="16 17 21 12 16 7"/><line x1="21" x2="9" y1="12" y2="12"/></svg>',
    "smartphone": '<rect width="14" height="20" x="5" y="2" rx="2" ry="2"/><path d="M12 18h.01"/></svg>',
}
WRAPPER = '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'


def test_the_icons_and_no_data_url():
    for name, shape in ICONS.items():
        assert (INTERFACE / "icons" / f"{name}.svg").read_text(encoding="utf-8") == WRAPPER + shape + "\n", name
    settings = (INTERFACE / "icons" / "settings.svg").read_text(encoding="utf-8")
    assert settings.startswith(WRAPPER + '<path d="M12.22 2h-.44a2 2 0 0 0-2 2v.18') and settings.endswith('<circle cx="12" cy="12" r="3"/></svg>\n')
    listed = (INTERFACE / "js" / "frame" / "icons.js").read_text(encoding="utf-8")
    assert "plus" in listed
    for name in (*ICONS, "settings"):
        assert f'"{name}"' in listed
    assert "url(" not in CSS.read_text(encoding="utf-8")


# --- the spend figures ---------------------------------------------------------------------------------------------------------

MODEL = r"""
import { meterOf, spendOf, liveOf } from "@JS@/blocks/spend-model.js";
const c = (name, unit, usdRecorded, usdReserved, runs, limit) => ({ name, unit, usdRecorded, usdReserved, runs, limit });
const pick = (m) => ({ tone: m.tone, pct: m.pct, recordedPct: m.recordedPct, reservedPct: m.reservedPct, value: m.value, sub: m.sub, subError: m.subError, label: m.label });
const main = (rec, lim, res = 0) => c("main-key", "usd", rec, res, 0, lim);
const team = (extra) => ({ ...c("team-plan", "runs", 0.54, 0, 5, 12), ...extra });
const s = (list) => { const r = spendOf(list); return { total: r.total, tone: r.tone, icon: r.icon, label: r.label }; };
console.log(JSON.stringify({
  m: [pick(meterOf(main(1.87, 4))), pick(meterOf(team({}))), pick(meterOf(main(3.40, 4))), pick(meterOf(main(4.00, 4))),
      pick(meterOf(team({ usdRecorded: 0.12, runs: 0, limit: 0 }))), pick(meterOf(team({ usdRecorded: 2.41, limit: null }))), pick(meterOf(main(2.37, 4, 0.50)))],
  s: [s([main(1.87, 4), team({})]), s([main(3.40, 4), team({ usdRecorded: 0.22 })]), s([main(4.00, 4), team({ usdRecorded: 0.12, runs: 0, limit: 0 })]),
      s([team({ usdRecorded: 2.41, limit: null })])],
  day: [null, { read: false }, { usdRecorded: 0, runs: 0, read: true }, { usdRecorded: 1.42, runs: 3, read: true }, { usdRecorded: 1.42, runs: 3, read: true, every: true },
    { usdRecorded: 1.42, runs: 3, read: true, unpriced: true }, { usdRecorded: 0, runs: 10, read: true, unpriced: true }, { usdRecorded: 0, runs: 1, read: true }]
    .map((d) => { const r = spendOf([], d); return [r.total, r.words, r.label, r.line, r.tone, r.icon, r.worst]; }),
  worstNull: spendOf([]).worst,
  live: [liveOf({ usdPerMin: 0.04, tokPerMin: 18000 }, 2), liveOf({ usdPerMin: 0.04, tokPerMin: 18000 }, 1), liveOf({ usdPerMin: 0.04, tokPerMin: 18000 }, 0), liveOf({ usdPerMin: 0.04, tokPerMin: 900 }, 0), liveOf(null, 2)],
}));
"""


@needs_node
def test_the_spend_figures(tmp_path):
    out = run_node(tmp_path, MODEL)
    m = out["m"]
    assert m[0] == {"tone": "ok", "pct": 47, "recordedPct": 47, "reservedPct": None, "value": "$1.87 of $4.00", "sub": "$1.87 recorded", "subError": "", "label": "main-key, $1.87 of $4.00 today, 47%"}
    assert (m[1]["tone"], m[1]["pct"], m[1]["value"], m[1]["sub"], m[1]["label"]) == ("ok", 42, "5 of 12 runs", "", "team-plan, 5 of 12 runs today, 42%")
    assert (m[2]["tone"], m[2]["pct"], m[2]["label"]) == ("warn", 85, "main-key, $3.40 of $4.00 today, 85%")
    assert (m[3]["tone"], m[3]["pct"], m[3]["label"]) == ("error", 100, "main-key, $4.00 of $4.00 today, limit reached")
    assert (m[4]["tone"], m[4]["pct"], m[4]["recordedPct"], m[4]["value"], m[4]["subError"], m[4]["sub"], m[4]["label"]) == (
        "error", 100, 100, "0 of 0 runs", "cap 0: nothing starts on this billing", "", "team-plan, 0 of 0 runs today, cap 0")
    assert (m[5]["tone"], m[5]["pct"], m[5]["value"], m[5]["label"], m[5]["recordedPct"]) == ("unknown", None, "unknown", "team-plan, unknown", None)
    assert m[6] == {"tone": "ok", "pct": 72, "recordedPct": 59, "reservedPct": 72, "value": "$2.87 of $4.00", "sub": "$2.37 recorded · up to $0.50 reserved", "subError": "",
                    "label": "main-key, $2.87 of $4.00 today, 72%: $2.37 recorded, up to $0.50 reserved"}
    assert out["s"] == [
        {"total": "$2.41", "tone": "ok", "icon": "circle-dollar-sign", "label": "Spend today $2.41; main-key at 47%"},
        {"total": "$3.62", "tone": "warn", "icon": "triangle-alert", "label": "Spend today $3.62; main-key at 85%"},
        {"total": "$4.12", "tone": "error", "icon": "circle-alert", "label": "Spend today $4.12; main-key at 100%"},
        {"total": "$2.41", "tone": "unknown", "icon": "circle-help", "label": "Spend today $2.41; team-plan, limit unknown"},
    ]
    assert out["worstNull"] is None
    unknown = ["not known", "Spend not known", "Spend not known", "What was spent today is not known yet."]
    none = ["unknown", "circle-help", None]
    assert out["day"] == [row + none for row in (
        unknown, unknown,
        ["$0.00", "$0.00 today", "Spend today $0.00", "Nothing ran today."],
        ["$1.42", "$1.42 today", "Spend today $1.42", "In this project."],
        ["$1.42", "$1.42 today", "Spend today $1.42", "In every project."],
        ["at least $1.42", "at least $1.42 today", "Spend today at least $1.42", "Some of today's work has no cost recorded, so the real figure can be higher."],
        ["10 runs", "10 runs today", "10 runs today", "Work ran today and no cost was recorded for it."],
        ["1 run", "1 run today", "1 run today", "Work ran today and no cost was recorded for it."],
    )]
    live = out["live"]
    assert live[0] == {"rate": "$0.04/min", "tokens": "18k tok/min", "label": "Live: 0.04 dollars per minute, 18 thousand tokens per minute", "notLive": "2 running runs not counted live"}
    assert live[1]["notLive"] == "1 running run not counted live" and live[2]["notLive"] == ""
    assert live[3]["tokens"] == "900 tok/min" and live[3]["label"].endswith("900 tokens per minute")
    assert live[4] is None


# --- the spend button and its popover -----------------------------------------------------------------------------------------

SPEND = r"""
import "@FAKE@";
import { createSpend } from "@JS@/blocks/spend.js";
const c = (name, unit, usdRecorded, usdReserved, runs, limit) => ({ name, unit, usdRecorded, usdReserved, runs, limit });
const main = (rec, lim, res = 0) => c("main-key", "usd", rec, res, 0, lim);
const team = (extra) => ({ ...c("team-plan", "runs", 0.54, 0, 5, 12), ...extra });
const live = { usdPerMin: 0.04, tokPerMin: 18000 };
const sets = { ok: [main(1.87, 4), team({})], warn: [main(3.40, 4), team({ usdRecorded: 0.22 })], error: [main(4.00, 4), team({ usdRecorded: 0.12, runs: 0, limit: 0 })],
  unknown: [team({ usdRecorded: 2.41, limit: null })], reserved: [main(2.37, 4, 0.5), team({ usdRecorded: 0 })] };
const buttons = {};
for (const [name, list] of Object.entries(sets)) {
  const sp = createSpend({ meterHref: () => "#" });
  sp.set(list, live, 2);
  const b = sp.button;
  const bar = b.querySelector(".wb-blk-spend-bar");
  buttons[name] = { cls: b.attrs.class, first: b.children[0].attrs.class, last: b.children[b.children.length - 1].attrs.class, text: b.textContent, label: b.attrs["aria-label"], title: b.attrs.title,
    haspopup: b.attrs["aria-haspopup"], barCls: bar.attrs.class, fills: bar.children.map((f) => [f.attrs.class, f.style.props["--wb-share"]]) };
}
const sp = createSpend({ meterHref: () => "#/costs" });
sp.set(sets.reserved.concat([team({ name: "cap-key", limit: 0, usdRecorded: 0.12, runs: 0 }), team({ name: "free-key", usdRecorded: 1, limit: null })]), live, 2);
const pop = sp.el.querySelector(".wb-blk-spend-pop");
const hiddenBefore = pop.hidden;
sp.open();
const rows = pop.querySelectorAll(".wb-blk-meter-row");
const rowInfo = rows.map((r) => ({ tag: r.tagName, href: r.attrs.href, label: r.attrs["aria-label"], text: r.textContent, track: r.querySelector(".wb-blk-meter-track").attrs.class,
  err: (r.querySelector(".wb-blk-meter-err") || { textContent: null }).textContent, subLines: r.querySelectorAll(".wb-blk-meter-sub").length, pct: (r.querySelector(".wb-blk-meter-pct") || { textContent: null }).textContent }));
const liveRow = pop.querySelector(".wb-blk-live-row");
const opened = { hiddenBefore, hidden: pop.hidden, expanded: sp.button.attrs["aria-expanded"], isOpen: sp.isOpen(), role: pop.attrs.role, label: pop.attrs["aria-label"],
  head: pop.querySelector(".wb-blk-pop-head").children.map((n) => n.textContent), liveLabel: liveRow.querySelector(".wb-blk-live").attrs["aria-label"], liveText: liveRow.textContent,
  notLive: pop.children[pop.children.length - 1].textContent };
sp.close();
const closed = { hidden: pop.hidden, expanded: sp.button.attrs["aria-expanded"] };
let threw = false;
try { createSpend({ meterHref: () => "/x" }).set(sets.ok, null, 0); } catch (e) { threw = true; }
const plain = createSpend({ meterHref: () => "#" });
plain.set([], null, 0, { usdRecorded: 1.42, runs: 3, read: true, unpriced: true });
plain.open();
const none = { text: plain.button.textContent, label: plain.button.attrs["aria-label"], cls: plain.button.attrs.class, bar: plain.button.querySelectorAll(".wb-blk-spend-bar").length,
  name: plain.popover.attrs["aria-label"], pop: plain.popover.textContent, meters: plain.popover.querySelectorAll(".wb-blk-meter-row").length };
console.log(JSON.stringify({ buttons, opened, closed, rowInfo, threw, none }));
"""


@needs_node
def test_the_spend_button(tmp_path):
    b = run_node(tmp_path, SPEND)["buttons"]
    tones = {"ok": ("pui-success", "circle-dollar-sign"), "warn": ("pui-warn", "triangle-alert"), "error": ("pui-error", "circle-alert"), "unknown": ("pui-muted", "circle-help"), "reserved": ("pui-success", "circle-dollar-sign")}
    for name, (cls, icon) in tones.items():
        assert b[name]["cls"] == f"pui-btn pui-soft {cls} wb-blk-spend-btn", name
        assert b[name]["first"].split()[1] == f"wb-icon-{icon}" and b[name]["last"].split()[1] == "wb-icon-chevron-down", name
        assert b[name]["label"] == b[name]["title"] and b[name]["haspopup"] == "dialog"
    assert "$2.41 today" in b["ok"]["text"]
    assert b["ok"]["fills"] == [["wb-blk-fill wb-blk-tone-ok", "47%"]]
    assert b["warn"]["fills"] == [["wb-blk-fill wb-blk-tone-warn", "85%"]]
    assert b["error"]["fills"] == [["wb-blk-fill wb-blk-tone-error", "100%"]]
    assert b["reserved"]["fills"] == [["wb-blk-fill wb-blk-tone-reserved", "72%"], ["wb-blk-fill wb-blk-tone-ok", "59%"]]
    assert b["unknown"]["barCls"] == "wb-blk-spend-bar is-unknown" and b["unknown"]["fills"] == []
    none = run_node(tmp_path, SPEND)["none"]
    assert none["text"] == "at least $1.42 today" and none["label"] == "Spend today at least $1.42" and none["bar"] == 0
    assert none["cls"] == "pui-btn pui-soft pui-muted wb-blk-spend-btn"


@needs_node
def test_the_spend_popover(tmp_path):
    out = run_node(tmp_path, SPEND)
    o = out["opened"]
    assert o["hiddenBefore"] is True and o["hidden"] is False and o["expanded"] == "true" and o["isOpen"] is True
    assert o["role"] == "dialog" and o["label"] == "Spend today by credential" and o["head"][0] == "Spend today" and o["head"][1] == "$3.99"
    rows = out["rowInfo"]
    assert [r["tag"] for r in rows] == ["A"] * 4 and all(r["href"] == "#/costs" for r in rows)
    assert rows[0]["label"] == "main-key, $2.87 of $4.00 today, 72%: $2.37 recorded, up to $0.50 reserved"
    assert "$2.37 recorded · up to $0.50 reserved" in rows[0]["text"]
    assert rows[2]["err"] == "cap 0: nothing starts on this billing"
    assert "unknown" in rows[3]["text"] and "is-unknown" in rows[3]["track"] and rows[3]["subLines"] == 0
    assert o["liveLabel"] == "Live: 0.04 dollars per minute, 18 thousand tokens per minute" and "$0.04/min" in o["liveText"] and "18k tok/min" in o["liveText"]
    assert o["notLive"] == "2 running runs not counted live"
    none = out["none"]
    assert none["name"] == "Spend today" and none["meters"] == 0
    assert none["pop"] == "Spend todayat least $1.42Some of today's work has no cost recorded, so the real figure can be higher."
    assert out["closed"] == {"hidden": True, "expanded": "false"}
    assert out["threw"] is True


# --- the switcher --------------------------------------------------------------------------------------------------------------

SWITCHER = r"""
import "@FAKE@";
import { createProjectSwitcher } from "@JS@/blocks/switcher.js";
const calls = [];
const mk = () => createProjectSwitcher({ onSwap: () => calls.push("swap"), onChoose: (id) => calls.push("choose:" + id), onAdd: () => calls.push("add"), onLeave: () => calls.push("leave") });
const three = [{ id: "northwind-site", name: "Northwind site" }, { id: "harbor-app", name: "Harbor app" }, { id: "atlas-docs", name: "Atlas docs" }];
const press = (el, key) => (el.listeners.keydown || []).forEach((fn) => fn({ key, preventDefault() {}, stopPropagation() {} }));
const sw = mk(); sw.set(three, "northwind-site");
const group = sw.el.children[0];
const list = sw.el.querySelector(".wb-blk-plist");
const box = sw.el.querySelector("[role=listbox]");
const opts = () => sw.el.querySelectorAll("[role=option]");
const nb = sw.nameButton;
const shape = { cls: sw.el.attrs.class, groupCls: group.attrs.class, kids: group.children.map((c) => c.attrs.class), nb: { haspopup: nb.attrs["aria-haspopup"], expanded: nb.attrs["aria-expanded"], controls: nb.attrs["aria-controls"], boxId: box.attrs.id, title: nb.attrs.title, text: nb.textContent },
  swap: { label: group.children[1].attrs["aria-label"], title: group.children[1].attrs.title },
  options: opts().map((o) => [o.attrs["aria-selected"], o.children[0].attrs.class, o.textContent]), listHidden: list.hidden, listCls: list.attrs.class, boxLabel: box.attrs["aria-label"], boxTab: box.attrs.tabindex };
group.children[1].click(); nb.click(); // swap, then open
const afterOpen = { open: sw.isOpen(), expanded: nb.attrs["aria-expanded"], hidden: list.hidden, active: box.attrs["aria-activedescendant"] === opts()[0].attrs.id, activeCls: opts()[0].attrs.class, focus: box.focused };
press(box, "ArrowDown"); press(box, "ArrowDown"); press(box, "ArrowDown");
const down = opts().map((o) => o.cls().includes("is-active"));
press(box, "Home"); const home = opts().map((o) => o.cls().includes("is-active"));
press(box, "End"); const end = opts().map((o) => o.cls().includes("is-active"));
press(box, "ArrowUp"); const up = opts().map((o) => o.cls().includes("is-active"));
nb.focused = false;
press(box, "Enter");
const chosen = { open: sw.isOpen(), calls: calls.slice(), focus: nb.focused, expanded: nb.attrs["aria-expanded"] };
sw.open(); nb.focused = false; press(box, "Escape");
const esc = { open: sw.isOpen(), focus: nb.focused };
sw.open(); press(box, "Tab"); const tab = { open: sw.isOpen() };
sw.open(); opts()[2].click(); const click = { open: sw.isOpen(), last: calls[calls.length - 1] };
const foot = list.querySelectorAll("button"); foot[0].click(); foot[1].click();
const footInfo = { texts: foot.map((b) => b.textContent), cls: foot.map((b) => b.attrs.class), icons: foot.map((b) => b.children[0].attrs.class.split(" ")[1]), footCls: list.querySelector(".wb-blk-plist-foot").attrs.class, calls: calls.slice(-2) };
const one = mk(); one.set([three[0]], "northwind-site");
const zero = mk(); zero.set([], null);
console.log(JSON.stringify({ shape, afterOpen, down, home, end, up, chosen, esc, tab, click, footInfo,
  one: { kids: one.el.children.map((c) => c.attrs.class || c.tagName) }, zero: { text: zero.nameButton.textContent } }));
"""


@needs_node
def test_the_switcher(tmp_path):
    o = run_node(tmp_path, SWITCHER)
    s = o["shape"]
    assert s["cls"] == "wb-blk-switcher" and s["groupCls"] == "pui-group-row"
    assert s["kids"][0].startswith("pui-btn pui-outline pui-surface wb-blk-name-btn") and s["kids"][1].startswith("pui-btn pui-outline pui-surface wb-blk-icon-btn")
    assert s["nb"] == {"haspopup": "listbox", "expanded": "false", "controls": s["nb"]["boxId"], "boxId": s["nb"]["boxId"], "title": "Northwind site", "text": "Northwind site"}
    assert s["swap"] == {"label": "Go to the next project", "title": "Go to the next project"}
    assert s["options"] == [["true", "wb-icon wb-icon-check wb-i12", "Northwind site"], ["false", "wb-blk-opt-gap", "Harbor app"], ["false", "wb-blk-opt-gap", "Atlas docs"]]
    assert s["listHidden"] is True and s["listCls"] == "wb-blk-panel wb-blk-plist" and s["boxLabel"] == "Projects" and s["boxTab"] == "-1"
    a = o["afterOpen"]
    assert a["open"] is True and a["expanded"] == "true" and a["hidden"] is False and a["active"] is True and "is-active" in a["activeCls"] and a["focus"] is True
    assert o["down"] == [False, False, True] and o["home"] == [True, False, False] and o["end"] == [False, False, True] and o["up"] == [False, True, False]
    assert o["chosen"] == {"open": False, "calls": ["swap", "choose:harbor-app"], "focus": True, "expanded": "false"}
    assert o["esc"] == {"open": False, "focus": True} and o["tab"] == {"open": False}
    assert o["click"] == {"open": False, "last": "choose:atlas-docs"}
    # decided by the maintainer on 2026-12-17: each action is a full-width option row, the icon then the word
    f = o["footInfo"]
    assert f["texts"] == ["Add", "Leave"] and f["calls"] == ["add", "leave"] and f["icons"] == ["wb-icon-plus", "wb-icon-log-out"]
    assert f["cls"] == ["wb-blk-opt wb-blk-foot-row"] * 2 and f["footCls"] == "wb-blk-plist-foot"
    assert len(o["one"]["kids"]) >= 1 and "pui-group-row" not in o["one"]["kids"]
    assert o["zero"]["text"] == "No project"


# --- the inbox button ----------------------------------------------------------------------------------------------------------

INBOX_BUTTON = r"""
import "@FAKE@";
import { createInboxButton } from "@JS@/blocks/inbox-button.js";
let opened = 0;
const out = {};
for (const [name, model] of Object.entries({ four: { state: "ready", count: 4 }, one: { state: "ready", count: 1 }, zero: { state: "ready", count: 0 }, loading: { state: "loading", count: 0 } })) {
  const b = createInboxButton({ onOpen: () => { opened += 1; } });
  b.set(model);
  const badge = b.el.querySelector(".wb-blk-inbox-count"), ring = b.el.querySelector(".wb-blk-inbox-ring");
  out[name] = { cls: b.el.attrs.class, label: b.el.attrs["aria-label"], title: b.el.attrs.title, badge: badge ? [badge.textContent, badge.attrs["aria-hidden"]] : null,
    ring: ring ? ring.attrs["aria-hidden"] : null, busy: b.el.attrs["aria-busy"] || null, disabled: "disabled" in b.el.attrs || b.el.disabled === true, expanded: b.el.attrs["aria-expanded"] };
  if (name === "four") { b.setExpanded(true); out.expandedAfter = b.el.attrs["aria-expanded"]; b.el.click(); out.opened = opened; }
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_inbox_button(tmp_path):
    o = run_node(tmp_path, INBOX_BUTTON)
    assert o["four"]["cls"].startswith("pui-btn pui-link pui-muted wb-blk-inbox") and o["four"]["label"] == o["four"]["title"] == "Waiting for you, 4 decisions"
    assert o["four"]["badge"] == ["4", "true"] and o["four"]["ring"] is None and o["four"]["disabled"] is False and o["four"]["busy"] is None
    assert o["one"]["label"] == "Waiting for you, 1 decision" and o["one"]["badge"] == ["1", "true"]
    assert o["zero"]["label"] == o["zero"]["title"] == "Waiting for you, nothing waits" and o["zero"]["badge"] is None and o["zero"]["ring"] is None and o["zero"]["disabled"] is False  # decided by the maintainer on 2026-12-17: enabled at 0
    assert o["loading"]["label"] == "Waiting for you, loading" and o["loading"]["badge"] is None and o["loading"]["ring"] == "true" and o["loading"]["busy"] == "true" and o["loading"]["disabled"] is False
    assert o["expandedAfter"] == "true" and o["opened"] == 1


# --- the settings popover ---------------------------------------------------------------------------------------------------

SETTINGS = r"""
import "@FAKE@";
import { createSettings } from "@JS@/blocks/settings.js";
const calls = [];
const base = { mode: "dark", bubbles: "important", daylight: "automatic", sound: false, seasons: true, storage: "ok", lan: false, disabled: false };
const mk = (values) => { const s = createSettings({ onChange: (k, v) => calls.push([k, v]), pairHref: "#pair", onForgetToken: () => calls.push(["forget"]) }); s.set(values); return s; };
const press = (el, key) => (el.listeners.keydown || []).forEach((fn) => fn({ key, preventDefault() {}, stopPropagation() {} }));
const s = mk(base);
const kids = s.el.children.map((c) => c.attrs.class);
const groups = s.el.querySelectorAll("[role=radiogroup]");
const info = groups.map((g) => ({ labelledby: g.attrs["aria-labelledby"], label: s.el.querySelectorAll("span").find((n) => n.attrs.id === g.attrs["aria-labelledby"]).textContent,
  options: g.children.map((b) => [b.textContent, b.attrs["aria-checked"], b.attrs.tabindex, b.attrs.class, b.attrs.role]), icons: g.querySelectorAll(".wb-icon").map((i) => i.attrs.class.split(" ")[1]) }));
const switches = s.el.querySelectorAll("input").map((i) => [i.attrs.role, i.attrs.type, "checked" in i.attrs, i.attrs["aria-checked"], i.attrs.class, i.attrs.id]);
const switchLabels = s.el.querySelectorAll("label").map((l) => [l.textContent, l.attrs.for]);
const last = s.el.children[s.el.children.length - 1];
const tail = { link: s.el.querySelector("a") && [s.el.querySelector("a").attrs.href, s.el.querySelector("a").textContent], forget: last.textContent, forgetCls: last.attrs.class };
const bubbles = groups[1];
bubbles.children[2].focused = false;
// ArrowRight from the last option wraps to the first
bubbles.children[1].click(); // choose important (no-op change still reports)
calls.length = 0;
bubbles.children[2].click();
press(bubbles, "ArrowRight");
const wrap = { calls: calls.slice(), checked: bubbles.children.map((b) => b.attrs["aria-checked"]), tab: bubbles.children.map((b) => b.attrs.tabindex), focus: bubbles.children[0].focused };
calls.length = 0;
s.el.querySelectorAll("input")[0].click();
const sw = { calls: calls.slice(), checked: s.el.querySelectorAll("input")[0].attrs["aria-checked"] };
s.focusFirst();
const first = groups[0].children[0].focused;
last.click();
const forget = calls.slice(-1)[0];
const refused = mk({ ...base, storage: "refused" });
const rk = refused.el.children.map((c) => c.attrs.class || c.tagName);
const note = refused.el.querySelector(".wb-blk-note");
const lan = mk({ ...base, lan: true });
const dis = mk({ ...base, disabled: true });
const disabledAll = dis.el.querySelectorAll("button").filter((b) => b.attrs.role === "radio").every((b) => b.disabled === true || "disabled" in b.attrs) && dis.el.querySelectorAll("input").every((i) => i.disabled === true || "disabled" in i.attrs);
console.log(JSON.stringify({ kids, info, switches, switchLabels, tail, wrap, sw, first, forget, rk, note: [note.attrs.role, note.textContent, note.attrs.class], lanText: lan.el.querySelector("p").textContent, lanLink: lan.el.querySelector("a"), disabledAll,
  head: s.el.children[0].textContent, el: [s.el.attrs.role, s.el.attrs["aria-label"], s.el.hidden] }));
"""


@needs_node
def test_the_settings_popover(tmp_path):
    o = run_node(tmp_path, SETTINGS)
    assert o["el"] == ["dialog", "Settings", True] and o["head"] == "Settings"
    assert o["kids"][0] == "wb-blk-pop-head" and o["kids"][1:6] == ["pui-field-group wb-blk-fld"] * 3 + ["pui-field-group wb-blk-fld wb-blk-sw"] * 2
    labels = [(g["label"], [x[0] for x in g["options"]]) for g in o["info"]]
    assert labels == [("Colour mode", ["Dark", "Light", "System"]), ("Bubbles", ["All", "Important", "None"]), ("Day and night", ["Automatic", "Day", "Night"])]
    assert o["info"][0]["icons"] == ["wb-icon-moon", "wb-icon-sun", "wb-icon-monitor"]
    for g, chosen in zip(o["info"], (0, 1, 0)):
        assert [x[1] for x in g["options"]].count("true") == 1 and [x[2] for x in g["options"]].count("0") == 1
        assert g["options"][chosen][1] == "true" and g["options"][chosen][2] == "0" and "pui-soft pui-theme" in g["options"][chosen][3]
        assert all(x[4] == "radio" for x in g["options"])
    assert [(x[0], x[1], x[2], x[3]) for x in o["switches"]] == [("switch", "checkbox", False, "false"), ("switch", "checkbox", True, "true")]
    assert all("pui-switch" in x[4] for x in o["switches"]) and [l[0] for l in o["switchLabels"]] == ["Sound", "Seasons and holidays"]
    assert [l[1] for l in o["switchLabels"]] == [x[5] for x in o["switches"]]
    assert o["tail"]["link"] == ["#pair", "Pair a phone"] and o["tail"]["forget"] == "Forget the token" and "pui-error" in o["tail"]["forgetCls"]
    assert o["wrap"]["calls"] == [["bubbles", "none"], ["bubbles", "all"]] and o["wrap"]["checked"] == ["true", "false", "false"] and o["wrap"]["tab"] == ["0", "-1", "-1"] and o["wrap"]["focus"] is True
    assert o["sw"] == {"calls": [["sound", True]], "checked": "true"}
    assert o["first"] is True and o["forget"] == ["forget"]
    assert o["rk"][-3:] == ["wb-blk-note pui-soft pui-warn", "pui-btn pui-link pui-surface wb-blk-link-row", "pui-btn pui-link pui-error pui-surface wb-blk-forget"]
    assert o["note"] == ["alert", "The choices hold for the page load only.", "wb-blk-note pui-soft pui-warn"]
    assert o["lanText"] == "Pairing a phone is asked on the computer." and o["lanLink"] is None
    assert o["disabledAll"] is True


# --- the bar -------------------------------------------------------------------------------------------------------------------

BAR = r"""
import "@FAKE@";
import { createTopBar } from "@JS@/blocks/topbar.js";
const calls = [];
const bar = createTopBar({ onSwap: () => calls.push("swap"), onChoose: (id) => calls.push("choose:" + id), onAdd: () => calls.push("add"), onLeave: () => calls.push("leave"), meterHref: () => "#", onInbox: () => calls.push("inbox"),
  onSettingsChange: (k, v) => calls.push("set:" + k), onHelp: () => calls.push("help"), pairHref: "#", onForgetToken: () => calls.push("forget") });
const credentials = [{ name: "main-key", unit: "usd", usdRecorded: 1.87, usdReserved: 0, runs: 0, limit: 4 }, { name: "team-plan", unit: "runs", usdRecorded: 0.54, usdReserved: 0, runs: 5, limit: 12 }];
bar.set({ projects: [{ id: "a", name: "Northwind site" }, { id: "b", name: "Harbor app" }], selected: "a", credentials, live: { usdPerMin: 0.04, tokPerMin: 18000 }, notLive: 2,
  inbox: { state: "ready", count: 4 }, inboxOpen: false, settings: { mode: "dark", bubbles: "important", daylight: "automatic", sound: false, seasons: true, storage: "ok", lan: false, disabled: false } });
const el = bar.el;
const kids = el.children.map((c) => (c.attrs.class || "").split(" ").filter((x) => x.startsWith("wb-blk-") || x.startsWith("pui-group")).join(" "));
const header = { tag: el.tagName, label: el.attrs["aria-label"], cls: el.attrs.class, word: el.children[0].textContent };
const spendBtn = el.querySelector(".wb-blk-spend-btn"), nameBtn = el.querySelector(".wb-blk-name-btn"), settingsBtn = el.querySelector("[aria-label=Settings]");
const settingsPop = el.querySelector(".wb-blk-settings"), spendPop = el.querySelector(".wb-blk-spend-pop"), plist = el.querySelector(".wb-blk-plist");
const state = () => ({ list: !plist.hidden, spend: !spendPop.hidden, settings: !settingsPop.hidden });
const press = (node, key) => (node.listeners.keydown || []).forEach((fn) => fn({ key, preventDefault() {}, stopPropagation() {} }));
const docClick = (target) => (document.listeners.click || []).forEach((fn) => fn({ target }));
nameBtn.click(); const s1 = state();
spendBtn.click(); const s2 = state();
settingsBtn.click(); const s3 = state(); const settingsFocus = settingsPop.querySelector("[role=radio]").focused;
spendBtn.focused = false; settingsBtn.focused = false;
press(el, "Escape"); const s4 = state(); const escFocus = settingsBtn.focused;
spendBtn.click(); const s5 = state();
docClick(el.querySelector(".wb-blk-wordmark")); const s6 = state();
spendBtn.click(); docClick(spendPop.querySelector(".wb-blk-pop-head")); const s7 = state();
docClick(document); const s8 = state();
el.querySelector("[aria-label=Help]").click();
const inboxBtn = el.querySelector(".wb-blk-inbox"); inboxBtn.click(); const s9 = state();
console.log(JSON.stringify({ kids, header, s: [s1, s2, s3, s4, s5, s6, s7, s8, s9], settingsFocus, escFocus, calls }));
"""


@needs_node
def test_the_bar(tmp_path):
    o = run_node(tmp_path, BAR)
    assert o["header"] == {"tag": "HEADER", "label": "Top bar", "cls": "wb-blk wb-blk-panel wb-blk-bar", "word": "openhora"}
    assert o["kids"] == ["wb-blk-t-wordmark wb-blk-wordmark", "wb-blk-switcher", "wb-blk-spend", "wb-blk-grow", "wb-blk-inbox", "pui-group-row", "wb-blk-panel wb-blk-settings"]
    off, only_list, only_spend, only_settings = ({"list": False, "spend": False, "settings": False}, {"list": True, "spend": False, "settings": False},
                                                  {"list": False, "spend": True, "settings": False}, {"list": False, "spend": False, "settings": True})
    s = o["s"]
    assert s[0] == only_list and s[1] == only_spend and s[2] == only_settings and o["settingsFocus"] is True
    assert s[3] == off and o["escFocus"] is True
    assert s[4] == only_spend and s[5] == off and s[6] == only_spend and s[7] == off and s[8] == off
    assert o["calls"] == ["help", "inbox"]


STABLE = """
import "@FAKE@";
import { createProjectSwitcher } from "@JS@/blocks/switcher.js";
import { createSettings } from "@JS@/blocks/settings.js";
import { createTopBar } from "@JS@/blocks/topbar.js";
import { createInboxButton } from "@JS@/blocks/inbox-button.js";
const none = () => {};
const dropped = (n) => n.dropped || 0;
const attached = (n) => n.parent !== null && n.parent !== undefined;
// 1) a re-render never detaches the button or the switch that holds the focus: the same node, never removed, still attached
const sw = createProjectSwitcher({ onSwap: none, onChoose: none, onAdd: none, onLeave: none });
const three = [{ id: "a", name: "Alpha" }, { id: "b", name: "Beta" }, { id: "c", name: "Gamma" }];
sw.set(three, "a");
const swap = sw.el.children[0].children[1];
const nameBtn = sw.nameButton;
const addBtn = sw.el.children[1].children[1].children[0].children[0];
const before = [dropped(swap), dropped(nameBtn), dropped(addBtn)];
sw.set(three, "b");
sw.set([...three, { id: "d", name: "Delta" }], "b");
const switcher = { same: sw.el.children[0].children[1] === swap && sw.nameButton === nameBtn, dropped: [dropped(swap), dropped(nameBtn), dropped(addBtn)].map((d, i) => d - before[i]), attached: [attached(swap), attached(nameBtn), attached(addBtn)] };
const settings = createSettings({ onChange: none, pairHref: "#pair", onForgetToken: none });
const values = { theme: "dark", bubbles: "important", daynight: "auto", sound: false, seasons: true, disabled: false, lan: false, storage: "ok" };
settings.set(values);
const keep = [];
const walk = (n) => { for (const c of n.children || []) { if (c.tagName === "INPUT" || c.tagName === "BUTTON") keep.push(c); walk(c); } };
walk(settings.el);
const dropsBefore = keep.map(dropped);
settings.set({ ...values, sound: true, storage: "refused" });
settings.set({ ...values, sound: true, lan: true });
const settingsOut = { n: keep.length, dropped: keep.map((n, i) => dropped(n) - dropsBefore[i]), attached: keep.every(attached) };
// 2) outsideClose: false adds no document click listener; the default adds one
let added = 0;
const real = document.addEventListener;
document.addEventListener = (...a) => { added += 1; return real ? real.apply(document, a) : undefined; };
const handlers = { onSwap: none, onChoose: none, onAdd: none, onLeave: none, meterHref: () => "#", onInbox: none, onSettingsChange: none, onHelp: none, pairHref: "#", onForgetToken: none };
createTopBar({ ...handlers, outsideClose: false });
const staticAdded = added;
createTopBar(handlers);
const liveAdded = added - staticAdded;
// 3) the inbox button points at its drawer
const withId = createInboxButton({ onOpen: none, controls: "drawer-1" });
const without = createInboxButton({ onOpen: none });
console.log(JSON.stringify({ switcher, settingsOut, staticAdded, liveAdded, controls: [withId.el.attrs["aria-controls"], without.el.attrs["aria-controls"] || null] }));
"""


@needs_node
def test_a_re_render_keeps_the_focused_nodes_the_static_bar_adds_no_listener_and_the_inbox_button_names_its_drawer(tmp_path):
    o = run_node(tmp_path, STABLE)
    assert o["switcher"] == {"same": True, "dropped": [0, 0, 0], "attached": [True, True, True]}
    assert o["settingsOut"]["n"] >= 8 and set(o["settingsOut"]["dropped"]) == {0} and o["settingsOut"]["attached"] is True
    assert o["staticAdded"] == 0 and o["liveAdded"] == 1
    assert o["controls"] == ["drawer-1", None]


STABLE_DRAWER = """
import "@FAKE@";
import { createInbox } from "@JS@/blocks/inbox.js";
import { createSpend } from "@JS@/blocks/spend.js";
import { INBOX, TOPBAR } from "@DEMO@/gallery-data.js";
const none = () => {};
const dropped = (n) => n.dropped || 0;
const find = (root, test, out = []) => { for (const c of root.children || []) { if (test(c)) out.push(c); find(c, test, out); } return out; };
const inbox = createInbox({ onClose: none, onOpenItem: none, onAnswer: none, onRetry: none, agentHref: () => "#" });
const model = { state: "ready", chosen: INBOX.chosen, now: new Date(INBOX.now), items: INBOX.items };
inbox.set(model);
const close = find(inbox.el, (n) => n.tagName === "BUTTON" && n.attrs["aria-label"] === "Close")[0];
const head = inbox.el.children[0];
close.focus();
const before = dropped(close);
inbox.set({ ...model, items: INBOX.items.slice(1) });
inbox.set({ ...model, state: "loading" });
inbox.set({ ...model, state: "ready", items: [] });
const drawer = { same: find(inbox.el, (n) => n.tagName === "BUTTON" && n.attrs["aria-label"] === "Close")[0] === close, head: inbox.el.children[0] === head, dropped: dropped(close) - before, active: document.activeElement === close };
// a button inside the rebuilt body keeps the focus at the same place
inbox.set(model);
const rows = find(inbox.el, (n) => n.tagName === "BUTTON" && String(n.attrs.class).includes("wb-blk-inbox-row"));
rows[1].focus();
inbox.set(model);
const rowsAfter = find(inbox.el, (n) => n.tagName === "BUTTON" && String(n.attrs.class).includes("wb-blk-inbox-row"));
const body = { n: rows.length, focusIsSecondRow: document.activeElement === rowsAfter[1] };
// the spend opener is never taken out; a link in the popover keeps the focus at the same place
const spend = createSpend({ meterHref: () => "#meter" });
spend.set(TOPBAR.sets.default, TOPBAR.live, TOPBAR.notLive);
const opener = spend.button;
opener.focus();
const openerBefore = dropped(opener);
spend.set(TOPBAR.sets.default, TOPBAR.live, TOPBAR.notLive);
const links = find(spend.popover, (n) => n.tagName === "A");
links[0].focus();
spend.set(TOPBAR.sets.default, TOPBAR.live, TOPBAR.notLive);
const linksAfter = find(spend.popover, (n) => n.tagName === "A");
const spendOut = { openerDropped: dropped(opener) - openerBefore, attached: opener.parent !== null, links: links.length, linkFocus: document.activeElement === linksAfter[0] };
console.log(JSON.stringify({ drawer, body, spendOut }));
"""


@needs_node
def test_the_drawer_and_the_spend_popover_keep_the_focus_across_a_re_render(tmp_path):
    o = run_node(tmp_path, STABLE_DRAWER.replace("@DEMO@", (INTERFACE / "demo").as_uri()))
    assert o["drawer"] == {"same": True, "head": True, "dropped": 0, "active": True}
    assert o["body"]["n"] >= 2 and o["body"]["focusIsSecondRow"] is True
    assert o["spendOut"]["openerDropped"] == 0 and o["spendOut"]["attached"] is True and o["spendOut"]["links"] >= 1 and o["spendOut"]["linkFocus"] is True


@needs_node
def test_a_cost_under_half_a_cent_is_said_as_under_a_cent_and_never_as_nothing(tmp_path):
    out = run_node(tmp_path, r"""
import { spendOf } from "@JS@/blocks/spend-model.js";
const say = (d, list = []) => { const r = spendOf(list, d); return [r.total, r.words, r.label, r.line]; };
const paid = { name: "main-key", unit: "usd", usdRecorded: 0.004, usdReserved: 0, runs: 0, limit: 4 };
console.log(JSON.stringify([
  say({ usdRecorded: 0.004, runs: 9, read: true }), say({ usdRecorded: 0.004, runs: 9, read: true, unpriced: true }),
  say({ usdRecorded: 0.006, runs: 1, read: true }), say(null, [paid]),
]));
""")
    cheap = ["less than $0.01", "less than $0.01 today", "Spend today less than $0.01"]
    assert out[0] == cheap + ["In this project."]
    assert out[1] == ["9 runs", "9 runs today", "9 runs today", "Some of today's work has no cost recorded."]
    assert out[2][:2] == ["$0.01", "$0.01 today"]
    assert out[3][:2] == ["less than $0.01", "less than $0.01 today"] and out[3][2].startswith("Spend today less than $0.01; main-key")


@needs_node
def test_a_city_with_a_project_left_out_does_not_say_every_project(tmp_path):
    out = run_node(tmp_path, r"""
import { spendOf } from "@JS@/blocks/spend-model.js";
const say = (d) => { const r = spendOf([], d); return [r.total, r.line]; };
console.log(JSON.stringify([
  say({ usdRecorded: 1.42, runs: 3, read: true, every: true, left: true }), say({ usdRecorded: 0, runs: 0, read: true, every: true, left: true }),
  say({ usdRecorded: 0, runs: 0, read: true, every: true }),
]));
""")
    assert out == [["$1.42", "In the projects whose settings are accepted."], ["$0.00", "Nothing ran today in the projects whose settings are accepted."],
                   ["$0.00", "Nothing ran today."]]


@needs_node
def test_a_credentials_meter_says_under_a_cent_where_the_button_does(tmp_path):
    out = run_node(tmp_path, r"""
import { meterOf } from "@JS@/blocks/spend-model.js";
const paid = { name: "main-key", unit: "usd", usdRecorded: 0.004, usdReserved: 0, runs: 0, limit: 4 };
const m = meterOf(paid), r = meterOf({ ...paid, usdReserved: 0.003 });
console.log(JSON.stringify([m.value, m.sub, m.label.includes("$0.00"), r.sub, r.label]));
""")
    assert out == ["less than $0.01 of $4.00", "less than $0.01 recorded", False, "less than $0.01 recorded · less than $0.01 reserved",
                   "main-key, $0.01 of $4.00 today, 0%: less than $0.01 recorded, less than $0.01 reserved"], out
