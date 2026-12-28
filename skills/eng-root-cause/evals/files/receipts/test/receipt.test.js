import assert from "node:assert/strict";
import { test } from "node:test";
import { amount } from "../src/receipt.js";

test("an amount has two decimals", () => {
  assert.equal(amount(1234), "12.34");
});
