"""Tests of the settings popover's model and mount (package C-9 of the new interface): `interface/js/app/models/settings.js` and
`interface/js/app/mount/settings.js`, SCREEN-21 and FLOW-24.

The model is pure: the five preferences and the page's address give the values the settings block shows, and the LAN page (any host that is not a
loopback one) replaces the Pair a phone link with the sentence that pairing is asked on the computer. The mount runs under Node over the blocks' fake
document, in a frame the test builds as a base would, with a context like the shell's: on a computer the popover is the top bar's own, and the mount
takes the press of Pair a phone (which opens the pairing dialog, never a route) and the Escape pressed in it; on the phone the icon bar's Settings
opens it in the frame's overlay and each choice goes to the same handler as the top bar's. Last, the shell itself (`js/app/main.js`) runs with the
real parts: one Escape closes the popover and nothing under it. Nothing of the service is called by the popover; the pairing dialog it opens reads its
own (`mount/pair.js`, tested in test_interface_app_pair.py). The project ids and names are read from
the demo fixtures, never typed (the plan's section 6, rule 3b).

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_app_settings.py
"""
from __future__ import annotations

import json
import re

from test_interface_blocks import INTERFACE, needs_node, run_node

JS_APP = INTERFACE / "js" / "app"
FIXTURES = INTERFACE / "js" / "mocks" / "fixtures"
PARTS = ("settings", "pair", "guide", "tour")
# The parts that call no client function: the pairing dialog and the setup guide read theirs since the mocks (G-38, G-7).
QUIET = ("settings", "tour")
# The client functions the pairing dialog calls when it opens (G-38): the settings popover calls none of its own.
PAIR_FNS = {"pairCode", "phoneAccess", "pairingCheck", "devices"}


def fixture(name: str) -> dict:
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


PROJECTS = fixture("projects")
PID = PROJECTS["projects"][0]["id"]
AGENTS = fixture("agents")


def mount_prelude(hash_: str, layout: str = "desk", address: str = "127.0.0.1:8765") -> str:
    """A frame built as a base builds it, the four parts of C-9 mounted over it, and a context like the shell's. `calls` records every handler of the
    context and every call of the client (any call of the client is a failure of these parts: they read and write nothing)."""
    return r"""
import "@FAKE@";
import * as routes from "@JS@/app/routes.js";
import * as prefs from "@JS@/app/prefs.js";
import { chromeOf } from "@JS@/app/models/chrome.js";
import { createDesktopFrame, createPhoneFrame } from "@JS@/screens/frame.js";
import * as settingsPart from "@JS@/app/mount/settings.js";
import * as pairPart from "@JS@/app/mount/pair.js";
import * as guidePart from "@JS@/app/mount/guide.js";
import * as tourPart from "@JS@/app/mount/tour.js";
const PROJECTS = """ + json.dumps(PROJECTS) + r""";
const AGENTS = """ + json.dumps(AGENTS) + r""";
const PID = """ + json.dumps(PID) + r""";
const LAYOUT = """ + json.dumps(layout) + r""";
const calls = [];
const parts = {};
const handlers = {
  top: { onSettingsChange: (key, value) => { calls.push(["setting", key, value]); prefs.set(key, value); }, onForgetToken: () => calls.push(["forget"]),
    onHelp: () => {}, pairHref: "#" },
  phone: { onSettings: () => { if (parts.settings) parts.settings.open(); }, onHelp: () => {} },
};
const api = new Proxy({}, { get: (_, name) => (...args) => { calls.push(["api", String(name), ...args]); return Promise.resolve({}); } });
const backdrop = () => document.createElement("div");
const frame = LAYOUT === "phone" ? createPhoneFrame({ backdrop, handlers }) : createDesktopFrame({ backdrop, handlers });
let hash = """ + json.dumps(hash_) + r""";
const ctxOf = (over = {}) => {
  const route = routes.parse(hash);
  const chrome = chromeOf({ projects: PROJECTS, chosen: route.project, city: !route.project, prefs: prefs.values() });
  return {
    route, layout: LAYOUT, reads: null, api, prefs, service: { state: "ready", command: null, message: null }, chrome, panel: null,
    projects: PROJECTS.projects, address: """ + json.dumps(address) + r""", frame, handlers, agentLook: undefined,
    go: (h) => calls.push(["go", h]), replace: (h) => calls.push(["replace", h]), close: () => calls.push(["close"]), reload: () => calls.push(["reload"]),
    can: () => false, ...over,
  };
};
// the base draws the chrome first, then the parts (the shell's order)
const draw = (over) => {
  const ctx = ctxOf(over);
  if (frame.top) frame.top.set(ctx.chrome.top);
  if (frame.shell) frame.shell.set(ctx.chrome.phone);
  for (const part of Object.values(parts)) part.update(ctx);
  return ctx;
};
const first = { ...ctxOf(), frame: null };
for (const [name, m] of [["settings", settingsPart], ["pair", pairPart], ["tour", tourPart]]) parts[name] = m.mount(first);
const walk = (n) => [...n.walk()].filter((x) => x !== n);
const shown = (n) => { for (let x = n; x; x = x.parent) if (x.hidden) return false; return true; };
const block = () => frame.el.querySelector(".wb-blk-settings");
const button = () => settingsPart && (frame.shell ? frame.shell.bar.buttons.settings : frame.top.el.querySelector('button[aria-label="Settings"]'));
const pairLinkOf = () => walk(frame.el).find((n) => n.tagName === "A" && n.textContent.trim() === "Pair a phone") || null;
const fire = (node, type, event) => { for (const fn of node.listeners[type] || []) fn(event); return event; };
const keyEvent = (target) => ({ key: "Escape", target, defaultPrevented: false, preventDefault() { this.defaultPrevented = true; }, stopPropagation() {} });
const clickEvent = (target) => ({ target, defaultPrevented: false, preventDefault() { this.defaultPrevented = true; }, stopPropagation() {} });
const apiCalls = () => calls.filter((c) => c[0] === "api");
"""


def node(tmp_path, body: str) -> dict:
    return run_node(tmp_path, body)


# --- the model -------------------------------------------------------------------------------------------------------------------------------------


@needs_node
def test_the_lan_page_is_any_host_that_is_not_a_loopback_one(tmp_path):
    out = node(tmp_path, r"""
import { hostOf, isLan, settingsOf } from "@JS@/app/models/settings.js";
const addresses = ["127.0.0.1:8765", "localhost:8765", "[::1]:8765", "::1", "127.0.0.2:8765", "shop.localhost:8765", "LOCALHOST", "",
  "192.168.1.20:8765", "10.0.0.7", "[fe80::1]:8765", "studio.lan:8765"];
const prefs = { mode: "light", bubbles: "all", daylight: "night", sound: true, seasons: false, storage: "refused" };
console.log(JSON.stringify({ lan: addresses.map((a) => [a, isLan(a)]), hosts: ["[::1]:8765", "192.168.1.20:8765", "localhost"].map(hostOf),
  local: settingsOf(prefs, "127.0.0.1:8765"), far: settingsOf(prefs, "192.168.1.20:8765"), none: settingsOf(prefs, null).lan }));
""")
    assert dict(out["lan"]) == {"127.0.0.1:8765": False, "localhost:8765": False, "[::1]:8765": False, "::1": False, "127.0.0.2:8765": False,
                                "shop.localhost:8765": False, "LOCALHOST": False, "": False, "192.168.1.20:8765": True, "10.0.0.7": True,
                                "[fe80::1]:8765": True, "studio.lan:8765": True}
    assert out["hosts"] == ["[::1]", "192.168.1.20", "localhost"]
    assert out["local"] == {"mode": "light", "bubbles": "all", "daylight": "night", "sound": True, "seasons": False, "storage": "refused", "lan": False,
                            "disabled": False}, "the preferences as the block shows them, the storage refusal kept"
    assert out["far"]["lan"] is True and out["none"] is False, "the LAN page replaces the link; an address the page cannot tell offers it"


# --- the mount on a computer -----------------------------------------------------------------------------------------------------------------------


@needs_node
def test_on_a_computer_the_popover_is_the_top_bars_and_escape_in_it_closes_it_alone(tmp_path):
    out = node(tmp_path, mount_prelude(f"#/p/{PID}") + r"""
draw();
const closed = { layers: parts.settings.layers(), shownBlock: shown(block()) };
button().click();                                  // the bar's own Settings opens its popover
const opened = { layers: parts.settings.layers(), shownBlock: shown(block()), link: pairLinkOf() ? pairLinkOf().attrs.href : null };
const inside = fire(frame.el, "keydown", keyEvent(block()));
const outside = fire(frame.el, "keydown", keyEvent(frame.world));
const viaShell = parts.settings.escape({ step: "dialog", kind: "popover" });
const after = { layers: parts.settings.layers(), shownBlock: shown(block()), focused: document.activeElement === button() };
const again = parts.settings.escape({ step: "dialog", kind: "popover" });
const other = parts.settings.escape({ step: "dialog", kind: "dialog" });
console.log(JSON.stringify({ closed, opened, inside: inside.defaultPrevented, outside: outside.defaultPrevented, viaShell, after, again, other, api: apiCalls() }));
""")
    assert out["closed"] == {"layers": [], "shownBlock": False}
    assert out["opened"]["layers"] == [{"kind": "popover"}] and out["opened"]["shownBlock"] and out["opened"]["link"] == "#", \
        "open, the popover is the first layer Escape closes (REQ-19 step 1), with its Pair a phone link"
    assert out["inside"] is True and out["outside"] is False, \
        "an Escape inside the bar is closed by the bar itself and marked handled, so the shell closes nothing more; one elsewhere reaches the shell"
    assert out["viaShell"] is True and out["after"] == {"layers": [], "shownBlock": False, "focused": True}, \
        "the shell's Escape closes the popover and the focus goes back to Settings"
    assert out["again"] is False and out["other"] is False, "a step that is not its own, or a popover already closed, is left to the next layer"
    assert out["api"] == []


@needs_node
def test_pair_a_phone_opens_the_pairing_dialog_and_follows_no_link(tmp_path):
    out = node(tmp_path, mount_prelude(f"#/p/{PID}") + r"""
draw();
button().click();
const link = pairLinkOf();
const press = fire(frame.el, "click", clickEvent(link.children[link.children.length - 1]));
const dialog = frame.overlay.children[0];
const elsewhere = fire(frame.el, "click", clickEvent(frame.world));
console.log(JSON.stringify({ prevented: press.defaultPrevented, popover: parts.settings.layers(), pair: parts.pair.layers(),
  dialog: dialog ? dialog.textContent : null, elsewhere: elsewhere.defaultPrevented, go: calls.filter((c) => c[0] === "go"), api: apiCalls() }));
""")
    assert out["prevented"] is True, "the link's own address is never followed: the press opens the dialog"
    assert out["popover"] == [] and out["pair"] == [{"kind": "dialog"}], "the popover closes and the pairing dialog stands open"
    assert "Pair a phone" in out["dialog"], "the pairing dialog (its content is the pairing's own test)"
    assert out["elsewhere"] is False and out["go"] == [] and {c[1] for c in out["api"]} <= PAIR_FNS, "the popover calls nothing; the dialog its own reads"


@needs_node
def test_on_the_lan_page_the_link_is_the_sentence_that_pairing_is_asked_on_the_computer(tmp_path):
    out = node(tmp_path, mount_prelude(f"#/p/{PID}", address="192.168.1.20:8765") + r"""
draw();
button().click();
console.log(JSON.stringify({ link: pairLinkOf() ? true : false, text: block().textContent, pair: pairPart.openPair(), layers: parts.pair.layers() }));
""")
    assert out["link"] is False and "Pairing a phone is asked on the computer." in out["text"], "SCREEN-21's LAN page state"
    assert out["pair"] is False and out["layers"] == [], "the dialog is never offered on the LAN page (SCREEN-22)"


# --- the mount on the phone ------------------------------------------------------------------------------------------------------------------------


@needs_node
def test_the_settings_layer_draws_the_phone_bar_with_the_city_title_away_from_a_project(tmp_path):
    # the settings layer draws the shell with the chrome's phone model: whoever draws last, the city's bar says City (CW5b review M1)
    out = node(tmp_path, mount_prelude("#/city", layout="phone") + r"""
const title = () => walk(frame.shell.bar.el).find((n) => n.cls && n.cls().includes("wb-blk-pname-text")).textContent;
const model = ctxOf().chrome.phone.title;
draw();
const atFirst = title();
handlers.phone.onSettings();
draw();
const open = title();
const inProject = (() => { hash = `#/p/${PID}`; draw(); return title(); })();
console.log(JSON.stringify({ atFirst, open, inProject, model }));
""")
    assert out["model"] == "City" and out["atFirst"] == "City" and out["open"] == "City", "the city's bar says City after the settings layer drew it"
    assert out["inProject"] != "City", "inside a project the bar names the project"


@needs_node
def test_on_the_phone_the_icon_bar_opens_it_and_each_choice_goes_to_the_top_bars_handler(tmp_path):
    out = node(tmp_path, mount_prelude(f"#/p/{PID}", layout="phone") + r"""
draw();
const before = { layers: parts.settings.layers(), expanded: button().attrs["aria-expanded"] };
handlers.phone.onSettings();                       // the icon bar's Settings, as the shell wires it
draw();
const pop = frame.overlay.children[0];
const opened = { layers: parts.settings.layers(), inOverlay: Boolean(pop && pop.contains(block())), expanded: button().attrs["aria-expanded"],
  shownBlock: shown(block()) };
const light = walk(block()).find((n) => n.attrs && n.attrs.role === "radio" && n.textContent === "Light");
light.click();
const forget = walk(block()).find((n) => n.tagName === "BUTTON" && n.textContent.includes("Forget the token"));
forget.click();
draw();
const checked = walk(block()).find((n) => n.attrs && n.attrs.role === "radio" && n.textContent === "Light").attrs["aria-checked"];
const inside = fire(frame.el, "keydown", keyEvent(light));
const viaShell = parts.settings.escape({ step: "dialog", kind: "popover" });
console.log(JSON.stringify({ before, opened, checked, inside: inside.defaultPrevented, viaShell, after: parts.settings.layers(),
  expanded: button().attrs["aria-expanded"], focused: document.activeElement === button(), mode: prefs.get("mode"),
  handled: calls.filter((c) => c[0] !== "api"), api: apiCalls() }));
""")
    assert out["before"] == {"layers": [], "expanded": "false"}
    assert out["opened"] == {"layers": [{"kind": "popover"}], "inOverlay": True, "expanded": "true", "shownBlock": True}, \
        "the popover stands under the icon bar, in the frame's overlay, and the bar's Settings says it is open"
    assert out["handled"] == [["setting", "mode", "light"], ["forget"]], "a choice and Forget the token go to the same handlers as the top bar's"
    assert out["mode"] == "light" and out["checked"] == "true", "the shell keeps the choice and the popover shows it on the next draw"
    assert out["inside"] is True, "an Escape inside the popover is the popover's: the shell closes nothing more with it"
    assert out["viaShell"] is True and out["after"] == [] and out["expanded"] == "false" and out["focused"] is True
    assert out["api"] == []


# --- the shell with the real parts -----------------------------------------------------------------------------------------------------------------


@needs_node
def test_in_the_shell_one_escape_closes_the_popover_and_nothing_under_it(tmp_path):
    from test_interface_app_shell import prelude
    out = node(tmp_path, prelude(f"#/p/{PID}") + r"""
app.start();
await settle();
const settings = () => root.querySelector('button[aria-label="Settings"]');
settings().click();
const step = app.onKey({ key: "Escape", preventDefault() {} });
await settle();
const open = settings().attrs["aria-expanded"], hash = entries[index];
const second = app.onKey({ key: "Escape", preventDefault() {} });
await settle();
console.log(JSON.stringify({ parts: app.state().parts, step, open, hash, second, after: entries[index],
  writes: calls.filter((c) => !["projects", "versions", "pending", "status", "agents", "costs"].includes(c[0])) }));
""")
    assert sorted(out["parts"]) == ["feed", "pair", "settings", "tour"]
    assert out["step"] == {"step": "dialog", "kind": "popover"} and out["open"] == "false" and out["hash"] == f"#/p/{PID}", \
        "the first Escape closes the popover and leaves the building"
    assert out["second"]["step"] == "city" and out["after"] == "#/city", "the next Escape goes on to the next layer, the building's"
    assert out["writes"] == []


def test_the_parts_reach_no_service_and_store_nothing():
    for name in PARTS:
        for path in (JS_APP / "mount" / f"{name}.js", JS_APP / "models" / f"{name}.js"):
            text = path.read_text(encoding="utf-8")
            assert text.startswith("// @ts-check\n"), path.name
            if name in QUIET:
                assert not re.search(r"\bctx\.api\b|\.api\.|from \"(?:\.\./)+api\.js\"", text), f"{path.name} calls the client"
            assert not re.search(r"\b(?:sessionStorage|localStorage|document\.cookie)\b", text), f"{path.name} stores"
        model = (JS_APP / "models" / f"{name}.js").read_text(encoding="utf-8")
        imports = re.findall(r'^import .* from "([^"]+)";$', model, re.M)
        assert all(i == "../routes.js" or re.fullmatch(r"\./[a-z-]+\.js", i) for i in imports), f"models/{name}.js is pure: {imports}"   # the app's own models
        assert not re.search(r"\b(?:document|window|navigator)\.", model), f"models/{name}.js reaches no document"
