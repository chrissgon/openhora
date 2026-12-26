## 2026-12-26: #1450, the reading of the level of a change is turned on for the four lab models

**Decision.** `runtime/change_level.json` is in the repository, `{"on": true, "models": [...]}`, with `claude-sonnet-5-5`, `openrouter/deepseek/deepseek-v4.1-flash`, `claude-haiku-5-5` and `openrouter/openai/gpt-6-luna`. It takes effect only when the maintainer merges it. It corrects the sentences of the two earlier entries of #1450 that say the file is absent.

**Why: the first test.** 60 requests, read by 4 models, 3 times each: no plan of the 720 was below its label. `openrouter/deepseek/deepseek-v4.1-flash`, `openrouter/openai/gpt-6-luna` and `claude-haiku-5-5` pass the seven lines. `claude-sonnet-5-5` missed the line of unread answers (17 of 180, limit 5): it wrote the whole answer twice. The reader was repaired (2026-12-26, A2b).

**Why: the second test.** `claude-sonnet-5-5` alone, with the repaired reader, 60 new requests, 3 times each: it passes the seven lines. Nothing was read in 2 of 180 (limit 5); 3 of 120 were below the label (limit 6), all of one request; no security request was made smaller.

**Cost.** Two more calls on a route to a flow with a choice of level, about 0.0002 to 0.0006 dollars on the cheap models. The limit of a route did not grow: each call still has a quarter of it, and a run still makes at most four calls.

**Time.** The route takes longer by the two calls, which run at the same time: a median of about 20 s on the two OpenRouter models and 2 to 3 s on `claude-haiku-5-5` and `claude-sonnet-5-5`.

**Known limit.** One request, a move to a new major version of a language, was read as `standard` by `claude-sonnet-5-5`.

**Loss accepted.** A level read too small leaves out tests and review; both approvals remain, and the person sees the level and `why` on the card and can raise it.
