## 2026-12-28: any line after an e-mail card reaches the model with the card (runtime 1381-7; issue 1381)

**Decision.** On the card of an e-mail that can be revised, the lists of words that chose which lines reach the revise call stop deciding. Every line code does not own goes to the same call as before. A line that quotes no text and leaves the e-mail as it was goes on to the interpreter as a normal line. The prompts, the catalog and the protocol are unchanged, and the checks on the model's answer stay. The recipients never go to the model.

**A line that is mostly a time** (the supervisor, 2026-12-28): it is no longer code's on an e-mail card and reaches the model, so that "the meeting is at 4pm, not 2pm" changes the e-mail. Only what `turn_gate.new_request` calls `bare`; a reminder and a write said in words stay code's. A failed call on such a line is a sentence and the card again, as for any line. An exact-text card keeps the narrow gate.

**What code still owns.** A card word, a closed form, the answer to an open question, a greeting, a command, a line with no letter, the project switch in words, help in words and a line about a file just sent.

**The mark of an exact text.** A text the person marked as exact keeps the narrow gate of word lists. Nothing recorded the mark, so the pending decision now keeps it (`exact_text` in its payload, set by the new store function `pending_mark`); a revised card keeps it, and a new card that cannot keep it is not left open. A closed conversation keeps the narrow gate too.

**What this gives up.** An ordinary line costs one more short call while the card is the last message, and the card's subject and body go to the provider with it (accepted on 2026-12-23). The model's empty recipient is answered with the recipients sentence, except when the line types an address the card does not hold: the prompt gives that answer also to an address written for another purpose, so the line goes on, and "add ana@... in copy" then loses the sentence. A call that failed, or an answer code refuses, is a sentence and the card again. A card this path cannot change (a reply, a file, a task) still uses the word list for its one sentence, so it can still take a line that is not about it. A card opened before this change carries no mark.

**Rejected.** A new list in place of the old ones (issue 1071). A new prompt that would say whether a line is about the card (a paid revision of the prompt, not needed by this package).
