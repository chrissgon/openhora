## 2026-12-23: settings, permission and connected accounts name one place (SENTENCES-2)

**Decision.** The maintainer approved the texts, theme by theme, on 2026-12-23. Every sentence that tells a person to change a setting, get a permission or connect an account names one place: the project's settings (`contracts/runtime.md`, "How a sentence for a person is written"). Where only the person who looks after the platform can act (settings not accepted yet, a changed configuration, the sources folder), the sentence says so.

**What changes.**

- The texts of 12 phrase keys, in both languages, and one new key, `FAIL_NOT_AUTHORIZED_ANY`: the approved sentence of `FAIL_NOT_AUTHORIZED` without the account's name, for the case where the platform does not know which account it was. Before, that case said a doubled word. The supervisor let it be built; it was not part of the maintainer's approval.
- A repeating event whose calendar cannot be read says the true reason (#1276): the connection ended or was never made, or the secret store is locked. It no longer advises trying again in a moment for these. Any other failure keeps its sentence.
- `NOT_ACCEPTED` has no place to fill in, and the sentence of a refusal on a messaging app is the same with and without a page link.

**Golden rows.** Rows of `runtime/tests/entry_golden.jsonl` (146) and of six files of `runtime/tests/entry_ext/` (`aceite-37` 1, `card-false-refusal` 1, `cb-9` 1, `fa-1` 1, `mail-ask` 2, `plan-question-form` 3) were recorded again for this decision. Only the words said and stored differ; no operation, kind, card or count changed.

**Rejected.** Keeping the page as the place: the project's settings is true today (`docs/project-settings.md`) and does not depend on a screen showing real data. A direction of the product stays open: when a step is brought to the page or to a channel, the package that brings it updates its sentence.
