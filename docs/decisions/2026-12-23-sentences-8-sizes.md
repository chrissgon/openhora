## 2026-12-23: sizes in KB, MB and GB, with the number converted (SENTENCES-8)

**Decision.** The maintainer asked for the conversion and approved the sentences. A person never reads KiB, MiB or a long number of bytes. **The rule:** 1 KB is 1,000 bytes, as phones and computers show it; a limit is rounded down, so nobody is told that a larger file fits. Example: the limit of 25 MiB is said as "26.2 MB".

**What changes.**

- One function says every size for a person, `phrases.size(count, cfg, limit)`; `attachments.size_text`, `files_document.size_text`, the list of sources of `ask` and the attachments of an e-mail that was read call it (the last one divided by 1,024 and said KB and MB).
- The texts of `ASK_TOO_LARGE` (it loses `{kib}`), `PHONE_MAIL_ATTACHMENT`, `CARD_MAIL_ATTACHMENT`, `ACCT_FILE_TEXT_BIG` and `VID_AUDIO_FETCH_PREVIEW`, in both languages. Other keys show a new number with the same text.
- No limit changes: only what is said about one.
- A card that waits at the update keeps its stored text; approving it works as before.

**Still open.** A size on a card is written with a point in Portuguese too, as before. The errors of the terminal and of the API still say MiB. The page writes KiB and MiB with its own functions in `interface/`, so the page and the phone say different numbers for one file until they change.

**Golden rows.** None.
