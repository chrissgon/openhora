## 2026-12-23: the planning agent and the paid work are said in plain words (SENTENCES-7A)

**Decision.** The maintainer approved the texts, word for word, on 2026-12-23. No sentence of this theme says "route", "router", "run", "flow", "skill", "render" or "effect": it says "the planning agent", "a model is used", "a part of the platform", "make the video" (`contracts/runtime.md`, "How a sentence for a person is written").

**What changes.**

- The texts of 19 phrase keys, in both languages. No key is added and no field is dropped.
- After the estimate, the reply showed the formula of the estimate, which names a document of the workbench (note 3 of the task). The reply no longer shows it; the plan's payload and the plan's card keep it.
- A title and a body of a question are stored in English and code recognises them by their words (note 4). A question stored before this change must still be known, so `runtime/phrases.py` keeps the three old texts in `BEFORE`.
- `EFFECT_REPLY` sends the person to the page, in the same English sentence as `PHONE_APPROVE_EFFECT`.

**Still open.** The body of a plan's card in `runtime/plan.py` and of `runtime/ops_round.py` has no phrase key and is in English only. `interface/js/app/models/card.js` has its own copy of "The router could not run".

**Golden rows.** Rows of `runtime/tests/entry_golden.jsonl` and of the `aceite-37`, `bl7-4`, `fa-1`, `lp-2`, `plan-question-form` and `s41-11-brake` files of `runtime/tests/entry_ext/` were recorded again for this decision. Only the estimate line differs; no operation, kind, card or count changed.
