import assert from "node:assert/strict";
import { test } from "node:test";
import { familyFare, fare } from "../src/fare.js";

test("an adult pays the full fare", () => {
  assert.equal(fare(30, 1000), 1000);
});

test("a small child pays half", () => {
  assert.equal(fare(5, 1000), 500);
});

test("a family pays the sum", () => {
  assert.equal(familyFare([30, 5], 1000), 1500);
});
