## 2026-12-28: any line after an e-mail card reaches the model with the card (runtime 1381-7; issue 1381)

**Decision.** On the card of an e-mail that can be revised, the lists of words that chose which lines reach the revise call stop deciding. Every line code does not own goes to the same call as before. A line that quotes no text and leaves the e-mail as it was goes on to the interpreter as a normal line. The prompts, the catalog and the protocol are unchanged, and the checks on the model's answer stay. The recipients never go to the model.

**A line that is mostly a time** (the supervisor, 2026-12-28): it is no longer code's on an e-mail card and reaches the model, so that "the meeting is at 4pm, not 2pm" changes the e-mail. Only what `turn_gate.new_request` calls `bare`; a reminder and a write said in words stay code's. A failed call on such a line is a sentence and the card again, as for any line. An exact-text card keeps the narrow gate.

**What code still owns.** A card word, a closed form, the answer to an open question, a greeting, a command, a line with no letter, the project switch in words, help in words and a line about a file just sent.

**The mark of an exact text.** A text the person marked as exact keeps the narrow gate of word lists. Nothing recorded the mark, so the pending decision now keeps it (`exact_text` in its payload, set by the new store function `pending_mark`); a revised card keeps it, and a new card that cannot keep it is not left open. A closed conversation keeps the narrow gate too.

**What this gives up.** An ordinary line costs one more short call while the card is the last message, and the card's subject and body go to the provider with it (accepted on 2026-12-23). The model's empty recipient is answered with the recipients sentence, except when the line types an address the card does not hold: the prompt gives that answer also to an address written for another purpose, so the line goes on, and "add ana@... in copy" then loses the sentence. A call that failed, or an answer code refuses, is a sentence and the card again. A card this path cannot change (a reply, a file, a task) still uses the word list for its one sentence, so it can still take a line that is not about it. A card opened before this change carries no mark.

**The second look** (the maintainer's yes, relayed by the supervisor, 2026-12-28; tried once). On the development set every change asked was made (16 of 16) and 2 of 18 lines about something else were written into the e-mail. A changed text is now checked by one closed question (`runtime/mail_look.py`): only a clear "other" keeps the card and lets the line go on. It is turned on by the enabling entry of 2026-12-28, the maintainer's yes of that day, as an exception to one bar.

**Measured.** On the blind set (60 lines, 2 runs): lines about something else that changed the e-mail, 0 of 28; questions that changed it, 0 of 8; lines lost to a sentence, 0 and 1 of 36 (bar 2); changes asked and not made, or made in part, 4 of 24 in each run against a bar of 3, accepted because the e-mail is always shown before it goes. Before this change 1 of 16 asked changes was made on the development lines.

**Known limits.** A change to another language can be taken for another matter. A change can be made in part and has to be asked again. About one second more when the e-mail changes. Rejected, as repairs by code alone: asking the interpreter first (it does not see the card), refusing a text added only at the end (a real postscript does the same), asking the revise call twice (both runs made the same mistakes).

**Rejected.** A new list in place of the old ones (issue 1071). A new prompt that would say whether a line is about the card (a paid revision of the prompt, not needed by this package).
