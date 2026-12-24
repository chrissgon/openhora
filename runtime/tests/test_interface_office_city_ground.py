"""Tests of the city's ground with the parks, gardens and square of CITY-LOOK CL2b composed on it: the features a real plan makes are plain data the painter
takes, and the low ground follows the halved 1:1 ground over every park template, a project block and the square. No browser: the pure modules run under Node.

Run: uv run --with pytest==9.1.1 pytest runtime/tests/test_interface_office_city_ground.py
"""
from __future__ import annotations

from interface_kit import needs_node, run_lobby_node as run_node

HEAD = r"""
import { featureOps, paintCityLow, paintGroundTile } from "@JS@/office/art/city/ground.js";
import { halve } from "@JS@/office/art/city/mip.js";
import { cityPlan, partsOf } from "@JS@/office/city/plan.js";
import { blockDecor } from "@JS@/office/city/compose.js";
import { PARK_TEMPLATES, parkTemplate } from "@JS@/office/city/templates.js";
import { PixelBuf } from "@JS@/office/art/core/pixbuf.js";
const plan = cityPlan(Array.from({ length: 6 }, (_, i) => ({ id: "p" + i, cols: [3, 5, 8][i % 3] })));
"""


@needs_node
def test_every_feature_of_a_city_is_plain_data_that_becomes_plain_data_operations(tmp_path):
    out = run_node(tmp_path, HEAD + r"""
const plain = (v) => typeof v !== "function" && (v === null || typeof v !== "object" || Object.values(v).every(plain));
const kinds = new Set(), bad = [];
for (const blk of plan.blocks) for (const f of blockDecor(plan, blk.b, null).features) {
  kinds.add(f.f);
  const ops = featureOps(f);
  if (!ops.length || !plain(f) || !plain(ops) || JSON.stringify(featureOps(JSON.parse(JSON.stringify(f)))) !== JSON.stringify(ops)) bad.push(f.f);
}
console.log(JSON.stringify({ kinds: [...kinds].sort(), bad: bad.slice(0, 5) }));
""")
    assert out["kinds"] == sorted(["shadow", "paving", "lawn", "stripes", "meadow", "paths", "walk", "pond", "deck", "bed", "treebed"])
    assert out["bad"] == []


@needs_node
def test_the_low_ground_follows_the_halved_one_over_every_park_template_a_project_and_the_square(tmp_path):
    out = run_node(tmp_path, HEAD + r"""
const blocks = {};
for (const blk of plan.blocks) {
  if (blk.kind === "park") blocks["park " + parkTemplate(blk.b)] ??= blk;
  else blocks[blk.kind] ??= blk;
}
const res = {};
for (const [name, blk] of Object.entries(blocks)) {
  // the block's west 2048 px, or for the square its middle
  const x = name === "square" ? blk.x + 704 : blk.x;
  const tx0 = Math.floor(x / 512), ty0 = Math.floor(blk.y / 512), rect = { x: tx0 * 512, y: ty0 * 512, w: 2048, h: 1024 };
  const full = new PixelBuf(2048, 1024);
  for (let j = 0; j < 2; j++) for (let i = 0; i < 4; i++) full.draw(paintGroundTile({ tx: tx0 + i, ty: ty0 + j, slice: plan, dress: null }), i * 512, j * 512);
  const q = halve(halve(full)), low = paintCityLow(plan, null, 1 / 4, rect);
  const mean = (b, x0, y0) => { const r = [0, 0, 0]; for (let y = y0; y < y0 + 16; y++) for (let x1 = x0; x1 < x0 + 16; x1++) { const k = (y * b.w + x1) * 4; for (let c = 0; c < 3; c++) r[c] += b.data[k + c]; } return r.map((v) => v / 256); };
  let worst = 0, sum = 0, n = 0;
  for (let by = 0; by + 16 <= q.h; by += 16) for (let bx = 0; bx + 16 <= q.w; bx += 16) {
    const a = mean(q, bx, by), b = mean(low, bx, by), d = Math.max(...a.map((v, i) => Math.abs(v - b[i])));
    worst = Math.max(worst, d); sum += d; n++;
  }
  res[name] = [worst, sum / n];
}
console.log(JSON.stringify({ res, names: Object.keys(res).sort(), templates: PARK_TEMPLATES.map((t) => "park " + t) }));
""")
    assert set(out["names"]) == set(out["templates"]) | {"project", "square"}, out["names"]
    for name, (worst, average) in out["res"].items():
        assert worst <= 13 and average <= 4, (name, worst, average)
