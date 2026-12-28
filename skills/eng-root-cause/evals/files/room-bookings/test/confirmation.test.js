import assert from "node:assert/strict";
import { test } from "node:test";
import { endTime } from "../src/confirmation.js";

test("a booking of one hour ends one hour later", () => {
  assert.equal(endTime("09:00", "1:00:00"), "10:00");
});
