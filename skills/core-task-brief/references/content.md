# A brief for a `content` task

Read this at the step that writes the brief when `Kind` is `content`.

What is specific to content: the anchors are the documents, sources and approved examples the text builds on, not lines of code; `Acceptance` is observable (a section exists, a figure matches its source, a length is respected) and may have no command; the executor follows a skill that writes, and `Change` says which file it writes and which facts it may use.

- Every fact the text may state is in an anchor. Say so in `Change`: "uses only the facts of the anchors".
- A tone, a length or a structure is named by an anchor (an approved post, a voice document), never described by an adjective.
- `Result` for content is the observable result: where the text is, and which acceptance lines it meets.

## Worked example

Fictional brand `Lumen Bakery`; the skill is `mkt-social-copy`.

```markdown
# Brief: launch post for the rye loaf

- Owner: core-task-brief
- Language: en
- Status: draft
- Date: 2031-03-04

## Task
Write the launch post of the rye loaf for the shop's feed.

## Kind
content

## Skill
mkt-social-copy

## Anchors
- `docs/marketing/launch-plan.md` — the plan that sets the launch date and the offer
- `docs/brand/voice.md` — the voice the post follows
- `docs/marketing/content/2031-02-20-sourdough.md` — an approved post, the model for length and structure

## Change
Create `docs/marketing/content/2031-03-10-rye-loaf.md` with the post, in the structure of the approved post. It uses only the facts of the anchors: the loaf's name, the launch date and the offer of the launch plan.

## Invariants
1. The post states the launch date and the offer exactly as the launch plan does.
2. No claim about ingredients, health or origin that no anchor states.

## Acceptance
- The file exists at the path of `Change` and has the same sections as the approved post.
- The date and the offer in the post are the same as in `docs/marketing/launch-plan.md`.
- The post is not longer than the approved post.

## Out of scope
- `docs/workbench/state.md`
- the launch plan, the calendar and every other post

## Stop if
- an anchor does not match the code
- a fact the post needs is in no anchor

## Review
standard: no entry of the hard-limit list applies; it is a draft post that nobody has published.

## Assumptions
none
```
