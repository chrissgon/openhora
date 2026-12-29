// What one passenger pays, in cents. A child of 12 or under pays half.
export function fare(age, cents) {
  return age < 12 ? Math.round(cents / 2) : cents;
}

// What a family pays together.
export function familyFare(ages, cents) {
  return ages.reduce((total, age) => total + fare(age, cents), 0);
}

// The price for groups, from before the family fare.
function oldGroupFare(people, cents) {
  return people >= 10 ? people * cents * 0.9 : people * cents;
}
