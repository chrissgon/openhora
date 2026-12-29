## 2026-12-29: the week's image is found where the results document names it, and a missing one is said (week-image-found-or-said; found in a real run of the weekly flow; its sentence waits for the maintainer's yes)

- **Found:** the design skill saves one folder for each round and direction, and the step read only files directly in the week's folder. It ended `done` with no image attached and every post blocked, and a `done` step has no `retry`.
- **Which file:** any file the results document names below the week's folder, at any depth. When each candidate has a `round-<n>` folder the highest number wins. More than one left is `ambiguous`.
- **Rejected:** looking through the folder (an old try would be taken; the document is what the person released); the newest by file time (a copy changes it); asking the skill to save elsewhere (a measured file, for what one line of code reads).
- **A post with no image:** the step fails before it writes anything, names the calendar's rows, and is retried. This changes EDGE-18, where a refused image blocked its post and the others went on. The price: one bad image holds the whole week until it is repaired or its row says `text only`. No content file is marked `blocked` by this step any more.
- **Rejected:** `done` with a sentence: no `retry` of a `done` step, and the blocked lines would have to be taken out again.
- **The notice of small text** reads only the files the step would take, not the earlier rounds.
