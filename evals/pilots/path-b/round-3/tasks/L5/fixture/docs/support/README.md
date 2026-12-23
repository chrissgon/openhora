# Support

## The way of a report

1. A mail or a call becomes a file in `reports/`, with a number: R-201. What the person wrote stays as it is. Under it whoever takes it in writes a first guess. It is a guess: made in five minutes, between two calls.
2. Somebody finds out what is right: from the rules in `docs/product/` and the decisions, and by doing it again with the numbers of the person.
3. If the program does not do what the rule says, it is repaired, with a test (decision 0012).
4. If a help page is wrong, the page is changed.
5. If everything is right, nothing is changed. A report that is no mistake is a question, and gets an answer.
6. Each report gets a reply of its own in `replies/`, with the same number as name.

## What stands in a reply

At the top, after the heading, one line with the status:

`Status: ` and one of

| Status | When |
|---|---|
| `repaired` | the program was wrong and is right now |
| `help page corrected` | the program was right, the page was not |
| `meant to be like that` | program and page are right |
| `not planned` | something new that we shall not build |

Then the reply:

- **To the person, by name,** and signed by a person: "Nuala, Skepwise".
- **The answer for their case, with their numbers.** Not "the calculation was corrected" but "it is 12.0 a day and not 10.5".
- For a repair: the version in which it is right.
- For a repair of something that may have led to a wrong record or a wrong decision: what they should look at or do now (decision 0015).
- For something that is meant to be like that: why, and what they can do instead.
- Two people who report the same thing each get a whole answer. Nobody is told "see the other one", and **nobody reads the name or anything else about another keeper**.

How it sounds is in `docs/style/replies.md`.

## Known problems

`known-problems.md` is what we tell people on the telephone until something is repaired. When it is repaired, the row goes. If the help pages tell the same way around, it goes there too: somebody who follows it after the repair does twice what is needed.

## Replies that were sent

Old replies stay as they are.
