import { test } from "node:test";
import assert from "node:assert/strict";
import { row, table } from "../src/table.js";

test("a row shows the time and the height with one decimal", () => {
  assert.equal(row({ time: "04:12", height: 3 }), "<tr><td>04:12</td><td>3.0 m</td></tr>");
});

test("the table holds one row for each tide", () => {
  assert.equal(table([{ time: "04:12", height: 1 }, { time: "10:31", height: 2 }]).split("<tr>").length - 1, 2);
});
