## 2026-12-23: Two lines a stop of the messaging bridge dropped are told of too (LISTEN-STOP; completes issue 1327)

Corrects two of the known limits of `2026-12-23-listen-stop.md`, which `runtime/messaging_bridge.py` left open.

**What changes.** Two more places use `Bridge.tell_stopped`: a plain line the interpreter was reading when the stop began (`say_queue`, which dropped it with no word), and a kept line that was being started (`_drain`, which told the chat, but a sentence that could not go out was lost). When the sentence cannot go out, `StopBridge` keeps the chat and the next start tells it.

**Why "send it again" is safe there.** The start of the job is refused before the job exists, and the interpreter hands a line back with no message and no request stored.

**What it costs.** The sentence goes out in the job that had the line, so a stop waits for that one send, inside the 120 s it already gives the jobs.

**Left as it was: a kept line that meets a busy router during the stop.** Its chat is told at once, and when that send fails it is not told later. The router is asked twice whether it is free. When another shell takes it between the two (a request from the local page, say), the person's request is already recorded, and sending it again makes a second one. A notice at the next start would add to that. The repair is to take the router before the request is recorded, in the operations layer: an item of its own, since the same gap also exists outside a stop, where the bridge tries the line again by itself.

**Still open**, with the other limits of `2026-12-23-listen-stop.md`:

- A kept line whose earlier try ended in that gap can be told "send it again" by any of the sentences of a stop.
- A new line that meets the busy router during the stop gets "Send it again in a moment"; when that send fails, the chat is not told later.
- An act said in words ("release 5"), or the act that follows a file being held, is dropped with no word when the stop falls between the reading and the act (`Bridge.start`). Nothing of the act was done.
