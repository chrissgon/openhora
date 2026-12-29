## 2026-12-29: two answers of the router, a flow and a step of it, are one request (REAL-JOB-2-REPAIRS-2)

On a large job one call of the router named the flow `flow-code-change` and the other the skill `eng-integration-tests`, with the pull request in its `rest`. Both answers were well formed and said the same work. The outcome was "The planning agent's answer was not understood", and nothing tries again.

**Decision.** When the two differ, one names a flow of the project and the other a skill that flow runs, the plan is of the flow in two cases: the skill's answer leaves a `rest`, so it says itself that its step is not all; or the skill is a writer of code and the size is read next, so a small change stays one task. Every other difference is as before. No call is added, and the prompt, the list and the record of the test are not touched.

**Why this and no more.** The recorded answers of the test of 2026-12-25 were read again, with no model. Of the 1,200 pairs on requests for work, 129 name two different choices and no `question` (`claude-sonnet-5-5` 16, `claude-haiku-5-5` 39, `openrouter/deepseek/deepseek-v4.1-flash` 40, `openrouter/openai/gpt-6-luna` 34). This rule takes 15 of them (0, 8, 1 and 6), and in all 15 the flow is a right answer by that test's labels. No pair on a question and none with a planted line changes, so no limit of the test is met less well.

**Rejected.** A third call that decides: on the same answers it would make about 5 more plans of `claude-haiku-5-5` seriously wrong, which stands at 15 with a limit of 15. The flow whenever it runs the skill: 4 pairs on a request for an opinion would become too large a plan. A skill with no `rest` may be all that was asked: "why does it fail" is not "fix it".

**Known limit.** The other differences still end in that sentence. The rule was made after its cases were seen, so the 15 are support and no test. The plan waits for the person as any plan does. When the size cannot be read, a flow and a step that leaves a `rest` still become the whole flow; the card says that the size was not read, offers the smaller one, and waits for a yes.
