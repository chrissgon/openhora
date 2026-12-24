## 2026-12-24: typed brakes run at once while the planning agent answers (brake; #1414)

A typed `/cancel`, `/stop-task` or `/retry` (with its number) is started as a job labelled with its own name. Its row calls no model, so it takes no model slot and runs while the planning agent holds it. It still runs `say`, so the rights, the record of who acted and the reply do not change. `messaging_bridge.SLOT_FREE_COMMANDS` and `slot_free`.

**Rule.** Only a command that stops work, or undoes a stop, skips the slot. `/progress`, `/status` and the others keep "Still working on the last message.". `/retry` is in: it only marks the task ready, it starts no run, asked in words it already ran with the slot held, and it is how a person undoes a wrong stop.

**Buttons.** No button is a brake by itself. Approve, Reject and Release of a card, and Yes and No of "Shall I go ahead?", already take no slot; the Yes of a question that calls a model does.

**Rejected:** keeping the command in the queue (a brake behind the run it should stop is of no use); letting every command that calls no model skip the slot (more than the problem asks for).

**Known, not fixed here.** Of two brakes at once on a run that takes long to end, the second is refused because the first holds the request's effect lock: the reason it gives (an effect is executing) is false, and on a phone that is not in English it is only the general sentence of a failure. Every shell does this today; it has an issue of its own (#1432).
