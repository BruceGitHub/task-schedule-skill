# task-schedule-skill

A small **OpenCode skill + CLI** to plan and run AI-assisted work sessions using a *Human time / AI time* workflow.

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

- `.opencode/skills/task-schedule-skill/SKILL.md` — OpenCode skill (planning + "what should I check?" routing)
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
make waiting T=T1 M="waiting for agent result"
```

From another repo/project (point to this skill's Makefile and your plan):

```bash
SKILL_DIR=/path/to/task-schedule-skill
make -f "$SKILL_DIR/Makefile" -C "$PWD" where
make -f "$SKILL_DIR/Makefile" -C "$PWD" next
make -f "$SKILL_DIR/Makefile" -C "$PWD" ui
```

The UI server binds only to `127.0.0.1`; stop it with Ctrl+C. It reads and updates the `plan.md` in the current project directory, just like the CLI. Set `PLAN_FILE=/path/to/plan.md` to use a different file, or `TASK_SCHEDULE_PORT=8766` to choose another port.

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
- `## Tasks` — table with priority/context/mode/status/next check
- `## Log` — optional history (not required for `next`)

Task statuses: `todo | in_progress | waiting_ai | ready_to_check | done | blocked`.

## OpenCode usage

With the skill installed in your project (`.opencode/skills/task-schedule-skill/`), ask:

- "Plan my session" (provide goal + tasks + WIP limit)
- "next" / "where was I?"
- "what should I check?"

The skill reads `plan.md` and (best effort) reconciles it with visible signals (changed files / git diff / session context) before recommending the next concrete check.

## Notes

This repo is a practical planning aid, not an autonomous scheduler. Verification remains human time.
