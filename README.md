# task-schedule-skill

A portable **Agent Skill + CLI** to plan and run AI-assisted work sessions using a *Human time / AI time* workflow.

It helps you decide **what to check next** when working with coding agents/models, without letting the first model response drive your attention.

## Core ideas

- **Human time vs AI time**: protect decision/verification time; delegate execution time deliberately.
- **FAST / LONG tasks**:
  - `FAST`: stay on the problem, tight iterations.
  - `LONG`: delegate a block, record what you're waiting for, switch to another planned task.
- **Priority + context**: order by priority, then keep same-context tasks adjacent to reduce context switching.
- **WIP limit**: count every started-not-closed task (including waiting for AI/verification).
- **Fast "next" loop**: answer `next` / "where was I?" from current state, not from long logs.

## Contents

- `skills/task-schedule-skill/SKILL.md` — portable Agent Skill (planning + "what should I check?" routing)
- `plan.py` — fast CLI for the `next` rotation and task state updates
- `plan_core.py` — shared plan operations used by the CLI and web UI
- `ui_server.py` + `ui.html` — local web interface
- `Makefile` — convenient commands
- `plan.md` — example plan/template

## Quick start

```bash
# from this repo
make where   # where you left off (reads Current state)
make active  # list all active tasks
make next    # print next task and mark it in progress
make ui      # start the local web UI at http://127.0.0.1:8765
make take T=T1
make done T3
make waiting T=T1
```

From another repo/project (point to this skill's Makefile and your plan):

```bash
SKILL_DIR=/path/to/task-schedule-skill
make -f "$SKILL_DIR/Makefile" -C "$PWD" where
make -f "$SKILL_DIR/Makefile" -C "$PWD" next
make -f "$SKILL_DIR/Makefile" -C "$PWD" ui
```

The UI server binds only to `127.0.0.1`; stop it with Ctrl+C. It reads and updates the `plan.md` in the current project directory, just like the CLI. Set `PLAN_FILE=/path/to/plan.md` to use a different file, or `TASK_SCHEDULE_PORT=8766` to choose another port.

The UI shows the loaded plan path, with copy, native open-file, editor-link, and new-plan controls. Opening a plan switches the UI to the selected Markdown file; a new plan is created beside the current file without overwriting existing files, then becomes active. Set `Editor URI` in `## Config` to the editor's URI handler (the template defaults to `vscode://file`). Priorities and the Pomodoro timer are also configured in that section:

```md
## Config
- Priorities: P1=3, P2=2, P3=1
- Work minutes: 25
- Short break minutes: 5
- Long break minutes: 15
- Long break every: 4
- Editor URI: vscode://file
```

Priority weights are numeric; a higher value is selected first, while tasks with equal weights rotate in plan order. The UI timer starts stopped, saves the current phase and remaining time in the browser for this plan path, and stays stopped after a reload.

Or call the script directly with a plan file:

```bash
SKILL_DIR=/path/to/task-schedule-skill
PLAN_FILE="$PWD/plan.md" python3 "$SKILL_DIR/plan.py" next
```

Tip: add a shell alias:

```bash
export TASK_SCHEDULE_SKILL_DIR=/path/to/task-schedule-skill
alias tnext='make -f "$TASK_SCHEDULE_SKILL_DIR/Makefile" -C "$PWD"'
# then: tnext next / tnext where / tnext done T3
```

Use a different plan file:

```bash
PLAN_FILE=/path/to/plan.md python3 plan.py next
```

## Plan format

`plan.md` keeps:
- `## Current` — fast path (`Focus`, `Next`, `WIP`, `Last update`)
- `## Tasks` — table with priority/context/mode/status/notes
- `## Log` — optional history (not required for `next`)

Task statuses: `todo | in_progress | waiting_ai | ready_to_check | done | blocked`.
The `Status:` comment above the task table defines the UI's status choices. Add custom values there, separated by `|`; custom states count as active until changed to `todo` or `done`. Priority names and weights come from `Priorities` in `## Config`.

## Agent CLI usage

The source skill uses the open `SKILL.md` format. Install it with your CLI's skill manager where available, or link/copy `skills/task-schedule-skill/` into that CLI's skill directory. Common project directories include `.agents/skills/`, `.claude/skills/`, and `.gemini/skills/`; some CLIs also discover `.agents/skills/` directly. Keep the skill folder name `task-schedule-skill` and its `SKILL.md` together.

For example, to make it available to a CLI that reads `.agents/skills/`:

```bash
mkdir -p .agents/skills
ln -s /path/to/task-schedule-skill/skills/task-schedule-skill .agents/skills/task-schedule-skill
```

For Claude Code or Gemini CLI, link the same source folder into `.claude/skills/` or `.gemini/skills/` respectively, or use that CLI's skill manager. Avoid maintaining multiple edited copies.

Once installed, ask:

- "Plan my session" (provide goal + tasks + WIP limit)
- "next" / "where was I?"
- "what should I check?"

The skill reads `plan.md` and (best effort) reconciles it with visible signals (changed files and git diff) before recommending the next concrete check. It does not inspect agent session transcripts.

## Notes

This repo is a practical planning aid, not an autonomous scheduler. Verification remains human time.
