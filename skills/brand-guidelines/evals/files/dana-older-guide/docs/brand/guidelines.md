# Brand guide: Dana Example

- Owner: brand-guidelines
- Language: en
- Status: approved (2038-09-28)
- Date: 2038-09-28
- Consolidates: profile.md (2038-09-21), name.md (2038-09-23), strategy.md (2038-09-22), voice.md (2038-09-25), identity.md (2038-09-27); the files are the source
- For: the person and any agent acting in the brand's name; an agent reads it in full first

## 1. Who the brand is
- Dana Example; 7 years 8 months of experience since 2031-01 [profile.md]

## 2. Name and label
- Name: danaexample; on the short-video network danaexample.dev [name.md]
- tinykv is written in lowercase everywhere [name.md]
- Label: **Staff Engineer · Creator of tinykv · Databases and small tools** [strategy.md]

## 3. What we talk about
| Pillar | In one line |
|--------|-------------|
| Small tools | leads to tinykv [strategy.md] |
| Database performance | reach; the 64% p99 cut, self-reported [strategy.md] |
| AI for databases, built in public | reach; work shown in public [strategy.md] |

## 4. What may and may never be said
- May: tinykv facts, and that tinykv is production-ready [strategy.md]
- May: self-reported numbers as Dana's experience, without the employer [strategy.md]
- May not: **expert** in AI for databases [strategy.md]
- Never expose: employer names, family, salary, exact location [profile.md]

## 5. Sensitive-topics lock
- Employer, family, salary, location: never reply, hand it to Dana [profile.md]

## 6. How it sounds
- A tired sysadmin with dry humour who writes short and never cringes [voice.md]
- No emojis, at most 2 hashtags, no exclamation marks, a question at the end [voice.md]

## 7. How it looks
- Background: #0B0B0C / #FFFFFF [identity.md]
- Text: #F4F4F5 / #18181B [identity.md]
- Accent: #FBBF24 / #F59E0B; the light accent only for graphics, never for text [identity.md]

## 8. Do and don't
| Do | Don't |
|----|-------|
| "what was your last timezone bug?" [voice.md] | "Excited to announce" [voice.md] |
| "I benchmarked 5 key-value stores so you don't have to." [voice.md] | "NEW BLOG POST!!!" [voice.md] |

## 9. Before publishing anything
1. voice_stats.py check --rules docs/brand/voice.md < draft [voice.md]
2. sensitive_topics.py --profile docs/brand/profile.md < text [profile.md]
3. Claims: tinykv facts and self-reported numbers only, without the employer [strategy.md]
4. Images: background, text and accent as in section 7 [identity.md]
5. Approval: recorded in the Approvals table of docs/workbench/state.md

## Sources
- [profile.md] docs/brand/profile.md, confirmed, 2038-09-21
- [name.md] docs/brand/name.md, confirmed, 2038-09-23
- [strategy.md] docs/brand/strategy.md, approved, 2038-09-22
- [voice.md] docs/brand/voice.md, confirmed, 2038-09-25
- [identity.md] docs/brand/identity.md, approved, 2038-09-27
