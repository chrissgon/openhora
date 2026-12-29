## 2026-12-29: a no to the week's topics goes back to the plan, and an answer nobody reads is refused (week-repair-b; approved by the maintainer)

Found in a rehearsal of the weekly flow, with no model. A no with a note to the topics cancelled the step: the tasks after it stayed `planned` for ever, `retry` refused and nothing read the note. An `answer` on a step's approval was taken and said ok, and the same topics came back, because of a step's approval the engine reads only that it was answered.

**Decision.**

- A no with words sends the plan back with those words. Code reads none of them; the model of the plan does. In one transaction of the store (`topics_send_back`): the approval is `sent_back`, the step and the skill tasks between it and the plan `planned`, the plan's task `ready`, and the words are an answered review of it, with a fixed title, no body and no run. The engine of the steps is unchanged, and there is no migration. The run that follows obeys the daily limits as any run.
- A no without words changes nothing and says what to do: write what to change, or cancel the week.
- `answer` on the approval of a step is refused before anything is written. The mark is the step the decision names (`payload.step`), not `payload.gate`, which the approval of a skill's effect has too. The approval of a skill's effect takes an answer as before.
- The plan may be further back than a direct dependency. When a plan was made and there is no single one to go back to (several further back, or a step between, since a step that is done does not run again), the no is refused, with words too: only `cancel` ends the week, so that one press never loses a paid plan. When nothing before the step writes the calendar, the no cancels the step and the tasks after it, so that the request closes.
- In a messaging app the Reject button carries no words, so after a bare no, and only then, the next line about the card may be the note, for an hour and while the card is the last one, once, with the same checks. The interpreter reads it first, with that question as its one open item that wants text (issue 1071): only a line it says answers the question is the note; an operation it names goes its own path; anything else, and a line nobody read, changes nothing and is asked again. So a phone whose interpreter is off gives the note with `/reject <id> <what to change>`. Rejected: reading any reply, or a line with a word of change, or every line that is not a cancel, as the note: praise, a question or giving up would start a paid run.
- A yes takes the decision's lock, so it cannot land together with a no.

**Rejected.** A yes for some topics on the approval (its hash covers all of them, and it would ask for a new document and new buttons). Cancelling the week on a bare no (the person loses a paid plan with one press).

**What it gives up.** A no from a messaging app's button carries no words, so it cancels nothing any more: the person writes what to change, or cancels the request. A no with words starts a run that costs money, from any channel that may `reject`, which the right to reject could not do before. Who may reject is unchanged.
