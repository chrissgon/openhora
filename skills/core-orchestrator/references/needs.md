# Inputs the router plans first

## The plan check

Follow this when `SKILL.md` step 5 sends you here. The routed skill's body is no substitute for this file. Write the `Plan:` line as the table below says: for each missing input of the routed skill that its rows list, unless the row's `Not planned when` fits the request, take the owner step 5 found for it. When that owner is installed (step 4) and no row of needs.md whose Skill column is that owner lists a missing input, write the `Plan:` line; otherwise no plan, and Next names the owner. The owner's own frontmatter inputs never stop a plan: an owner with no row there is always planned.

## The table

When the skill you route to needs a document that does not exist, and another installed skill writes it, the routing block carries a `Plan:` line (step 5). This table says which inputs count. Only a row below is planned; an input of a skill that has no row here is reported as missing and nothing more.

| Skill | Needed input | Not planned when |
|-------|--------------|------------------|
| biz-gtm | docs/business/icp.md | — |
| mkt-social-copy | docs/brand/voice.md | — |
| mkt-engage | docs/brand/voice.md | the request is only about the engagement policy (write, renew or pause it: procedure A), or the run is a runtime task |
| product-roadmap | docs/product/prd.md | the request edits an existing docs/product/roadmap.md |

Every other request for a skill with a row whose input is missing is planned, a one-off draft included (one post, one reply to one pasted comment). A request that mixes both (pause the automatic replies and draft a reply to this comment) is planned, because it also asks for a draft. Only the `Not planned when` column, an owner that is not installed, or an owner whose own needed input is missing (step 5) stops a plan. Whether a policy exists, or whether anything is sent, does not matter.

The owner of the input is not repeated here: it is the row of [owners.md](owners.md) for that path.

## Checks of a plan

- A `Plan:` line names one installed owner from references/needs.md and the routed skill, never an owner's owner, and the route stays the requested skill; Next announces it and asks nothing.
