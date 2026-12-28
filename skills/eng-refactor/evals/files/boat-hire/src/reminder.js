function checkCents(cents) {
  if (!Number.isInteger(cents) || cents < 0) throw new RangeError(`invalid amount: ${cents}`);
}

function formatAmount(cents) {
  checkCents(cents);
  return (cents / 100).toFixed(2).replace(".00", "");
}

// The text message sent the day before the trip.
export function reminderText({ boat, cents }) {
  return `Tomorrow: ${boat}. To pay on arrival: EUR ${formatAmount(cents)}`;
}
