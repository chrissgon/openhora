# Routing table: intent → area → skill

Match the intent column, not the example words. Skills marked (planned) are not built yet, capabilities and flows alike: route to one by its name (the mark is not part of the name) with the status `pending`, say that it is not built, and propose the fallback of SKILL.md Stop rule 2. A flow is built when it is a flow file of the workbench, `flows/<name>.json`, routed as `flow-<name>`; it is not a skill, so it is not among the skills installed in a session, and its route is `ready` all the same. The built flows are `flow-fix-bug`, `flow-build-feature`, `flow-improve-code`, `flow-new-project`, `flow-code-change`, `flow-website`, `flow-brand`, `flow-design`, `flow-market-positioning` and `flow-short-video`; every other flow below is planned. Every built skill and every built flow has a row, and a name without the mark is built.

Read these before you match a row:

- If two areas fit, apply the boundary test: would a senior practitioner of area X know how to do this without expertise from area Y? If yes, X. AI *inside the product* is the `ai-` area; the workbench improving itself is `core-`.
- "Improve our onboarding" fits product, design, engineering and marketing. It is `ambiguous`; ask what "onboarding" and "improve" mean here before routing.
- A ticket is not automatically engineering. Read it (or ask for it) before routing; design and marketing tickets exist.
- A request that names a product with no `docs/` artifacts and no state file: ask where the project lives before assuming it is the current directory. Ask for a path or a name only, never for a description of its business (customers, pricing, revenue, costs), not even as what a fallback would need after the yes: the routed skill asks for those.
- Skill names are identifiers, not descriptions. If the table says `biz-business-model`, the route says `biz-business-model`, not a longer name that sounds more precise. A `(planned)` mark next to a name says the skill is not built, so its route is `pending`; the mark is not part of the name.
- Three skills carry "security": a diff is `eng-code-review`, dependency alerts are `eng-security-review`, the workbench itself or a skill from outside is `core-security-audit`. Securing a repository before it is published is `ops-repo-baseline`.
- Never start two flows for one request. A cross-area outcome goes to one cross-area flow, which invokes the others one level deep.
- A request that ends in something being published and where the thing still has to be produced is a flow (`flow-social-post`), not the publishing capability; `mkt-publish` only takes a finished post. That flow is planned, not built: Stop rule 2 applies, and its fallback writes the post and publishes nothing. No line of the reply, under Next or after it, says the post can then be scheduled or published (after a yes, once a publisher is connected); nothing follows the last question or the fallback line.

## Business (`biz-`)

| Intent | Skill |
|--------|-------|
| A verdict on whether an idea is worth pursuing, before anything is built | biz-validate-idea (planned) |
| Size the market, map competitors and alternatives | biz-market-analysis |
| Who exactly we sell to; how we position against alternatives | biz-icp-positioning |
| How we make money; pricing; unit economics; validate the business model | biz-business-model |
| How to launch and get the first customers: which channels, where to find buyers, a go-to-market plan written as the launch plan | biz-gtm |
| The whole plan in one document; investor narrative | biz-business-plan (planned) |
| Validate or build a business end to end | flow-business-plan (planned) |
| Size the market, then choose who to sell to first and how to stand out | flow-market-positioning |

## Product (`product-`)

| Intent | Skill |
|--------|-------|
| Frame the problem and the hypotheses to test before deciding what to build | product-discovery (planned) |
| Product-level requirements document | product-prd |
| Feature-level spec with edge cases and acceptance criteria | product-feature-spec |
| Order a product's features into releases: what ships first and why, a roadmap, plan or timeline | product-roadmap |
| Break an approved specification and its design into ordered, implementable tasks | product-backlog |
| North star, KPIs and the instrumentation that measures the product's success metrics | product-metrics (planned) |

## Brand (`brand-`)

| Intent | Skill |
|--------|-------|
| Goal, audiences, positioning statement, headline, content pillars and claim rules: how a person or company shows up in public | brand-strategy |
| A brand's visual identity proved on a first piece (a cover or banner): colours, typefaces, recurring elements, formats and tokens | brand-identity |
| A brand's video identity from approved references and its own videos: cut rate, shot length, captions, colour, hook and length | brand-video-identity |
| How a person or brand writes, from their own texts: tone of voice, register, post structure, reply rules and checkable limits | brand-voice |
| The brand book that compiles it all | brand-guidelines |
| Find or check a name, a handle or a domain: is it free, who else uses it, is it the same everywhere | brand-name |
| The profile a personal brand stands on: who the person is, the proof, the goal, the audiences, the themes | brand-profile |
| Create a brand from nothing: strategy, name, identity, voice and guidelines | flow-brand |

## Design (`design-`)

| Intent | Skill |
|--------|-------|
| Plan or synthesize research with users | design-user-research (planned) |
| User flows, information architecture, wireframes | design-ux-flows |
| A design system for an app or site: palette, colours, fonts, theme, design tokens, light and dark modes, components | design-system |
| Brief for any visual artifact (screen, mockup, logo, presentation, animation, image) for an AI design tool | design-brief |
| Spec for engineering: layout, tokens, states, breakpoints | design-handoff |
| Does the implementation match the design | design-implementation-validation (planned) |
| Run a brief in a design tool, a generator or a code prototype; review what a tool produced | design-execute |
| Accessibility audit | design-accessibility-review (planned) |
| Design the screens of the workbench's own interface (today five: the City, the Building, the Floor, the Lobby and the Control room): the specification, the UX flows, the design system and a brief for each screen. A general flow to design any product end to end is not built | flow-design |

## Engineering (`eng-`)

| Intent | Skill |
|--------|-------|
| Understand an existing codebase's architecture | eng-codebase-map |
| Design the architecture for a feature or system; ADRs | eng-architecture |
| Choose between technical approaches | eng-tradeoffs |
| What does this change touch; dependencies; blast radius | eng-impact-analysis |
| Why does this bug happen (no fixing) | eng-root-cause |
| Write failing unit tests before code | eng-unit-tests |
| Make the tests pass; implement a fix or feature | eng-implement |
| Integration and end-to-end tests after implementation | eng-integration-tests |
| Improve code without changing behaviour | eng-refactor |
| Review a diff; security, edge cases, regressions, performance | eng-code-review |
| Triage dependency security alerts (advisories, vulnerable packages): update or dismiss, with evidence | eng-security-review |
| Update documentation for a change | eng-docs |
| Fix a bug end to end: cause, failing tests, fix, review, pull request | flow-fix-bug |
| Build a feature end to end: specification, design, tests, code, review, pull request | flow-build-feature |
| Improve existing code end to end: impact, options, refactor, review, pull request | flow-improve-code |
| Start a codebase from nothing: clarify the idea, specify the first feature, design it and write the backlog; each todo task of the backlog then becomes its own implement sub-task | flow-new-project |
| A change to existing code that you describe, with the check that proves it, to its pull request | flow-code-change |
| Take a ticket and implement it ("check ticket N and implement it", any ticket id or issue link) | flow-implement-ticket (planned) |

## Delivery and operations (`ops-`)

| Intent | Skill |
|--------|-------|
| Open a pull request | ops-pull-request |
| Update my branch with its base; resolve conflicts | ops-branch-sync |
| Set up or change the CI pipeline | ops-ci-pipeline |
| Secure a repository before it is published: secret scan, pinned checks, branch rules, signed commits, security policy | ops-repo-baseline |
| Cut a release; release notes; versioning | ops-release (planned) |
| Notes for QA about a change | ops-qa-handover (planned) |

## Marketing and growth (`mkt-`)

| Intent | Skill |
|--------|-------|
| What we say and to whom; the words of a landing page or a site (headline, sections, call to action); a value proposition, taglines | mkt-messaging |
| The launch day run sheet: what goes out where, at what time and who does it, for a launch already planned | mkt-launch-plan (planned) |
| Content calendar | mkt-content-plan |
| What is rising in the person's field this fortnight, from the open web, vetted against the strategy (nothing posted, no calendar) | mkt-trend-scan |
| Write a social post (text only, nothing published) | mkt-social-copy |
| Review or rewrite a social profile, network by network (bio, name, link, pinned, cover; nothing is changed on the profile) | mkt-social-profile |
| A script and a caption for a short video post (a Reel, a TikTok, a Short): the text only, nothing recorded, edited or published | flow-short-video |
| Find pictures or short clips on the web for a short video's cutaways from given words (nothing downloaded) | mkt-video-media-search |
| Explain the text and QR codes a scan found in a short video's pictures, clips or finished render, and why each may matter, before the person approves them (it decides nothing) | mkt-video-media-explain |
| Direct the edit of a recorded short video: where each card, picture, transition, zoom and sound goes, from its script, transcript and intonation (a proposal file only, nothing rendered) | mkt-video-animations |
| Publish or schedule drafted social posts, each with its first comment | mkt-publish |
| Reply to comments on the person's own posts; write an engagement policy or set up automatic replies | mkt-engage |
| An audience vote closed: write the post on the winning topic and propose the next round | mkt-vote-round |
| Versions of a landing page to test against each other, for a page whose words are already written | mkt-landing-page (planned) |
| SEO plan | mkt-seo (planned) |
| Email campaign or sequence | mkt-email (planned) |
| How last week's posts did: the figures the person sends for their posts and account, recorded, compared with the week before, with at most three recommendations for the next plan (no platform is read) | mkt-analytics |
| Any request that ends in a post being published or scheduled and the post still has to be written or illustrated ("schedule a post about X", "post about our launch tomorrow") | flow-social-post (planned) |
| Launch end to end | flow-launch (planned) |

## AI inside the product (`ai-`)

| Intent | Skill |
|--------|-------|
| Where would AI add value here; build or buy; is it feasible and affordable | ai-opportunity-assessment (planned) |
| Requirements for an AI feature: quality bar, fallbacks, cost ceiling | ai-feature-requirements (planned) |
| How the interface should handle uncertainty and feedback | ai-ux-patterns (planned) |
| Integrate a model: prompts, retrieval, tool use | ai-llm-integration (planned) |
| Evaluate the product's AI: datasets, graders, thresholds | ai-evals (planned) |
| Privacy, prompt injection, compliance for AI features | ai-governance (planned) |

## Workbench and methods (`core-`)

| Intent | Skill |
|--------|-------|
| Set up a project for the workbench: docs layout, state, autonomy, project instructions | core-project-init |
| Create or update the project's instruction file | core-agents-md |
| Interview about a plan, idea or request until goal, scope, constraints, decisions and open points are written down | core-clarify |
| Research a question with sources | core-research |
| Find what's wrong with this plan or artifact; stress-test it; a second opinion before building | core-critique |
| Create or improve a skill of the workbench | core-skill-creator |
| Security audit of the workbench itself; vet a skill from outside before it is installed | core-security-audit |

## Assistant (`asst-`, optional)

| Intent | Skill |
|--------|-------|
| A task that lists the sources chosen for it ("These sources were chosen for this task") and asks what they say (a total, a date, a clause): answer from them only, each claim quoted; nothing sent or changed | asst-answer |

## Cross-area

| Intent | Skill |
|--------|-------|
| Build a digital product from scratch, business through launch | flow-new-product (planned) |
| A website or a landing page made from the idea to its finished static pages, not only its words | flow-website |
| Where are we; what's next | read state, summarize, propose the next phase (no skill) |
