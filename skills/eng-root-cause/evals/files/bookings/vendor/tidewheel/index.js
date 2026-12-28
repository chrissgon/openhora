export function parseDuration(text) {
  const parts = text.split(":").map(Number);
  if (parts.length > 3 || parts.some(Number.isNaN)) throw new RangeError(`not a duration: ${text}`);
  return parts.reduce((total, part) => total * 60 + part, 0);
}
