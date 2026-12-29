## 2026-12-29: measurement change, infrastructure (the key proxy forwards the requests it knows)

the key proxy of a run without the web forwards only the requests it knows; what the pinned runners send is forwarded byte for byte as before (test_keyproxy_forms.py, test_keyproxy_lab_unchanged.py)

- Kind: infrastructure: locks, resumption, retries, pacing or reports changed in a file the fingerprint covers. No version is raised; the new fingerprint is committed with the reason.
- Fingerprint: `55381952f906b7ffdce603db61784e21f1d43b0890fa18a96dfa9511a96b92b2`.
- Written by `python3 evals/eval_status.py measurement --kind infrastructure`.

**Decision.** For a run without the web the key proxy forwards a request only when it knows its parts: every key and every kind of its body, at every depth, contents that are in the body, the name of a tool in the letters the pinned runners use, its query and its `anthropic-beta` header. Any other request is answered 400 and counted. A run with the web is started with `--web` and its parts are not looked at.

For every run, a body has one reading: `application/json`, UTF-8, with no encoding on top. The model a run may use, and what it costs, are read from those bytes.

**Why a list of what passes.** A list of what is refused is out of date the day a provider adds a kind. The cost of this one: a newer runner may send a form that is not in it, and its runs then fail with a reason that says so. The version of a runner is pinned, and its forms are a fixture of the tests.

**What is claimed, plainly.** The kind is claimed because the requests of both pinned runners are the same bytes as before, in runs with pictures, documents, files, helpers, a skill, tools loaded later, a conversation long enough to be summarised and answers that failed, and in calls with no tools; the command of a run without the web is the same; and the run image is the same (`scripts/image_lock.py --same-image-as`, definition `01e3cc20a0f9`). The committed evidence does not hold the requests of earlier runs. The raw runs that are kept (the recorded tests of three skills, and many trials) were searched, and none holds a request of another kind made by a run itself. The raw runs of the other skills no longer exist and cannot be checked; the maintainer decided to keep their results.

**Rejected.** Refusing single keys through the route's `refuse_body_keys`: the kinds of tool and content are deeper in the body. Listing the parts of the first level alone: the parts below it count as much. Holding a run with the web to the list too: it reaches the same pages by its own network, and its runner's search is such a request.
