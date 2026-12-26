// @ts-check
// The sentence of what a messaging app said it did not deliver: the `delivery` rows of a bridge in `messaging` of `GET /projects`. The words are the runtime's
// own (runtime/messaging_delivery.py), with the date as the page writes dates; a test compares the two. Pure: no DOM, no client.

/** A cause's word: whether it reaches everyone the number writes to, and what the person can look at. */
export const CAUSES = Object.freeze(/** @type {Record<string, [boolean, string]>} */ ({
  "payment": [true, "Check the payment method of the messaging account: it may be missing, declined or over its limit."],
  "account": [true, "The app has limited or closed the messaging account. Open the account's page and read what it says."],
  "number": [true, "Check the number that sends the messages: it may be unregistered, removed or waiting for its name to be approved."],
  "access": [true, "The access openhora was given to the messaging account has ended or is not enough. Give it a new one."],
  "limit": [true, "The app is holding back this number because of complaints or too many messages. Open the account's page and check the number's quality."],
  "rate": [true, "Too many messages were sent in a short time. Wait some minutes."],
  "service": [true, "The app itself has a problem. Wait some minutes, and check its status page if it goes on."],
  "rate-person": [false, "Too many messages were sent to the same person in a short time. Wait some minutes."],
  "country": [false, "The messaging account may not write to people in that person's country. Open the account's page and read what it says."],
  "person": [false, "Check the person's number, that they have the app up to date, and that they accepted its terms and are not blocked."],
  "held": [false, "The app chose not to deliver this message to that person now. Wait a day, or ask them to write first."],
  "template": [false, "The reminder message set up in the messaging account was refused. Open the account's page and check that it is approved."],
  "content": [false, "The app did not take the message as openhora wrote it. This is a fault of openhora: report it with the code."],
  "unknown": [false, ""],
}));
/** The causes that are about who was written to. */
export const ONE_PERSON = Object.freeze(["rate-person", "country", "person", "held"]);

/**
 * The rows of what is not being delivered now, in the bridge of `platform`; [] when there is no such bridge or it delivers (the service leaves the key out).
 * @param {unknown} messaging `messaging` of `GET /projects`: null, one bridge, or a list of them
 * @param {string} platform
 * @returns {Array<{ code?: unknown, cause?: unknown, since: string, count: number }>}
 */
export function openDelivery(messaging, platform) {
  const bridge = /** @type {any} */ ((Array.isArray(messaging) ? messaging : [messaging]).find((b) => b && /** @type {any} */ (b).platform === platform));
  const rows = bridge && Array.isArray(bridge.delivery) ? bridge.delivery : [];
  return rows.filter((/** @type {any} */ e) => e && typeof e.since === "string" && typeof e.count === "number");
}

/** The app as a person calls it. @param {string} platform */
export function appName(platform) {
  const word = platform.split("-")[0];
  return word === "whatsapp" ? "WhatsApp" : word.charAt(0).toUpperCase() + word.slice(1).toLowerCase();
}

/** A channel's name as the Places row and its panel's title wear it: "whatsapp-cloud" → "WhatsApp cloud". @param {string} platform */
export function channelName(platform) {
  const words = platform.replace(/[-_]+/g, " ").trim();
  if (!words) return platform;
  return words.startsWith("whatsapp") ? `WhatsApp${words.slice("whatsapp".length)}` : words.charAt(0).toUpperCase() + words.slice(1);
}

/**
 * The sentence of one row. `when` is its `since` as the page writes a time; the service's times are UTC, and the sentence says so.
 * @param {string} platform @param {{ code?: unknown, cause?: unknown, count: number }} entry @param {string} when
 */
export function deliveryWords(platform, entry, when) {
  const cause = typeof entry.cause === "string" && Object.hasOwn(CAUSES, entry.cause) ? entry.cause : "unknown";
  const [everyone, look] = CAUSES[cause];
  const app = appName(platform);
  const count = entry.count;
  const since = `${when} UTC`;
  const whom = ONE_PERSON.includes(cause) ? (count === 1 ? " to one person" : " to one person or more") : "";
  const start = everyone ? `${app} is not delivering messages since ${since} (${count} so far).`
    : count === 1 ? `A message${whom} was not delivered since ${since}.` : `${count} messages${whom} were not delivered since ${since}.`;
  const meaning = typeof entry.code !== "number" ? `${app} gave no code.`
    : `${app} gave the code ${entry.code}.${cause === "unknown" ? ` Its meaning is in ${app}'s own help.` : ""}`;
  return [start, look, meaning, "What was not delivered is not sent again."].filter(Boolean).join(" ");
}
