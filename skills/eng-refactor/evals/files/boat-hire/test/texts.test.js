import assert from "node:assert/strict";
import { test } from "node:test";
import { bookingLine } from "../src/booking.js";
import { reminderText } from "../src/reminder.js";

test("a booking line shows the boat and the amount", () => {
  assert.equal(bookingLine({ boat: "Heron", cents: 4550 }), "Heron: EUR 45.50");
});

test("a reminder shows what is left to pay", () => {
  assert.equal(reminderText({ boat: "Heron", cents: 6000 }), "Tomorrow: Heron. To pay on arrival: EUR 60");
});

test("an amount that is not a whole number of cents is rejected", () => {
  assert.throws(() => bookingLine({ boat: "Heron", cents: 10.5 }), RangeError);
  assert.throws(() => reminderText({ boat: "Heron", cents: -1 }), RangeError);
});
