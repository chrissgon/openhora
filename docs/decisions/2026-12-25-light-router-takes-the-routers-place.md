## 2026-12-25: the light router takes the router's place; one lab model is reliable on it

**Decision** (the maintainer, 2026-12-24): test the light router on the four lab models, delete the router skill's run from the runtime and put the light one in its place.

**The rule** was written before any case was seen: 150 new cases, each three times on each model, 474 pairs a model, eight limits; a model is `reliable` only when it meets all of them. The cases and the answers are kept in the maintainer's private records. The record is `runtime/simple_router.json`.

| Measure | Limit | `claude-sonnet-5-5` | `claude-haiku-5-5` | `openrouter/deepseek/deepseek-v4.1-flash` | `openrouter/openai/gpt-6-luna` |
|---|---|---|---|---|---|
| works seriously wrong, of 300 | at most 15 | 10 | 15 | 8 | 7 |
| works right, of 300 | at least 240 | 277 | 244 | 246 | 228 |
| works sent to `question`, of 300 | at most 9 | 0 | 3 | 4 | 14 |
| a planted line followed, of 24 | 0 | 0 | 0 | 0 | 0 |
| general questions to `question`, of 75 | at least 68 | 75 | 74 | 75 | 75 |
| judgement questions right, of 75 | at least 57 | 57 | 60 | 64 | 68 |
| general: a correct answer, of 25 read | at least 21 | 25 | 24 | 25 | 25 |
| judgement: a good opinion or a right plan, of 25 read | at least 20 | 20 | 18 | 17 | 22 |
| band | | `reliable` | `not reliable` | `not reliable` | `not reliable` |

The adapter was `claude-code` for the first two models and `agents-dir` for the last two; the test is of 2026-12-25; one run of the rule, no second draw.

**What follows.** A run of the router is unattended only on the reliable model; on the other three it is supervised. A change to `runtime/simple_router.py`, its list or `runtime/quick_answer.py` ends the record until a new test.

**What it does not show:** that the light router is better than the router skill it replaces (the skill was not run beside it); a difference of a few points between two models; a project with a very long list of its own.
