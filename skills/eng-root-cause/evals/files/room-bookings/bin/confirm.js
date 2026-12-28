import { readFileSync } from "node:fs";
import { endTime } from "../src/confirmation.js";

const bookings = JSON.parse(readFileSync(new URL("../data/bookings.json", import.meta.url), "utf8"));
const booking = bookings.find((entry) => entry.id === Number(process.argv[2]));
if (!booking) {
  console.error(`no booking ${process.argv[2]}`);
  process.exit(1);
}
console.log(`${booking.room}: ${booking.start} to ${endTime(booking.start, booking.length)}`);
