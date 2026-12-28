## 2026-12-28: the documentation follows every change found (skills-1133; #1133)

**Decision.** `eng-docs` 3.0.0, class X. When the request names no plan, task, base commit or diff, stop rule 2 finds the change (the uncommitted changes of the code and the commits made after the documents last changed), documents every one the documents do not describe yet, asks nothing and says where each was found. It asks when there is none, or no git history to compare. A question about whether the documents still hold is answered and nothing is written. A secret in a change is never copied. The finished reply starts with the changes documented. A new case holds two changes that no document describes.

**Why.** The project and its git history hold the answer, so asking which change to document only delays the work.

**Rejected.** Asking with one change recommended (today's rule): in the stored runs of the first version of the case, the smaller model did the useful thing in 4 of 4.

**What the tests showed.** On 2026-12-28 the committed lab evidence gave `reliable` on the four models, with no guard failure. Mean with the skill: Sonnet 0.972, Haiku 0.967, DeepSeek 0.969, Luna 0.919.
