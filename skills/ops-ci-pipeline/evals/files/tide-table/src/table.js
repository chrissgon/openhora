export function row({ time, height }) {
  return `<tr><td>${time}</td><td>${height.toFixed(1)} m</td></tr>`;
}

export function table(tides) {
  return `<table>${tides.map(row).join("")}</table>`;
}
