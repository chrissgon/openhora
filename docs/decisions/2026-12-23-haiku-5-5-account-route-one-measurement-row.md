## 2026-12-23: a measurement-only account route for Claude Haiku 5.5, and its screen (HAIKU-5-5-ACCOUNT-ROUTE; 174 account calls on development sets, no lab run, fingerprint unchanged)

The source is the maintainer's request of 2026-12-22, for the conversation work that follows #1071: to see how Claude Haiku 5.5, on the maintainer's account, does as a backup of the conversation model. This entry adds one route row so that the interpreter's harness can measure it.

- **The row.** `runtime/interpreter_routes.json` gains `acct-claude-haiku-5.5`, kind `account`: `model`, `upstream_model` and `lab_model` `claude-haiku-5-5` (the gate file already lists it with the account's variable), `params` `{max_tokens 2000, reasoning "low"}`, `temperature` null, `deadline_ms` 60000, `reference` false, the retention sentence of the other account rows. It is for tests: `daily_routes()` does not list it (kind `account`), with a test. No other route, the enabling file, the prompt, the catalog and the protocol are untouched.
- **Why `low` and 2000, not `off` and 300.** The row was first asked for as `acct-claude-haiku-4.5` is (300 output tokens, reasoning off). The probe showed that for this model the tool does not honour `off`: it sends adaptive thinking with effort `medium`, while for `claude-haiku-4-5` it sends thinking disabled. A row saying `off` would be false, and thinking would count against 300 tokens. With `low` the tool sends effort `low`, and 2000 tokens is what the Sonnet account row, which also thinks, uses. Settled with the independent reviewer. So a comparison with the Haiku 4.5 row is between different settings.
- **The values** come from `run-text.sh --probe` (no model call, no credential): `runner_version` `run-text/1 cli/2.1.357`, `runner_sha256` as the other account rows, `envelope_sha256` `c34a0d43...`; `stable`, `reply_ok`, `credential_ok`, `outside_ok`, `system_verbatim` and `user_verbatim` true, `messages_requests` 1. They were measured in a cloud container; the maintainer decided on 2026-12-23 that any test may run in the cloud. An account call runs on the host's command-line tool (`lab.account_text` starts the runner on the host), not in the eval image, so the row records that host's tool and not the image's pinned version. A tool or kernel update makes the row refuse until it is probed again.
- **The extras the harness adds.** `system[0]` 74 characters, `system[1]` 62, `messages[1].content[0]` 1129, the same at both probes (tool 2.1.356 and 2.1.357). The last is an environment block that names the operating system's kernel version, so `envelope_sha256` holds only on a host with the same tool version and the same kernel version; elsewhere the call is refused with `E_ROUTE` before the credential is read. Probe again on any other host.
- **Reaching the provider.** The runner gives the tool a closed environment without the proxy variables; from the cloud container that ran the screen the calls arrived. Not verified for another host that needs a proxy.
- **The two older account rows** are pinned to tool 2.1.283 and fail the preflight on a host with a newer tool. They are not changed here.

### The screen (two development sets, two runs each, 174 calls, on the maintainer's account, at commit 873bf04b)

Command, once per set: `python3 runtime/interpreter_measure.py --corpus evals/interpreter/<set>.jsonl --route acct-claude-haiku-5.5 --record <folder outside the checkout>`. Evidence: `evals/interpreter/evidence/ix-20261223T054335Z-4700f637.jsonl` and `ix-20261223T054411Z-15a072f6.jsonl`; answers under `evals/interpreter/replay/acct-claude-haiku-5.5/screen-20261223/`, replayed with no call to the same counts.

| Set | Items | Correct in both runs | Wrong card | Wrong read | Missed | Clarify |
|---|---|---|---|---|---|---|
| `dev-reading-v4` | 37 | 28 (75.7%) | 2 | 0 | 0 | 7 |
| `question-dev-v1` | 50 | 41 (82.0%) | 0 | 5 | 2 | 2 |
| Both | 87 | 69 (79.3%) | 2 | 5 | 2 | 9 |

- An item counts by the worst of its two runs. No provider error and no unreadable reply.
- Latency per call: median 1,502 ms; p95 3,657 ms on `dev-reading-v4` and 2,526 ms on `question-dev-v1` (nearest rank); 7 of the 174 calls took more than 3.5 seconds.
- **The screen.** The stop rule was: more than 10 points below the main model on the two sets together. The main model's run on the same sets, earlier the same day at another commit, gave 72 of 87 (82.8%); its evidence is not in this repository, so that figure cannot be checked here. Haiku 5.5 is 3.5 points below and passes.
- **Limits.** The sets are small and were used for development, so this moves no band. The latency goes through the command-line tool, which adds time and a longer prompt, so it says little about a direct call. The account route stays for tests only: a backup in the product needs a route with the person's own key, and that route needs its own measurement.
- **No backup is named and nothing is switched on.** Naming one is the maintainer's decision.
