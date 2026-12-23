"""Tests of the city's art that the live painters share (ART-CITY): the order in which a facade's windows light, the style and the floors a building is
painted with, the sizes of the small lawn pieces, the city decor of each date of the calendar on the facade over a footprint, the licence notices of the
ported files, and that the art holds no clock and no random number. The facade, the ground and the painter have their own tests
(test_interface_office_facade.py, ..._office_city_world_art.py, ..._office_city_compose.py, ..._app_paint_service.py). No browser and no service: the
pure modules run under Node.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_office_city.py
"""
from __future__ import annotations

import re

import standin_tree as st
from interface_kit import needs_node, run_lobby_node as run_node
from test_interface_files import strip_js

OFFICE = st.REPO / "interface" / "js" / "office"
CITY = OFFICE / "art" / "city"
APP = st.REPO / "interface" / "js" / "app"

HEAD = r"""
import { FACADE_STYLES, drawnOf, paintBuildingFacade, windowOrder } from "@JS@/office/art/city/facade.js";
import { CITY_DRESSES, cityDressOf } from "@JS@/office/art/city/dresses.js";
import { DATES } from "@JS@/office/art/decor/scenes.js";
import { rowOf } from "@JS@/office/dress/calendar.js";
import { tuft } from "@JS@/office/art/city/ground.js";
import { bush, rock } from "@JS@/office/art/city/props.js";
import { hash32 } from "@JS@/office/art/core/rng.js";
import { fallbacks } from "@JS@/app/city-art.js";
"""


# ---- 1 to 5: the facade


@needs_node
def test_window_order_is_a_seeded_permutation(tmp_path):
    out = run_node(tmp_path, HEAD + r"""
const ok = [], again = [];
for (let v = 0; v < 40; v++) { const a = windowOrder(v, 16); ok.push([...a].sort((p, q) => p - q).join() === Array.from({ length: 16 }, (_, i) => i).join()); again.push(a.join() === windowOrder(v, 16).join()); }
console.log(JSON.stringify({ ok: ok.every(Boolean), again: again.every(Boolean), differ: new Set(Array.from({ length: 40 }, (_, v) => windowOrder(v, 16).join())).size > 20 }));
""")
    assert out["ok"] and out["again"] and out["differ"]


@needs_node
def test_the_style_follows_the_id_and_the_floors_are_one_to_four(tmp_path):
    out = run_node(tmp_path, HEAD + r"""
const ids = ["northwind-site", "harbor-app", "atlas-docs"];
console.log(JSON.stringify({ walls: ids.map((id) => FACADE_STYLES.findIndex((s) => s.wall[0] === fallbacks.wall(hash32(id)))), drawn: [undefined, 0, 1, 2, 3, 4, 9, NaN].map(drawnOf),
  sizes: [bush(), rock(), tuft("#f2c14e")].map((b) => [b.w, b.h]) }));
""")
    assert out["walls"] == [4, 1, 0] and out["drawn"] == [1, 1, 1, 2, 3, 4, 4, 1]
    assert out["sizes"] == [[22, 16], [16, 12], [7, 4]]


# ---- the city decor


@needs_node
def test_every_dress_changes_a_facade_and_an_unknown_one_does_not(tmp_path):
    out = run_node(tmp_path, HEAD + r"""
const fac = (dress) => Buffer.from(paintBuildingFacade({ w: 768, seed: hash32("atlas-docs"), floors: 2, dress }).data);
const plain = fac(null);
console.log(JSON.stringify({ keys: Object.keys(CITY_DRESSES).sort(), dates: [...DATES].sort(), rows: Object.keys(CITY_DRESSES).map((k) => rowOf(k) !== null),
  differ: DATES.map((d) => [d, !fac(d).equals(plain)]), unknown: fac("diwali").equals(plain) }));
""")
    assert out["keys"] == out["dates"], "the table's keys are the dates of the calendar's art"
    assert all(out["rows"]), "each key is the id of a row of the calendar"
    assert all(d for _, d in out["differ"]), out["differ"]
    assert out["unknown"], "an unknown dress paints the plain facade"


@needs_node
def test_a_row_art_with_its_own_city_overrides_the_table(tmp_path):
    out = run_node(tmp_path, HEAD + r"""
const X = { facade: () => {} };
console.log(JSON.stringify({ own: cityDressOf({ id: "christmas", city: X }) === X, table: cityDressOf({ id: "christmas" }) === CITY_DRESSES.christmas,
  none: cityDressOf(null), unknown: cityDressOf({ id: "diwali" }), proto: cityDressOf({ id: "constructor" }) }));
""")
    assert out == {"own": True, "table": True, "none": None, "unknown": None, "proto": None}


# ---- 11 and 12: the ports and the rules of the app modules


def test_the_ports_keep_their_licence_notice():
    portuguese = re.compile(r"[\u00e3\u00f5\u00e7\u00c3\u00d5\u00c7]|(?<!\w)(?:n\u00e3o|voc\u00ea|is" + "so|p" + r"ra|est\u00e1|tamb\u00e9m)(?!\w)", re.IGNORECASE)
    for name in ("facade.js", "dresses.js"):
        text = (CITY / name).read_text(encoding="utf-8")
        lines = text.splitlines()
        assert lines[0] == "// @ts-check" and text.count("// @ts-check") == 1, name
        assert lines[1].startswith("// Ported from habblaud (the repository marmottajr/habblaud on GitHub), commit faa1a01, client/src/world/city/facade.ts")
        assert "MIT License, Copyright (c) 2026" in lines[1] and "validate: allow english-only" in lines[1], "the copyright holder's name is the one thing that is not English"
        assert lines[2].startswith("// Changes: "), name
        for needle in ("// MIT License", "Permission is hereby granted, free of charge", "The above copyright notice and this permission notice shall be included in all",
                       'THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND', "// SOFTWARE."):
            assert any(needle in line for line in lines), (name, needle)
        assert not re.search(r"https?://", text), "the source is named, never linked"
        body = [line for line in lines if "validate: allow english-only" not in line]
        assert not any(portuguese.search(line) for line in body), f"{name} holds Portuguese"
        assert not re.search(r"[\xe0-\xff]", "\n".join(body)), "an accented letter outside the copyright holder's name"
    ground = (CITY / "ground.js").read_text(encoding="utf-8")
    assert "Ported from" not in ground and "MIT License" not in ground, "ground.js is new code and carries no notice"
    assert (APP / "city-art.js").read_text(encoding="utf-8").startswith("// @ts-check\n")


def test_the_city_art_holds_no_clock_and_no_random():
    files = [*sorted(CITY.glob("*.js")), APP / "city-art.js"]
    assert len(files) == 5 + 4, "facade, dresses, ground, plaza, props, street, mip, surface and city-art"
    for path in files:
        code = strip_js(path.read_text(encoding="utf-8"))
        for word in ("Math.random", "Date", "setTimeout", "setInterval", "requestAnimationFrame", "fetch", "document", "performance"):
            assert not re.search(rf"\b{re.escape(word)}\b", code), f"{path.name} uses {word}"
    code = "\n".join(line for line in (APP / "city-art.js").read_text(encoding="utf-8").splitlines() if not line.lstrip().startswith(("//", "*", "/**")))
    assert not re.search(r"#[0-9A-Fa-f]{3,8}\b", code), "an app module holds no colour literal"
