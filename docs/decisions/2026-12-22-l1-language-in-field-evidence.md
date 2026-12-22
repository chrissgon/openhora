## 2026-12-22: A field evidence line may say whether a language was chosen (L1; issue #898)

**Decision.**

1. A field line takes one optional key, `language_set`, a JSON bool and nothing else (`1`, `0`, `null`, `"true"` or any text are refused, and the refusal never repeats the value). Absent means unknown: an older recorder, or one that was not told. It is never written as `false` by default.
2. `true` means that a language was chosen for the use, by the run's task or request row (a router's proposal the person approved on the plan included) or by the project's `language` key; `false` means that neither names one, so the default `en` applied (`runtime/language.py`, `effective`). An explicit `en` is a choice.
3. The key moves no score, band, cause, gate or signal, and not the uses, judged or mean figures. A test runs the whole repository's status with a field signal on, with the key absent, `true` and `false`, and compares.
4. It is shown by `eval_status.py status` only: each model's `field` carries `language_set` with the figures for `true`, `false` and `unknown`, which add up to the model's. The inventory tables do not change, because their snapshot has its own pull request and the site's tools parse their header.

A committed field file that gives one key twice is refused, since JSON keeps the last and a free-text value could sit unread in the bytes.

**Alternatives rejected.**

- Recording the language tag itself: it says something about a project that the question "does a chosen language change how a skill does" does not need, and a tag is a text a person writes. A bool keeps the line free of free text (principle 8).
- Writing `false` when the recorder is not told: it would state as a fact something nobody observed (principle 10), and mix old lines with uses that took the default.
- A column in the inventory tables: it changes a generated snapshot and the header the site reads, for a figure that decides nothing.

**Why.** A lab run never gets the runtime's language line, so only field evidence can show how a skill does with a chosen language. Whether a chosen language goes with worse verdicts can only be seen if the line says that one was chosen; it promotes and demotes nothing until there is data.
