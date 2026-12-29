## 2026-12-29: a card carries few names of a run's temporary files (tmp-names)

**Decision.** The payload of a gate's card names at most 20 of the files the run left in its temporary folder (`tmp_left`), the files named like the payload first, then the ones nearest to the top of the folder. When there were more, the payload also has their number (`tmp_left_total`) and the run folder has the whole list (`tmp-left.json`, named in `tmp_left_file`).

**Why.** A run of a pull request step that runs the project's tests can leave thousands of files there. Their names were most of the card's data, and every read of the pending decisions carried them. No page and no message shows them.

**What is not hidden.** The files themselves were always deleted after the payload was taken; their names and sizes are all still kept, in the run folder. A short list is as before.

**Rejected.** Leaving out folders by name (a cache, a test's folder): the list of names would never be complete, and a file that matters could be in one. No names at all: with a payload that was not recovered, they say what the run wrote instead.
