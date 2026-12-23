## 2026-12-23: a post or a pull request with characters nobody can see is refused before its card (HIDDEN-CHARS, #1377)

**Decision.** The text and the first comment of a post, and the title and the body of a pull request, are refused when they hold a character that no screen draws. The refusal comes before a card exists. The hash already covered such characters, so the approval was exact, but the person approved something they were not shown.

**The table.** It is closed and in one place, `runtime/hidden_text.py`. It is written out by code point, so it does not change with the version of Python.

- Refused: the controls C0 (but the tab and the line end), DEL and C1; every direction mark, embedding, override and isolate; the tag characters; the zero-width characters; the soft hyphen, the fillers, the selectors and the other format controls that draw nothing.
- Quiet, one at a time and only in its place: a selector after an emoji; the selector of a keycap; U+200D between two emoji; the three flags written with tag characters, whole and exact; U+200C or U+200D after a letter of a script that shapes with it (Arabic, the Indic scripts, Khmer, Myanmar, Mongolian); U+200B after a character of Thai, Lao, Khmer or Myanmar; the selectors of Mongolian after its letters.

**A lone zero-width character** is refused between ordinary letters: there it draws nothing and changes nothing, so it can only hide something. After a Persian or a Hindi letter it changes what is drawn, so an honest text holds it.

**What is stored does not change.** The rule is asked where a document is made: `publish_document.document` and `effect_pull_request.mismatch`. `publish_document.check` is unchanged, because it also reads a stored document at the card, at the image and at the approval. A document that waits for an approval at the upgrade keeps its hash and its card, and can still be approved. If its task starts over (the file changed, or the slot passed), the new document is held to the rule.

**The sentence** is one phrase, `HIDDEN_CHARACTERS`. It travels as the neighbouring refusals do: in the note of the failed task for a post, and at the head of the review for a pull request.

**Rejected.** The rule of the mail card: it refuses U+200D and U+FE0F, which ordinary emoji need. Removing the characters in silence: the text would no longer be the one the skill wrote.

**Known limits.**
- An honest Hebrew or Arabic text with a direction mark (U+200E, U+200F, U+061C) is refused, and so is a text copied with soft hyphens, or a Japanese name with an ideographic selector.
- A quiet place still carries a little: whether a joiner is there after each Persian letter, or a selector after each emoji. It needs a visible character for each.
- A character that takes room but draws nothing (a wide space, a blank braille pattern) and a private-use character are not refused.
- Both notes are stored in English, like the refusals beside them, and are shown so to a person whose language is Portuguese. A messaging app cuts the note of a failed task at 80 characters: it keeps the first sentence.
- The rest of a dry run, and the file of a post published by hand, are not read by this rule.

**Golden rows.** None. 0 model calls, 0 lab runs.
