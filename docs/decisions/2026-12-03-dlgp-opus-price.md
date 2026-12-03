## 2026-12-03: the strong model's price in the price table (DLG-P)

**Decision.** `runtime/prices.json` gets one entry, `anthropic/claude-opus-5-5` (alias `claude-opus-5-5`): input 4, output 20, cache read 0.2 and cache write 5 dollars per million tokens. Source: the provider's own price table, https://platform.claude.com/docs/en/about-claude/pricing, read on 2026-12-03.

**Why.** The delegation pilot's cost needs the strong model's price; without an entry the cost of its runs is unknown.

**Caveat.** The provider's table lists two cache-write prices: 5 minutes ($5) and 1 hour ($8). The price table holds one cache-write price, so the entry carries the 5-minute one, and 1-hour cache writes are priced below their real price. The entry's `notes` says so.

**Not covered by the script.** `scripts/update_prices.py` reads only OpenRouter's models API, so it does not write or refresh this entry; it was not run. The entry is re-checked by hand against the provider's page, and `accessed` is updated then.

**Alternatives rejected.**
- The OpenRouter route (`openrouter/anthropic/claude-opus-5.5`, written by the script): not the provider's own price, and the runs under measure go to the provider's endpoint.
- A second cache-write kind in the table (5-minute and 1-hour): a change of the table's shape and of its readers, its own change.
