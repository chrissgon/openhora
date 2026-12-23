## 2026-12-23: A field evidence line may say whether the project's instructions were present (INSTRUCTIONS; issue #885)

**Decision.**

1. A field line takes one more optional key, `instructions_present`, a JSON bool and nothing else (the refusal never repeats the value). `record --start --instructions-present true|false` writes it; a verdict, the export and the import carry it.
2. `true` means that the text of the project's instructions entered the prompt the run was started with: the block was not empty. `false` means that the runtime looked at the run's start and there was no text to give: no file, or a blank one. A file that exists but is blank is `false`, because the run received nothing; a file that fails a check starts no run.
3. Absent means unknown: an older line, or a recorder that was not told. It is never written as `false` by default.
4. The value comes from the block the run already holds, so the file is read once per run.
5. The key moves no score, band, cause, gate or signal, and not the uses, judged or mean figures. `eval_status.py status` alone shows it: each model's `field` carries `instructions_present` with the figures for `true`, `false` and `unknown`, beside the split by `language_set`.

**Alternatives rejected.**

- `true` when the file exists: it states a condition the run did not have, since a blank file gives the run nothing.
- `false` when the recorder is not told: it would state as a fact something nobody observed (principle 10).
- A hash or a length of the text: either identifies a text a person wrote (principle 8), and the question needs neither.
- A second read of the file in the recorder: the file may have changed, so the line could differ from what the run got.

**Why.** A lab run is never given a project's instructions, so only field evidence can show how a skill does with them, and until now a use with them could not be told from one without.

**Limit.** The key says that the run was started with the text, not that the model followed it, and a run may fail after the line is written. Only the runtime gives the option today: a use recorded by the block of the project's instruction file, or by an adapter's hook, does not say, and counts as unknown.
