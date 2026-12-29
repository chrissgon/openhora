## 2026-12-29: a question with a sentence after it is still a question (leftovers-1; issue #1594)

A reply that asks the person something and then says one more sentence ended `done`, and a mode that releases proven work went on without the answer. 12 of the 109 archived replies that ended `done` do so (`runtime/tests/corpus/endings.jsonl`), and so does one of the two measured replies of #1589.

**Decision.** A run is not `done` when a sentence of the last line of its reply ends with a question mark and more text follows on that line. The next word must not begin with a small letter, so a title or a question inside a sentence does not count; nor does a question mark in a quotation, a code span, an address or a table's row. The rule is read only where `done` would be the answer, so no other ending moves: a run that left out one of its outputs stays `unclassified`, and never becomes a draft that a flow lets pass.

**Counted.** All 12 are caught, each of them does ask the person something, no other archived reply changes, and no label is broken.

**Why not the fixed line of #1589 in every area.** It is the better sign: where a code step is asked for it, the line alone decides and this rule is not read. Asking it of every skill adds a paragraph to every prompt, and a step that forgets it waits although it finished; nobody has measured that outside the code areas. This rule asks nothing of the model.

**Cost.** Code still reads free text. A finished reply that closes with a courtesy ("Any questions? Reply here.") waits for the person, who releases it. None of the 97 others does. In the week of posts, a step that ends as a draft goes on as before, but one with no declared output, and `design-brief`, stops at such a closing.

**Still ends `done`:** a question in an earlier line with a paragraph after it: a question and then its options A and B, or "Which date?" and then "Recommended: Monday." as a paragraph of its own.

**Rejected.** A question mark anywhere in the last line: on the archive it catches the same 12, and it would also stop at an address or a quoted title. A question mark anywhere in the reply: finished replies quote and explain questions.
