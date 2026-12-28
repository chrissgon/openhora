## 2026-12-28: the card of a code step says why it waits (runtime-1589-3; issue #1589)

A code step that names what it left undone, or does not say, waits for the person. Its card said only "draft with questions" or "unclassified", and a reply to it on a messaging app was not taken as its answer.

**Decision.** Two notes on top of the card, in the words the maintainer approved: `STEP_LEFT_A_PART` and `STEP_DID_NOT_SAY`. The fixed line alone chooses between them, not the ending: a run whose line names something can end `unclassified` (two of the six measured runs with a missing part did), and the person must read what is missing there too. Both keys ask for an answer (`refusal_note.ASKING`), so a reply to the card answers the step.

**The end of the text.** The first note says that the end of the text tells what is missing. So the line is moved there and stands once, unless text that belongs to it follows (then the end holds a copy, because moving it would leave a list that reads as done), and a card cut for a messaging app keeps it.

**No note** when the release is refused, because both sentences offer one: a change set that is blocked or was not read. Those cards have notes of their own. No `STEP_LEFT_A_PART` either for a `draft_with_questions` of a task that carries `draft_passes`: the author of the flow chose to let it go on. Code reads the flag and the ending, not whether the mode then does.

**Rejected.** Changing the ending of those two runs to `draft_with_questions`: it would hide why they were not classified, and both endings wait already. Putting the line at the top of the card: the approved sentence says the end. Reading the line again in the stored body when a card is cut: a second reader of a model's text; the payload holds what the first one read.
