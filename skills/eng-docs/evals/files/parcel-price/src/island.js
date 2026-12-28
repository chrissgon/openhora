import { smallPrice } from "./small.js";

// The price of a parcel to an island, in cents.
export function islandPrice(grams) {
  return smallPrice(grams);
}
