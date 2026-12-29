## 2026-12-29: the website flow asks for the look only after the drawings (design-look; `flows/website.json`; no skill changes, no model call, no lab run)

**Authority.** The maintainer's decision, 2026-12-29: in the website flow the look is chosen only after seeing the drawings.

**Why.** `design-brief` now asks for the idea when nobody gave it, and the flow's task `execute` asks which direction to keep after drawing them all. The person met the same choice twice.

**What changes.** With no idea from the person or a document, the brief says `- Direction: chosen: all, drawn to compare` and does not ask; `execute` draws every direction and asks then. With an idea given, it is the only direction, and `execute` does not ask the person to choose among one.

**What stays.** Both tasks are milestones, so the person still sees the brief and the drawings. A request already planned keeps its text, and a flow a project saved as its own is not touched.

**Rejected.** Asking in the brief alone: the person would choose from words, without seeing.
