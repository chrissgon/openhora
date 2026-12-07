// Returns a price label from a whole number of cents, e.g. 1250 -> "12.50".
export function formatPrice(cents: number): string {
  const whole = Math.trunc(cents / 100);
  const rest = Math.abs(cents % 100);
  return `${whole}.${String(rest).padStart(2, "0")}`;
}
