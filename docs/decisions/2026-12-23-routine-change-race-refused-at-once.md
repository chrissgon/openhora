## 2026-12-23: a change of a routine that meets another change is refused and writes nothing (ROUTINE-CHANGE-RACE, #1372)

**The decision.** `routine_change` of the store takes `read`, the row the runtime worked the new fields out from, and compares it with the stored row inside its own write transaction, as `routine_approve` does since #1368. When they differ, nothing is written and the person reads that the routine was changed somewhere else at the same moment, that this change was not saved, and what to do. So a consent, a flow or an argument that another change cleared or replaced is never written back.

**Refused at once, not worked out again.** Working it out again would repeat every check of the operation (the flow, the limits of a messaging app, the providers, the consent) on a row the person has not seen, and would still need the refusal for a second meeting. A consent given in the same call would also land on a model that another change had just chosen. Refusing is the smaller change and the safer one; its cost is that the person makes the change again, in a case that is rare.

**Any move counts as a change.** An approval, a pause or a stop made between the read and the write refuses the change too, even though it alters no field the change works from. An approval just given is then not cleared by a change that did not know of it. A cancelled routine keeps its own sentence.

**What stays open.** Only what happens between the read and the write of one call is seen. A page or a terminal that shows an old state and sends a change later is not refused: the change is worked out from the routine as it is then. A consent sent from such a page is recorded for the model the routine has at that moment; the approval that must follow shows that model.
