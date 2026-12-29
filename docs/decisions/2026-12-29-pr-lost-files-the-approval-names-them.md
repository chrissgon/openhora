## 2026-12-29: the approval of a pull request names the files whose new text was lost (pr-lost-files; part of #883)

**Decision.** When a run that stopped at the gate of a pull request has texts that are not in the project (`payload.not_placed`), the effect document names them in `not_placed`, sorted and only when there is any, and the approval lists them above the hash. The person approves without them, or answers to have the step done again. A path stands in one list only: not also in `documents` or `left_in_project`.

This changes what `2026-12-28-runtime-883-every-left-out-file-is-named.md` left for such a skill, where the list was only in the payload and no sentence said it. No mode gives this yes: a person does, and did it without knowing.

**Rejected.** A review opened in place of the approval: the pull request is good, and the person would have to run the step again to get it. A note above the document: the hash of the yes would not cover it.
