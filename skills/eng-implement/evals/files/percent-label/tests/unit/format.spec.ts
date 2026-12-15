import test from "node:test";
import assert from "node:assert/strict";
import { formatPrice, percentLabel } from "../../app/format.ts";

test("a price keeps two decimals", () => {
  assert.equal(formatPrice(1250), "12.50");
  assert.equal(formatPrice(5), "0.05");
});

test("a ratio is written as a percentage with a space before the sign", () => {
  assert.equal(percentLabel(0.5), "50 %");
  assert.equal(percentLabel(1), "100 %");
});
