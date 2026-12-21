"""Tests of the calendar of the world's dress (DRESS-1): the pixels of the eight dresses, the calendar's rules, the hemisphere, the models that read the
one rule, the costumes, the mounts, a festivity added with one art module and one row, and the purity of the dress modules. Offline: Node and the
shared fake document.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_dress_calendar.py
"""
from __future__ import annotations

from test_interface_blocks import needs_node, run_node

# (width, height, hash) of outside(date) and sampleRoom(date), read on the base before the refactor
PIXELS = {
    "null": {"outside": [1344, 584, -1880417501], "room": [192, 160, 1481177900]},
    "christmas": {"outside": [1344, 584, -1620037075], "room": [192, 160, -780880368]},
    "halloween": {"outside": [1344, 584, 768889788], "room": [192, 160, -1050179800]},
    "carnival": {"outside": [1344, 584, -998500111], "room": [192, 160, -1632372076]},
    "june": {"outside": [1344, 584, -1862697015], "room": [192, 160, -1126959475]},
    "spring": {"outside": [1344, 584, 1407494948], "room": [192, 160, 1795159350]},
    "summer": {"outside": [1344, 584, -1447329477], "room": [192, 160, -1268147500]},
    "autumn": {"outside": [1344, 584, -1823909317], "room": [192, 160, 1302092725]},
    "winter": {"outside": [1344, 584, 1005477408], "room": [192, 160, 1507793195]},
}

PIXELS_RUN = r"""
import { outside, sampleRoom, DATES } from "@JS@/office/art/decor/scenes.js";
const sum = (d) => { let h = 0; for (let i = 0; i < d.length; i++) h = (Math.imul(h, 31) + d[i]) | 0; return h; };
const out = {};
for (const date of [null, ...DATES]) {
  const o = outside(date), r = sampleRoom(date);
  out[String(date)] = { outside: [o.w, o.h, sum(o.data)], room: [r.w, r.h, sum(r.data)] };
}
console.log(JSON.stringify(out));
"""


@needs_node
def test_the_eight_dresses_keep_their_pixels(tmp_path):
    out = run_node(tmp_path, PIXELS_RUN)
    assert out == PIXELS
