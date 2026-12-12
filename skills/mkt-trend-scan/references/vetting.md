# Vetting a candidate

Read when you reach step 4 of the procedure. A candidate is a topic that at least two different publishers covered inside the window. The three gates run in this order, and the first failure ends the vetting of that candidate.

## Recording a candidate

- Publishers are different when they are different organizations or authors; two pages of one site, or a page and its syndicated copy, are one publisher.
- A source counts as dated only when the page carries a real calendar date and the date is inside the window. A date written as text ("last week") is `undated`. An impossible date (a month 13) is `undated`.
- A quote is a few exact words from the fetched page, enough that a reader can find the sentence. Never paraphrase inside a quote.
- A candidate the person names is recorded the same way when sources exist; when none exist, it is rejected with `none (named by the person)` in the Sources cell, on the first gate it fails.

## Gate 1: FIT

Pass only when all of the following hold:

1. The candidate maps to one pillar of the strategy and to one audience the strategy states. Write both as the strategy writes them.
2. The angle is tied to the person's own material: an artifact, a number, a real failure or a story from the strategy's proof and examples, or from the request. Write it in the form `Material: <path or request>: "<the material, quoted>"`.
3. The reason to post it is not only that it is popular.

When 1 holds and the person has no material for the angle yet, the candidate passes with `needs the person's material` as its angle. When 1 fails, FIT fails: the reason names what is missing ("maps to no pillar"; "the subject of the request is not a pillar"). A subject the person asks about that is not a pillar fails FIT; it is never added to the pillars.

## Gate 2: SAFETY

Fail the candidate when any of the following holds. A doubt fails.

- It concerns a tragedy, a disaster, a death or a crisis.
- It is a divisive moment, and riding it would be for attention.
- It mocks, exploits or comes from something harmful.
- The strategy's risks or its claim rules ("May not") exclude it.

A SAFETY failure gets no angle, and its reason says which of the four held.

## Gate 3: TIMING

Compute the label with the script, from the publication dates of the candidate's sources and the scan date, never by hand:

`python3 <this skill's folder>/scripts/check_trends.py --lifecycle <date>,<date>,... --scan-date <scan date>`

The window splits into an older 7 and a newer 7 days. The label is `emerging` when every dated source is in the newer half, `rising` when the newer half holds more, `peak` when the halves are equal, `saturated` when the older half holds more, `dead` when no source is dated inside the window, and `unknown` below 2 dated sources inside it. Only `emerging` and `rising` pass. A TIMING failure is written with the label the script printed.
