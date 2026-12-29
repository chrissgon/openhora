# Project settings: where each thing is done today

When the platform says "do it in the project's settings", this page says how. The settings are one file of the project and a few commands. Checked against the code on 2026-12-26.

**The platform's page shows your project. For most of the settings below it can only show what is set, or nothing.**

## Before you start

- **Who does it.** The person who looks after the platform, at the computer where it runs. Nothing here can be done from a messaging app.
- **Where to type.** In a terminal, in the folder of the platform's checkout. `<project>` is the project's folder.
- **The settings file.** `<project>/docs/workbench/runtime.json`. Its keys are listed in [runtime/README.md](../runtime/README.md), "The keys of `runtime.json`". It must always hold these four full paths:

  ```json
  {
    "workbench": "/home/ana/openhora",
    "data_dir": "/home/ana/openhora-data",
    "store_db": "/home/ana/openhora-data/tasks.sqlite",
    "sources_dir": "/home/ana/openhora-sources"
  }
  ```

  They are, in order: the platform's checkout, a folder for its data outside every repository, the database file in it, and a folder used only for this project's sources.
- **Each example below is a part of the file, not the whole file.** Add its keys inside the outer braces. Never replace the file with it. Never write a key twice: the last one wins, with no warning.
- **No password goes in the file.** Passwords and keys are typed at a hidden prompt and kept in the system's secret store. On a computer with no desktop session, read [unattended.md](architecture/platform/unattended.md).
- **What you need.** Python 3.9 or newer and `uv`. Docker too, for section 8. The GitHub CLI (`gh`), signed in, to get the image in section 8.

| What you want | Where it is done | What the platform's page does today |
|---|---|---|
| 1. Accept the settings | command | says that they wait, and gives the command to copy |
| 2. People and permissions | settings file | not yet |
| 3. A wider permission | command | makes a permission narrower; for a wider one it gives the command |
| 4. Limits | settings file | shows each agent's daily limits and today's use; does not change them |
| 5. Connect an account | command | shows what is connected; does not connect |
| 6. Folders, calendars, task lists | settings file | not yet |
| 7. Add a mailbox or a calendar | command | not yet |
| 8. The part that reads sources | command | shows whether Docker and the image are ready; does not start them |
| 13. Use a model of your own choice | command | offers it for an agent once it is added |
| 14. The notice of small text on a post's image | settings file | not yet |

## 1. Accept the settings

Do this after every change of the file. Until then, the platform refuses to work on the project.

1. Read the file.
2. See its hash (a code that changes when the file changes):

   ```sh
   python3 runtime/cli.py config --project <project>
   ```

   `accepted` says whether this version is accepted, `sha256` is the hash, and `widening` lists what the file newly allows.
3. Accept it:

   ```sh
   python3 runtime/cli.py accept-config --project <project> --sha256 <hash>
   ```

4. If it answers that the file widens something, go to section 3.

A mistake in the file (an unknown key, a number out of range) is refused with the name of the key.

## 2. Choose people and permissions

A person is a sender id on a messaging app. A permission is a group, such as `ask` or `research`. A profile is a named list of groups.

Start with one person and little:

```json
{
  "policies": {
    "guest": {"groups": ["read-limited", "talk"]}
  },
  "messaging": {
    "senders": {"telegram": [{"id": "100000001", "policy": "guest"}]}
  }
}
```

This person sees what the work is and what waits, and can write to the planning agent. To give more, change the profile or add people:

```json
{
  "policies": {
    "family": {"groups": ["read-limited", "talk", "ask"], "sentence_language": "pt-BR"}
  },
  "messaging": {
    "senders": {"telegram": ["100000001", {"id": "100000002", "policy": "family"}]}
  }
}
```

- **Warning, `100000001` has no profile here:** this person sees everything the channel shows, the spend and the connections included, answers the questions of tasks, and pauses and cancels routines.
- **Warning, `ask`:** answers made from the full text of all the project's sources are sent through the messaging app, and pass its company's servers.

1. Add the keys to the settings file.
   - A sender with no profile has the groups of `channels.messaging`. With no such key, they are `read`, `talk`, `answer` and `routine-brakes`.
   - A sender with a profile has the groups of that profile, and only those.
2. Accept the file (sections 1 and 3): a new person always counts as a wider permission.
3. To remove a person or a group, take it out of the file and accept again. The bridge reads the accepted file at each message, so it needs no restart.

What each group gives: [contracts/runtime.md](../contracts/runtime.md), "The channel policy". How to find a sender id and store a bot's token on each app: [providers/messenger/README.md](../providers/messenger/README.md).

**To find a Telegram id**, stop the bridge, send any message to your bot, and run the command below. The id is the `sender` of your message.

```sh
uv run --with keyring==25.7.0 python3 providers/messenger/telegram.py receive --platform telegram
```

## 3. Accept a wider permission

When the file gives something the accepted one did not, `accept-config` accepts nothing. It lists each new permission in words and prints the full command, with a second hash.

1. Read the list. Each line says who or what receives it, and what it allows.
2. If you agree with every line, run the command it printed:

   ```sh
   python3 runtime/cli.py accept-config --project <project> --sha256 <hash> --widen <hash of the list>
   ```

3. If you do not agree with a line, take it out of the file and go back to section 1.

A new account, address, calendar, folder or task list is listed here too.

Removing a person, or one group from a list, does not ask for this step. **Removing can also give more, and then it asks:** taking the profile off a person, taking away a channel's whole list, or removing the first calendar or task list (the next one becomes the default). Read the list every time.

## 4. Change the limits

Every key is optional. These are the defaults, except the agent, which is an example (its own defaults are 0 a day):

```json
{
  "max_running": 3,
  "max_cost_usd_per_run": 0.5,
  "text_limit": 8000,
  "research": {"max_cost_usd": 0.6, "timeout_seconds": 300, "max_per_day": 10},
  "file_ask": {"max_cost_usd": 0.25, "timeout_seconds": 180, "max_per_day": 20},
  "area_agents": {
    "marketing": {"pack": "marketing", "max_runs_per_day": 5, "max_usd_per_day": 2.0, "max_parallel": 1}
  }
}
```

| Key | What it limits | Range |
|---|---|---|
| `max_running` | tasks at the same time | 1 to 14 |
| `text_limit` | the characters of a message, a request or an answer you type; a longer one is refused whole, never cut | 1000 to 20000 |
| `max_cost_usd_per_run` | the spend of one task, on a paid key. On a subscription a task stops at the limit of its model; to lower it, see `other-model` (section 13) | more than 0; the platform does not check the value |
| `research` | each web search, and how many a day | cost 0.01 to 5, seconds 30 to 900, 1 to 100 a day |
| `file_ask` | each question about one file, and how many a day | the same |
| `max_runs_per_day` | an agent's runs a day, on a subscription or a free model | 0 or more |
| `max_usd_per_day` | an agent's spend a day, on a paid key | 0 or more |

An agent's daily limit (`max_runs_per_day`, `max_usd_per_day`) that is not written is 0, never unlimited. Change the file, then accept it (section 1).

**At a daily limit nothing starts, also when you start it.** `run-next` and `run-task` say which limit was reached and give the command that goes past it, for that one run:

```
python3 runtime/cli.py run-next --project <project> --past-the-limit
```

**Nothing warns you about a higher limit, except `text_limit` and `team_limit` (below),** which are on the list of section 3 when they give more. Raising any other is accepted like any other change, with no list and no second hash: check the numbers yourself. The example above also turns on the marketing agent, which may then spend up to 2 dollars a day on a paid key.

### A limit for requests to the team

With this key, a request whose plan fits the limit starts without waiting for your yes. You still get the plan, and you can stop it. Without the key, every plan waits, as before.

```json
{
  "team_limit": {"agents": ["marketing"], "skills": ["mkt-social-copy"], "max_usd_per_request": 10}
}
```

- All three are required.
- `agents`: names from `area_agents`.
- `skills`: each skill by its exact name, from the platform's `skills/` folder. There is no word for "all", and a skill from outside is refused.
- `max_usd_per_request`: 0.05 to 100. It is one amount for all the work of a request, at list price. A run can pass it by the price of its last answer, and the planning agent's own runs are outside it.

**A plan waits** when it uses an agent or a skill that is not in the limit, a stopped agent, a part with no plan or a missing file, a task that reads your files and uses the internet, a change that may touch security, or a model whose cost cannot be known. It also waits when the request came from the MCP mode, from a routine or from the task board, or from a phone whose sender may not approve plans and cancel. A task that writes code waits too, unless the planning agent read its change as touching no security.

**It never publishes, sends, deletes or pays:** those still ask for your approval, and each result is still reviewed as before.

**When the money of a request ends,** the work stops and you are asked for the same amount again. You say yes in the terminal or on the page (not by typing it into a conversation, and not from a phone). A no cancels the request.

**To stop:** `/cancel <number>` for a request, `/stop-task <number>` for one task, a stopped agent, or take the key out (new requests only).

**If you rename or remove a skill or an agent** that the limit names, the whole settings file is refused until you correct the limit. Fix the name (or take the key out), then accept the file (section 1).

A new limit, one more agent, one more skill or a higher amount is on the list of section 3. Less of any of them, or taking the key out, needs only section 1.

## 5. Connect an account, or connect it again

Run it on a computer with a browser. Use the same command the first time and every time the platform says the connection ended.

**Warning: this gives access to the whole account.** Read, change and send e-mail, all the files of Drive or OneDrive, the calendars and the task lists. Google's and Microsoft's permissions even allow deleting some things for good; what prevents it is the platform's own code ([providers/accounts/README.md](../providers/accounts/README.md)). To take the access away, see the `forget` step below.

**Google** (Gmail, Calendar, Drive, Tasks):

```sh
uv run providers/accounts/google_auth.py authorize
uv run providers/accounts/google_auth.py check
```

**Microsoft** (Outlook, OneDrive, To Do):

```sh
uv run providers/accounts/microsoft_auth.py authorize
uv run providers/accounts/microsoft_auth.py check
```

1. `authorize` asks for the app's id at a hidden prompt (Google also asks for its secret), then opens the browser.
2. Sign in with the account and keep every box ticked. With one box missing, nothing is stored.
3. `check` says whether the connection is stored and complete. It does not contact the service.
4. To let the platform write in the account, list it in the settings file (section 6).

The first time, the app itself must exist at Google or Microsoft: [providers/accounts/README.md](../providers/accounts/README.md) and `--help` of each command say how. A connection made before task lists existed must be made again once: `check` fails and says so.

To disconnect, run the same command with `forget`. It removes the stored connection only: remove the app's access in your Google or Microsoft account too.

**Google Tasks says the platform has no access to it.** The account is connected, but the Google Tasks API is off in the Google Cloud project that owns the app you connected with (the one whose id you typed at `authorize`). Turn it on once:

1. Open https://console.cloud.google.com and choose that project at the top. Another project does not help.
2. Go to Menu > APIs & Services > Library, search for "Google Tasks API", open it and click **Enable**.
3. Check: `uv run providers/tasks/google.py lists` shows your task lists. If it still says the API is not enabled, wait a few minutes and run it again.
4. If the command asks for `authorize` instead, the connection was made before task lists existed: connect again with the commands above and keep every box ticked.

**LinkedIn** (publishing). The connection lasts 60 days, then run the first command again. `--help` says how to create the app.

```sh
uv run providers/publisher/auth.py --provider linkedin
uv run providers/publisher/auth.py --provider linkedin --check
```

## 6. Choose the folders, calendars and task lists

Listing an account lets the platform write in it. With the `address` alone it can already prepare e-mails from it. Calendars, folders and task lists are changed only in the places the file lists. Each e-mail and each change waits for a person's approval.

You choose each name (lowercase letters, digits and hyphens); the value is the place's id at the service. Start with one account and one calendar:

```json
{
  "accounts": {
    "google": {"address": "ana@mail.example", "calendars": {"home": "primary"}}
  }
}
```

A full example:

```json
{
  "accounts": {
    "google": {
      "address": "ana@mail.example",
      "calendars": {"home": "primary"},
      "folders": {"default": "/Documents"},
      "task_lists": {"home": "default"}
    },
    "microsoft": {
      "address": "ana@office.example",
      "folders": {"default": "/Documents"},
      "task_lists": {"work": "default"}
    },
    "default": "google"
  }
}
```

1. Connect the account first (section 5).
2. Find the ids:

   | What | Google | Microsoft |
   |---|---|---|
   | Calendars | `uv run providers/calendar/google.py calendars` | `uv run providers/calendar/outlook.py calendars` |
   | Task lists | `uv run providers/tasks/google.py lists` | `uv run providers/tasks/microsoft.py lists` |
   | Folders | write the path, such as `/Documents` | write the path, such as `/Documents` |

3. Add them to the file, then accept it (sections 1 and 3). A Google path is looked up when you accept: a folder that is missing, or that exists twice, is refused by its path.

- With no name in the request, an event goes to the first calendar listed, a task to the first task list, and a file to the folder named `default`.
- `accounts.default` is the account used when a request names no service and both could serve it.
- `mail_folders` lists where messages may be moved, by the label id (Gmail) or the folder id (Outlook). No command of the platform lists those ids today.

## 7. Add a mailbox or a calendar

This lets the platform answer questions about your messages and events. It changes nothing in your account. When you ask about these messages or events, their text is sent to the company of the model that answers. Connect the account first (section 5).

Keep the quotes around `--origin`: without them, the terminal cuts the line at the first `;`.

```sh
python3 runtime/cli.py source-mail --project <project> --source inbox --origin "gmail:box=inbox;days=7;max=50"
python3 runtime/cli.py source-calendar --project <project> --source agenda --origin "google:calendar=primary;past=0;ahead=14"
```

| Part | Gmail | Outlook |
|---|---|---|
| `box` | `inbox`, `important`, `starred`, `unread` | `inbox`, `unread` |
| `days` | 1 to 31 days back | the same |
| `max` | 1 to 100 messages | the same |

| Part | Google Calendar | Outlook Calendar |
|---|---|---|
| `calendar` | `primary`, or an id | `default`, or an id |
| `past`, `ahead` | 0 to 7 days before, 0 to 31 after | the same |

- For Microsoft, start with `outlook:` in place of `gmail:` or `google:`.
- The first command adds it and reads it once. What was read is a picture of that moment.
- To read it again: `python3 runtime/cli.py source-refresh --project <project> --source inbox`.
- To see everything added: `python3 runtime/cli.py sources --project <project>`.
- For another box or other days, add another one with another name.

## 8. Turn on the part that reads sources

The platform reads your sources, files and web pages in a closed environment that runs on Docker.

1. Start Docker. After a restart of the computer, this is usually the only step.
2. Check:

   ```sh
   uv run --with keyring==25.7.0 python3 runtime/cli.py service-check --project <project>
   ```

   `secret_store`, `credential`, `docker` and `image` should each say `ok`.
3. If `image` is not `ok`, get the image, once for each version of it:

   ```sh
   python3 scripts/image_lock.py pull
   ```

4. If `credential` is not `ok`, store the key it names, as [contracts/secrets.md](../contracts/secrets.md) says.
5. To add files such as a PDF or a spreadsheet, prepare the converter, once for each version of it:

   ```sh
   python3 providers/converter/container.py build --confirmed
   python3 providers/converter/container.py --check
   ```

6. Ask your question again.

## 9. Repair the place where the sources are kept

It is the folder `sources_dir` of the settings file. The command in the terminal names the reason; a messaging app does not. By reason:

- **The folder does not exist:** first look whether it was moved, or its disk is not connected: your sources are still there. Accepting the settings again (section 1) creates an **empty** folder.
- **It is not a plain folder** (a file, or a link to another place): put a real folder there: the old one, or an empty one, with `chmod 700 <folder>`. After an empty one, accept the settings again (section 1).
- **It is not owned by the user the platform runs as:** change the owner.
- **Others can open it:** run `chmod 700 <folder>`, as the message says.

## 10. Check a file by its check code

The check code of a file is its SHA-256. To compare it yourself, run `sha256sum <file>` (on a Mac, `shasum -a 256 <file>`). A short code is the beginning of the full one. The check code of a whole approval is made by the platform from everything the approval lists, so it can only be compared with the one the platform shows.

## 11. Sounds of the video library

`python3 runtime/cli.py audio-starter --project <project>` lists the starter sounds, their licences and where they come from, and sends nothing. It also prints a hash. The same command with `--confirm --hash <sha256>`, with that hash, downloads them, from the sources this project accepted. The volume on a video's approval is in LUFS and its peak in dBTP, the usual units for sound on the internet.

## 12. The router

The router reads a request and only chooses who does it. It makes two short calls with no tools at the same time and proposes a plan only when both agree. When they differ, you are told that the request was not understood. A question that needs no work gets a short answer from a third call. The text it sends to the model includes up to 600 characters of the first paragraph of your `README.md`.

There is no key to set: a `runtime.json` that still has `router` is refused, so delete the key. The model is `default_model`, else `auto`. The router's test says which models are reliable. Its record, with each model's band and the date of its test, is [runtime/simple_router.json](../runtime/simple_router.json). A run on a model it does not mark reliable is supervised.

The read operation `config` shows each model's standing, the flows and skills that wait for a test (`waiting`) and those whose line in the list file differs from the one in the routing table (`changed`).

## 13. Use a model of your own choice

openhora tests a few models and chooses among them. You may use another one. We have not tested it, so each step it does waits for you, unless you let an agent or a routine go on alone. Today you can add any Claude model your subscription gives you.

1. See what you would accept. This writes nothing:

   ```sh
   python3 runtime/cli.py other-model --project <project> --model claude-opus-5-5
   ```

   It shows the price, the most one task may cost (5 dollars at list price, for each task and not for each day) and the command of step 2. Write the full name of the model: a short name such as `opus` is refused.
2. Run the command it shows, which is the same with `--accept`. It writes the model in the settings file and accepts the file.
3. Use it for one request, or for one step that is ready:

   ```sh
   python3 runtime/cli.py request --project <project> --text "<what you want>" --model claude-opus-5-5
   python3 runtime/cli.py run-next --project <project> --model claude-opus-5-5
   ```

| If you want | Add to the command |
|---|---|
| Another limit for one task | `--limit-usd 8` |
| A lower limit for a model openhora tests | `--limit-usd 1.5`, by the full name of the model and with nothing else in the command: from 0.01 up to the most that model may cost for one task. It holds for every task on that model, also when openhora chose it. An amount a flow writes on a task still wins, lower or higher. `--remove` gives the usual limit back, also for a plan already approved |
| No limit in money | `--limit-usd 0`: a task goes on until it ends, until its time runs out or until you stop it. What it spends is still counted (`costs`). A plan you had already approved keeps a limit, the most that model may cost for one task (5 dollars for a model you added, or its number of tokens, when the price is not known), for each task with no amount of its own, also when you had written a lower one; and a routine you had approved stops and asks you again. If the task meets the limit of your account, that start counts as one of its tries. A paid key keeps its own limits: `max_cost_usd_per_run`, which is 0.50 dollars when you wrote nothing, and `max_usd_per_day`. To go back to 5 dollars, run the command again without `--limit-usd`. It works for the models openhora tests too, by their full name and with nothing else in the command: it then holds for every task on that model, also when openhora chose it, and `--remove` gives the usual limit back, also for a plan already approved |
| A model whose price openhora does not know | `--price "input=4 output=20 cache-read=0.2 cache-write=5 cache-write-1h=8 long=none" --price-source <address of the price page>`: dollars for a million tokens. If a long request costs more, the command's help says what to write in place of `long=none` |
| To use it without knowing the price | `--price unknown`: the limit of a task is then a number of tokens (5 million, or what you write with `--limit-use`). A task that has its own limit in dollars does not start on it |
| To let it use the web | `--web` |
| To take it out | `--remove` |

A second `--accept` replaces what you had written for that model. It is never the model used when nobody chose one.

**Letting it go on alone** is said for one agent (`set-model`) or one routine, after a warning. The command of step 1 names the ones you allowed. Taking the model out, adding it again, turning the web on or taking its limit in money away ends that, and you are asked again. A routine then starts nothing until you approve it again (`routine-approve`). If you change the file by hand instead, it does not end: use the command.

**It shares your subscription.** If this model reaches the limit of your account, everything on this computer that uses the same account waits, also the work of the other models, until the account works again.

## 14. The notice of small text on a post's image

When a run makes the images of a week's posts and a text is too small to read on a phone, its card says so first. It only tells: nothing is held, and in a mode that lets the work go on it still goes on.

With nothing written, the smallest size is 1/30 of the image's width (36 px on an image 1080 wide). The size is your design choice:

```json
{
  "small_text_px": 40
}
```

| Value | What it does |
|---|---|
| no key | 1/30 of the image's width |
| a whole number from 1 to 500 | a text under that many px is told of |
| `false` | nothing is told |

Any other value is refused with the name of the key. Add the key to the settings file and accept it (section 1).

openhora reads the `font-size` written in `px` in the HTML beside each image and in the stylesheets it links inside the results folder of that week. A size written another way is not read, and a page enlarged with `zoom` or `scale(`, or smaller than its image, is not judged.
