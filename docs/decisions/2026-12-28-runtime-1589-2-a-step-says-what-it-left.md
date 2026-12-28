## 2026-12-28: a code step says in a fixed line what it left undone (runtime-1589-2; issue #1589)

Two replies of a measured run said that the work was not finished. Both ended `done`, and the mode released them.

**Decision.** The runtime asks a code task to end its reply with `Left undone: none`, or `Left undone: ` and what is missing or waits for an answer. The model that did the work judges it; code reads the fixed line and nothing else. Only `none` ends `done`, and only as the last line of the reply: text after it could take it back. A line that names something counts anywhere. The request for the line is the last paragraph of the prompt on every run of the task, after the person's answers, which may have changed the task. A line that names something ends `draft_with_questions`; no line ends `unclassified`. Both already wait for the person in every mode, except that a flow whose author wrote `draft_passes` on a task lets its `draft_with_questions` go on; that stays the author's choice. So no mode rule, no ending and no migration is added.

**Who is not asked.** A review, a task with a gate and a repair, whose result code or a later step already reads; and every task outside the code areas.

**Rejected.** A list of words: the archived finished replies use the same words for remarks outside the task. A second model that reads the reply: one more call for each step, a prompt to measure and a new way to fail, to learn what the first model already knows; it stays open if the line is often missing. The line in the skills' own templates: a change of each skill, with new lab tests. A new ending word: the list is closed in the store.

**Cost.** One paragraph more in the prompt and one line more in the reply; no more calls. A step that forgets the line waits for the person although it is finished. A step that says `none` wrongly still goes on: the integration tests and the review remain the check of that.
