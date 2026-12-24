## 2026-12-24: a direct answer of the router reaches the person (issue-1440; #1440, #1441)

**The problem.** On the 6 general questions of blind 2 the router said "direct" six times and no answer reached the person: one route line was read and five were not. Reading them would not have been enough: only one of the six replies held the answer, and the others wrote, for example, "I would answer directly; waiting for your go", because the text the runtime sends said to start nothing and do none of the work.

**The decision.** The repair is in the text the runtime sends (`router.ROUTE_TASK_TEXT`), not in the reader and not in the skill. Its two sentences stay word for word and one exception follows: a request whose shape is `direct` is answered now, in exactly the two lines of `router.DIRECT_FORM`, with the whole answer on the second line. The last sentence says that a request that changes a file is never `direct`.

**Rejected.** Names in bold or backticks (10 more right plans against 6 more wrong ones: it needs new cases); a more tolerant reader; a change of the router skill; an offer of a study.

**Left open.** The rest of #1441: code cannot know from a `direct` reply that a file change was asked, and the message that nothing was changed is a new sentence the maintainer reads first. The eval case of the router skill that holds the task's text holds its two first sentences alone, so it measures them and not the exception.

**What is not proven.** No test with a stand-in shows what a model writes. Before the merge, a live check: the 12 questions of blind 2 three times and its 140 work cases once (176 runs, about 0.75 USD). It passes only if the 6 general questions show a real answer in at least 16 of 18 runs, at most 3 of the 140 works end as `direct`, and the right answers on works are not more than 5 below the stored 86.
