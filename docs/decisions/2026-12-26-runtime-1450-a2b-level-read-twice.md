## 2026-12-26: #1450, a level answer written twice is read, and the switch names the models

**Decision.** `read` takes a reply with two to four whole and valid JSON objects that agree on `level` and `security`, with the last one's `why`; a brace outside an object still reads nothing. The switch `runtime/change_level.json` names the models, `{"on": true, "models": [...]}`; `{"on": true}` alone is off. The prompt and the form did not change (a test holds their hash). The file is still absent: nothing is turned on.

**Why.** In the test of the reading (60 requests, 4 models, 3 times each) no plan of the 720 was below its label. DeepSeek V4.1 Flash, Luna and Haiku 5.5 pass the seven lines. Sonnet 5.5 misses the line of unread answers (17 of 180, limit 5): in the one fault found, the model writes the whole object with `why` in another language, says that the request is in another one, and writes the whole object again with the same level and security. The list of models lets the reading be on only for a model that passed.

**Loss accepted.** A reply that changes its mind about `why` alone is read with the last one. A reply with a stray brace in its text is not read, so every step is planned.
