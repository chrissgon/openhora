import assert from "node:assert/strict";
import { test } from "node:test";
import { entryPrice, groupPrice } from "../src/entry.js";

test("an adult pays the full price", () => {
  assert.equal(entryPrice(30, 1000), 1000);
});

test("a child of 12 pays half", () => {
  assert.equal(entryPrice(12, 1000), 500);
});

test("a group pays the sum", () => {
  assert.equal(groupPrice([30, 8], 1000), 1500);
});
