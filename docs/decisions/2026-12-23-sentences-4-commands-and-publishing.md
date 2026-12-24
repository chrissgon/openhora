## 2026-12-23: sentences about commands, permission and publishing say what to do (SENTENCES-4)

**Decision.** The maintainer approved the texts, word for word, on 2026-12-23. No sentence of these themes shows the name of a file of settings, a key of it, a script, a token, a ledger or a placeholder such as `<id>`. A command that a person types stays, in quotes where the sentence holds it, with what to put in it (`contracts/runtime.md`, "How a sentence for a person is written").

**What changes.**

- The texts of 59 phrase keys, in both languages. `VID_AUDIO_STARTER_HINT` loses its `{command}` field, so the command is not built any more.
- One new key, `MR_OR` ("or" / "ou"): the code joined two references with the English word in both languages.
- `messaging_inbound.USAGE` was a second copy of the seven `USAGE_*` texts. It now holds only the names of the commands, and the text is read from the table.
- On the page, and in a line typed on the page, "your mailbox is not in this project yet" says what is missing and where, with no command, as on a phone. The terminal keeps the command.
- Thirteen keys send the person to the page or speak of data that the page must show: `INSTR_WHERE_SAYS`, `INSTR_WHERE_ELSEWHERE`, `NOT_NAMED_NEXT`, `NOT_NAMED_NEXT_PHONE`, `HAND_CHANGED`, `SNAPSHOT_HERE`, `NAT_PLACE_PAGE`, `NAT_PLACE_BOTH`, `NW_REF_NOT_READABLE`, `ACCT_MAIL_REF_NOT_READABLE`, `ACCT_MBOX_REF_NOT_READABLE`, `ACCT_REF_NOT_READABLE`, `PROFILE_PROPOSED`. The package that brings the data to the page updates a sentence if it needs to.

**Still open.** `item_refs.py` writes its own English reasons, and one path of `ops_mail_read.py` shows them as they are. `WEEK_SUMMARY_MANUAL_CHOSEN` still says "manual" beside the new "by hand". The line `CARD_MAIL_APPROVE` / `CARD_FILE_APPROVE` of a card keeps its command until package 6.

**At the update.** A text stored in English before the update, and found in the table by its exact English sentence, is shown in English to a person whose language is Portuguese. It affects only what is open when the new version starts.

**Golden rows.** Rows of `runtime/tests/entry_golden.jsonl` and the row `cb-9.line_todo_add.01` of `runtime/tests/entry_ext/cb-9.golden.jsonl` were recorded again for this decision. Only the words sent or stored differ; no operation, kind, card or count changed.
