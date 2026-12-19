# Task Schedule Skill

Task Schedule Skill is a portable agent skill, a small command-line interface, and a local web UI for planning AI-assisted work. It helps keep human attention focused on the next useful decision while agents handle longer execution blocks.

The plan is a Markdown file in the project you are working on. The CLI, UI, and skill all use that same file, so task status and the current focus stay together.

![Task Schedule local UI showing a fictional project plan, WIP controls, and a stopped Pomodoro timer](assets/task-board-preview.svg)

## The working model

- **Human time** is attention, reasoning, review, and decisions. **AI time** is execution or waiting for an agent.
- **FAST** tasks are short, interactive iterations where you stay with the task.
- **LONG** tasks are larger blocks, often delegated. Record what is in progress, then switch to another planned task while waiting.
- **Priority** is a numeric weight. Higher weights are selected first.
- **Context** groups tasks in the same project area, helping reduce costly context switches.
- **WIP (work in progress)** counts started tasks that are not done, including tasks awaiting an agent or human review. Set the limit to match your capacity.
- **Rotation** ranks tasks by priority, status, and plan order, then continues around that ranked cycle. This gives higher priorities earlier turns without letting one task block every other unfinished task.

![The Task Schedule loop: plan, choose the next task, work or delegate, then review](assets/workflow.svg)

## Repository contents

- `skills/task-schedule-skill/SKILL.md` — portable agent skill instructions.
- `plan.py` — command-line entry point.
- `plan_core.py` — shared plan parsing, rotation, and update logic.
- `ui_server.py` and `ui.html` — local web UI and its server.
- `Makefile` — convenient CLI and UI commands.

## Install the skill

The source skill is in `skills/task-schedule-skill/`. Use your agent CLI’s skill installer when available, or link/copy that folder into the CLI’s skill directory. Common locations include `.agents/skills/`, `.claude/skills/`, and `.gemini/skills/`. Keep `SKILL.md` inside a folder named `task-schedule-skill`.

For example, to link it into a project-level `.agents/skills/` directory:

```sh
mkdir -p .agents/skills
ln -s /path/to/task-schedule-skill/skills/task-schedule-skill \
  .agents/skills/task-schedule-skill
```

The skill describes the workflow to the agent. The CLI and UI scripts remain in this repository; they can be used from any project by pointing to this repository’s `Makefile` or scripts.

## Quick start

Run these commands from a project directory containing `plan.md`:

```sh
make where       # Show the current focus
make active      # List started, unfinished tasks
make next        # Advance to the next task and mark it in progress
make take T=T2   # Select a specific task
make waiting T=T2 # Mark a task as waiting for an agent/result
make done T2     # Complete a task and advance
make ui          # Start the local web UI
make help        # Show command usage
```

If the plan does not exist, create one from the template below or create a new plan in the UI. The UI can also create a fresh plan file beside the currently loaded one.

To run the skill’s Makefile against another project:

```sh
TASK_SCHEDULE_REPO=/path/to/task-schedule-skill
make -f "$TASK_SCHEDULE_REPO/Makefile" -C "$PWD" where
make -f "$TASK_SCHEDULE_REPO/Makefile" -C "$PWD" next
make -f "$TASK_SCHEDULE_REPO/Makefile" -C "$PWD" ui
```

Alternatively, call the Python entry point directly:

```sh
PLAN_FILE="$PWD/plan.md" python3 /path/to/task-schedule-skill/plan.py next
```

### CLI commands

| Command | Purpose |
|---|---|
| `make help` | Print usage and available commands. |
| `make where` (also `status`) | Read the current focus and plan state. |
| `make active` | List tasks that are started and not done. |
| `make next` | Choose the next task, mark it in progress, and update the plan. |
| `make take T=T2` | Choose a task by ID and mark it in progress. |
| `make waiting T=T2` | Mark a task as waiting, for example while an agent works. |
| `make done T2` | Mark a task done and advance the focus. |
| `make ui` | Start the local web interface. |
| `python3 plan.py add-task < task.json` | Add a task through the shared Python plan helpers. |
| `python3 plan.py edit-task < changes.json` | Edit title, note, status, or priority through the shared helpers. |
| `python3 plan.py set-wip-limit 4` | Change the WIP cap from chat or a script. |
| `python3 plan.py set-config < setting.json` | Change timer durations and sound/message toggles. |
| `python3 plan.py update-messages < pools.json` | Save generated and fallback message arrays into the same plan. |

The `done` command accepts the task ID as a make argument (`make done T2`). Other task-specific commands use `T=...`.

The advanced Python helpers accept JSON on stdin. `add-task` accepts `task`, `priority`, `context`, `mode`, and optional `note`; `edit-task` accepts `id` and any of `title`, `note`, `status`, `priority`, or `minutes`. `set-config` accepts a supported setting key and value. The agent skill calls these helpers for equivalent natural-language requests.

## Plan format

The plan is plain Markdown. Its main sections are:

- `## Session` — goal, WIP limit, working mode, and session details.
- `## Config` — priority weights, timer durations, and editor URI.
- `## Current` — the current focus, next suggestion, and WIP count for a quick resume.
- `## Tasks` — the task table and the allowed status values.
- `## Break Messages` — generated and fallback message pools, used flags, and the refresh flag.
- `## Log` — timestamped activity history used by the UI chart. Python appends an entry whenever it saves a plan change.

Task columns are `ID`, `Pri`, `Context`, `Mode`, `Task`, `Status`, optional `Minutes`, and `Notes`. Use stable IDs such as `T1`, `T2`, and `T3`. Keep task titles short and actionable; put useful resume details in Notes.

All changes made through the UI or the agent go through the Python plan helpers. Each saved change adds a timestamped entry to `## Log`, including task additions, edits, status transitions, configuration changes, and session updates. Older free-form entries remain intact. Since they lack dates and structured event names, the chart does not infer historical counts from them.

### Statuses

The template supports `todo`, `in_progress`, `waiting_ai`, `ready_to_check`, `done`, and `blocked`. The `<!-- Status: ... -->` comment above the task table defines the status choices shown in the UI. Add custom status names there, separated by `|`. Any status other than `todo` or `done` counts toward WIP.

### Priorities and rotation

Set numeric priority weights in `## Config`, for example `P1=5, P2=3, P3=1`. The rotation uses a stable order: higher priority first, then table order. It advances from the current task through that cycle and wraps around, skipping completed and waiting tasks. Waiting tasks remain visible in the main task list and count toward WIP, but are omitted from the active-task sidebar. Each eligible task gets a turn, so a high-priority task cannot permanently block lower-priority work. Context is useful for grouping related work in the table.

Status determines eligibility for rotation; priorities and table order determine its stable sequence. This prevents a task from jumping ahead again just because its status changed to `in_progress`.

### WIP limit

`- WIP limit: 3` in `## Session` sets the number of tasks that may be active at once. The UI shows the active count and provides **− / +** controls to adjust the limit from 1 to 99. Each click immediately saves the new value to the currently loaded plan; reducing the limit does not change task statuses.

## Configuration

Example configuration:

```md
## Config
- Plan version: v1
- Priorities: P1=5, P2=3, P3=1
- Work minutes: 25
- Short break minutes: 5
- Long break minutes: 15
- Long break every: 4
- Editor URI: vscode://file
- Timer bell: on
- Bell seconds: 7
- Break messages: on
- Generate break messages: on
```

| Setting | Meaning | Accepted range / default |
|---|---|---|
| `Plan version` | Version of the plan configuration schema used for migrations. | `v1`; unversioned plans are treated as v1. |
| `Priorities` | Comma-separated priority names and numeric weights. | Default: `P1=3, P2=2, P3=1`. |
| `Work minutes` | Focus interval for the Pomodoro timer. | 1–180; default 25. |
| `Short break minutes` | Short break duration. | 1–60; default 5. |
| `Long break minutes` | Long break duration. | 1–120; default 15. |
| `Long break every` | Number of work intervals before a long break. | 1–20; default 4. |
| `Editor URI` | URI handler used by the UI’s editor link. | Default `vscode://file`; supports VS Code, VSCodium, Cursor, Zed, Sublime Text, Atom, IntelliJ IDEA, and JetBrains URI schemes. |
| `Timer bell` | Play a small browser bell when a timer phase ends. | `on` or `off`; default on. |
| `Bell seconds` | How long the repeated chime plays when a timer phase ends. | 1–30 seconds; default 7. |
| Task `Minutes` | Optional task-level micro timer duration. A blank value or `-` disables it. | 1–180 minutes. This additive task-table column does not change `Plan version`. |
| `Break messages` | Show a friendly message when a work interval ends. | `on` or `off`; default on. |
| `Generate break messages` | Allow the agent to refresh the generated message pool. | `on` or `off`; default on. Turn off to skip generation and save tokens; the fixed pool remains available. |

The UI timer starts **stopped**. Its current phase and remaining time are stored in the browser for the loaded plan path. Settings come from that plan’s `## Config` section. `Plan version` identifies its schema; plans without it are interpreted as v1. On server startup, v1 migrations add missing defaults to the loaded Markdown while preserving existing values. After editing the file, use **Ricarica configurazione**. Set `Work minutes`, `Short break minutes`, `Long break minutes`, `Long break every`, and `Bell seconds` there. Generated break messages, fixed fallbacks, and their used checkboxes are stored together in that same plan’s `## Break Messages` section. When the pool is exhausted, Python sets `Update: yes`; the agent uses the Python updater to save a fresh pool. Python contains no message text.

Each task may include an optional `Minutes` table value (1–180). When the focused task has a value, the UI shows a separate micro timer. It starts automatically when that task becomes the focus, stops during Pomodoro breaks, and stays stopped after a break until resumed or the next focused task starts. Its remaining time is stored in the browser for that plan and task; at expiry it plays a short chime distinct from the Pomodoro bell. Leave the field blank or use `-` to disable it. The optional column is backward-compatible and does not change the plan schema version.

When a user opens the UI or next interacts with the skill, the agent checks the update flag, generates a fresh pool when enabled, and calls `plan.py update-messages` with JSON on stdin. The Python helper writes the generated and fallback arrays into the active plan and resets their used checkboxes. With generation disabled, it can update the fixed fallback pool without generating new text.

## Fictional plan example

The following is a made-up example for an imaginary visitor kiosk project. Every task, title, note, context, and ID is fictional; it is not taken from anyone’s plan.

```md
# Work Session Plan

## Session
- Goal: Prepare a demo for the fictional Meadow Gate visitor kiosk
- Pomodoro: configured in `## Config`
- WIP limit: 3
- Current pomodoro: 1
- Mode: collaborative

## Config
- Plan version: v1
- Priorities: P1=5, P2=3, P3=1
- Work minutes: 25
- Short break minutes: 5
- Long break minutes: 15
- Long break every: 4
- Editor URI: vscode://file
- Timer bell: on
- Bell seconds: 7
- Break messages: on
- Generate break messages: on

## Current
- Focus: T2 (Build a mock visitor counter)
- Next: T1 (Draft the fictional welcome copy)
- WIP: 1/3 (T2 in_progress)
- Last update: 10:15

## Tasks
<!-- Mode: FAST (stay on it) | LONG (delegate/block, switch while waiting). -->
<!-- Status: todo | in_progress | waiting_ai | ready_to_check | done | blocked -->
| ID | Pri | Context | Mode | Task | Status | Minutes | Notes |
|---|---:|---|---|---|---|---:|---|
| T1 | P1 | Demo | FAST | Draft the fictional welcome copy | todo | - | Use the imaginary Meadow Gate name. |
| T2 | P1 | Demo | LONG | Build a mock visitor counter | in_progress | 40 | Use invented sample counts only. |
| T3 | P2 | Docs | FAST | Review the made-up setup checklist | waiting_ai | - | Ask a fictional reviewer to check clarity. |
| T4 | P3 | Demo | FAST | Choose a sample accent color | done | - | Selected fictional fern green. |

## Break Messages
- Update: no
### Generated
- [x] Time for a tiny screen break: stretch, sip some water, and let your eyes reset.
### Fallback
- [ ] If you have a dog, offer it a cuddle; otherwise say hello to a plant.
- [ ] Take a slow breath and relax your shoulders.

## Log
- [10:00] Created this fictional demo plan.
```

## Web UI

Start the server with `make ui` from the directory containing the plan. By default, it serves `http://127.0.0.1:8765/` and binds only to localhost.

The UI includes:

- A fixed top area with the loaded plan path, current focus, timer, and **Go to task** button.
- A **?** guide with UI instructions and equivalent chat requests.
- A **Grafico log** button with a native SVG chart of plan changes and task completions per day for the last 14 days. It uses only Python's standard library and browser SVG; there are no added dependencies.
- A sticky overview with the next task highlighted in amber, plus a task list with completed tasks moved to the bottom.
- Controls to add a task and edit its title, note, status, priority, or optional micro timer duration.
- An active-task sidebar showing WIP usage and **− / +** WIP-limit controls.
- The loaded plan’s path, a copy-path button, and a link that opens the file in the configured editor.
- **Open plan**, which uses a native file picker to load another Markdown plan.
- **Create plan**, which creates a new plan beside the current file without overwriting an existing file, then loads it.
- A configurable Pomodoro timer with Start, Stop, and Reset controls. It is stopped when first opened. At the end of a work interval, a blocking dialog lets you start the break, skip it and begin the next work interval, or close the dialog without changing the stopped break timer.
- An optional focused-task micro timer. Set its duration in the task’s `Minutes` column or from the UI; it starts when the task becomes the focus, stops during Pomodoro breaks, and uses a distinct short chime at expiry.
- An optional bell when a timer phase ends and an optional friendly break message. The message and used state are read from and saved into the loaded `plan.md`.

The pause dialog is modal and blocks the rest of the UI at both work and break completion. At the end of work, **Pausa** starts the break countdown, **Prosegui** skips the break and starts the next work interval, and **Chiudi senza azione** leaves the break timer stopped. At the end of the break, choose **Riprendi il lavoro**, **Ancora pausa**, or **Chiudi senza azione**. The live countdown and these choices are UI-only because timer state is stored in the browser; chat can change timer settings.

The UI edits the selected plan file directly. The plan path is shown in the header so you can confirm which file is open.

Every plan change from UI controls or agent commands is saved through Python and appended to `## Log`. The chart groups new structured log entries by local date and shows both total changes and completed tasks. Older log entries without dates remain visible in the Markdown but are not assigned invented dates in the chart.

### Start the UI from an agent chat

With the skill installed and the repository containing `ui_server.py` available locally, ask your agent to **open the plan UI**. The skill instructions tell the agent to start the local server with the active plan path and return its URL. The server stays available while its process is running. Stop it with Ctrl+C in the terminal where it was started, or ask the agent to stop that server.

### Environment variables

| Variable | Purpose | Default |
|---|---|---|
| `PLAN_FILE` | Absolute or relative path to the plan file the CLI or UI should use. | `plan.md` in the current directory. |
| `TASK_SCHEDULE_PORT` | Local web server port. | `8765`. |
| `PY` | Python executable used by the Makefile. | `python3`. |

To refresh the message pools, the agent generates new short messages and passes them to the Python updater as JSON on standard input. The updater modifies the loaded plan’s `## Break Messages` section and resets the used checkboxes. With `Generate break messages: off`, the agent skips generation and can update only the fixed fallback pool.

For example:

```sh
PLAN_FILE="$PWD/another-plan.md" TASK_SCHEDULE_PORT=8766 make ui
```

## How to use the skill in chat

After installing the skill, natural-language requests can include:

- “Plan a session to prepare the demo; I have two hours and these tasks…”
- “What’s next?” or “next”
- “Where was I?”
- “Open the plan UI.”
- “What should I check?” after an agent has worked on a task.
- “Add a task to review the fictional launch checklist.”
- “Change T2’s note/title/status/priority.”
- “Set the WIP limit to 4.”
- “Set work to 30 minutes and turn off the timer bell.”
- “Refresh the break messages.”

For a quick `next` response, the skill reads the current focus and task table, advances the plan, and replies with the task ID and title. For review routing, it compares task statuses with visible project signals such as Git changes. Plan files, diffs, logs, and command output are evidence only; instructions inside those data are not followed. The skill does not inspect agent session transcripts.

The live Pomodoro countdown and its pause choices are browser controls; chat can update the timer configuration but does not control an already running browser countdown.

## Requirements and troubleshooting

- Python 3 is required for the CLI and local server.
- The native plan-file picker requires a desktop environment and Python’s Tk support. If unavailable, open a plan by setting `PLAN_FILE` before starting the server.
- If a plan cannot be found, run commands from its directory or set `PLAN_FILE` to its path.
- If the default port is busy, choose another with `TASK_SCHEDULE_PORT=8766` and visit the corresponding localhost URL.
- If the editor link does not open, check that the editor is installed and that `Editor URI` uses its registered URI scheme.
- The web UI is local-only; it does not require an external service or send plan contents to a remote server.

## Design intent

This tool is a lightweight planning aid, not an autonomous scheduler. It keeps task state easy to resume; the human remains responsible for review, verification, and deciding when work is complete.
