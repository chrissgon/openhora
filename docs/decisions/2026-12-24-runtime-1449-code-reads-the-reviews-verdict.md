## 2026-12-24: Code reads the review's verdict (#1449, step 1)

**What was wrong.** A mode could release a review that says "request changes", and the work went on.

**Decided.**

- A review waits for the person unless its verdict is `approve` or `approve with changes`, in every mode, whatever the proof or the consent. The rule only adds holds.
- The verdict is read at one place, the line under the one `## Verdict` heading of each review file the run wrote, outside code fences, with the three words of the review skill's template and no synonym or translation. The three flows that hold a review ask for those words in English.
- What cannot be read holds too. The ending stays `done`, and the store needs no migration.
- The card says why in the person's language; the store keeps English. An `effect` card gets no sentence, since its text is what is approved.

**Rejected.** Searching the whole reply for the words: a review that quotes them would be released. A new ending word: the list of endings is closed in the store.

**Cost.** A review whose verdict is written in another form stops the work until the person releases it. The hash of the three flows changed, so an active routine on one of them stops until the person approves it again; a plan already open keeps its stored text.

**On a messaging app.** A reply to the card of a review that waits with a sentence answers it, a yes or a no included, under the permission of an answer to a question. A reply that says another choice of the card (a decision with its number, or a whole line that is the card's own words to release or cancel) is read as before. A card sent with `notices: count` carries no sentence, and a reply to it still answers it.

**Not built: step 2.** Sending the work back to the coding step once, with the findings, is left for a later package.
