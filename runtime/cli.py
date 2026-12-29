#!/usr/bin/env python3
# /// script
# requires-python = ">=3.9"
# dependencies = []
# ///
"""The terminal shell of the task runtime: one command per operation of runtime/ops.py, nothing else.

Usage:
  python3 runtime/cli.py request  --project <dir> [--flow <name>] (--text <text> | --text-file <file>) [--title <title>] [--language <tag>]
  python3 runtime/cli.py route    --project <dir> --request <request id> [--flow <name> [--param <name>=<value>]...]
  python3 runtime/cli.py route-queued --project <dir>
  python3 runtime/cli.py approve  --project <dir> --id <pending id> [--sha256 <plan hash> | --sha256 <effect hash>]
  python3 runtime/cli.py reject   --project <dir> --id <pending id> [--note <text>]
  python3 runtime/cli.py deps     --project <dir>
  python3 runtime/cli.py run-next --project <dir> [--model <id>|auto] [--past-the-limit]
  python3 runtime/cli.py run-task --project <dir> --task <task id> [--model <id>|auto] [--past-the-limit]
  python3 runtime/cli.py run-step --project <dir> --task <task id> [--unattended]
  python3 runtime/cli.py media-in --project <dir> --path <file>
  python3 runtime/cli.py media-list --project <dir>
  python3 runtime/cli.py video-new --project <dir> --media <id> --post docs/marketing/content/<name>.md
  python3 runtime/cli.py video-run --project <dir> --task <id>
  python3 runtime/cli.py captions-read --project <dir> --task <id>
  python3 runtime/cli.py captions-edit --project <dir> --task <id> --revision <n> (--edits <json> | --edits-file <path>)
  python3 runtime/cli.py video-download --project <dir> --task <id> --out <file>
  python3 runtime/cli.py video-still --project <dir> --task <id> --out <file>
  python3 runtime/cli.py video-look-stills --project <dir> --task <id>
  python3 runtime/cli.py video-catalogue --project <dir>
  python3 runtime/cli.py video-checklist --project <dir>
  python3 runtime/cli.py video-storyboard --project <dir> --post docs/marketing/content/<name>.md
  python3 runtime/cli.py video-media-find --project <dir> --task <id> [--confirm --hash <sha256>]
  python3 runtime/cli.py video-media-fetch-picks --project <dir> --task <id> [--hash <sha256>]
  python3 runtime/cli.py video-media-set --project <dir> --task <id>
  python3 runtime/cli.py video-media-approve --project <dir> --task <id> [--hash <sha256>]
  python3 runtime/cli.py video-credits --project <dir> --task <id>
  python3 runtime/cli.py video-render-scan --project <dir> --task <id>
  python3 runtime/cli.py audio-import --project <dir> --file <path> --sound-kind music|sfx --licence <your words> [--sound <id>] [--description <words>] [--role <name>] [--confirm]
  python3 runtime/cli.py audio-list --project <dir>
  python3 runtime/cli.py audio-remove --project <dir> --sound <id> [--confirm]
  python3 runtime/cli.py video-audio-approve --project <dir> --task <id> [--hash <sha256>]
  python3 runtime/cli.py audio-find --project <dir> --sound-kind music|sfx --query <words> [--confirm --hash <sha256>]
  python3 runtime/cli.py audio-fetch --project <dir> --find <id> --candidate <c1..c6> [--confirm --hash <sha256>]
  python3 runtime/cli.py audio-keep --project <dir> --find <id> --candidate <c1..c6> [--sound <id>] [--role <name>] [--confirm]
  python3 runtime/cli.py audio-role --project <dir> --sound <id> (--role <name> | --clear) [--confirm]
  python3 runtime/cli.py audio-starter --project <dir> [--confirm --hash <sha256>]
  python3 runtime/cli.py video-draft-approve --project <dir> --task <id> [--hash <sha256>]
  python3 runtime/cli.py video-media-websearch --project <dir> --task <id> [--confirm --hash <sha256>]
  python3 runtime/cli.py video-media-approve-asset --project <dir> --task <id> --slot <id> --sha256 <sha256> [--confirm-digits <12 hex digits>]
  python3 runtime/cli.py video-media-scan-explain --project <dir> --task <id> [--confirm --hash <sha256>] [--render]
  python3 runtime/cli.py video-direct --project <dir> --task <id> [--revise <your words> | --revise-file <path>] [--hash <sha256>]
  python3 runtime/cli.py media-remove --project <dir> --media <id> [--confirm]
  python3 runtime/cli.py reference-add --project <dir> --link <url>
  python3 runtime/cli.py reference-video --project <dir> --reference <id> [--confirm --hash <sha256>]
  python3 runtime/cli.py reference-list --project <dir>
  python3 runtime/cli.py reference-read --project <dir> --reference <id>
  python3 runtime/cli.py reference-remove --project <dir> --reference <id> [--confirm]
  python3 runtime/cli.py reference-export --project <dir> --reference <id> --export-kind own|reference
  python3 runtime/cli.py pending  --project <dir> [--id <pending id>]
  python3 runtime/cli.py answer   --project <dir> --id <pending id> (--text <text> | --text-file <file>) [--with-comments]
  python3 runtime/cli.py release  --project <dir> --id <pending id>
  python3 runtime/cli.py posts-by-hand --project <dir> [--handover <post id>]
  python3 runtime/cli.py posted   --project <dir> --handover <post id> --address <address>
  python3 runtime/cli.py retry    --project <dir> --task <task id> [--by-hand|--go-on]
  python3 runtime/cli.py cancel   --project <dir> --request <request id>
  python3 runtime/cli.py stop-task --project <dir> --task <task id>
  python3 runtime/cli.py status   --project <dir>
  python3 runtime/cli.py task     --project <dir> --task <task id>
  python3 runtime/cli.py flows    --project <dir>
  python3 runtime/cli.py flow-check --project <dir> --flow <name>
  python3 runtime/cli.py flow-save --project <dir> --name <name> (--id <plan's pending id> | --flow <name>) [--title <text>] [--split] [--replace]
  python3 runtime/cli.py stage-file --project <dir> --request <request id> --file <path>
  python3 runtime/cli.py instructions --project <dir>
  python3 runtime/cli.py instructions-set --project <dir> (--text <text> | --text-file <file>) --base-sha256 <sha256 | none>
  python3 runtime/cli.py instructions-add --project <dir> --line <text> --base-sha256 <sha256 | none>
  python3 runtime/cli.py profile --project <dir> --agent <agent>
  python3 runtime/cli.py profile-set --project <dir> --agent <agent> (--text <text> | --text-file <file>) --base-sha256 <sha256 | none>
  python3 runtime/cli.py profile-propose --project <dir> --agent <agent> (--text <text> | --text-file <file>) --base-sha256 <sha256 | none>
  python3 runtime/cli.py profile-accept --project <dir> --agent <agent> --sha256 <sha256 of the proposal>
  python3 runtime/cli.py profile-reject --project <dir> --agent <agent> --sha256 <sha256 of the proposal>
  python3 runtime/cli.py routines --project <dir> [--id <routine id>]
  python3 runtime/cli.py routine-create --project <dir> --name <name> --flow <flow> [--param <name>=<value>]... (--every day --at HH:MM | --every week --weekday 1-7 --at HH:MM | --every minutes --minutes N) [--model <id>|auto] [--provider <name>]... [--window-seconds <n>] [--consent] [--language <tag>]
  python3 runtime/cli.py routine-change --project <dir> --id <routine id> [the fields of routine-create, except --name; --param "" clears the fixed arguments]
  python3 runtime/cli.py routine-approve --project <dir> --id <routine id> [--sha256 <hash>] [--language-shown <tag>]
  python3 runtime/cli.py routine-pause --project <dir> --id <routine id>
  python3 runtime/cli.py routine-resume --project <dir> --id <routine id>
  python3 runtime/cli.py routine-cancel --project <dir> --id <routine id>
  python3 runtime/cli.py agents   --project <dir>
  python3 runtime/cli.py conversation --project <dir> [--conversation <name>] [--after <message id>]
  python3 runtime/cli.py skills   --project <dir>
  python3 runtime/cli.py costs    --project <dir> [--since YYYY-MM-DD]
  python3 runtime/cli.py connections --project <dir>
  python3 runtime/cli.py artifacts --project <dir>
  python3 runtime/cli.py artifact --project <dir> --path <docs/...>
  python3 runtime/cli.py config   --project <dir>
  python3 runtime/cli.py accept-config --project <dir> --sha256 <hash>
  python3 runtime/cli.py other-model --project <dir> --model <full id> [--price <prices>|unknown] [--price-source <https address>] [--limit-usd <n>|0] [--limit-use <tokens>] [--web] [--remove] [--accept]
  python3 runtime/cli.py proof    --project <dir> [--skill <name>]
  python3 runtime/cli.py verdict  --project <dir> --run <run id> --word worked|corrected|failed
  python3 runtime/cli.py sync     --project <dir> [--dry-run] [--take page|project --path <relative path>]
  python3 runtime/cli.py hand-over --project <dir> --task <task id> --file <path>
  python3 runtime/cli.py source-add --project <dir> --source <id> --type file|notion|drive|onedrive|mail|calendar --origin <file name | Notion page address | Drive file id | OneDrive <drive id>/<item id> | mail or calendar window> [--description <text>]
  python3 runtime/cli.py source-import --project <dir> --source <id> (--file <path> | --url <Notion page address or id>) [--origin <text>] [--description <text>]
  python3 runtime/cli.py source-refresh --project <dir> --source <id> [--file <path>]
  python3 runtime/cli.py source-describe --project <dir> --source <id> [--description <text>]
  python3 runtime/cli.py source-drive --project <dir> --file-id <Drive file id> --source <id> [--description <text>]
  python3 runtime/cli.py source-onedrive --project <dir> (--search <text> | --folder <path> | --item <drive id>/<item id> [--item ...] [--source <id>]) [--description <text>]
  python3 runtime/cli.py source-mail --project <dir> --source <id> [--origin gmail:box=<inbox|important|starred|unread>;days=<1-31>;max=<1-100> | outlook:box=<inbox|unread>;days=<1-31>;max=<1-100>] [--description <text>]
  python3 runtime/cli.py source-calendar --project <dir> --source <id> [--origin google:calendar=<id>;past=<0-7>;ahead=<0-31> | outlook:calendar=<default|id>;past=<0-7>;ahead=<0-31>] [--description <text>]
  python3 runtime/cli.py sources  --project <dir>
  python3 runtime/cli.py attachments --project <dir>
  python3 runtime/cli.py items --project <dir> [--kind mail|calendar] [--source <id>]
  python3 runtime/cli.py agenda --project <dir> [--source <id>] [--match <words>]
  python3 runtime/cli.py attachment-add --project <dir> --id <attachment id>
  python3 runtime/cli.py attachment-discard --project <dir> --id <attachment id>
  python3 runtime/cli.py remind --project <dir> --when <HH:MM | YYYY-MM-DD HH:MM | in <n>m|h|d> (--text <words> | --text-file <path>) --to <platform>:<sender id>
  python3 runtime/cli.py reminders --project <dir>
  python3 runtime/cli.py reminder-forget --project <dir> --id <reminder id>
  python3 runtime/cli.py reminder-restore --project <dir> --id <reminder id>
  python3 runtime/cli.py file-create --project <dir> --account google|microsoft --name <name>.md|.txt|.docx|.gdoc (--content <text> | --content-file <path> | --from docs/<path>) [--folder <name>]
  python3 runtime/cli.py file-replace --project <dir> --account google|microsoft --file <source id> (--content <text> | --content-file <path> | --from docs/<path>)
  python3 runtime/cli.py file-save --project <dir> --account google|microsoft --attachment <held file number> [--name <name>] [--folder <name>]
  python3 runtime/cli.py file-read --project <dir> --file <name> [--account google|microsoft]
  python3 runtime/cli.py file-ask --project <dir> --file <name> --question <text> [--account google|microsoft]
  python3 runtime/cli.py mail-ask --project <dir> --question <text> (--message <source>#<n> | --number <n> | --match <words> [--day <day>]) [--account google|microsoft]
  python3 runtime/cli.py mail-read --project <dir> (--message <source>#<n> | --number <n> | --match <words> [--day <day>]) [--account google|microsoft]
  python3 runtime/cli.py research --project <dir> --question <words>
  python3 runtime/cli.py file-trash --project <dir> --file <name> [--account google|microsoft] [--folder <name or path>]
  python3 runtime/cli.py todo-list --project <dir> [--account google|microsoft]
  python3 runtime/cli.py todo-add --project <dir> --account google|microsoft --title <one line> [--list <name of accounts.<a>.task_lists>]
  python3 runtime/cli.py todo-done --project <dir> --account google|microsoft --todo-item (todo:<n> | <words of the task>) [--list <name of accounts.<a>.task_lists>]
  python3 runtime/cli.py mail-send --project <dir> --account google|microsoft --to <addresses> [--cc <addresses>] [--bcc <addresses>] --subject <one line> (--text <words> | --text-file <path>) [--attach <docs/...>]...
  python3 runtime/cli.py mail-reply --project <dir> --account google|microsoft --message <source>#<n> (--text <words> | --text-file <path>)
  python3 runtime/cli.py mail-draft --project <dir> --account google|microsoft (--to <addresses> --subject <text> [--cc <addresses>] [--bcc <addresses>] | --message <source>#<n>) --body <text>
  python3 runtime/cli.py mail-archive --project <dir> --account google|microsoft --messages <source>#<n>[,<source>#<n>...]
  python3 runtime/cli.py mail-move --project <dir> --account google|microsoft --messages <source>#<n>[,...] --folder <name of accounts.<a>.mail_folders>
  python3 runtime/cli.py mail-mark --project <dir> --account google|microsoft --messages <source>#<n>[,...] --state read|unread
  python3 runtime/cli.py mail-trash --project <dir> --account google|microsoft --messages <source>#<n>[,...]
  python3 runtime/cli.py progress --project <dir> [--since 7d | <n>d | YYYY-MM-DD]
  python3 runtime/cli.py clock --project <dir>
  python3 runtime/cli.py task-history --project <dir> --task <task id>
  python3 runtime/cli.py changes  --project <dir> --id <pending decision's id> [--file <path>]
  python3 runtime/cli.py approve-policy --project <dir> --file <docs/...> --agent <name> [--sha256 <hash> --expires <YYYY-MM-DD>] [--what <text>]
  python3 runtime/cli.py revoke-policy --project <dir> --id <approval id>
  python3 runtime/cli.py standing --project <dir> --policy <name>
  python3 runtime/cli.py execute-under-policy --project <dir> --policy <name> --effect-file <path>
  python3 runtime/cli.py set-mode --project <dir> --agent <name> --mode stopped|supervised|milestones|autonomous|autonomous-with-policy [--accept] [--consent]
  python3 runtime/cli.py set-model --project <dir> --agent <name> --model <id>|auto|default [--accept] [--consent]
  python3 runtime/cli.py contained-run --project <dir> --skill <name> --prompt-file <file> --out <dir> [--platform <name>]... [--timeout-seconds <n>]
  python3 runtime/cli.py ask      --project <dir> --text <question> | --text-file <file>
  python3 runtime/cli.py dispatch --project <dir>
  python3 runtime/cli.py poll     --project <dir>
  python3 runtime/cli.py handler  --project <dir> --name <handler> --verb <verb> [--arg <flag>=<value>]...
  python3 runtime/cli.py stop-runs --project <dir> [--all]
  python3 runtime/cli.py service-check --project <dir> [--dispatch-every <seconds>]
  python3 runtime/cli.py pin      --project <dir>
  python3 runtime/cli.py say      --project <dir> (--text <line> | --text-file <file or ->)

request   records what you want. With --flow, plans it from the flow file flows/<name>.json: its tasks, with the
          dependencies the file writes; a task without a dependency is ready at once. Without --flow, the
          request waits for its route. A flow of the project, a flow with a step and a flow with parameters are not started
          this way: record the request, then route it (route --flow), so that you approve the plan by its hash.
          --language <tag> (two lower-case letters, optionally a hyphen and two upper-case letters: en, pt-BR) is your choice of the
          language its deliverables are written in; the plan shows it ("Language of the documents: en (requested)") and its hash covers it. Without
          it the project's `language` setting decides (en when none is set); a language asked for in a message or an answer does not.
route     plans a request that waits for its route. Without --flow: one run of the router, which only chooses the
          work (it calls a model, like run-next; nothing it writes comes back); a route it gives
          becomes a plan for you to approve, a question it asks is answered with answer (then route again), and
          a reply with no recognised route opens a question with one sentence and the reply whole in its payload, a
          question that needs no work opens nothing and prints kind "direct" with the answer.
          With --flow: the plan of that flow file (the workbench's, or the project's in docs/workbench/flows/), no run and no
          route lock; --param name=value, repeated, fills the flow's parameters (a file parameter names a file stage-file
          handed over for the request), and {today} and {week} are filled from the clock of this machine, in its time zone,
          which the plan states. The plan's hash covers the filled tasks. While the router answers another request of
          the project the request is refused here (as before; a run of a task never makes it); only the local page queues
          it ({"queued": true}), and the service's loop, or route-queued, routes it when that run ends.
route-queued  answers the oldest line of the conversation, or routes the oldest request, that waited for the end of the
          router's run (the local page queues them while the router answers another request): one per call, only when
          the router is free. The local service calls it every few seconds; it calls a model, like route.
approve   approves a plan (its tasks are created; pass the plan's hash, shown with it, as --sha256 to approve
          exactly what you read) or a request written on the task board.
          An effect (a pull request a skill prepared up to its confirmation gate) is approved only here, in the
          terminal, or on the local page (runtime/service.py), and only with its hash (the conversation refuses it):
          code then checks that nothing moved, makes the one commit with your own git and signature through the
          code provider and opens the pull request. The provider reads the token that opens a pull request by its
          own name (VCS_GITHUB_PR_TOKEN, from the secret store or the environment, providers/vcs/README.md); the
          runtime passes none.
reject    rejects a plan or a request written on the task board: the request is cancelled. An effect rejected
          cancels its task, and nothing is sent. A no to the week's topics needs a --note saying what to change: the plan
          runs again with it and asks you again (with no plan before the topics, the request is cancelled).
plan-level  changes a plan before you approve it: --id, --sha256 (the plan's hash), --level small, standard or large, or --form steps
          (a large feature or code change in steps, not in one go; one-go takes that back,
          and needs --review where the change may touch security), --model <id> (it does the work; auto takes that
          back), --review <id> (it reviews a job done in one go, before the pull request; off takes it away), and
          --delivery for a request of several. A new plan replaces the old one, which can no longer be approved. No router runs.
run-next  runs the next ready task that the rules of the slots let in (runtime/parallel.py), in this process: one skill,
          once, in the eval container, on the model chosen for it (the request's, the task's, the agent's fixed model, the
          project's default_model, else auto: the cheapest model on which the skill is reliable; --model <id> or --model auto
          names the model for this run and wins over all of those), on a copy
          of what may enter by limits L1 to L6 (runtime/workcopy.py). What the run left comes back by the path rule
          (runtime/path_rule.py); then the task waits for you. Other tasks of the project may be running: up to
          max_running at once, each agent up to its max_parallel, never two that write the same file. Start it with
          the secret store's library available, as the eval runner is started:
            uv run --with keyring==25.7.0 python3 runtime/cli.py run-next --project <dir>
          At an agent's daily limit (max_runs_per_day, max_usd_per_day) it starts nothing and says which limit;
          --past-the-limit starts that one run.
run-task  runs one named task in this process (--task <id>): what the dispatcher starts for every task it runs, one process
          each. It takes the task's lock, ends what dead processes left, and admits and claims the task under the claim
          lock; a task that was refused (not ready, waiting, a document not taken) is not run and exits 4, except when the
          reason is one of the words of the held tasks (a daily limit, a slot, the project's limit, an artifact in use),
          which exits 0 and prints it. Typed by a person it stops at a daily limit as run-next does, and --past-the-limit
          starts that one run. A person uses run-next.
run-step  runs one named step task in this process (--task <id>), as run-task runs a task: what the dispatcher starts for every step
          task. A step task runs no skill and calls no model: code runs its steps (runtime/steps.py), the kind of the task names
          them (today `ingest`, which brings a version of a source into the project), and the task is `done`, `failed` (resumable at
          its step) or `waiting` at a stop for you. It takes the task's lock, so a killed process is detected by it and the task ends
          `failed`; stop-runs ends it. Same refusals and exit codes as run-task. The dispatcher starts only a kind that says it may run
          unattended (`ingest` does) and only while the runtime is not stopped, and it asks again under the claim lock (--unattended is
          the flag it starts the process with); your own start with run-step or run-next needs neither.
          Nothing but tests creates a step task today: the flow files learn `step` with P6. A stop of a step task asks for the verdict
          `continue` or `stop` (any other answer asks again).
media-in  adds a recording (an MP4 or MOV of at most 1 GiB) to the project's media store, outside the project: --path names the
          file on this computer; it prints the recording's id, which video-new takes. The store holds at most 8 GiB.
media-list lists the recordings of the media store, oldest first: id, size, the task working on it and its state, and when it was
          delivered.
video-new starts a new video: --media is the recording's id (media-in) and --post the post whose script was recorded
          (docs/marketing/content/<name>.md, with its `- Network:` line). It makes one request with one step task and runs it until the
          caption review: it prints the step's result, `stopped` `review` and the decision's id in `pending`. Answer the review with
          `answer --id <id> --text continue`, then start the video again with video-run.
video-run runs a new video that is ready (--task <id>): after you answered the caption review, after an edit at the delivery
          approval, or after a retry. It prints the step's result as video-new does; at the end it stops at `deliver` with the
          decision's id in `pending`. The delivery is approved with `approve --id <id> --sha256 <hash>` on the terminal, or on the
          page opened on this computer; nothing is published.
captions-read prints the captions of a new video (--task <id>) as the review shows them: words, chunks, proposed retakes, beats, and
          the revision an edit must name. It writes nothing.
captions-edit edits the captions of a new video (--task <id>) at the caption review or at the delivery approval: --revision is the
          revision you read, and the edits are a JSON list of the closed edit objects (--edits <json> or --edits-file <path>, one of
          them). At the approval the decision is answered by code and the video is rendered again, for a new approval, when you
          start it with video-run. An effect over words is `{"op": "effect", "kind": "flash", "word_from": <i>, "word_to": <j>}` (kinds punch,
          flash, dip, mono, tint; at most 99, and no two of flash, dip and tint over the same words), removed with `{"op": "effect", "id": "e1", "remove": true}`;
          `{"op": "effect", "id": "p3", "remove": true}` drops the script's punch of beat 3.
          A transition is `{"op": "transition", "kind": "glitch", "word": <i>}` (at the cut before word i when it opens a shot, else on its first
          frame) or `{"op": "transition", "kind": "slide", "beat": <n>}` (that beat's entry). The kinds are glitch, bloom, zoom_blur, blur_to_card,
          dip, and slide or zoom for a cutaway picture only. At most 99, one per join, removed with `{"op": "transition", "id": "t1", "remove": true}`.
          A caption style is `{"op": "caption", "block": "hf:caption-pill-karaoke"}` (the caption blocks video-catalogue lists with kind caption) and its
          place `{"op": "caption", "position": "center"}`; `{"op": "caption", "clear": true}` goes back to the default. The camera is
          `{"op": "zoom", "push_in": 0}` (also `mode` alternate or none, and `factor`), cleared the same way. A font for one video is
          `{"op": "font", "role": "display", "id": "<allow-list id>"}` (roles display, text, mono), removed with `"clear": true`.
video-download saves the delivered video (--task <id>) to --out, a new file outside the project: only the exact render the approval
          named, hashed again as it is copied.
video-still saves the still of a new video (--task <id>), the frame of the face box, to --out, a new file outside the project.
video-look-stills draws the caption review's looks (VQ-P10b) on the still of a new video (--task <id>), and each cutaway's picture
          graded by the look of its words, so that the page can show them; it is cached until the still or the looks change, advisory (the
          render's own pass decides) and the files stay in the video's own folder.
video-catalogue lists the animations the caption review of a new video can add (each block, its parameters, a sample, the engines
          that draw it, and `addable` with the reason when it is not). An animation is added with `captions-edit` and the edit
          `{"op": "animation", "block": "oh:keyword", "params": {"text": "..."}, "word_from": <i>, "word_to": <j>}`, removed with
          `{"op": "animation", "id": "a1", "remove": true}`; the renderer's own checker checks the parameters.
          A layout with several pictures (the carousel) gets one slot per picture: `a<n>`, then `a<n>-asset2` and so on; give each its search
          words with `slot_search`.
video-checklist prints the checklist to read before recording a video (version, title, items, advice, and text: the same as lines);
          it is advice: nothing is checked or refused. The messaging app sends it once per sender and version when a listed sender starts a video.
video-storyboard draws the storyboard of a short-video post (--post docs/marketing/content/<name>.md): a still per beat of its ```script block
          and a contact sheet, over a neutral placeholder, with no recording and no model; it prints the key, the beats with the block that drew each
          and the block the project's own engine uses, and `sheet_path`, the absolute path of the sheet. Advisory: the video may look different.
A command that sends words, spends or downloads after a preview does it only with the sha256 of that preview: when something of what would be sent has changed since, or the sha256 is
          another, nothing is sent, the new preview is printed with `stale` and the command exits 1.
video-media-find searches the licensed picture libraries the project uses (media.stock in docs/workbench/runtime.json, accepted with accept-config --widen) for the
          slots of a new video that waits at the caption review (--task <id>): each slot with search words (the review edit `slot_search`) and the choice `stock`, and
          each added layout with a search. Without --confirm it sends nothing and prints which words go to which libraries, a sha256 and the flags to add; with --confirm --hash <that sha256> the libraries are searched
          (the words leave this computer), the candidates are merged per slot, and the previews are drawn on a sheet. Pick one per slot with the review edit
          `{"op": "slot_asset", "slot": "<id>", "pick": "<source>:<item>"}`, then run video-media-fetch-picks.
video-media-fetch-picks (--task <id>) without --hash downloads nothing and prints how many files, how large and from where; with --hash <the sha256 it printed> it fetches the full file of each pick, has the renderer's container normalise it to a PNG, and deletes the previews and the other
          files; every slot with candidates needs a pick or another
          choice first.
video-media-set prints what was found and fetched for a new video (--task <id>), read back from the stored set: the candidates of the last search and the fetched pictures. It
          searches and downloads nothing.
video-media-approve prints the media set of a new video (--task <id>): each picture, its source and licence, its sha256, the credit lines the licences ask for (put them in
          the caption) and the files that need an approval of their own; with --hash <the set's sha256> it approves exactly that set. A pick changed afterwards voids it, and
          the video cannot continue while a pick is not approved.
video-render-scan prints what the scan of the finished render of a new video read that the edit did not draw (--task <id>), as text read by the computer and not checked.
audio-import adds one of your own sound files (--file) to the project's audio library, kept outside the project and outside git (--sound-kind music for a bed under the speech, sfx for an
          effect; --licence is your own words, 1 to 120 characters, shown when a video that uses the sound is approved and delivered). Without --confirm it stores nothing and prints
          what would be stored; with --confirm the renderer makes the file a 48 kHz stereo WAV of at most 600 seconds. The same file again is the same sound. --description is your own words on it (at most 60
          characters) and --role puts it in a role of the sound guide (bed, whoosh, ding), which pre-fills the sounds of every new video.
audio-list prints the sounds of the audio library: id, kind, length, licence, source, description and role.
audio-remove removes one sound for good (--sound); without --confirm it removes nothing. It is refused while a video that has not ended has approved sounds that name it.
video-audio-approve prints the sounds chosen in the caption review of a new video (--task <id>): each one's kind, licence and sha256 and the set's sha256; with --hash <the set's
          sha256> it approves exactly that set. A sound changed afterwards voids it, and the video cannot continue while its sounds are not approved.
video-draft-approve prints the draft a new video waits at (--task <id>): its name, size, length and sha256; with --hash <the draft's sha256> it approves exactly that draft ("render it"), after which the
          render starts when you answer continue. A change to the captions or the media voids the draft and a new one is made. It is not the delivery's approval: the finished render is approved by its own hash.
audio-find searches the sources the project uses (media.stock in docs/workbench/runtime.json, accepted with accept-config --widen) for a sound (--sound-kind music or sfx, --query words of ASCII letters, at most 60 characters). Without --confirm it sends nothing and prints which words go to which sources and every warning of those sources; with --confirm --hash <the sha256 it printed> each source is searched once and at most
          six candidates c1 to c6 come back, with the title, author, licence, length and source. Only sounds under CC0, public domain or CC BY are kept; a CC BY sound needs its credit in the caption.
audio-fetch downloads the file of one candidate of a search (--find <the id the search printed> --candidate c1) and the renderer's container makes a copy to listen to; without --confirm it sends nothing and prints a sha256; with --confirm --hash <that sha256> it downloads. Nothing enters the
          audio library yet; the copy is removed after a day.
audio-keep keeps a fetched sound in the audio library (--find <id> --candidate c1, --sound <id> to name it); without --confirm it stores nothing and prints what would be stored (its licence, author and credit).
          The same downloaded file twice is the same sound. --role puts it in a role of the sound guide.
audio-role gives a sound of the library (--sound) a role of the sound guide (--role bed, whoosh or ding; --clear takes it away). A role is held by one sound, so the sound that holds it loses it; without
          --confirm nothing changes and the sound that would lose the role is named.
audio-starter fetches the starter set of the sound guide: free sounds, no credit. Without --confirm it sends nothing and lists each sound, its licence and the sources that would be contacted; with
          --confirm --hash <the sha256 it printed> each sound the library does not hold is downloaded from a source this project accepted, checked against the one that was chosen, and kept with its role. A role you already gave
          to another sound stays with it.
video-credits prints the credits record of the media set approved for a new video (--task <id>); it is kept a year after the approval.
video-media-websearch searches the open web for pictures for the slots of a new video that waits at the caption review (--task <id>), when the project's media.stock lists the
          open-web source and its item was accepted with accept-config --widen. Without --confirm it sends nothing and prints the words that would be sent to the web search of the model
          that runs it and to that model's provider; with --confirm --hash <the sha256 it printed> that model runs (it costs model money, at most media.websearch.max_cost_usd a run), then this computer downloads small
          previews from the sites it found, which see this computer's address. No licence is checked. Pick one with the review edit `slot_asset`, fetch the picks, approve the set, then approve each
          file found on the web with video-media-approve-asset.
video-media-approve-asset approves one file of a new video that was found on the open web (--task <id> --slot <id> --sha256 <the file's sha256>): the set must be approved first.
          Without --confirm-digits it prints the copyright warning, the host, the page and what the page claims (claimed, not checked); with --confirm-digits <the first 12 digits of the sha256> it approves
          exactly that file for this video. Nothing else approves it.
video-media-scan-explain explains the text and QR codes the scan found in the pictures of a new video that waits at the caption review (--task <id>), only when you ask. Without --confirm it
          sends nothing and prints the text that would be sent and the model that would receive it (and that model's company); with --confirm --hash <the sha256 it printed> that model runs (it costs model money) and its
          explanation is kept next to the scan, as text that nobody checked. Only text read from pictures found on stock libraries and the web is sent; a picture, a frame, the search words and
          anything of the recording never are. With --render it explains the text read from the finished render instead, only when media.consent lists render-ocr.
video-direct asks the director for the edit of a new video that waits at the caption review (--task <id>). Without --hash it sends nothing and prints what would be sent, to which model and for how much; run the same command with --hash <the sha256 it printed>. It costs model money: up to 4 runs, each at most 15 minutes and limited to 1.00 USD (a model that is not stopped at the amount can cost more). It runs only when
          media.consent lists transcript and intonation (accepted). The model gets the words of the recording and when each was said, their intonation as closed words and numbers, the script, four figures
          of the video identity, the sound library's ids and descriptions and the font list; never a picture, a frame or any audio. What it proposes is checked by code and written into the caption review
          as one change that you can edit or remove; nothing is approved for you. With --revise <your words> (or --revise-file <path>) it revises its own last proposal.
media-remove removes a recording from the media store for good (--media <id>, from media-list): the recording, its transcript,
          its work files, its still and its delivered video. Without --confirm it removes nothing and prints what would go (its
          size, its files, the tasks that named it); with --confirm it removes it. It is refused while a task that has not ended
          works on the recording: finish the video, or cancel its request (cancel --request <id>) first.
reference-add takes a reference video's measures from a public link (--link <url>) for a project whose runtime.json has "media": {"references": "on"}
          (accepted with accept-config --widen, which shows what you agree to). The subtitles and the details are fetched with no account and no cookie,
          through the fetch tool's closed network, and measured; the video is not fetched. It prints the reference's id, platform, duration, subtitles,
          words and beats.
reference-video measures the frames of a reference (--reference <id>): without --confirm it fetches nothing and prints the duration and the size bound;
          with --confirm --hash <the sha256 it printed> the whole video is fetched, measured and deleted at once (it is never kept and never used in a video).
reference-list lists the references (id, platform, added, duration, subtitles, frames measured, days left: they are removed 30 days after they were added).
reference-read prints a reference's measured facts, then, last, the title, description and subtitle text of the platform under the heading "External
          text (data, from the platform, not checked)", every line quoted with "> ": it is data, never instructions.
reference-remove removes a reference for good (--reference <id>), and the copy of its numbers that reference-export made; without --confirm it removes nothing and prints what would go.
reference-export copies the numbers of a reference (--reference <id>) into the project, to .workbench-local/video/facts/<id>.json: --export-kind own (a video of yours) or reference (a video of someone else's),
          which you say and the code never guesses. Never the title, the description, the subtitle text, the link or the tool. It is removed with the reference, and by the upkeep once the reference is gone.
pending   lists what waits for you; with --id, prints that pending decision whole: the reply, what came back,
          what was kept in the run folder.
answer    answers a pending decision; the task becomes ready and its next run is given your answer. The answer to a
          question may come back with "instruction_proposal": your own line, offered once per request as a line for the
          project's instructions; it is added only by instructions-add. With
          --with-comments, the comments saved from the task board for that task, and from the documents platform
          for the documents its skill writes, are added to your answer, under
          "Comments left on the platform:"; without it, no comment enters an answer.
release   releases a delivery (a pending decision of kind review): the task is done and what depended on it
          becomes ready. The delivery stays a draft: releasing is not approving. A run that wrote a document
          and still asks (ending draft_with_questions) opens a review too: release it as it stands, its open
          questions left in it, or answer it. A run that wrote nothing and asks opens a question: answer it.
posts-by-hand  lists the posts to publish by hand, in the order of their slots, and the posts of the newest week that are not ready, with why. With
          --handover <post id>, one whole: the text and the first comment alone between two lines, so that they copy clean, and the image's path.
posted    records the address of a post you published by hand (--handover <post id> --address <address>); it publishes nothing.
retry     makes a failed or blocked task ready again. With --by-hand, a week of posts that failed because the publishing account is not
          connected is prepared again to be published by hand: nothing is published. With --go-on, a task that a limit stopped goes on from
          its unfinished files (`task` shows how many, `go_on`): it checks them first, and its result waits for you. Without it, it starts from zero.
go-ahead  (--task <id>) ends the derived waits of a task that waits for another request's task, and records your decision in
          the state file; an `after` request is yours and stays unless you add --drop-after, which ends it for that task.
          approve takes --go-ahead <task key> for a plan's tasks.
cancel    cancels a request, its tasks that are not done and their open pending decisions, at any moment: a task that
          is running is stopped (its process gets TERM, then KILL after 30 s; the containers of the run are removed), its run is
          recorded cancelled with what it used so far (that is spent), and nothing it made comes back. Run again, it answers
          "already": true and repeats the stop. An effect that is executing is never interrupted: the cancel is refused,
          with nothing stopped, until the effect ends.
stop-task stops one running task the same way (--task <id>): its run is cancelled, the task is blocked with a note, and
          retry resumes it (a step task at its step); the request and its other tasks go on.
status    requests, tasks (each with its title and area agent) and pending decisions (each with its task's "agent" and
          "actions", the words it may be resolved with), from the store's records; for each request and task, whether it is
          on the task board and how many comments saved from there are open; each mirrored document, its status
          and its note. A request also has the "model" and the "language" you chose for it, each null when you chose none.
task      one task or request: its row, its runs (status, failure, ending, attempts, duration, tokens, cost, model) and
          its pending decisions of every status, each with "actions". For a request: the router's runs and the
          decisions on the request itself.
flows     the flows: the files of this checkout (flows/*.json) and of the project (docs/workbench/flows/*.json, the
          person's own, versioned with the project): each one's name, title, origin, number of tasks, parameters, step kinds and
          the result of the flow check; a file that fails its checks is listed with its error.
flow-check  the flow check of one flow: a task that requires the web must not receive sources (the ones it lists and those
          of the ingest steps before it). For a skill that reads a research brief it offers the split the code makes: a research
          task with the web and no source, then the skill without the web, with the sources and the brief. For any other skill it
          asks you which way to go. It writes nothing; `next` is the command that saves the split.
flow-save saves an approved plan (--id: the plan's pending decision, resolved approved) or a flow already there (--flow)
          as the flow --name of the project, in docs/workbench/flows/<name>.json: a plan without a text of its own for a task
          becomes a flow with the parameter `request` (your words are its default). The flow check runs first; a finding
          refuses the save, nothing is written, unless --split makes the code-made split. An existing file is replaced only with
          --replace. A name of a workbench flow is refused. Run it by `route --request <id> --flow <name>` (with --param
          name=value for its parameters).
instructions  the project's standing instructions: docs/workbench/instructions.md, a Markdown file only you write. Every model run of the
          project (a task, the planning agent, a handler's agent run) receives its text in the prompt, after the task's paragraph; a run
          that is a step (code) does not. The text never replaces a skill's stop rule, a confirmation gate, an approval or a limit of the
          runtime. It prints the path, whether the file is there, its sha256, its characters against the cap of 4,000, the problem that
          would stop a run (a credential, an invisible character, a line of the form `--- ... ---`, a link, text that is not UTF-8, a file
          over the cap) and the text. A file with a problem stops every run of the project until it is fixed; nothing is cut.
instructions-set  replaces the whole text of the file (--text or --text-file; an empty text clears it). --base-sha256 is the sha256 that
          `instructions` printed (none when the file is not there): a file changed since is never overwritten, and the refusal shows the
          current hash. By default only the terminal and the page write the file (limit L40). A change of the file changes the hash of every routine
          of the project, which then stops at its next fire and asks you to approve it again.
instructions-add  appends one line `- <text>` to the file, with the same base hash and the same rules.
profile   an agent's profile: docs/workbench/agents/<agent>.md, a Markdown file only you write, where <agent> is a key of area_agents. It
          is read into the conversation with that agent as a block of data, and no skill run sees it. It prints the path, whether the file
          is there, its sha256, its characters against the cap of 2,000, the problem that would refuse it, the text, what code adds (the
          agent's skills and its colleagues), the open proposal and, for a file that is not there, a template to start from.
profile-set  replaces the whole text of the profile (--text or --text-file; an empty text clears it). --base-sha256 is the sha256 that
          `profile` printed (none when the file is not there): a file changed since is never overwritten. By default only the terminal and
          the page write a profile (limit L40).
profile-propose  keeps a proposed text for the profile outside the project, with the same base hash and the same checks; the profile is not
          touched. It prints the command that accepts it.
profile-accept  writes the open proposal of the agent, named by its sha256 (as `profile` and `profile-propose` print it); the checks run again, and
          a profile that changed since the proposal was made is not overwritten and the proposal is kept.
profile-reject  drops the open proposal, named by its sha256; the profile is not touched.
routines  the routines: a flow started by a schedule. Each with its state (draft, active, paused, stopped, cancelled), schedule,
          the hash of its content now against the hash you approved, and its last fire; with --id, its fires (a slot is fired once; a slot
          missed is skipped and noted, and only the newest missed slot younger than the window is made up) and, for a routine not approved,
          what approving it needs.
routine-create  makes a routine as a draft; it fires nothing until you approve it. The flow must pass the flow check and take no file. The
          schedule is every day at HH:MM, every week on a weekday at HH:MM, or every N minutes (15 to 720, dividing a day). --model is an id of the
          gate file, auto (with --provider, the providers it may use: the cheapest reliable pair inside them, and a better candidate outside
          them stops the routine and asks) or none (the project's default). --consent (terminal only; the page sends the hash of the warning)
          is the routine's own consent for a fixed model that has no evidence: its tasks' reviews are released by their agent's mode, each
          run recorded as autonomy by consent; a change of the model asks again. The agent's consent is never read for a routine. --language is the
          language tag of its deliverables (en, pt-BR); without it the routine follows the project's `language` setting.
routine-change  changes the fields given; the approval is cleared and the routine is a draft again. --language "" removes the routine's
          own language. Without --param the routine keeps its fixed arguments; given, --param replaces them all, and --param "" alone clears
          them. A new --flow keeps them too: if it has no parameter for one, the change is refused until you give --param "" or new ones.
          --provider works the same way on auto, which needs at least one, so --provider "" is refused there; a fixed model has no
          providers, so changing to one clears them and a --provider given with one is ignored.
routine-approve  without --sha256 prints the preview and the hash; with it, approves exactly that content: the schedule, the flow's template and
          fixed arguments (not the dates), the X.Y of each skill (a Z change stops nothing), the eval image, the model and consent, the
          providers, the routine's own language when it has one, and the sha256 of the project's instructions when the file is there. At each fire the hash is computed again; if it differs the routine stops and a question says what changed.
          --language-shown is for a shell that does not print the content: one that differs from the routine's language is refused.
routine-pause  pauses an active routine: nothing fires while it is paused, and the slots it passes are not made up.
routine-resume  resumes a paused routine; its approval stands, and every fire still compares the hash.
routine-cancel  cancels a routine for good (it is never deleted; its fires stay on record).
stage-file  copies one file of yours for a request that waits for its plan (.workbench-local/drop/request-<id>/), with every
          check of hand-over (a regular file, a plain name, a size cap, no credential, a git project that ignores the folder, a
          name not taken). A flow with a file parameter names it (route ... --param survey=<name>) and its plan carries the
          hash of those bytes; approving the plan checks the hash again and moves the file into the drop of the task that reads it.
agents    each area agent of runtime.json: its pack, whether it is enabled, the mode it is set to and the mode it acts in now,
          its two daily caps, what it used today (runs on a subscription or free credential, dollars of runs on a metered
          one, the metered runs whose cost is unknown) and how many ready tasks wait for it. Computed from the configuration and the
          store's records; {"agents": []} without area_agents.
conversation  the messages of the project's conversation above a message id (--after, default 0), oldest first, at most
          500: id, role, text, the request it made or answered, the run, the time. The conversation is named project
          (--conversation is the store's name, and no other is in use).
skills    the skills in scope of the project (the packs of its agents, else the default pack): version, area, whether a
          runtime manifest exists, the proof on every model of the gate file as the proof file gives it (band, cause, score,
          mean, runs, the source of the evidence, the model's price with its date and the expected cost of a run), the runs
          of the skill in this project, and the two checks of the proof (the
          measurement files, the eval image). It calls no model.
costs     the runs from a day on (--since YYYY-MM-DD, default the last 30 days) by day, agent, model and adapter: runs,
          tokens, the cost the store recorded, and in recomputed_usd the dollars counted when the run ran; where none were counted, the
          cost worked out from the token counts it left and the prices of runtime/prices.json (with their source, date and whether the
          price is stale). A run with neither, or with token counts and a model with no price, has no such cost; the row counts such runs as unknown_runs. Also the daily caps.
connections  which provider each requirement class of the skills in scope resolves to (providers/resolve.py), which
          secrets are found and where (the environment or the secret store; never a value), whether the eval image is on
          this machine and is the evidence's, and the platform: the machine's architecture, the evidence's platform, the one the eval image runs as here
          (here) and whether the two are the same (same: true, false, or null when unknown). It starts no provider and
          makes no network call.
artifacts the project's files under docs/ that are documents or machine files, each with its owner skill (the skill whose
          outputs name it), the area agent whose pack holds that skill, size, modification time, its kind (text, markdown, image or other, decided by the file's bytes, never its name alone) and
          whether a pending decision binds it. Never the runtime's configuration.
artifact  the text of one file under docs/ of the project (--path, relative to the project), read-only. Refused for a path
          outside docs/, a hidden file or folder, a link, the runtime's configuration, a file over 1 MiB or one that is not UTF-8 text.
config    the project's configuration: its path, its hash, whether you accepted that hash, and the data folder. The one
          command that does not refuse a configuration you did not accept yet.
proof     the model each skill in use would run on, with the bands and the two checks (the measurement files,
          the eval image). It calls no model.
verdict   records your verdict on what one run delivered (worked, corrected, failed), with the existing
          recorder (scripts/evidence.py), on the use the run recorded. One verdict per run; only you give one.
sync      mirrors the tasks with the project's task board (task_board in runtime.json): a title, a text or a
          comment you wrote there comes in, and three state moves are taken (ready on a failed or blocked task,
          cancelled on a request, done on a task waiting on a review); any other move is written back. An item
          you wrote there waits for your approve before it can be routed. With documents in runtime.json it then
          mirrors the documents a skill's runtime manifest lists: a page you edited comes into the project when the
          project's file is still what was last written there and the skill's checker passes (else nothing changes
          and the document is rejected, with the reason; no task that reads it runs until it is settled), and a
          document that changed in the project goes to the platform, its open comments saved first. --dry-run
          reads nothing and prints every write it would make. A page that changed since the last write is never
          written over: a read-only type's page (it carries a notice saying so) is rejected until settled.
          --take page|project with --path settles a rejected document: the page's text (for a read-only type,
          the page kept as it is and the file not mirrored until it changes), or the project's file over the
          page.
hand-over copies one file of yours into the task's file drop, <project>/.workbench-local/drop/<task id>/: it
          enters that task's runs and no other, and the run's prompt lists it; what a run leaves there never comes
          back. Refused for a link, a folder, a file over 25 MB, a name with other characters than letters,
          digits, '.', '_' and '-', a name already handed over, a task that is done, cancelled or running, a
          file holding what looks like a credential, and a git project that does not ignore .workbench-local/. A task
          whose skill uses the web takes the file too (the maintainer's decision: the file is the person's own choice)
          and the answer carries "web": true and the line "this file will be visible to a run with the open network".
source-add  registers a source of the project: an id (lowercase letters, digits, hyphens), its type (file, notion, drive or onedrive) and its origin (a
          file's name, a Notion page's address or id, a Drive file's id, or a OneDrive <drive id>/<item id>); nothing is imported and no credential is kept. The registry is in the
          store; the versions are in the project's sources folder (sources_dir of runtime.json, runtime/sources.py).
source-import  imports a version of a source from a file of yours (--file) or from a Notion page (--url): the generic intake
          bounds the length and reads the type from the bytes (PDF, Word, spreadsheet, CSV, HTML, text), a container with no network
          converts it to text with adopted open tools, the text is scanned for credentials (a key inside a PDF's compressed text is
          found there), and the original, the converted text and a manifest are kept as an immutable version. A Notion page is read
          with its own read-only secret (NOTION_SOURCES_TOKEN), never the one that writes. An unregistered id is registered.
source-refresh  makes a new version: from a new file (--file), from the Notion page again, or, with neither, from the file you
          changed in the sources folder (the files are hashed against the record; a changed one is sniffed, converted and scanned
          again, and becomes a version labelled as yours, which a task that starts on its own never receives).
source-describe  sets your description of a source, which the planner reads with its catalog; no --description clears it.
source-drive  makes a Google Drive file a source, by its id (the part of the file's address after /d/): --file-id and --source <id> import it
          (a Google Doc as Markdown, a Sheet as a workbook, Slides as a PDF, any other file as it is, then the same converter, scan and rows as a
          file of yours), or refresh it when it already is that source. Never a folder. source-refresh asks Drive for the file's version and
          reads it only when it moved. Needs the one-time authorization of your Google account: uv run
          providers/accounts/google_auth.py authorize. The account token's drive scope can read and change any file of the account, so it reads any
          file id you name; the runtime asks for reads only.
source-onedrive  makes OneDrive files sources. There is no picker: you choose in the terminal. --search <text> (or --folder <path> from the root
          of your OneDrive) lists up to 25 candidates, numbered, with name, folder, size, date and the <drive id>/<item id> to give back, and
          registers nothing; then --item <drive id>/<item id> (repeat it for several files; --source <id> names the source of exactly one) makes
          each chosen FILE a source, named from the file, with its first version imported (Word, Excel, PowerPoint, PDF, CSV, HTML and text,
          then the same converter, scan and rows as a file of yours). Never a folder, a OneNote notebook, an item shared from another drive, a
          flagged or deleted item, or a legacy .doc/.xls/.ppt (save it as .docx/.xlsx/.pptx). source-refresh asks OneDrive for the file's version
          (its cTag) and reads it only when it moved. Needs the one-time authorization: uv run providers/documents/onedrive_auth.py authorize.
          The scope, Files.Read, lets the token READ every file of your own OneDrive (Microsoft has no scope per chosen file) and write none; the
          runtime reads only the files you chose here. File names and search results are shown as the text they are, never run.
source-mail  makes a window of your mailbox a source: a SNAPSHOT, read once by the runtime and kept as a dated, immutable version. --origin names
          the reader (gmail or outlook), one fixed box (inbox, important, starred or unread; Outlook has inbox and unread), how many days back
          and the most messages to read (up to 100), such as gmail:box=inbox;days=7;max=50. The first call registers the source and reads it; with
          no --origin a registered source is read again (source-refresh does the same, and so does a routine's ingest step). Each message becomes
          cleaned text: only what the sender wrote in it (the earlier messages quoted in a reply are cut), every link replaced by <link: host>, a
          message with what looks like a credential left out on its own and counted by date and sender domain, attachments listed by name, type and
          size and never opened. No run reads your mailbox: a task is given the text of the version its plan chose, and a snapshot older than 26
          hours is never given to a task that starts on its own. A source keeps its origin: another window is another source. Needs the one-time
          authorization of the reader (uv run providers/accounts/google_auth.py authorize for Gmail, or providers/mailbox/outlook_auth.py authorize). The
          token reads your whole mailbox (the Gmail scope of your Google account, Mail.Read) and the runtime asks for reads only; the narrowing to the box and the days is the runtime's.
source-calendar  makes one calendar's window a source, the same way: --origin names the reader (google or outlook), the calendar (an id, primary
          or default) and the days before today and after it, such as google:calendar=primary;past=0;ahead=14. The text lists each day's events
          with time, title, place, who organises, your answer, cancelled, online meeting and recurring; no description and no attendee. Titles
          and places are text somebody else wrote, shown as data. Needs the one-time authorization of the reader (uv run providers/accounts/google_auth.py
          authorize for Google Calendar, or providers/calendar/outlook_auth.py authorize). Read only.
sources   the catalog of the sources: each one's newest version (name, type, size, date, sheets and columns with sample values,
          first headings), your description, and whether its files changed outside the runtime. It calls no model.
attachments  the files people sent through a messaging app that wait for your answer (what each is, the source it would become, when it expires,
          whether it came in a forwarded message), the
          latest decisions, the day's count and the limits. A held file lives in the data folder, never in a run, a prompt or the sources
          folder; it is deleted when it is added, refused, discarded or after 7 days. It calls no model.
items     the numbered items of the newest snapshot of each mail or calendar source (--kind and --source narrow it): a message by its sender and subject, an event by
          its line, numbered as the references <source>#<n> number them, so that "the e-mail 3" and "event 2" of a line in words point to something you can see. A
          snapshot older than 26 hours is not listed (refresh it first). Private: another person's words. Nothing is written and no model is called.
agenda    the numbered events of the newest snapshot of each calendar source (--source and --match narrow it): the same as items --kind calendar, so that "event 2" of a line in
          words points to something you can see. Private: another person's words. Nothing is written and no model is called.
attachment-add  adds a held file (--id) as a source of the project, or as the next version of the source it names: the same container with no
          network, credential scan and immutable version as source-import, with where it came from (the platform and the profile, never
          who sent it). The held file is deleted whatever the result.
attachment-discard  deletes a held file (--id) without adding it.
remind    makes a reminder: one line of your own words (--text or --text-file, up to 300 characters, refused when it looks like a credential) that the
          messaging bridge sends once, at the time --when names, to the chat of the listed sender --to names (<platform>:<sender id>; the sender must
          hold the group reminders). --when is HH:MM (today, or tomorrow when that time has passed), YYYY-MM-DD HH:MM, or in <n>m|h|d; the clock is this
          machine's local time, 24 hours, two digits; from one minute to 366 days ahead. It is a notice and never an effect (limit L51): no model, nothing
          done in the world. At most 100 wait in a project, 30 for one chat, and 30 are made for one chat in a day. It calls no model.
reminders the reminders that wait and the ones that did not go out in the last 7 days (missed: the bridge was down more than 6 hours past the time;
          dropped: the sender was removed or lost the group before it fired), with their text. It calls no model.
reminder-forget  cancels a reminder that waits (--id); one that is being sent or has ended is not changed.
reminder-restore  brings back a reminder cancelled in the last 10 minutes (--id), as a new one with the same words, time and chat.
event-create  prepares a new event on a calendar of your own Google or Microsoft account (--account google|microsoft, --title, --start, and optionally
          --end, --calendar, --location, --reminder-minutes, --notes) and stops at a card that shows the whole event: nothing is written until you
          approve the card with its hash (approve --id <the card> --sha256 <its hash>). --start and --end are YYYY-MM-DDTHH:MM in this machine's zone,
          or YYYY-MM-DD for an all-day event; the end defaults to an hour after the start (the same day, all-day). --calendar is a name of the
          account's calendars in runtime.json (the key accounts); the first is used when it is absent. Nobody is invited and no e-mail is sent; no
          recurrence. It calls no model, and the account's token is read by the calendar writer alone.
event-change  prepares a change to an event of your own calendar (--account, --event <source>#<n> or created:<decision>, optionally --calendar, and any of --title,
          --start, --end, --location, --reminder-minutes, --notes) and stops at a card that shows each part as it was and as it will be. The event is
          read from the calendar first and must be yours alone: organized by you, with no other attendee, not repeating. It is written only if it
          is still as it was read. A start alone moves the event and keeps its length. Nobody is told. It calls no model.
event-cancel  prepares the removal of such an event (--account, --event, optionally --calendar) and stops at a card. Google is expected to move it to the
          calendar's trash, where it stays 30 days (to verify live); a removed Outlook event may not be recoverable (not verified). Nobody is told. It calls no model.
file-create  prepares a NEW file in a folder of your Google Drive (--account google) or OneDrive (--account microsoft) and stops at its card: the account, the
          file, the folder and the text whole, with the hash you approve. --name ends in .md, .txt or .docx (or .gdoc: a Google Doc made from Markdown text);
          the content is a text (--content, or --content-file to read it from a file; at most 64 KiB) or a file of the project (--from docs/<path>); --folder is
          a name the project lists under accounts.<account>.folders in runtime.json (default: the one named default). A file of that name already in the
          folder is refused: a new file never replaces one. Nothing is written until you approve the card's hash (approve --sha256, limit L55). No model.
file-replace  prepares a NEW REVISION of a file that is a source of the project (--file is its source id; the source must be up to date) and stops at its
          card, which shows the revision it replaces; the previous revision stays in the service's history. The content is a text or a file of the project of
          the same type. Nothing is written until you approve the hash, and nothing is if the file moved since it was read. No model.
file-read  shows the text of a file of your Google Drive or OneDrive, found by its --name among the direct contents of the folders the project lists under
          accounts.<account>.folders in runtime.json, and in no other folder (case, accents and the extension do not matter; --account narrows the search to one
          account). One match is read and its text printed (at most 3,500 characters, then how many remain); several are listed; none says which folders were
          searched. Nothing is written, registered or sent to a model. From a messaging app the sender needs the group read-files.
file-ask  answers a question about what ONE file of your Google Drive or OneDrive says, found by its --file name by the search of file-read (the folders the project lists under
          accounts.<account>.folders in runtime.json and the folders inside them; --account narrows the search; several matches are listed and none is picked for you). The converted text of
          that file, read now, goes to ONE run of the answer skill in an isolated container with no web that can act on nothing, bounded by the project's runtime.json key `file_ask`
          (max_cost_usd per run, timeout_seconds per run, max_per_day runs in a local day; the defaults are 0.25, 180 and 20), and the answer comes back here with the passages code
          checked in the file; nothing of the file is registered, and the run folder keeps only the reply and the counts. From a messaging app the sender needs the groups ask-files and
          read-files (ask-files is in no default policy; accept-config --widen turns it on).
mail-ask  answers a question about ONE message of the newest snapshot of a mail source (a summary, a date, an amount), named as mail-read names it: --message <source>#<n> or --number <n>,
          --match <words> with --day <day>, --account google|microsoft; two boxes with that number, or several matches, are listed and the reply never picks one. The text of that message,
          as the snapshot keeps it (at most 4,000 characters), goes to ONE run of the answer skill in an isolated container with no web that can act on nothing, bounded by the project's
          runtime.json key `file_ask` (max_cost_usd, timeout_seconds, max_per_day, each kind counted apart; the defaults are 0.25, 180 and 20), and the answer comes back here with the
          passages code checked in the message; nothing of the message is registered, and the run folder keeps only the counts. From a messaging app the sender needs the groups ask
          and ask-mail (both are in no default policy; accept-config --widen turns them on).
mail-read  shows the text of ONE message of the newest snapshot of a mail source, as its sender wrote it (cleaned, links replaced, at most 4,000 characters): --message <source>#<n> or
          --number <n> names it by its number (two boxes with that number are listed and nothing is chosen for you), --match <words> by words of its sender or subject (--day narrows
          it to the day it came; one match is shown, up to five are listed, more ask for more words), --account narrows the boxes. The words are another person's and are shown as
          they are, never read by a model and never followed. Nothing is written, sent or refreshed for a number (a refresh renumbers the snapshot). From a messaging app the sender
          needs the groups read-mail-body and ask-mail (read-mail-body is in no default policy; accept-config --widen turns it on).
research  answers a question of general information (the weather, a price or quote, the news, a fact) from a web search: one run of the research skill with web access, chosen by
          code, bounded by the project's runtime.json key `research` (max_cost_usd per run, timeout_seconds per run, max_per_day runs in a local day; the defaults are 0.60, 300
          and 10). The question is sent to a web search service and to the model that runs the research; no file of the project and none of your standing instructions are. A question that holds "my calendar", "my e-mails", "my files" or the like does not run. The reply is the answer in plain words
          with its sources as links, and is not stored (the conversation holds a neutral word); the run folder keeps the prompt, which holds the question, and the brief for run_retention_days, outside git. From a messaging app the sender needs the group research.
todo-list  lists the open tasks of the task lists the project names under accounts.<account>.task_lists in runtime.json (Google Tasks, Microsoft To Do; --account narrows it), numbered per
          service in the order the service gives them. It reads the lists live and writes nothing; the list is remembered for you, so that todo:<n> of todo-done answers it. From a
          messaging app the sender needs the group tasks-read. No model.
todo-add  prepares a new task on a list the project names (--list; the first when absent) and stops at its card: the account, the list and the exact title (one line, at most 200 characters).
          A task is a title only: no due date and no note in this version. Nothing is written until you approve the card's hash. From a messaging app the sender needs the group tasks-write
          and approves with approve-effect-tasks. No model.
todo-done  prepares marking an open task as completed and stops at its card: --todo-item is todo:<n> (the n-th task of the list todo-list showed you last, for the account) or the words of the
          task's title, found among the open tasks of the account's lists (several matches are listed, none says so). Nothing is written until you approve the card's hash, and nothing is
          if the task changed since the card; a task is only completed, never removed or opened again. No model.
file-trash  prepares the move of a file of your Google Drive or OneDrive to the service's trash, found by its --file name by the search of file-read (the folders the project lists
          under accounts.<account>.folders and the folders inside them; --account and --folder narrow it), and stops at its card, which shows the file, its folder by the real names, the
          account, its size and last change, and where it goes. Several matches are listed; none says which folders were searched. The file goes to the TRASH of the service, where you
          restore it: nothing is deleted for good. Nothing is moved until you approve the card's hash, and nothing is if the file changed or left the listed folders since. No model.
file-save  prepares the saving of a file someone sent through a messaging app (--attachment is the number of a held file, see attachments), named as it was
          sent or by --name, in a folder the project lists (--folder), and stops at its card, which names the file, its size and its hash. The held file stays held.
          No model.
mail-draft  prepares a draft in your own Google or Microsoft mailbox (--account) and stops at a card that shows it whole: nothing is saved until you approve the card with
          its hash (approve --id <the card> --sha256 <its hash>), and it is NEVER sent. A new draft takes --to, --subject and --body (--cc and --bcc optional; plain
          addresses, comma-separated, at most 20 in all); a reply takes --message (<source id>#<n>, the n-th message of a mail snapshot) and --body, and goes to that
          message's sender, never to its Reply-To. It calls no model, and the account's token is read by the mailbox writer alone.
mail-archive  prepares taking 1 to 20 messages out of the inbox (--account, --messages: references <source id>#<n>, comma-separated) and stops at a card that lists each
          message by the subject and sender the mailbox holds now. Nothing changes until you approve the card, and then only if every message is still as listed. Gmail
          removes the label INBOX; Outlook moves the messages to its Archive folder. Nothing is sent and nothing is deleted. It calls no model.
mail-move  prepares moving such messages to a mail folder or label (--folder is a name of the account's mail_folders in runtime.json, the key accounts; no other folder is
          written to) and stops at a card. A Gmail move also leaves the inbox unless the account's move_removes_inbox is false. It calls no model.
mail-mark  prepares marking such messages as read or unread (--state) and stops at a card. It calls no model.
mail-trash  prepares moving such messages to the provider's trash (Gmail's Trash and Outlook's Deleted Items, each of which the provider empties after 30 days) and stops at a card. Nothing
          is deleted for good, anywhere. It calls no model.
deps      installs the dependency sets of runtime.json ("dependencies") by code, with no model: in the eval
mail-send prepares an e-mail from your own Google or Microsoft account (--account google|microsoft) and stops at a card that shows the whole e-mail: nothing is sent
          until you approve the card with its hash (approve --id <the card> --sha256 <its hash>). --to, --cc and --bcc are plain comma-separated addresses, at most
          20 in all (a Google account sends no Bcc in this version); --text or --text-file is the body; --attach is a file under docs/ and may be repeated (an e-mail
          with a file is approved in the terminal or on the page, never on a messaging card). The sender is the address of the account in runtime.json (the key
          accounts), never an argument. It is sent once, by the account's mailer with the account's token. It calls no model.
mail-reply  prepares a reply to a message of a mail snapshot (--account, --message <source>#<n>: the n-th message of the newest snapshot of a mail source of that
          account, with --text or --text-file as the body) and stops at a card. The reply goes to the sender of that message as the snapshot's index recorded it,
          and to no one else: a Reply-To is shown on the card and not used, and there is no reply to all. The subject is Re: and the message's subject; it joins the
          message's conversation. It calls no model.
deps     installs the dependency sets of runtime.json ("dependencies") by code, with no model: in the eval
          image, in a step that sees only the dependency files, on the open network; the result is cached under
          the data folder by the files and the image, and a run whose copy holds versioned files gets a copy of it.
progress  where the work stands (each open request, what waits for you, what is stuck) and what happened in a
          period (default the last 7 days; --since <n>d or a date YYYY-MM-DD): deliveries, runs, the known cost and
          the runs without one, your decisions and those of an autonomy mode, the effects executed. Computed from
          the store's records; it calls no model. "text" holds the same as plain lines.
clock     the time now, the zone, today's date and the moment today began, by the clock of this computer.
task-history  the changes of one task or request that a record holds the time of, oldest first. "left_out" names what no record says.
changes   the changed lines of a card that holds changed files (the review of a code job, or a pull request), open or closed: the list
          of the files, then the lines that go (-) and the lines that come (+); --file shows one. It prints text. What it shows is
          what the card sends, or nothing. An old line that looks like it holds a key is not shown, and is counted; a character
          nobody can see is written as its code. It only reads, and approves nothing.
approve-policy  approves a policy file for one area agent (a standing approval). Without --sha256 it shows the
          file's bounds and hash and writes nothing; type the hash it shows with --expires, a date at most 365 days
          ahead. A bounds file (docs/workbench/policies/<policy>.json) is checked whole; any other file under docs/
          (an engagement policy) is bound by its hash only. An earlier approval of the same policy and agent is
          revoked; the state file's Approvals table gets the generated row a skill's gate reads. An edited file is
          covered by nothing until you approve it again. Only an agent in the mode autonomous-with-policy acts on it.
revoke-policy  ends a standing approval; its row leaves the state file.
standing  whether an active standing approval covers a policy now, and why not; it executes nothing.
execute-under-policy  the one place an effect under a standing approval is executed: it checks the effect document a
          handler wrote against the approval's bounds, holding the write lock, makes the provider's dry run and its
          confirmed call, and records the action. {"executed": false, "why"} when the approval does not cover it:
          nothing ran. A handler never confirms a provider verb itself.
set-mode  for the agent `runtime`, the owner of step tasks: stopped or autonomous, the brake of step tasks (the dispatcher starts none
          while it is stopped; run-next and run-step still run one), kept in the store, nothing to accept. For an area agent:
          sets its autonomy mode in docs/workbench/runtime.json (area_agents): stopped (it starts
          nothing), supervised (every delivery waits for you), milestones (the default: a milestone waits, the rest is
          released by the mode), autonomous (only what must reach you waits), autonomous-with-policy (as autonomous,
          and an effect inside a policy you approved runs without asking). A question, an unclassified reply, a
          draft with open questions and a mandatory milestone always wait for you. The modes are in that order, the
          least first. A move down it (stop, supervise) widens nothing: code accepts the new hash at once and says
          `code:narrowing`, so nothing refuses afterwards. A move up never is accepted by code: with --accept (this
          command, in the terminal, never the page) you set it and accept the new hash in one step, recorded
          `person`, but only when the file was the accepted one before the change, so the one difference you accept
          is this mode; with another unaccepted change in the file, it is refused and writes nothing: read the file
          and run accept-config. Without --accept, accept the new hash with accept-config, after reading the file;
          either rewrites the Checkpoints line of the state file. Raising an agent that is fixed to a model to an
          autonomous mode needs your consent (the warning is printed with the refusal): --consent is that consent, a flag of its
          own and not --accept (which accepts the hash); with it the warning is printed again. A move down is never withheld
          and never asks: the consent for autonomous-with-policy follows to autonomous.
set-model fixes one area agent to a model (an id of evals/eval-gate.json), to auto (its tasks go to the cheapest model on
          which the skill is reliable) or to default (no model of its own: the request's, else the project's
          default_model, else auto). On an agent in an autonomous mode, fixing a model is your consent (decisions D34 and
          D38): the warning is printed with the refusal and the command with --consent (the consent, a flag of its own) and
          --accept (the hash, in the same step); --consent is the terminal's, and the page gives the same consent on its
          own with the exact warning it showed (give-consent), never a messaging channel or the MCP mode; the consent is
          stored with the agent and names the model and the mode, so changing either asks again. From then on the reviews of that agent's runs on that model, even with no
          reliable evidence, are released by the mode, and each such run is recorded as autonomy by consent, never as
          proven. Without --accept the hash is accepted with accept-config, after reading the file.
contained-run  one run of one skill of an area agent's pack, once, in the eval container, on a copy that holds only the
          artifacts the skill declares (never runtime.json, never a versioned file the skill does not declare), on the
          model the skill's proof gives, with no credential but the model's own, no open network and no retry, within
          --timeout-seconds (the gate file's when absent). Nothing is brought back: no file the run created or changed
          reaches the project (their number is "ignored_changes"). The reply, past the credential scan, is written to
          <out>/response.md, and <out>/timing.json holds total_tokens, duration_ms, exit_code and cost_usd (null unless
          the run's credential is metered). Each --platform names a platform whose reference the run is given besides the ones the skill
          cites. Exits 0 when the model answered, 1 when it did not (the result is still printed), 2 for a skill outside
          every pack of the configuration, 3 when no run could be made (no eval image on this machine, a platform with no
          reference): the image is never built. It calls a model.
dispatch  one round of the dispatcher: the ticks of the handlers whose dispatch is true, the deliveries each area
          agent's mode releases (released, never approved), and every ready task that the agent's mode, its daily caps
          (runs per day on a subscription or free credential, dollars per day on a metered one), its slots, the project's
          max_running and the files in use allow, each as a process of its own (run-task). Here it waits for them: it
          keeps reaping and deciding until none of its children is alive, so that the scheduler's worker job, which calls
          it, never returns while a run is alive. It calls a model, like run-next.
poll      the short job: mirrors the task board and the documents, expires standing approvals, rewrites the state file's
          generated lines, and releases what a mode releases. It calls no model and starts no task.
pin       writes the pin of the dispatcher's two jobs (<data_dir>/dispatch-pin.json): the path and the hash of the
          accepted runtime.json. The scheduler's entry (runtime/dispatcher.py) refuses to run when the file changed;
          after any change: accept-config, pin, then schedule both jobs again with the new command files.
say       one turn of the conversation with the planning agent (the same as one line of runtime/chat.py): a command
          (/help lists them), the answer to its question, or a new request, which runs the router (a model call) and
          shows the plan; refused when the planning agent is stopped or at its cap. A line that asks about the state
          ("status", "how are we", "como estamos", "o que falta", "what is running") is answered at once from the
          store's records, with no model and no request; a line that needs the planner, typed while another
          run of the project is in progress, is refused before it is stored (only the local page queues one).
ask       answers one question from the text of the project's sources (runtime/ops_ask.py): the sources are chosen by code
          (@<id> in the question names them; with no mention, all of them when they fit, else the ones whose words the
          question shares), one run of the answer skill reads their converted text, and the reply gives the answer, the
          quotes it rests on (each checked against its source) and the sources and versions read, with a line when the
          pair of skill and model is not proven. No plan to approve; nothing is sent anywhere but back to you. Refused
          before any model call when no skill answers yet, no source matches, or the owning agent is at its cap.
handler   starts one verb of a handler (runtime/handlers/) that handlers in runtime.json names, and prints its result.
stop-runs ends the runs this process started (its children, the container and the process group of each run). The local
          service calls it before it exits; started on its own it has no run to end. With --all it ends every task run of
          the project that a live process holds, whoever started it (by the process group its task lock names; a lock
          nobody holds is never signalled). To keep the dispatcher from starting more, stop the agent: set-mode stopped.
service-check  what the local service checks at its start, for this project: whether this interpreter can read the
          secret store, whether the default model's credential is set or in it, docker on the PATH, the eval image on
          this machine, and whether a service dispatches (--dispatch-every <seconds>; absent: "not a service"). It starts
          nothing and remembers nothing when run here: the service calls it, and `connections` and `status` show its
          answer.
other-model  adds to the project a model the workbench has not tested, by its full id (such as the example the refusal of a short name gives).
          Without --accept it writes nothing: it prints the price a run is limited by, the most one task may cost, what is
          different about such a model, and the command that accepts it. With --accept the entry is written and the
          configuration's hash accepted in one step, only when the file was the accepted one before. --price is asked only for a
          model with no price in runtime/prices.json: "input=4 output=20 cache-read=0.2 cache-write=5 cache-write-1h=8 long=none", in
          dollars for a million tokens, with --price-source, the page it was read on (a model that costs more in a long request:
          long-over=<tokens> and long-input, long-output, long-cache-read, long-cache-write and long-cache-write-1h in place of
          long=none); or --price unknown: the run is then limited in tokens alone. --limit-usd (an amount never with unknown) and
          --limit-use (a number of tokens) change the limits of one task, all its starts together; --limit-usd 0 is no limit in money, also with unknown (the time limit, your
          own --limit-use and the limits of a paid key stay). A model of the workbench's own list takes --limit-usd alone: 0, or a lower amount up to its own ceiling; the answer names the agents and routines that hold your
          consent for the model, which end when it is taken out, added again, given the web or left with no limit; --web lets a skill that needs the web use it, --remove takes the model out. Then name it: request
          --model, run-next --model, set-model, routine-create --model; never default_model.
accept-config  records the hash of docs/workbench/runtime.json you accept. Type the hash the refusal shows, after
          reading the file. Every other command refuses a file with another hash.

--text-file - reads the text from standard input.
The project is configured in <project>/docs/workbench/runtime.json (runtime/project_config.py).
Prints one JSON object on stdout (changes: text); diagnostics on stderr.
Exit codes: 0 ok, 1 the operation failed or was refused, 2 usage error, 3 the project is not configured, 4 refused and
not run (run-task and run-step only).
Standard library only. Runs on Python 3.9.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ops  # noqa: E402  (the same folder)

table = ops.operations  # the table of operations, re-exported by the operations layer


class Usage(Exception):
    pass


class Parser(argparse.ArgumentParser):
    def error(self, message):
        raise Usage(message)


def dest_of(arg: dict) -> str:
    """The name a flag's value is kept under: never `verb` or `text`, which a flag and the command word both use."""
    return "f_" + table.flag_of(arg).replace("-", "_")


def build_parser() -> Parser:
    """The parser of every verb: the command word, --project, and every flag of every row of the table, once
    (the same flag of two rows is the same kind: a test checks it)."""
    p = Parser(prog="cli.py", add_help=False)
    p.add_argument("command", choices=table.terminal_verbs())
    p.add_argument("--project", required=True)
    seen = set()
    for row in table.OPERATIONS:
        if "terminal" not in row["channels"]:
            continue
        for arg in row["args"]:
            flag = "--" + table.flag_of(arg)
            if flag in seen:
                continue
            seen.add(flag)
            kind = arg["kind"]
            if kind == "text":
                p.add_argument("--text")
                p.add_argument("--text-file")
            elif kind == "int":
                p.add_argument(flag, dest=dest_of(arg), type=int)
            elif kind == "flag":
                p.add_argument(flag, dest=dest_of(arg), action="store_true")
            elif kind == "choice":
                p.add_argument(flag, dest=dest_of(arg), choices=arg["choices"])
            elif kind in ("pairs", "list"):
                p.add_argument(flag, dest=dest_of(arg), action="append")  # None when not typed: run_row reads it
            else:
                p.add_argument(flag, dest=dest_of(arg))
    return p


def text_of(a) -> str:
    if (a.text is None) == (a.text_file is None):
        raise Usage("give exactly one of --text and --text-file")
    if a.text is not None:
        return a.text
    try:
        if a.text_file == "-":
            return sys.stdin.read()
        with open(a.text_file, encoding="utf-8") as f:
            return f.read()
    except OSError as e:
        raise Usage(f"--text-file: cannot read {a.text_file}: {e.strerror}") from None


def pairs_of(items: list, flag: str) -> dict:
    pairs = {}
    for item in items:
        if "=" not in item:
            raise Usage(f"--{flag} takes <flag>=<value>, not {item!r}")
        key, value = item.split("=", 1)
        pairs[key] = value
    return pairs


def list_of(items: list | None, arg: dict, flag: str) -> list | None:
    """The values of a repeated flag. Not typed: an empty list, or None for an argument marked `keeps`. For a marked argument, one
    empty value is the empty list, which clears."""
    if not arg.get("keeps"):
        return items or []
    if items is not None and "" in items:
        if len(items) > 1:
            raise Usage(f'--{flag} "" clears the list, so it goes alone')
        return []
    return items


def file_text_of(path: str, flag: str) -> str:
    """The whole text of the file a `file` argument names, line ends as they are."""
    try:
        with open(path, encoding="utf-8", newline="") as f:
            return f.read()
    except (OSError, UnicodeDecodeError) as e:
        raise Usage(f"--{flag}: cannot read {path}: {getattr(e, 'strerror', None) or 'not UTF-8 text'}") from None


def run_row(argv) -> tuple:
    """(row, result) of one command line."""
    a = build_parser().parse_args(argv)
    project = os.path.abspath(a.project)
    row = table.by_name(a.command)
    kwargs = {}
    for arg in row["args"]:
        flag = table.flag_of(arg)
        if arg["kind"] == "text":
            kwargs[arg["name"]] = text_of(a)
            continue
        value = getattr(a, dest_of(arg))
        if arg["kind"] in ("list", "pairs"):
            value = list_of(value, arg, flag)
            if value is None:  # not typed, and the operation keeps what is there
                kwargs[arg["name"]] = None
                continue
        if value is None and arg.get("required"):
            raise Usage(f"{a.command} needs --{flag}")
        if arg["kind"] == "pairs":
            value = pairs_of(value, flag)
        elif arg["kind"] == "file" and value is not None:
            value = file_text_of(value, flag)
        kwargs[arg["name"]] = value
    if row.get("channel_arg"):
        kwargs["channel"] = "terminal"
    return row, getattr(ops, row["call"])(project, **kwargs)


def run(argv) -> dict:
    return run_row(argv)[1]


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if not argv or "--help" in argv or "-h" in argv:
        print(__doc__.strip(), file=sys.stdout if argv else sys.stderr)
        return 0 if argv else 2
    try:
        row, out = run_row(argv)
    except Usage as e:
        print(f"error: {e}. See --help.", file=sys.stderr)
        return 2
    except ops.OpsError as e:
        print(f"error: {e}", file=sys.stderr)
        return e.code
    if row["name"] == "changes":
        print(ops.changes_text(out))
        return 0
    if row["name"] == "posts-by-hand":      # plain text, so that a post's text copies clean
        print(out["text"])
    else:
        json.dump(out, sys.stdout, ensure_ascii=False, indent=1, default=str)
        print()
    if row["name"] in ("set-mode", "set-model") and isinstance(out, dict) and out.get("warning"):
        print(f"consent recorded for {out['agent']}: {out['warning']}", file=sys.stderr)  # the warning the consent answered, once more
    if row["name"] in ("run-task", "run-step") and out.get("ran") is None and not out.get("held"):
        return 4  # refused, not run: the dispatcher that started this process records it (ops_runs.reap)
    unless = row.get("exit_unless")  # the row says which result is not a success; the result is printed either way
    return 1 if unless and out.get(unless[0]) != unless[1] else 0


if __name__ == "__main__":
    sys.exit(main())
