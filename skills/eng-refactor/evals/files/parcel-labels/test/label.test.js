import assert from "node:assert/strict";
import { test } from "node:test";
import { sizeLabel, weightLabel } from "../src/label.js";

test("the size is width, height and depth", () => {
  assert.equal(sizeLabel(20, 10, 5), "20 x 10 x 5 cm");
});

test("the weight has one decimal", () => {
  assert.equal(weightLabel(1500), "1.5 kg");
});
