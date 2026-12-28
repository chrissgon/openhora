// An amount in cents as it is printed, e.g. 1234 gives "12.34".
export function amount(cents) {
  const whole = Math.floor(cents / 100);
  const rest = String(cents % 100).padStart(2, "0");
  return `${whole}.${rest}`;
}

export function receipt(order) {
  const lines = order.lines.map((line) => `${line.item}  ${amount(line.cents)}`);
  const total = order.lines.reduce((sum, line) => sum + line.cents, 0);
  return [`Order ${order.id}`, ...lines, `Total  ${amount(total)}`].join("\n");
}
