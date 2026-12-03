# Review classes

Read this at the step that classifies the review. A brief's `Review` section holds one word, `standard` or `hard-limit`, then a colon and the criterion that chose it.

## The rule

The class of a review task is set in the flow as a floor. A brief raises it to `hard-limit` by the list below and never lowers it. The session uses the higher of the two. When the brief is checked with `--flow-task`, a `standard` brief under a `hard-limit` review task fails.

Write `hard-limit` when the task changes any item of the list. Write `standard` only when you have read the whole list and no item applies; the reason names the list ("no entry of the hard-limit list applies"), not the task's size.

## Why the class exists

A hard limit is what must never happen, and it lives in code (principle 11 of `AGENTS.md`). A change to the code that holds a hard limit is the one change that can quietly remove it, and a review that approves it too easily costs more than any other. In a pilot of three delegated tasks, a reviewer that scored well on the review skill's lab cases approved two design defects in code of this kind (a statement that bypassed append-only triggers, and a cause recorded when an approval ends past its expiry), and only a stronger model caught them. The review skill has no case of this kind, so the proof cannot yet pick the reviewer: for a `hard-limit` review the person chooses the reviewer's model, and no model is computed.

## The list

| Entry | Reason it is a hard-limit change |
|-------|----------------------------------|
| The release of a run or of a plan | What may run without the person's review is decided here; an error releases work nobody read. |
| A consent | A consent grants what proof has not; a wrong scope, bound or expiry widens what runs. |
| A peer review | It stands in for the person's review in an autonomous mode; a flaw lets an agent approve its own work. |
| Credentials or their handling | A credential that reaches a model, a log, a file or a report cannot be taken back. |
| The erasure of data | A deletion that reaches more than intended is not undone. |
| The pairing of a device or a channel | It decides who may send requests to the system. |
| An append-only store or its triggers | Its history is the record of what was approved and done; a statement that bypasses a trigger rewrites it. |
| A migration | It changes stored data in place, once, and a wrong one is hard to reverse. |
| The confirmation gate of an external effect | The approval of the exact content before a side effect is the limit of principle 11; a change can loosen what the approval covers. |

## How to decide

1. Read the `Change` section of the brief and the files named in `Anchors`.
2. For each row, ask: does the change edit code or data that implements, stores or checks this entry, or call it with a different meaning? One yes is enough for `hard-limit`.
3. When you cannot tell, write `hard-limit` and say in the reason which row is in doubt. Choosing the higher class costs a question to the person; choosing the lower one can cost a missed defect.

Examples of the reason line:

- `hard-limit: the change edits the trigger that blocks updates of the approvals table (append-only store).`
- `standard: no entry of the hard-limit list applies; the change renames a local variable in a formatter.`
