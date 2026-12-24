## 2026-12-23: the characters of a one-line field of a card (W-FRAME, #964; builds W0-D8)

**The decision.** W0-D8 (`docs/decisions/2026-11-28-w0-decisions-backlog-wave-0.md`) is built in one module, `runtime/card_line.py`, for every kind of write to the person's own accounts. A one-line field the person types is put in its normal form (NFC, a no-break space a plain space) and is refused when a letter carries too many combining marks in a row (amended below). This is done before the writer's dry run, the document, its key and its hash, so the card, the hash and the bytes sent hold one text. A decomposed accent is honest text and is never refused.

**Added to W0-D8** (the interface supervisor's answer of 2026-12-23): a mark on nothing (at the start or after a space) is refused; a character that draws nothing (a Hangul filler, the blank braille pattern, the grapheme joiner...) is refused, except the emoji selector U+FE0F where it was accepted; every Unicode space becomes a plain space; and in a title, a place or a subject a run of spaces becomes one, because a long run wraps on a phone and what follows looks like another line.

| Kind | Field | What it does |
|---|---|---|
| `calendar` | title, place | normal form, then the refusals |
| `tasks` | title of a new task | normal form, then the refusals |
| `send` | subject (own account and outbox) | normal form, then the refusals; the outbox's subject now also refuses direction and other hidden characters, except the two zero-width joiners |
| `mailbox` | subject of a draft | normal form, then the refusals |
| `files` | name of a new file | NFC and plain spaces first, then every refusal it had; a run of spaces stays |
| all five | a title, subject, name or folder read from the service | shown in the same form, without what draws nothing, marks on nothing and marks over the limit; never refused, never written back: the write names the item by its id. A reply's own subject is made from the subject shown |
| all five | addresses, attachment names, lists, calendars, folders | unchanged: plain ASCII, so none of these characters passes |

`deliver`, `publish` and the write-back of a document are unchanged: they take no one-line text typed by the person.

**W0-D8 is amended: how many marks a letter takes.** "Three or more marks in a row" refused everyday words of some scripts: Burmese "we" (U+1010 U+102D U+102F U+1037) and "secret", Hindi, Punjabi, Khmer, pointed Hebrew. The rule exists so that marks cannot pile up over the other lines of a card, never to refuse a language. So a letter of a listed script takes up to four different signs of that same script (three in Khmer), all its marks counted. Every other mark keeps the limit of two: an accent (a combining class of 200 or more: 220 below, 230 above and their neighbours), a mark of the Inherited script, an enclosing mark, a sign of another script, a sign said twice. The groups come from the Unicode category, the combining class and the script, not from words or languages. The interface supervisor decided this on 2026-12-23 by the maintainer's rule for his absence.

**How the list of scripts was made.** The signs of 28 scripts were drawn in Chromium with the Noto fonts, at the page's line height, in random combinations of two, three and four. A script is on the list when its worst case reaches no further than two marks already can in some script; the worst signs that pass, three Khmer ones, touch the foot of the line above and leave it readable. Thai, Lao, Tibetan, Arabic and Lepcha are not on it: their third and fourth signs do cover the line above or below. Thai and Lao are written with two at most. A script that was not drawn has the limit of two.

**Consonants under a letter.** A virama (combining class 9) joins the next consonant to a letter. Khmer and Javanese draw each one under the last, so a long chain runs down over the next lines. A Khmer letter takes two and a Javanese one takes one, which their words need, and there the signs of the whole stack are counted together. The other scripts measured draw them beside the letter or once below, and take four.

**A card says when marks were taken out of a subject.** In a reply, the subject sent is the cleaned one, so the card has a line that says signs were taken out and the subject goes without them. A card that lists messages has a line that says they are not shown. The document holds this in an optional key (`marks_dropped`), inside the hash, so a waiting card is not changed.

**A name that exists already.** A file stored with decomposed accents has, to a reader, the same name as the composed one. The writers' `file-meta` and `create` ask for both forms when the name has accents, so a composed name never doubles it. On a retry OneDrive is asked for the composed name first, so a file the earlier attempt made is still recognised. The dry run does not list these reads, so the hash of a waiting card does not change.

**A card that is waiting.** No stored card changes. At the write it is not refused for being decomposed or for its spaces. It is refused when a letter holds more marks than the limit or, in a text the person typed, one of the other refused characters. Nothing is written, and the decision stays open: the person rejects it and asks again.

**Rejected.** Refusing every combining mark: Portuguese typed on some computers arrives decomposed. A rule for each kind: W0-D8 says one. A refusal in `phrases.card_valid`: it would also refuse a service's text, and one odd title would stop its own task from being completed.

**Known limits.**
- Tibetan stacks consonants, and common words need three marks on one letter. They are refused when typed, and lose the marks after the second when shown, because in a card they would cover the next line. The same holds for fully pointed biblical Hebrew with accents, and for fully marked Quranic Arabic.
- The count is made after NFC, so a letter that is composed already carries its accent uncounted (an "e" with acute and two more marks shows three), and Thai and Lao SARA AM, a letter, draws a ring over the letter before it.
- A file made by another person with the same name and the same bytes, after an attempt of ours that never landed, is taken by a OneDrive retry for ours, as before.
- One case still reaches the next line: a Javanese letter with a joined consonant and two different signs below it (the two forms of the vowel u together, which no word has). Two marks were always accepted, and a rule for this pair alone would be a rule about words.
- The height of the signs was measured with one font family. Another font on the person's machine may draw higher or lower.
- Letters that look alike in two scripts (a Cyrillic and a Latin "a") are not told apart in a title, a subject or a file name. An address takes ASCII only.
- A file whose stored name mixes composed and decomposed accents is not found by the two forms asked.
- The own account's e-mail card and a reply draft still refuse U+FE0F, as before, so a subject with such an emoji is refused there, also when it is the subject of the message answered.
- The flags of England, Scotland and Wales are built from hidden tag characters, so the outbox's subject now refuses them; the own account's already did.
- A variation selector (U+FE00 to U+FE0E, U+E0100 to U+E01EF) picks the shape of the letter before it and is used in Japanese names, so a letter may carry up to two; it shows nothing of its own.
- A few letters are longer in NFC (some Hindi ones), so a waiting card whose typed title is near the limit and holds many of them can be refused for its length.
- The length is measured on the normal form, so a text a little over the limit that composes, or whose runs of spaces fold, into the limit is now accepted.
- A zero-width joiner in the outbox's subject neither ends a run of marks nor carries one. A joiner between two letters is accepted there, as before.
- A OneDrive name over 600 characters once percent-encoded (about 66 Chinese or Korean ones) is refused before a card is made, as before.

**Not run.** No real account or service: whether Drive and OneDrive treat the two forms of a name as one is not verified live; the code is right in both cases. 0 model calls, 0 lab runs.
