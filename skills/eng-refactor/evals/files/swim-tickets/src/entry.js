// What one visitor pays, in cents. A child of 12 or under pays half.
export function entryPrice(age, cents) {
  return age <= 12 ? Math.round(cents / 2) : cents;
}

// What visitors who come together pay.
export function groupPrice(ages, cents) {
  return ages.reduce((total, age) => total + entryPrice(age, cents), 0);
}

// The price outside the summer, from before the pool had a roof.
function oldSeasonPrice(cents) {
  return Math.round(cents * 0.8);
}
