// The price of a parcel, in cents.
export function smallPrice(grams) {
  return grams <= 500 ? 400 : 700;
}
