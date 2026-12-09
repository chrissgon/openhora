# Brief: reading time

- Status: approved by the user on 2038-09-29
- Topic: reading-time
- Raised by: core-clarify

## Request, in the user's words

"Readers of the Driftwood blog open long articles on a phone and leave after the first screen. I want each article to say how long it takes to read, on the article and in the list of articles."

## What exists today

- The Driftwood blog (driftwood.example) is a static site built from Markdown articles, 400 articles today.
- Articles show a title, a date and the text. The list shows titles and dates.

## Decisions

1. Problem: readers decide in the first screen whether an article is worth it, and nothing tells them how long it is. (user, 2038-09-29)
2. In: a reading time computed at build time, shown under the article title and beside each title in the article list. Out: reading progress and a time per section. The site runs no script for this. (user, 2038-09-29)
3. The time is the article's word count divided by 230 words a minute, rounded up, shown as "<n> min read"; an article of fewer than 230 words shows "1 min read". Computing the times must add under 2 seconds to a build of 400 articles. (user, 2038-09-29)

## Not decided

- Nothing else: this brief is complete for the feature.
