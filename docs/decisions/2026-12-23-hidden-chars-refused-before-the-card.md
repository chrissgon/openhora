## 2026-12-23: a post or a pull request with characters nobody can see is refused before its card (HIDDEN-CHARS, #1377)

**Decision.** The text and the first comment of a post, and the title and the body of a pull request, are refused when they hold a character that no screen draws. The refusal comes before a card exists. The hash already covered such characters, so the approval was exact, but the person approved something they were not shown.

**The table.** It is closed and in one place, `runtime/hidden_text.py`. It is written out by code point.

- Refused: the controls C0 (but the tab and the line end), DEL and C1; the marks of direction (U+200E, U+200F, U+061C); every embedding, override and isolate; the tag characters; the zero-width characters; the soft hyphen, the fillers, the selectors and the other format controls that draw nothing.
- Quiet, one at a time and only in its place: a selector after an emoji; the selector of a keycap; U+200D between two emoji; the three flags written with tag characters, whole and exact; a mark of direction beside a letter written from right to left; U+200C or U+200D beside a letter of a script that shapes with it (Arabic, the Indic scripts, Khmer, Myanmar, Mongolian and some others); U+200B beside a character of a script written without spaces (Thai, Lao, Khmer, Myanmar and some others); the selectors of Mongolian after its letters.

**A lone zero-width character** is refused between ordinary letters: there it draws nothing and changes nothing, so it can only hide something. Beside a Persian or a Hindi letter it changes what is drawn, so an honest text holds it.

**What is stored does not change.** The rule is asked where a document is made: `publish_document.document` and `effect_pull_request.mismatch`. `publish_document.check` is unchanged, because it also reads a stored document at the card, at the image and at the approval. A document that waits for an approval at the upgrade keeps its hash and its card, and can still be approved. If its task starts over (the file changed, or the slot passed), the new document is held to the rule.

**The sentence** says near which words the first character stands (`HIDDEN_CHARACTERS_NEAR`, at most 30 characters), because nobody finds an unseen character by looking. Only plain words are said: letters, at most 12 of them, so that a key written without blanks is never repeated in a note, whole or in part. When there is none, or the text without its hidden characters holds what looks like a credential, it says no words (`HIDDEN_CHARACTERS`). It travels as the neighbouring refusals do: in the note of the failed task for a post, and at the head of the review for a pull request.

**After a refusal.** A post's task is `failed`: write the file again and retry the same task. A pull request opens a review: the person's answer runs the task again. A test holds each.

**Rejected.** The rule of the mail card: it refuses U+200D and U+FE0F, which ordinary emoji need. Removing the characters in silence: the text would no longer be the one the skill wrote.

**Known limits.**
- Refused though honest: a text copied with soft hyphens; a mark of direction that is beside a sign and no letter; a Japanese name with an ideographic selector; a flag of a region that is not one of the three; a few rare sequences of selectors; U+200C inside pointed Hebrew; an emoji joined to an Arabic letter.
- A password that is a short word of letters, or a key written as groups of letters with blanks between them, can be among the words said, when the credential scan does not know it. A text written without spaces often gets the sentence with no words.
- A quiet place still carries a little: whether a joiner is there beside each Persian letter, or a selector after each emoji. It needs visible characters around it.
- What takes room but draws nothing (spaces at the end of a line, a wide space, a blank braille pattern, U+1D159) and a private-use character are not refused.
- The account, the token's time and the ledger's path on the card of a post come from the provider and the machine, not from the text, and are not read by this rule; nor is the rest of the dry run.
- Both notes are stored in English, like the refusals beside them, and are shown so to a person whose language is Portuguese. A messaging app cuts the note of a failed task at 80 characters: it keeps the first sentence.
- The file of a post published by hand is not read by this rule.

**Golden rows.** None. 0 model calls, 0 lab runs.
