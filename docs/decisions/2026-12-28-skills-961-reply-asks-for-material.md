## 2026-12-28: the calendar's reply asks for the material of an empty slot (#961; mkt-content-plan 1.5.0)

Stop rule 3 asks for material in the reply, but the reply template had no line for it and ended on the approval question, so a reply that copied the template left the request inside the calendar file only.

- **Decided:** the reply template has a "Waiting on you" line (each row with no topic, each topic the sensitive check took out, or "nothing"), and its closing line says, only when a row is empty, that the row stays empty until the material arrives. It is a statement, so the approval stays the reply's only question.
- **Decided:** on approval of the topics, a slot with no topic stays `proposed`; only the other slots of the approved weeks become `topic-approved`, as the runtime's own approval already does. No eval case measures this.
- **Class Y** (a template and a procedure step). The maintainer approved the new words, the change of step 9 and the money of the test on 2026-12-28.
- **Rejected:** more words in Stop rule 3 (it already says it, and it would be class X); changing only the tag of the case's assertion (the person would still not be asked).
- **Also in 1.5.0 (repair 4 of #900):** `read_trends.py` ends with exit 2, naming the heading, when a scan has no `## Passed` or `## Sources` section. A scan with translated headings used to read as fresh with no candidate, so nobody was told why no trend was taken. Step 4 already says what to do with exit 2. An empty section with `none` stays exit 0.
- **What "Left out" holds, and the end of the reply:** "Left out" says what counts (each topic of the named material with no slot, and each recommendation step 4 sends there), and nothing follows the closing line (step 8).
