## 2026-12-23: each line of the routing table says what the skill delivers (ROUTING-LINES)

Two rules for `skills/core-orchestrator/references/routing.md`:

1. A built line names what the skill delivers, in the words of its own description or outputs, and holds no example of a request.
2. A planned line promises nothing a built skill or flow already delivers.

A line was changed when it broke a rule in a way that could move a request: it hid a deliverable, added one the skill does not name, or quoted a request. A line that only uses a shorter or a different word for the same deliverable stays. 18 of 91 rows changed. Rows of `docs/inventory.md` follow the planned rows whose scope narrowed.

`mkt-landing-page (planned)` is now versions of a page to test, for words already written; `mkt-messaging` delivers the words. `mkt-launch-plan (planned)` is now the launch day run sheet, because `biz-gtm` writes the launch plan.

Rejected: rewriting every line from its description's exact words. It would move routing on rows with no known problem, and each move costs a test.

`flow-new-project`, `flow-new-product (planned)` and `flow-business-plan (planned)` did not change: two lines that promise a new product would compete.
