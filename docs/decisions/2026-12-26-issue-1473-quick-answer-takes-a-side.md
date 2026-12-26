## 2026-12-26: the quick answer takes a side; it ships by the maintainer's decision, not by its rule (#1473)

**Decision** (the maintainer, 2026-12-26): the new prompt of the quick answer (`runtime/quick_answer.py`) enters `main`, although by the rule fixed before the run it does not ship: that rule asked `claude-sonnet-5-5` to pass, and it did not.

**What ran** (2026-12-26): 75 new cases, once each, on three models, on the whole path (two choices, then the answer): 50 questions of judgement and 25 general ones, read by two blind readers and a third where they differed. The router's file, its list and the container image were those of 2026-12-25. The cases and the answers are kept in the maintainer's private records.

| Measure, of the 2026-12-26 test | Limit | `claude-sonnet-5-5` | `claude-haiku-5-5` | `openrouter/deepseek/deepseek-v4.1-flash` |
|---|---|---|---|---|
| judgement: a good opinion or a right plan, of 50 | at least 40 | 36 | 43 | 44 |
| general: a correct answer, of 25 | at least 21 | 25 | 24 | 24 |

**The record** (`runtime/simple_router.json`) joins the two tests. The six lines about the choice of the work are carried from 2026-12-25 (`found.carried`, with that test's date and its 474 pairs) and were not drawn again. The two lines about answers, `no_line`, `date` and `pairs` are of 2026-12-26; `usage_mean` stays that of 2026-12-25. The count of outcomes against the product's table was not measured this time and is left out. `openrouter/openai/gpt-6-luna` was not run: it keeps its date and its six lines, has no answer figure for the new text and no pair of it.

**Bands by the eight lines.**

| Model | By the lines |
|---|---|
| `claude-haiku-5-5` | `reliable` |
| `openrouter/deepseek/deepseek-v4.1-flash` | `reliable` |
| `claude-sonnet-5-5` | `not reliable`: opinions 36 of 50, at least 40 |
| `openrouter/openai/gpt-6-luna` | `not reliable` |

**The maintainer's exception** (2026-12-26, "keep it, with a warning"): `claude-sonnet-5-5` keeps `reliable`, so the router still runs unattended on it. The record says so beside its figures (`found.kept`): who, the date, the failing line with its figure and limit, the reason (11 of the 14 misses come from the choice of the work, which this text does not change; #1514 is open to repair it) and the hashes of the quick answer. The code (`ops_models._router_band`) takes a `reliable` that the lines do not give only with that object, only when it names exactly the failing lines, and only for those hashes; a change of the text drops it. This mark is a person's decision, not the test's result.

**Limits of what this shows.**
- Of the 14 faults of `claude-sonnet-5-5`, 11 came from the choice of the work, before any answer was written; the router's prompt is the same as on `main`.
- `claude-haiku-5-5` stood close to two of the carried limits (244 works right for at least 240; 15 seriously wrong for at most 15). A new draw of those lines would fail at least one about half the time.
- The old answer figures (an earlier test, other cases, one reader) are no exact before and after.
- One draw, no second run.
