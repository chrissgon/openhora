## 2026-12-23: a WhatsApp message that Meta accepts and then does not deliver is told of (CLOUD-FAILED; #1387)

**The decision.** The provider `whatsapp-cloud` turns every `failed` status of a message it sent into the protocol event `undelivered`: Meta's code and one word of a closed list of causes. The bridge keeps one record for each platform (`messaging-<platform>-delivery.json`, state folder) with one entry for a run of the same failure, and shows it in its log, in the `messaging` state of the local service and in `scripts/doctor.py --unattended`. The closed window (131047) keeps its own path. Nothing is sent again.

**The codes.** Only those Meta's error page names (developers.facebook.com/docs/whatsapp/cloud-api/support/error-codes, read 2026-12-23), grouped by what a person can look at. Any other code is `unknown` and is shown as it is. The map from code to cause is in the provider, and the sentences are in the runtime, which names no platform's code.

**What ends a failure.** Meta's status `delivered`, or `read`, of a message sent after the failed one (developers.facebook.com, "status messages webhook", read 2026-12-23: a message read at once gets no `delivered`). A failure that reaches everyone (payment, account, number, access, limit, rate, the service) ends with a message to anyone. One that may be of a single person, and an unknown code, ends only with a message to that person, so that a message to someone else does not hide it.

**The cost of keeping no chat in the record.** Which person a failure belongs to is only in the provider's memory. After a restart the first message that arrives, to anyone, ends what was recorded before it. If the failure goes on, the next failed message opens a new entry.

**The sentences.** "WhatsApp is not delivering messages" is said only of a failure that reaches everyone. A person who blocked the number, or has no WhatsApp, is "A message to one person was not delivered". A code that is not known points to WhatsApp's own help.

**Bounds.** 20 entries, what is over leaving first; one log line for a run of a failure, at most one an hour for a code. A record that could not be written is tried again every minute.

**Rejected.** A kind of the event `error`: those are the state of the connection, and this is not. A hash of the chat in the record: a phone number is easily found from its hash. Ending a failure after a time: nothing proves it. Telling the person on the app: the app is what fails.

**Open.** The page draws no words for it yet (the service serves the field). `whatsapp-twilio` has the same gap (it reads only 63016) and is to be removed (#1367). A failure of a message sent before the provider was started again is not matched.
