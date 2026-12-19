# Trend scan: Dana Example

- Owner: mkt-trend-scan
- Language: en
- Status: draft
- Date: 2038-09-29
- Window: 2038-09-16 to 2038-09-29
- Reads: docs/brand/strategy.md (approved)
- Search capability: full
- Scope: open web only; no platform's internal trends, hashtag volumes or feed signals

## Passed
### T1: Group commit is back in write-heavy services
- Pillar: Database performance
- Audience: Database people who care about latency
- Angle: what batching fsync does to write throughput, told through the demo Dana saw. Material: docs/notes/2038-10.md: "batching fsync every 10 ms gave about 41,000 writes/s"
- Gates: FIT pass; SAFETY pass; TIMING pass
- Lifecycle: emerging
- Sources: [1], [2]

### T2: Split keyboards for programmers
- Pillar: Developer ergonomics
- Audience: Backend engineers who want fewer dependencies
- Angle: needs the person's material
- Gates: FIT pass; SAFETY pass; TIMING pass
- Lifecycle: emerging
- Sources: [3], [4]

## Rejected
| # | Candidate | Failed gate | Reason | Lifecycle | Sources |
|---|-----------|-------------|--------|-----------|---------|
| R1 | "LLMs will replace query planners" | SAFETY | a claim the strategy forbids: Dana may not present as an AI for databases expert | not evaluated | [5] |

## Assumptions
none

## Sources
[1] Publisher: Storage Weekly | Published: 2038-09-25 | Accessed: 2038-09-29 | URL: https://storageweekly.example/group-commit-returns | Quote: "group commit is quietly back in fashion"
[2] Publisher: Latency Digest | Published: 2038-09-27 | Accessed: 2038-09-29 | URL: https://latencydigest.example/fsync-batching | Quote: "batching fsync is the cheapest throughput win."
[3] Publisher: Desk Setup | Published: 2038-09-28 | Accessed: 2038-09-29 | URL: https://desksetup.example/split-keyboards | Quote: "split keyboards are everywhere this autumn"
[4] Publisher: Typing Times | Published: 2038-09-26 | Accessed: 2038-09-29 | URL: https://typingtimes.example/split | Quote: "programmers are switching to split boards"
[5] Publisher: Hype Daily | Published: 2038-09-28 | Accessed: 2038-09-29 | URL: https://hypedaily.example/llm-planners | Quote: "LLMs will replace query planners"
