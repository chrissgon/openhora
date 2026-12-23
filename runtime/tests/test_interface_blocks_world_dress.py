"""Tests of the world's dress block (UB-22 to UB-31 of the wireframe canvas): the holiday, season and outdoor pieces, each painted by the art's own code
(interface/js/office/art/decor/), each board drawn by interface/js/blocks/world-dress.js with the boards' words, the date that chooses a dress
(world-dress-date.js), its rules and its section of the gallery. Offline: Node and the shared fake document, and the stylesheet's text.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_blocks_world_dress.py
"""
from __future__ import annotations

import re

from test_interface_blocks import BLOCKS, CSS, EXPECTED_STATES, INTERFACE, declarations, needs_node, rule, run_node, strip_comments

DECOR = INTERFACE / "js" / "office" / "art" / "decor"
COPY = BLOCKS / "world-dress-copy.js"

# Every rule of the UB-22 section, in order. The canvas's rule each stands for: openhora-bridge.css 121, 122, 124, 123, 126, 127, 128, 773, 774, 770, 132
# (the board's ink on the canvas's paper is the page's muted text token here, and the title keeps the page's text face: the brand face is the wordmark's alone).
RULES = [
    (".wb-blk-dress", "display: flex; flex-direction: column; gap: 16px; min-width: 0;"),
    (".wb-blk-dress-kicker", "margin: 0; font-size: 12px; line-height: 1.5; letter-spacing: 0.08em; text-transform: uppercase; color: var(--pui-text-muted);"),
    (".wb-blk-dress-title", "margin: 0; font-size: 32px; line-height: 1.2; font-weight: 500; letter-spacing: -0.02em;"),
    (".wb-blk-dress-credit", "margin: 0; font-size: 12px; line-height: 1.5; color: var(--pui-text-muted);"),
    (".wb-blk-dress-meta", "margin: 0; max-width: 1100px; font-size: 14px; line-height: 1.5;"),
    (".wb-blk-dress-grp", "display: flex; flex-direction: column; gap: 12px; min-width: 0;"),
    (".wb-blk-dress-h", "margin: 0; font-size: 18px; line-height: 1.3; font-weight: 600;"),
    (".wb-blk-dress-note", "margin: 0; font-size: 13px; line-height: 1.5; color: var(--pui-text-muted);"),
    (".wb-blk-dress-row", "display: flex; flex-wrap: wrap; align-items: flex-start; gap: 16px 24px; min-width: 0;"),
    (".wb-blk-dress-cell", "display: flex; flex-direction: column; gap: 6px; min-width: 0;"),
    (".wb-blk-dress-art", "display: block; max-width: none; image-rendering: pixelated;"),
    (".wb-blk-dress-cap", "margin: 0; font-size: 12px; line-height: 1.5; color: var(--pui-text-muted);"),
]

STATES = ["ub-22/christmas", "ub-23/halloween", "ub-24/carnival", "ub-25/festa-junina", "ub-26/spring", "ub-27/summer", "ub-28/autumn", "ub-29/winter",
          "ub-30/outdoor-pieces", "ub-31/outdoor-building"]

# The boards' words, verbatim: the page title (the gallery's caption), the board's title, and its groups' headings in order, with the number of pictures.
BOARDS = {
    "ub-22": ("UB-22 · Holiday pieces · Christmas", "Holiday pieces: Christmas", [("The room", 6), ("Props", 5), ("On the figures", 3), ("The sample room (2 times)", 2)]),
    "ub-23": ("UB-23 · Holiday pieces · Halloween", "Holiday pieces: Halloween", [("The room", 4), ("Props", 5), ("On the figures", 9), ("The sample room (2 times)", 2)]),
    "ub-24": ("UB-24 · Holiday pieces · Carnival", "Holiday pieces: Carnival", [("The room", 5), ("Props", 4), ("On the figures", 6), ("The sample room (2 times)", 2)]),
    "ub-25": ("UB-25 · Holiday pieces · Festa Junina", "Holiday pieces: Festa Junina", [("The room", 3), ("Props", 6), ("On the figures", 3), ("The sample room (2 times)", 2)]),
    "ub-26": ("UB-26 · Season pieces · Spring", "Season pieces: Spring", [("The room", 7), ("Props", 1), ("On the figures", 3), ("The sample room (2 times)", 2)]),
    "ub-27": ("UB-27 · Season pieces · Summer", "Season pieces: Summer", [("The room", 5), ("Props", 1), ("On the figures", 3), ("The sample room (2 times)", 2)]),
    "ub-28": ("UB-28 · Season pieces · Autumn", "Season pieces: Autumn", [("The room", 7), ("Props", 1), ("On the figures", 3), ("The sample room (2 times)", 2)]),
    "ub-29": ("UB-29 · Season pieces · Winter", "Season pieces: Winter", [("The room", 7), ("Props", 2), ("On the figures", 3), ("The sample room (2 times)", 2)]),
    "ub-30": ("UB-30 · Outdoor pieces", "Outdoor pieces: every date",
              [("Christmas", 9), ("Halloween", 9), ("Carnival", 2), ("Festa Junina", 2), ("Spring", 2), ("Summer", 4), ("Autumn", 11), ("Winter", 6)]),
    "ub-31": ("UB-31 · Outdoor building", "Outdoor building: every date", [("The outside of the building (1 time)", 8)]),
}
KICKER = "openhora interface · world art · holidays"

# A sample of the boards' words, verbatim (caption, accessible name): one or more from every board.
SAMPLE = [
    ("Rug · 96 × 64 px", "Christmas rug"), ("Wall lights (still frame) · 96 × 32 px", "Christmas wall lights"), ("Elevator door · 34 × 49 px", "Elevator door with the wreath"),
    ("Window snow (still frame) · 24 × 15 px", "Window with snow"), ("Snow pile (inside the office) · 28 × 14 px", "Snow pile"), ("Ada · santa costume · 24 × 34 px", "Ada"),
    ("Ghost · frame 2 of 2 · 28 × 38 px", "Ghost, frame 2"), ("Bat · frame 1 of 2 (still) · 39 × 23 px", "Bat, frame 1"), ("Clara · vampire · 24 × 34 px", "Clara"),
    ("Umbrellas hanging from the ceiling · 48 × 59 px", "Umbrellas hanging from the ceiling"), ("Bruno · frevo umbrella · 30 × 40 px", "Bruno"),
    ("Falling confetti · frame 3 of 3 · 48 × 40 px", "Falling confetti"), ("Faceted lantern, lit · 23 × 38 px", "Faceted lantern, lit"),
    ("Bonfire · frame 1 of 3 (still) · 26 × 24 px", "Bonfire"), ("Watering can and tulips · 31 × 18 px", "Watering can and tulips"),
    ("Window with the sun · 32 × 24 px", "Window with the sun"), ("Surfboard in a low, lumpy mound of sand · 39 × 33 px", "Surfboard in a low, lumpy mound of sand"),
    ("Fallen leaves in a loose, low drift · 48 × 11 px", "Fallen leaves in a loose, low drift"), ("Clara · beanie · 24 × 34 px", "Clara"),
    ("Snowman · 30 × 37 px", "Snowman"), ("Window with snow · frame 2 of 3 · 32 × 24 px", "Window with falling snow"),
    ("Entrance sign (Oh) with the wreath · 14 × 34 px", "Entrance sign (Oh) with the wreath"),
    ("Lamp, Halloween lights, orange glow and lantern · 20 × 34 px", "Street lamp with Halloween lights, an orange glow and a lantern"),
    ("Lamp pair with streamers and pennants · 168 × 33 px", "Lamp pair with streamers and pennants"),
    ("Beach towel, three-quarter view, with flip-flops and sunscreen · 46 × 26 px", "Beach towel a person lies on, three-quarter view, with flip-flops and sunscreen"),
    ("Autumn hedge, rust · 34 × 16 px", "Autumn hedge, rust"), ("Christmas · 1344 × 584 px", "The outside of the building dressed for Christmas"),
    ("Winter · 1344 × 584 px", "The outside of the building dressed for Winter"), ("No decor · 192 × 160 px", "Sample room with no decor"),
]


def ub22_section() -> str:
    css = CSS.read_text(encoding="utf-8")
    start = css.index("/* --- UB-22 holiday, season and outdoor pieces --- */")
    rest = css[start + 1:]
    end = rest.find("/* --- UB-")
    return css[start:] if end < 0 else css[start:start + 1 + end]


# --- the rules and the modules --------------------------------------------------------------------------------------------------


def test_the_world_dress_rules():
    section = strip_comments(ub22_section())
    lines = [ln for ln in section.splitlines() if ln.strip()]
    assert [ln.split(" {", 1)[0] for ln in lines] == [s for s, _ in RULES], "the section holds exactly the rules of the table, in order"
    for selector, text in RULES:
        assert rule(selector) == declarations(text), selector
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(|url\(", section), "tokens only, no colour literal, no picture"


def test_the_art_is_pure_code_and_the_block_draws_no_art():
    names = sorted(p.name for p in DECOR.glob("*.js"))
    assert names == ["costumes.js", "dresses.js", "holidays.js", "kit.js", "outdoor.js", "pieces.js", "scenes.js", "seasons.js"]
    for path in DECOR.glob("*.js"):
        text = path.read_text(encoding="utf-8")
        assert text.startswith("// @ts-check"), path.name
        assert not re.search(r"\bdocument\b|\bwindow\.|Math\.random|Date\.now|new Date|fetch\(|https?://|\.png|\.svg|url\(", text), f"{path.name}: pure code, no DOM, clock, random, network or file"
        assert not re.search(r"[\xe0-\xff]", text), f"{path.name}: English only"
        for target in re.findall(r"""from\s+["']([^"']+)["']""", text):
            assert re.fullmatch(r"\./[a-z]+\.js|\.\./core/(pixbuf|color)\.js|\.\./character/render\.js", target), f"{path.name} imports {target}"
    block = (BLOCKS / "world-dress.js").read_text(encoding="utf-8")
    assert not re.search(r"""from\s+["'][^"']*office/""", block) and "getContext" in block and "createImageData" in block, "the block is given its painter; it paints only the given pixels"
    for name in ("world-dress.js", "world-dress-copy.js", "world-dress-date.js"):
        assert (BLOCKS / name).read_text(encoding="utf-8").startswith("// @ts-check"), name
    # the one hex the boards' words hold (the winter wash) is copy, split so that no module of the page names a colour
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", COPY.read_text(encoding="utf-8"))
    assert '"#" + "b9d3f5 at 7 percent alpha' in COPY.read_text(encoding="utf-8")


# --- the pieces -----------------------------------------------------------------------------------------------------------------

PIECES_RUN = r"""
import { PIECES, paintPiece, stillFrame } from "@JS@/office/art/decor/pieces.js";
const look = { skin: "#7a4a2b", hair: "#1d1d22", hairStyle: "side_part", eyes: "#6b5b8c", top: "#39c68b", topAccent: "#94dbbe", topStyle: "sweater", bottom: "#2b3445",
  shoes: "#e8e6e0", accessory: "glasses", accessoryColor: "#2e7d6b", lanyard: null, look: "f", facialHair: "none", bottomStyle: "shorts" };
const out = {};
const sum = (d) => { let h = 0; for (let i = 0; i < d.length; i++) h = (Math.imul(h, 31) + d[i]) | 0; return h; };
for (const [id, p] of Object.entries(PIECES)) {
  if (id.startsWith("building.") && !["building.christmas", "building.halloween"].includes(id)) continue;
  const frames = [];
  for (let f = 0; f < p.frames; f++) {
    const a = paintPiece(id, f, look), b = paintPiece(id, f, look);
    frames.push({ w: a.w, h: a.h, opaque: a.countOpaque(), same: sum(a.data) === sum(b.data), sum: sum(a.data) });
  }
  out[id] = { w: p.w, h: p.h, n: p.frames, costume: p.costume || null, frames, still: [stillFrame(p, 1, true), stillFrame(p, p.frames + 1, false)] };
}
let threw = false;
try { paintPiece("christmas.santa", 0); } catch (e) { threw = e.message; }
console.log(JSON.stringify({ out, threw }));
"""


@needs_node
def test_every_piece_is_painted_at_its_size_the_same_every_time_and_its_strip_holds_still(tmp_path):
    res = run_node(tmp_path, PIECES_RUN)
    out = res["out"]
    assert len(out) >= 110, "every piece but six of the eight buildings (the slowest to paint), which the block test draws through the gallery"
    for pid, p in out.items():
        for f in p["frames"]:
            assert (f["w"], f["h"]) == (p["w"], p["h"]), pid
            assert f["opaque"] > 0 and f["same"], f"{pid}: drawn, and the same pixels every time (no randomness a seed does not fix)"
        assert p["still"][0] == 0, f"{pid}: under reduced motion the strip stands on its first frame"
        if p["n"] > 1:
            assert len({f["sum"] for f in p["frames"]}) == p["n"], f"{pid}: each frame of a strip differs"
            assert p["still"][1] == 1 % p["n"], pid
    assert {k: v["n"] for k, v in out.items() if v["n"] > 1} == {
        "christmas.wall-lights": 2, "christmas.window": 3, "halloween.wall-lights": 2, "halloween.ghost": 2, "halloween.bat": 2, "carnival.falling-confetti": 3,
        "june.bonfire": 3, "spring.window": 3, "autumn.window": 3, "winter.window": 3,
    }
    costumes = {k: v["costume"] for k, v in out.items() if v["costume"]}
    assert costumes == {"christmas.santa": "santa", "halloween.witch": "witch", "halloween.pumpkin-hat": "pumpkin", "halloween.vampire": "vampire", "carnival.mask": "mask",
                        "carnival.frevo": "frevo", "june.straw-hat": "straw", "spring.crown": "crown", "summer.sunglasses": "sunglasses", "autumn.beanie": "beanie",
                        "winter.scarf": "scarf"}
    assert res["threw"] == "a costume piece is painted on a look"


SCENE_RUN = r"""
import { FURNITURE, PATHS, DATES, roomProps, sampleRoom, outside, BUILDING, boxOf } from "@JS@/office/art/decor/scenes.js";
const hit = (a, b) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;
const crossings = [];
for (const date of DATES) for (const p of roomProps(date)) for (const f of [...FURNITURE, ...PATHS]) if (hit(boxOf(p), f)) crossings.push([date, p.kind, f]);
const same = (a, b, box) => { for (let y = box.y; y < box.y + box.h; y++) for (let x = box.x; x < box.x + box.w; x++) { const i = (y * a.w + x) * 4; for (let c = 0; c < 4; c++) if (a.data[i + c] !== b.data[i + c]) return false; } return true; };
const plain = sampleRoom(null);
const kept = {};
for (const date of DATES) if (date !== "winter") kept[date] = FURNITURE.filter((f) => f.name !== "plant").every((f) => same(plain, sampleRoom(date), f));
const inside = { x: BUILDING.x + 8, y: 0, w: BUILDING.w - 16, h: BUILDING.h - 12 };
const bare = outside(null);
const insideKept = {};
for (const date of ["christmas", "halloween", "june", "summer"]) insideKept[date] = same(bare, outside(date), inside);
const wash = sampleRoom("winter"), noWash = sampleRoom("spring");
console.log(JSON.stringify({ crossings, kept, insideKept, kinds: DATES.map((d) => roomProps(d).map((p) => p.kind)), washDiffers: !same(wash, noWash, FURNITURE[0]) }));
"""


@needs_node
def test_decor_moves_nothing_and_props_stand_on_free_floor(tmp_path):
    out = run_node(tmp_path, SCENE_RUN)
    assert out["crossings"] == [], "a prop, a ceiling piece or a floating piece crosses a desk, a seat, the plant or the walk path"
    assert all(out["kept"].values()) and len(out["kept"]) == 7, "the desks and the seats keep every pixel on every date (winter's wash aside)"
    assert all(out["insideKept"].values()), "the building's inside is the same on every date: the outside never takes the inside's dress, nor the inside the dusk grade"
    assert out["washDiffers"], "winter lays its cool wash over the whole room"


# --- the boards' words and the block --------------------------------------------------------------------------------------------

BLOCK_RUN = r"""
import "@FAKE@";
import { createWorldDress, DRESS_BOARDS, scalePixels } from "@JS@/blocks/world-dress.js";
import { PIECES } from "@JS@/office/art/decor/pieces.js";
const calls = [];
const paint = (piece, frame, look) => { calls.push([piece, frame, look || null]); const p = PIECES[piece]; return { w: p.w, h: p.h, data: new Uint8ClampedArray(p.w * p.h * 4) }; };
const boards = DRESS_BOARDS.map((board) => {
  const { el } = createWorldDress({ board, paint });
  const t = (sel) => el.querySelector(sel).textContent;
  return {
    id: board.id, state: board.state, name: board.name, root: el.attrs.class, kicker: t(".wb-blk-dress-kicker"), title: t(".wb-blk-dress-title"), credit: t(".wb-blk-dress-credit"),
    meta: t(".wb-blk-dress-meta"),
    groups: el.querySelectorAll(".wb-blk-dress-grp").map((g) => ({ h: g.querySelector(".wb-blk-dress-h").textContent, tag: g.querySelector(".wb-blk-dress-h").tagName,
      note: g.querySelector(".wb-blk-dress-note").textContent,
      cells: g.querySelectorAll(".wb-blk-dress-cell").map((c) => { const a = c.querySelector(".wb-blk-dress-art"); return { tag: a.tagName, role: a.attrs.role, alt: a.attrs["aria-label"],
        w: Number(a.attrs.width), h: Number(a.attrs.height), piece: a.attrs["data-piece"], cap: c.querySelector(".wb-blk-dress-cap").textContent }; }) })),
    focusable: el.querySelectorAll("button").length + el.querySelectorAll("a").length + [...el.walk()].filter((n) => "tabindex" in n.attrs).length,
  };
});
const sizes = Object.fromEntries(Object.entries(PIECES).map(([k, p]) => [k, [p.w, p.h]]));
const big = scalePixels({ w: 2, h: 1, data: new Uint8ClampedArray([1, 2, 3, 4, 5, 6, 7, 8]) }, 2);
let threw = false;
try { scalePixels({ w: 1, h: 1, data: new Uint8ClampedArray(4) }, 1.5); } catch (e) { threw = e.message; }
console.log(JSON.stringify({ boards, sizes, calls, big: [...big], threw }));
"""


@needs_node
def test_each_board_is_drawn_with_its_words_and_each_picture_at_its_size(tmp_path):
    out = run_node(tmp_path, BLOCK_RUN)
    boards = out["boards"]
    assert [b["state"] for b in boards] == STATES
    cells = []
    for b in boards:
        name, title, groups = BOARDS[b["id"]]
        assert (b["name"], b["title"], b["kicker"]) == (name, title, KICKER)
        assert b["root"] == "wb-blk wb-blk-dress"
        assert [(g["h"], len(g["cells"])) for g in b["groups"]] == groups
        assert all(g["tag"] == "H4" and g["note"] for g in b["groups"])
        assert b["credit"].endswith("(MIT, copyright 2026 Márcio Junior), commit faa1a01") or "MIT, copyright 2026 Márcio Junior), commit faa1a01" in b["credit"]
        assert b["focusable"] == 0, "the pictures are images, not controls: nothing takes the focus"
        for g in b["groups"]:
            for c in g["cells"]:
                cells.append(c)
                assert c["tag"] == "CANVAS" and c["role"] == "img" and c["alt"], c
                w, h = out["sizes"][c["piece"]]
                size = re.search(r"(\d+) × (\d+) px$", c["cap"])
                assert size and (int(size.group(1)), int(size.group(2))) == (w, h), f"{c['cap']!r} is the size of {c['piece']}"
                scale = c["w"] // w
                assert c["w"] == w * scale and c["h"] == h * scale and scale in (1, 2, 4), c
                expected = 1 if c["piece"].startswith("building.") else 2 if c["piece"].startswith("room.") else 4
                assert scale == expected, c
    assert len(cells) == 171 and len(out["calls"]) == 171
    for cap, alt in SAMPLE:
        assert any(c["cap"] == cap and c["alt"] == alt for c in cells), (cap, alt)
    # the frames of a strip and the figures of a costume are the boards' own
    assert ["halloween.ghost", 1, None] in out["calls"] and ["carnival.falling-confetti", 2, None] in out["calls"]
    assert ["christmas.santa", 0, "ada"] in out["calls"] and ["winter.scarf", 0, "clara"] in out["calls"]
    winter = next(b for b in boards if b["id"] == "ub-29")
    assert "#b9d3f5 at 7 percent alpha" in winter["meta"], "the copy is joined back to the board's words"
    assert next(b for b in boards if b["id"] == "ub-31")["meta"].endswith("Dark pane only: both panes would pass the 8000 px cap.")
    assert out["big"] == [1, 2, 3, 4, 1, 2, 3, 4, 5, 6, 7, 8, 5, 6, 7, 8] * 2
    assert out["threw"] == "a picture is shown at a whole-number scale"


# --- the date ------------------------------------------------------------------------------------------------------------------

DATE_RUN = r"""
import { dressOn, easter, holidayOn, seasonOn } from "@JS@/blocks/world-dress-date.js";
const d = (y, m, dd) => ({ y, m, d: dd });
const pt = [d(2027, 12, 20), d(2027, 12, 27), d(2027, 2, 6), d(2027, 6, 15), d(2027, 10, 15)].map((x) => holidayOn(x, "pt-BR"));
const en = [d(2027, 12, 20), d(2027, 12, 27), d(2027, 2, 6), d(2027, 6, 15), d(2027, 10, 15)].map((x) => holidayOn(x, "en"));
const carnival = [d(2027, 2, 5), d(2027, 2, 6), d(2027, 2, 9), d(2027, 2, 10), d(2027, 2, 11)].map((x) => holidayOn(x, "pt-BR"));
const july = [seasonOn(d(2027, 7, 15), "south"), seasonOn(d(2027, 7, 15), "north"), seasonOn(d(2027, 7, 15), null)];
const edges = [d(2027, 2, 28), d(2027, 3, 1), d(2027, 5, 31), d(2027, 6, 1), d(2027, 8, 31), d(2027, 9, 1), d(2027, 11, 30), d(2027, 12, 1)].map((x) => seasonOn(x, "north"));
const junina = dressOn(d(2027, 6, 15), { lang: "pt-BR", hemisphere: "south" });
const none = dressOn(d(2027, 12, 20), { lang: "pt-BR", hemisphere: "south", setting: "none" });
const other = dressOn(d(2027, 12, 20), { lang: "fr", hemisphere: "north" });
const tags = ["pt-BR", "pt-br", "PT-BR", "pt", "en", "en-US", "en-GB", "EN", "fr", "fr-CA", "ptx", ""];
const tagged = Object.fromEntries(tags.map((t) => [t, [holidayOn(d(2027, 6, 15), t), holidayOn(d(2027, 10, 15), t), holidayOn(d(2027, 12, 20), t)]]));
console.log(JSON.stringify({ tagged, pt, en, carnival, july, edges, junina, none, other, easter: [easter(2027), easter(2024), easter(2025)] }));
"""


@needs_node
def test_the_dress_of_a_date(tmp_path):
    out = run_node(tmp_path, DATE_RUN)
    assert out["pt"] == ["christmas", None, "carnival", "festa-junina", None], "AC-49, pt-BR"
    assert out["en"] == ["christmas", None, None, None, "halloween"], "AC-49, en"
    assert out["carnival"] == [None, "carnival", "carnival", "carnival", None], "from the Saturday before Carnival Tuesday to Ash Wednesday (EDGE-32)"
    assert out["july"] == ["winter", "summer", None], "AC-48: the southern winter, the northern summer, no season with no hemisphere"
    assert out["edges"] == ["winter", "spring", "spring", "summer", "summer", "autumn", "autumn", "winter"], "seasons start on 1 March, 1 June, 1 September, 1 December"
    assert out["junina"] == "festa-junina", "a holiday and a season never mix: Festa Junina in the southern winter draws no winter (EDGE-33)"
    assert out["none"] is None and out["other"] == "winter", "none draws nothing; a language with no holidays keeps its season"
    pt, en, none = ["festa-junina", None, "christmas"], [None, "halloween", "christmas"], [None, None, None]
    assert out["tagged"] == {"pt-BR": pt, "pt-br": pt, "PT-BR": pt, "pt": pt, "en": en, "en-US": en, "en-GB": en, "EN": en,
                             "fr": none, "fr-CA": none, "ptx": none, "": none}, "a tag counts by its primary subtag, in any case"
    assert out["easter"] == [{"y": 2027, "m": 3, "d": 28}, {"y": 2024, "m": 3, "d": 31}, {"y": 2025, "m": 4, "d": 20}]


# --- the gallery ---------------------------------------------------------------------------------------------------------------

GALLERY = r"""
import "@FAKE@";
import { buildGallery } from "@DEMO@/gallery.js";
const main = document.createElement("main");
buildGallery(main, ["ub-22"]);
const section = main.querySelector("#ub-22");
const col = (cls) => section.querySelectorAll(`.${cls} .wb-gal-cell`).map((c) => ({ state: c.attrs["data-state"], cap: c.querySelector("figcaption").textContent,
  root: c.children[0].attrs.class, canvases: c.querySelectorAll("canvas").length }));
console.log(JSON.stringify({ title: section.querySelector("h2").textContent, dark: col("wb-gal-dark"), light: col("wb-gal-light") }));
"""


@needs_node
def test_the_gallery_draws_every_board_in_dark_and_light(tmp_path):
    assert [s for s in EXPECTED_STATES if s.split("/")[0] in {b for b in BOARDS}] == STATES
    out = run_node(tmp_path, GALLERY.replace("@DEMO@", (INTERFACE / "demo").as_uri()))
    assert out["title"] == "UB-22 to UB-31 · Holiday, season and outdoor pieces"
    for column in (out["dark"], out["light"]):
        assert [c["state"] for c in column] == STATES
        assert [c["cap"] for c in column] == [BOARDS[s.split("/")[0]][0] for s in STATES]
        assert all(c["root"] == "wb-blk wb-blk-dress" for c in column)
        assert sum(c["canvases"] for c in column) == 171


def test_the_gallery_section_is_one_module_of_its_own():
    gallery = (INTERFACE / "demo" / "gallery.js").read_text(encoding="utf-8")
    assert gallery.count("gallery-world_dress.js") == 1 and gallery.count("WORLD_DRESS_BLOCK") == 2
    own = (INTERFACE / "demo" / "gallery-world_dress.js").read_text(encoding="utf-8")
    assert "@" not in own and "https://" not in own and "http://" not in own
    assert 'from "./gallery-data.js"' in own and "LOOKS" in own, "the figures are the gallery's fictional Ada, Bruno and Clara"
