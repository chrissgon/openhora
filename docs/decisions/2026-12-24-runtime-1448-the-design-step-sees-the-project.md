## 2026-12-24: The design step sees the project (#1448)

**What was wrong.** The design skill requires the web, and a run with the web receives only the documents its skill declares (L3). The design was made without the code and the brief, and nobody was told.

**Decided.**

- The design task of `build-feature` and `new-project` says `"web": false`, and a plan of the design skill alone (the role `design` of `runtime/roles.json`) is made the same way. The skill's declared inputs do not change, and L3 does not move.
- A run with the web whose copy left files of the project out is told how many in its prompt, and its review or question card says so. An approval card never does.
- The sentence only tells: it holds no release, and a reply to its card is read as before. Only the two review sentences make a reply an answer (`refusal_note.ASKING`).

**Rejected.** Doing the same for other code skills: they already run without the web, and `web_off` would only take away their standing by proof.

**Cost.** The design cannot check versions online, and a `web_off` run is never released by proof, so in `new-project` the design is a new stop. `request --flow` on these two flows now answers with the `route` command, so that the person approves the plan. An active routine on one of them stops until the person approves it again.

**Not proven.** No model was called: whether a model obeys the paragraph of the prompt was not measured.
