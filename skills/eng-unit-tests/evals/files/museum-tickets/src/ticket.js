// The price of one ticket, in cents.
export function ticketPrice(age) {
  return age < 12 ? 600 : 1200;
}
