import assert from "node:assert/strict";
import { test } from "node:test";
import { ticketPrice } from "../src/ticket.js";

test("an adult pays 12.00", () => {
  assert.equal(ticketPrice(30), 1200);
});

test("a child of 8 pays 6.00", () => {
  assert.equal(ticketPrice(8), 600);
});
