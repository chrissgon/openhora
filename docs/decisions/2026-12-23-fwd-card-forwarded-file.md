## 2026-12-23: The card of a forwarded file says that it was forwarded (FWD-CARD; #1359)

The card that offers a file read as if the sender had made it, also when the file came in a message the sender only passed on. `docs/decisions/2026-12-23-at5-forwarded-email-files.md` left this open under "Not done". The maintainer decided on 2026-12-23 that the card says it, in these words:

- e-mail: "It came inside a forwarded e-mail."
- the other apps: "It came in a forwarded message."

The Portuguese sentences are also the maintainer's, as they are in `runtime/phrases_parts/fwd-card.pt-BR.json`.

**What is built.** The mark of the update goes from the intent to `attachment-hold` (flag `forwarded`), stays with the held file, and comes back in the held rows of `attachments`, from which every card of the file is drawn. It is read fail closed at each step: absent or false is no, any other value is yes. It is a fact of the message and never a judgement of the file. No name, address or subject of the first sender is shown or stored.

**Decided on recommendation.**

- **The mark is an empty file `forwarded` beside the held file**, in `<data_dir>/attachments/held/<id>/`. It has to outlive the first card, because a card sent again is drawn from the held file. It is written before the file is moved in, so a forwarded file is never held without it (when it cannot be written, the file is not held and the person is told), and it is deleted with the hold. Rejected: a column in the store, a migration of every project's database for a fact that matters for 7 days at most. Rejected: the bridge's ledger, which the operation that lists the held files does not read.
- **One forward is enough.** A hold is reused by the platform's reference and never by content: the same bytes under two references are two files, each with its own mark. When a reference already held arrives again in a forward, the held file is marked; when a marked one arrives again from the person, the mark stays. The answer to a repeated file is still that it already waits; its card says the line from the next time it is sent. Left as it is: a forward that arrives in the instant between the row of the same file and its folder is answered as a repeat and marks nothing.
- **A held row whose file is not on the disk has `forwarded` null.** The row is made before the file is kept, so a crash between the two leaves a row with neither: not known is said, never false. No card is sent for such a row: there is no file to offer.
- **The card's hash does not cover it.** The hash binds an answer to the file, its target and its label. The mark can only be added, never taken away, and is no part of what is approved, and adding it would make every card already sent answer "changed".
- **The e-mail sentence is chosen by the capability `actions_need_reply`**, as the bridge already tells e-mail apart, and not by a platform's name.
- **A card with notices `count` does not say it**: that card says nothing of the file.
- **A file held before this change has no mark, so its card shows no line.** Nothing tries to guess it.
- **Commands.** The held rows of `attachments`, printed in the terminal, have `forwarded` true or false (null once decided, or when the file is not on the disk). `/pending` names a file by its number and name, and `/attachments` on a phone says a count: neither describes where a file came from, so neither changed. The issue asked for the line in "the answer of the commands that show a held file"; it was built for those that describe the origin.

**A limit.** The mark belongs to the message, not to each file: when a person writes an e-mail with a file of their own and also attaches another message, the provider marks the whole e-mail as a forward, so the card of their own file has the line too.

**Not done.** The page in `interface/` does not show it; the row it reads has the value.

**Not verified.** No real messaging app or mailbox was used.
