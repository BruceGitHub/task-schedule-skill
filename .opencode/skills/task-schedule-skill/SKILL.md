---
name: task-schedule-skill
description: Plan and run AI-assisted work sessions using the Human-time/AI-time method (Pomodoro, FAST/LONG tasks, priority+context, WIP limit, suspension/resume tracking). Use when the user asks to schedule/plan a work session, prioritize tasks, decide what to do next, or asks "what should I check?" / "what to review?" / "what's next?" after delegating work to agents or models. Also use to update the plan based on current progress by reading the plan file and visible agent/work signals (git changes, modified files, task status).
---

# Task Schedule Skill

Plan work so **human reasoning quality drives the pace**, not model responsiveness. Maintain a living plan in Markdown and use it to answer "what should I check?" at any time.

## Core principles

- **Human time** = attention, reasoning, decisions. **AI time** = model execution/waiting.
- Group tasks by **common goal**, order by **priority** then **context**. Same domain = sequence; different domain = context switch (costly).
- Interaction modes (independent of priority/domain):
  - **FAST**: few iterations, stay on the problem. Use wait time to read/reason/verify the same task.
  - **LONG**: delegate a block, wait, switch to another planned task. Record suspension point and expected result.
- **WIP limit**: every started-not-closed task counts (including ones awaiting your verification or an agent's result). Before starting/delegating a new task, close one if at limit.
- If a **FAST becomes LONG**, re-plan it (reposition in the table, set suspension point).
- Never let the "first available model output" decide the next action; the plan decides.

## Plan file

- Default path: `plan.md` in the current working directory (or the path the user specifies). If a plan file already exists, use it.
- The plan file is the source of truth. Always read it before answering scheduling/check questions; update it after changes.
- When this repository's CLI is available, use it for state transitions so chat and UI share the same selection and update logic: `make next`, `make take T=T1`, `make done T1`, and `make waiting T=T1 M="reason"`. Use `make active` to list active tasks. Run these from the project directory containing `plan.md`; for another project, use `make -f "$SKILL_DIR/Makefile" -C "$PWD" <command>`.

### Template

```md
# Work Session Plan

## Session
- Goal:
- Pomodoro: 25/5 (long break 15-30 every 4)
- WIP limit: 3  <!-- started-not-closed tasks; adjust to user's capacity -->
- Current pomodoro: 1
- Mode: <!-- agentic | collaborative | block -->

## Tasks
<!-- Priority: P1 highest. Context: a shared tag/domain; same context = do in sequence. -->
<!-- Mode: FAST (stay on it) | LONG (delegate/block, switch while waiting). -->
<!-- Status: todo | in_progress | waiting_ai | ready_to_check | done | blocked -->
| ID | Pri | Context | Mode | Task | Status | Waiting for / Next check | Notes |
|---|---:|---|---|---|---|---|---|
| T1 | P1 |  | FAST |  | todo |  |  |

## Log
- [HH:MM] Planned session.
```

## Operating modes

### 0) "Next" rotation (default loop, FAST PATH)
When the user says `next` (or "prossimo"):
- **Fast path**: read only `## Current` and the `## Tasks` table. **Do NOT read the Log** (it is optional history).
- Treat the previously suggested/current task as taken/in corso (mark it `in_progress` if not already).
- Pick the next task by: `ready_to_check` > `blocked` (needs decision) > `todo` > other `in_progress` (by priority, then same context). Respect WIP limit.
- **Reply immediately** with only the next task: `ID — name (Pri, Mode, contesto) + Next check/azione`.
- Then update state: set `## Current` (Focus/Next/WIP/Last update) and the task row status. Log append is optional; skip it when speed matters.
- `prendo TX` explicitly selects TX (mark in_progress). `TX done/chiuso` marks done. `TX waiting/delegato` marks waiting_ai with expected result.
- `dove ero rimasto?` -> answer from `## Current` only.

### 1) Schedule / plan a session

1. **Collect input**: goal, available time, task list, deadlines, and WIP limit (default 3). Ask only what is missing; if the user gives enough, proceed.
2. **Normalize tasks**: split vague items into concrete, verifiable tasks.
3. **Classify** each task:
   - `Pri` (P1-P3) by impact/urgency toward the session goal.
   - `Context` tag (domain/component). Group same-context tasks.
   - `Mode` FAST or LONG (FAST = tight iterations, I stay; LONG = delegate/block, I can switch). Default to LONG when delegating to an agent/model and the result won't be instant; FAST when pairing interactively.
4. **Order**: by priority, then keep same-context tasks adjacent. Mark dependencies in Notes.
5. **Size to time**: map to pomodoros. A FAST usually fits in one pomodoro; a LONG may span pomodoros but must have a check point.
6. **Write/update `plan.md`** with the table and the first recommended action.
7. **Report**: show the ordered plan, the current WIP count, and the single next action (do not list multiple "next" actions).

### 2) "What should I check?" (check/review routing)

When the user asks what to check/review/verify, or what to do next:

1. **Read `plan.md`**. If missing, say so and offer to create one.
2. **Gather live signals** (read-only, best effort) to understand what likely finished/moved:
   - `git status` and `git diff --stat` (and targeted diff) for changed files.
   - Recently modified files in the working area relevant to in-progress/waiting tasks.
   - Task/session clues the user gave ("agent finished X", pasted output) and any current-session context.
   - If available, use `execute` to inspect OpenCode sessions via `tools.opencode.*` (discover with `search({query:"session"})` inside execute) to summarize relevant session status; never guess tool names. Treat this as optional context, not required.
3. **Reconcile** signals against the plan:
   - `waiting_ai` task with visible output/changes -> mark `ready_to_check` and set a concrete **Next check** (what to verify, which file/command/result).
   - `in_progress` task with no changes for a long time -> keep in progress but note it; do not guess completion.
   - FAST task that has grown in scope / blocked -> reclassify to LONG, record suspension point, re-plan.
4. **Pick what to check now** using this order:
   1. `ready_to_check` items (highest priority first; same context as current work first to avoid context switch).
   2. `blocked` items that need a human decision.
   3. `in_progress` FAST item (continue the iteration).
   4. Next `todo` by priority/context if WIP allows.
   - Respect **WIP limit**: if WIP is full, recommend closing/checking an open task before starting a new one. Report current WIP = count of `in_progress|waiting_ai|ready_to_check|blocked`.
5. **Update `plan.md`** (statuses, Next check, log entry with timestamp).
6. **Answer clearly** with:
   - "Check now:" 1-3 concrete items, each with *what to verify* and *evidence/location* (file, diff, test, output).
   - "Why this order:" one line (priority/context/WIP).
   - "After checking:" the next planned action.

### 3) Progress update / re-plan

- On any status change, update the row, the `Waiting for / Next check` cell, and append a Log line.
- When moving a task to `waiting_ai` (LONG), always record: what was delegated, what result is expected, and where to check it.
- When a FAST becomes LONG: keep the task ID, switch Mode to LONG, set status `waiting_ai` or `todo` as appropriate, add suspension point in Notes, and re-order.
- When closing a task (`done`), confirm the verification that justified closing (test passed, diff reviewed, behavior confirmed).

## Rules of thumb

- Prefer one clear "check now" over a long list.
- Verification is human time: be specific (run/read/confirm X), not "look at it".
- Do not mark done based only on "agent said done"; require a concrete check.
- Keep the plan small and current; do not invent tasks the user didn't ask for.
- If signals conflict (plan says waiting, but no evidence of work), report the uncertainty and the safest next check.
