## 2026-12-23: an approval of a routine is written only on the row it was read from (ROUTINE-APPROVE-RACE, #1368)

**The decision.** `routine_approve` of the store takes `read`, the row the runtime computed the hash from, and compares it with the stored row inside its own write transaction, as `routine_fire` compares the approved hash. When they differ, nothing is written. The runtime then reads the routine once more, only to word the refusal: the sentence that exists, with the hash of the content now.

**The whole row, not `updated_at` alone.** Two writes can carry the same stamp (a clock that is set back, a coarse clock), so every field is compared. No column was added.

**A pause counts as a change.** A routine paused during its approval stays paused, and one cancelled stays cancelled. The content is the same after a pause, so the hash sentence would be false; the store's own is said: "routine N changed while it was being approved (it is paused now): nothing was approved". A routine that was already paused when the approval read it is approved, as before.

**What stays open.** The hash also covers what is outside the row (the flow's file, the skills, the instructions, the project's default model). A change of those between the read and the write is not seen here; the fire compares the hash again and stops the routine, as before. Of two approvals of the same content at the same moment, the second is refused and says that the routine is active now.
