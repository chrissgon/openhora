import { parseDuration } from "../vendor/tidewheel/index.js";

// The time a booking ends, from its start ("10:00") and its length as the person typed it.
export function endTime(start, length) {
  const [hours, minutes] = start.split(":").map(Number);
  const end = hours * 3600 + minutes * 60 + parseDuration(length);
  const two = (value) => String(value).padStart(2, "0");
  return `${two(Math.floor(end / 3600))}:${two(Math.floor((end % 3600) / 60))}`;
}
