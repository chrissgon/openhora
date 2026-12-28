import assert from "node:assert/strict";
import { test } from "node:test";
import { smallPrice } from "../src/small.js";

test("a parcel of 300 g costs 4.00", () => {
  assert.equal(smallPrice(300), 400);
});
