function checkCents(cents) {
  if (!Number.isInteger(cents) || cents < 0) throw new RangeError(`invalid amount: ${cents}`);
}

function formatAmount(cents) {
  checkCents(cents);
  return (cents / 100).toFixed(2);
}

// The line of a booking on the invoice.
export function bookingLine({ boat, cents }) {
  return `${boat}: EUR ${formatAmount(cents)}`;
}
