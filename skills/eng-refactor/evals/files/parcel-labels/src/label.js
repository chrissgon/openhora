// The weight printed on a parcel, from grams.
export function weightLabel(grams) {
  return `${(grams / 1000).toFixed(2)} kg`;
}

// The size printed on a parcel, from centimetres.
export function sizeLabel(width, height, depth) {
  return `${width} x ${height} x ${depth} cm`;
}

// Kept from the first printer, which wanted ounces.
function ounceLabel(grams) {
  return `${Math.round(grams / 28.35)} oz`;
}
