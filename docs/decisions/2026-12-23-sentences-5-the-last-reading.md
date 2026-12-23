## 2026-12-23: sentences about e-mails, events and sources say reading, and what to do (SENTENCES-5)

**Decision.** The maintainer approved the texts, word for word, on 2026-12-23. No sentence of this theme says "snapshot", "index", "reference", "version", "registered" or `<source id>`: it says "the last reading", and what to do: refresh that source, then ask again (`contracts/runtime.md`, "How a sentence for a person is written").

**What changes.**

- The texts of 47 phrase keys, in both languages. No key is added and no field is dropped. No code and no behaviour changes.
- `NO_SOURCES` now sends the person to the platform's page. The package that brings that step to the page updates the sentence if it needs to.

The word "snapshot" stays in the documents and in the code, where it names what the runtime stores.

**Still open.** `runtime/item_refs.py` writes its reasons in English, outside the phrase tables.

**At the update.** A text stored in English before the update, and found in the table by its exact English sentence, is shown in English to a person whose language is Portuguese. A card of an effect open at the update no longer equals today's lines: who may read all of it gets the stored English text, and who may not gets no line of it and no approval (`2026-12-23-card-text-mismatch-hides.md`). It affects only what is open when the new version starts.

**Golden rows.** The row `command.take.03` of `runtime/tests/entry_golden.jsonl` was recorded again for this decision. Only the words sent and stored differ; no operation, kind, card or count changed.
