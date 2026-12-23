## 2026-12-23: Three lines a stop of the messaging bridge dropped are told of too (LISTEN-STOP; completes issue 1327)

Corrects two of the known limits of `2026-12-23-listen-stop.md`, which `runtime/messaging_bridge.py` left open.

**What changes.** A line the bridge already had when the stop began is told of through `Bridge.tell_stopped` in three more places: a plain line the interpreter was reading (`say_queue`, which dropped it with no word), a kept line that meets a busy router, and a kept line that is being started (both were told, but a sentence that could not go out was lost). When the sentence cannot go out, `StopBridge` keeps the chat and the next start tells it.

**Why "send it again" is safe there.** In each place nothing of the line was done: the start of the job is refused before its thread exists, the interpreter handed the line back with nothing stored, and a busy router refuses a line before anything of it is stored. No line is served later by the bridge itself.

**What it costs.** The sentence goes out in the job that held the line, so a stop waits for that one send, inside the 120 s it already gives the jobs.

**Still open.** The other known limits of `2026-12-23-listen-stop.md` stand.
