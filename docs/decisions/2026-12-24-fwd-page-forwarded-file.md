## 2026-12-24: The page says that a held file was forwarded (CW7)

It closes the "Not done" of `2026-12-23-fwd-card-forwarded-file.md`: the panel "Held files" now says it, in the line of each held file, after where the file came from. The words are the maintainer's two sentences of the card (`runtime/phrases_parts/fwd-card.en.json`), and a test compares the page's with that file.

**Decided on recommendation.**

- **Only a true `forwarded` adds the sentence.** False, null (decided, or the file is not on the disk) and a missing key add nothing, as on the card.
- **The e-mail sentence is chosen by the platform `email`.** The bridge chooses it by a capability, which the row does not carry, and `email` is the one name an e-mail provider declares. Any other name gets the second sentence, which is true of an e-mail too.
- **No new element or style.** The sentence is part of the line the panel already draws.

**Not verified.** No real messaging app or mailbox was used.
