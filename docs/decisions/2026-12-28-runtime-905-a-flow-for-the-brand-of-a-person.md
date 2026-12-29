## 2026-12-28: a flow for the brand of a person, started by name (runtime-905; issue #905)

**Built.** `flows/brand-of-a-person.json`: profile, strategy, identity, voice and guide, in five tasks, each standing on the ones before it. It takes one required parameter, `platform`: three of its skills stop when nobody names the platform. It is started by name with that parameter. Plain words do not reach it yet; they reach `brand-profile`, which runs since #882.

**Rejected.** A step for the person's name: a person already has one, the guide says how to go on without it, and `brand-name` can be asked alone. A row in the routing table and in the light router's list now: each is bound to a paid test. Leaving the flow out inside `simple_router.py`: its hash is bound to the paid test too; a flow with a required parameter is not offered there.

**The page cannot start it yet.** The page lists this flow under "Choose a flow" but sends no parameters, so it answers that a value for `platform` is needed. Today it is started from the terminal (`--param platform=<name>`) or through the API (`params`). The page part is its own issue.

**Recorded run.** On 2026-12-28 the five skills ran in this order on one model, for an invented person: seven runs, five documents. Two steps (strategy, voice) stopped to ask and went on after one answer each. **Known limit.** The strategy did not see the person's own files, said so, and worked from the profile.
