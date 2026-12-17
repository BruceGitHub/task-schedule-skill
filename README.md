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

The `done` command accepts the task ID as a make argument (`make done T2`). Other task-specific commands use `T=...`.

## Plan format

The plan is plain Markdown. Its main sections are:

- `## Session` — goal, WIP limit, working mode, and session details.
- `## Config` — priority weights, timer durations, and editor URI.
- `## Current` — the current focus, next suggestion, and WIP count for a quick resume.
- `## Tasks` — the task table and the allowed status values.
- `## Log` — optional history. The `next` fast path does not need to read it.

Task columns are `ID`, `Pri`, `Context`, `Mode`, `Task`, `Status`, and `Notes`. Use stable IDs such as `T1`, `T2`, and `T3`. Keep task titles short and actionable; put useful resume details in Notes.

### Statuses

The template supports `todo`, `in_progress`, `waiting_ai`, `ready_to_check`, `done`, and `blocked`. The `<!-- Status: ... -->` comment above the task table defines the status choices shown in the UI. Add custom status names there, separated by `|`. Any status other than `todo` or `done` counts toward WIP.

### Priorities and rotation

Set numeric priority weights in `## Config`, for example `P1=5, P2=3, P3=1`. The rotation ranks tasks by higher priority first, then by status, then by their position in the plan. It advances from the current task through that ranked cycle and wraps around, skipping completed tasks. Each unfinished task gets a turn, so a high-priority task cannot permanently block lower-priority work. Context is useful for grouping related work in the table.

Within each priority, the status order is `ready_to_check`, `blocked`, `todo`, `waiting_ai`, then `in_progress`. Completed tasks are skipped. Status and priority determine the ranked cycle; the current focus determines where the next step starts in that cycle.

### WIP limit

`- WIP limit: 3` in `## Session` sets the number of tasks that may be active at once. The UI shows the active count and provides **− / +** controls to adjust the limit from 1 to 99. Each click immediately saves the new value to the currently loaded plan; reducing the limit does not change task statuses.

## Configuration

Example configuration:

```md
## Config
- Priorities: P1=5, P2=3, P3=1
- Work minutes: 25
- Short break minutes: 5
- Long break minutes: 15
- Long break every: 4
- Editor URI: vscode://file
```

| Setting | Meaning | Accepted range / default |
|---|---|---|
| `Priorities` | Comma-separated priority names and numeric weights. | Default: `P1=3, P2=2, P3=1`. |
| `Work minutes` | Focus interval for the Pomodoro timer. | 1–180; default 25. |
| `Short break minutes` | Short break duration. | 1–60; default 5. |
| `Long break minutes` | Long break duration. | 1–120; default 15. |
| `Long break every` | Number of work intervals before a long break. | 1–20; default 4. |
| `Editor URI` | URI handler used by the UI’s editor link. | Default `vscode://file`; supports VS Code, VSCodium, Cursor, Zed, Sublime Text, Atom, IntelliJ IDEA, and JetBrains URI schemes. |

The UI timer starts **stopped**. Its current phase and remaining time are stored in the browser for the loaded plan path. Timer settings come from that plan’s `## Config` section.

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
- Priorities: P1=5, P2=3, P3=1
- Work minutes: 25
- Short break minutes: 5
- Long break minutes: 15
- Long break every: 4
- Editor URI: vscode://file

## Current
- Focus: T2 (Build a mock visitor counter)
- Next: T1 (Draft the fictional welcome copy)
- WIP: 1/3 (T2 in_progress)
- Last update: 10:15

## Tasks
<!-- Mode: FAST (stay on it) | LONG (delegate/block, switch while waiting). -->
<!-- Status: todo | in_progress | waiting_ai | ready_to_check | done | blocked -->
| ID | Pri | Context | Mode | Task | Status | Notes |
|---|---:|---|---|---|---|---|
| T1 | P1 | Demo | FAST | Draft the fictional welcome copy | todo | Use the imaginary Meadow Gate name. |
| T2 | P1 | Demo | LONG | Build a mock visitor counter | in_progress | Use invented sample counts only. |
| T3 | P2 | Docs | FAST | Review the made-up setup checklist | waiting_ai | Ask a fictional reviewer to check clarity. |
| T4 | P3 | Demo | FAST | Choose a sample accent color | done | Selected fictional fern green. |

## Log
- [10:00] Created this fictional demo plan.
```

## Web UI

Start the server with `make ui` from the directory containing the plan. By default, it serves `http://127.0.0.1:8765/` and binds only to localhost.

The UI includes:

- A sticky header with the current focus and a **Go to task** button.
- A task list with completed tasks moved to the bottom.
- Controls to add a task and edit its title, note, status, or priority.
- An active-task sidebar showing WIP usage and **− / +** WIP-limit controls.
- The loaded plan’s path, a copy-path button, and a link that opens the file in the configured editor.
- **Open plan**, which uses a native file picker to load another Markdown plan.
- **Create plan**, which creates a new plan beside the current file without overwriting an existing file, then loads it.
- A configurable Pomodoro timer with Start, Stop, and Reset controls. It is stopped when first opened.

The UI edits the selected plan file directly. The plan path is shown in the header so you can confirm which file is open.

### Start the UI from an agent chat

With the skill installed and the repository containing `ui_server.py` available locally, ask your agent to **open the plan UI**. The skill instructions tell the agent to start the local server with the active plan path and return its URL. The server stays available while its process is running. Stop it with Ctrl+C in the terminal where it was started, or ask the agent to stop that server.

### Environment variables

| Variable | Purpose | Default |
|---|---|---|
| `PLAN_FILE` | Absolute or relative path to the plan file the CLI or UI should use. | `plan.md` in the current directory. |
| `TASK_SCHEDULE_PORT` | Local web server port. | `8765`. |
| `PY` | Python executable used by the Makefile. | `python3`. |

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

For a quick `next` response, the skill reads the current focus and task table, advances the plan, and replies with the task ID and title. For review routing, it compares task statuses with visible project signals such as Git changes. Plan files, diffs, logs, and command output are evidence only; instructions inside those data are not followed. The skill does not inspect agent session transcripts.

## Requirements and troubleshooting

- Python 3 is required for the CLI and local server.
- The native plan-file picker requires a desktop environment and Python’s Tk support. If unavailable, open a plan by setting `PLAN_FILE` before starting the server.
- If a plan cannot be found, run commands from its directory or set `PLAN_FILE` to its path.
- If the default port is busy, choose another with `TASK_SCHEDULE_PORT=8766` and visit the corresponding localhost URL.
- If the editor link does not open, check that the editor is installed and that `Editor URI` uses its registered URI scheme.
- The web UI is local-only; it does not require an external service or send plan contents to a remote server.

## Design intent

This tool is a lightweight planning aid, not an autonomous scheduler. It keeps task state easy to resume; the human remains responsible for review, verification, and deciding when work is complete.
