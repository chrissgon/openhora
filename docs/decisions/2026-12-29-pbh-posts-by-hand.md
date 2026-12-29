## 2026-12-29: A week published by hand is read and marked in the terminal and on the page (PBH; hard limit, changes limit L88)

**What was wrong.** A week published by hand ended `done`, and the terminal and the page said nothing more: the hand-overs and the summary were read by the messaging bridge alone. A person with no messaging app had no list of what to publish and no way to say it was published. Found in a rehearsal of the weekly flow, with no model.

**What.** Two operations over the records of PB29, for the terminal and the page: `posts-by-hand` and `posted`. No new record, no decision that waits, no reminder, nothing published.

**Limit L88, changed.** An address is recorded, and the slot set to `manual`, (a) from a reply in the chat of the hand-over, as before, or (b) from the person in the terminal or on the page, for a hand-over of the project. The check against the platform data file's `post.url` is the same code for both, and only the one calendar cell is written. The maintainer's approval is recorded in the pull request. Whoever may answer on the page may also record the address of a post: the page's permission is the group `answer`.

**Rejected.** A decision for each post (a week by hand opens none, and an approval that publishes nothing would mislead). A file in the project with the texts (a second copy that can differ).

**Choices made in the build.**
- The flag is `--handover`, not `--id`: `--id` is a number in every other row, and one flag has one kind.
- `posted` is in the policy group `answer`, `posts-by-hand` in `read`. No new group: the record of an accepted configuration is near its size cap. A grant of effects has a kind of decision, which `posted` has not.
- "The newest week" is the newest summary of each platform, and only when it was published by hand.
- "The next one" in `progress` is the first post whose slot has not passed, else the oldest late one.
- A day is the weekday and the date of the slot. When every post is late, `progress` says only how many there are.
- With one post, the week ends with the line of `progress`, not with "{count} posts are ready".
- A text with a character nobody can see is printed with its code, as `changes` does; a clean text is exact.
- Both operations are of the natural class `G` and internal (runtime/gated_ops.json), like `task-history`: the terminal and the page alone, never served in words, no confirmation sentence.
- A reason with no sentence of its own is shown as its closed code, as the week's summary does.

**Not done here.** The page itself. A way to drop a post the person will not publish: it stays listed as late, and counted.
