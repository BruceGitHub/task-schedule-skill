"""Shared plan parsing, rotation, and state updates for the CLI and local UI."""
from __future__ import annotations

import datetime
import os
import re

STATUS_ORDER = {"ready_to_check": 0, "blocked": 1, "todo": 2, "waiting_ai": 3, "in_progress": 4, "done": 5}
DEFAULT_STATUSES = ["todo", "in_progress", "waiting_ai", "ready_to_check", "done", "blocked"]
DEFAULT_PRIORITIES = [("P1", 3), ("P2", 2), ("P3", 1)]
NEW_PLAN_TEMPLATE = """# Work Session Plan

## Session
- Goal: <define goal>
- Pomodoro: configurable in `## Config`
- WIP limit: 3  <!-- started-not-closed tasks; adjust to user's capacity -->
- Current pomodoro: 1
- Mode: block  <!-- agentic | collaborative | block -->

## Config
- Priorities: P1=3, P2=2, P3=1  <!-- higher number = higher priority -->
- Work minutes: 25
- Short break minutes: 5
- Long break minutes: 15
- Long break every: 4
- Editor URI: vscode://file

## Current (fast path — read this, not the log)
- Focus: -
- Next: -
- WIP: 0/3 (none)
- Last update: -

## Tasks
<!-- Choose a configured priority. Context: same context = do in sequence. -->
<!-- Mode: FAST (stay on it) | LONG (delegate/block, switch while waiting). -->
<!-- Status: todo | in_progress | waiting_ai | ready_to_check | done | blocked -->
| ID | Pri | Context | Mode | Task | Status | Notes |
|---|---:|---|---|---|---|---|

## Log
- [--:--] Piano creato.
"""


def read_plan(path: str) -> str:
    if not os.path.exists(path):
        raise FileNotFoundError(f"plan non trovato: {path}\nCrea plan.md nella cartella del progetto o imposta PLAN_FILE.")
    with open(path, encoding="utf-8") as file:
        return file.read()


def write_plan(path: str, content: str) -> None:
    content = normalize_plan(content)
    with open(path, "w", encoding="utf-8") as file:
        file.write(content)


def create_plan(current_path: str, filename: str) -> str:
    filename = filename.strip()
    if not filename or filename in {".", ".."} or any(char in filename for char in "/\\\r\n"):
        raise ValueError("Inserisci un nome file semplice, senza cartelle.")
    if any(ord(char) < 32 for char in filename) or len(filename) > 100:
        raise ValueError("Il nome file non è valido o supera 100 caratteri.")
    if not filename.lower().endswith(".md"):
        filename += ".md"
    if os.path.splitext(filename)[1].lower() != ".md":
        raise ValueError("Il nuovo piano deve essere un file Markdown (.md).")
    directory = os.path.dirname(os.path.abspath(current_path))
    new_path = os.path.abspath(os.path.join(directory, filename))
    try:
        with open(new_path, "x", encoding="utf-8") as file:
            file.write(NEW_PLAN_TEMPLATE)
    except FileExistsError as error:
        raise ValueError(f"Esiste già un file chiamato {filename}.") from error
    return new_path


def load(path: str) -> tuple[str, list[dict[str, str]]]:
    content = read_plan(path)
    return content, parse_tasks(content)


def parse_tasks(md: str) -> list[dict[str, str]]:
    tasks = []
    for line in md.splitlines():
        if not line.startswith("|") or line.startswith("| ID ") or line.startswith("|---"):
            continue
        parts = [part.strip() for part in line.strip().strip("|").split("|")]
        if len(parts) < 7:
            continue
        if len(parts) >= 8:
            tid, pri, ctx, mode, task, status, _, notes = parts[:8]
        else:
            tid, pri, ctx, mode, task, status, notes = parts[:7]
        if re.match(r"^T\d+$", tid):
            tasks.append({"id": tid, "pri": pri, "ctx": ctx, "mode": mode, "task": task,
                          "status": status, "notes": notes})
    return tasks


def parse_statuses(md: str) -> list[str]:
    match = re.search(r"<!--\s*Status:\s*(.*?)\s*-->", md, re.IGNORECASE)
    declared = [status.strip() for status in match.group(1).split("|") if status.strip()] if match else DEFAULT_STATUSES.copy()
    present = [task["status"] for task in parse_tasks(md)]
    return list(dict.fromkeys([*declared, *present, "done"]))


def task_line(task: dict[str, str]) -> str:
    return f"| {task['id']} | {task['pri']} | {task['ctx']} | {task['mode']} | {task['task']} | {task['status']} | {task['notes']} |"


def normalize_plan(md: str) -> str:
    lines = md.splitlines(keepends=True)
    for index, line in enumerate(lines):
        if line.startswith("| ID ") and "Waiting for / Next check" in line:
            lines[index] = "| ID | Pri | Context | Mode | Task | Status | Notes |\n"
            continue
        if line.startswith("|---"):
            parts = [part.strip() for part in line.strip().strip("|").split("|")]
            if len(parts) >= 8:
                parts = parts[:6] + parts[7:]
                newline = "\n" if line.endswith("\n") else ""
                lines[index] = "| " + " | ".join(parts) + " |" + newline
            continue
        if not re.match(r"^\|\s*T\d+\s*\|", line):
            continue
        parts = [part.strip() for part in line.strip().strip("|").split("|")]
        if len(parts) >= 8:
            task = {"id": parts[0], "pri": parts[1], "ctx": parts[2], "mode": parts[3],
                    "task": parts[4], "status": parts[5], "notes": parts[7]}
            newline = "\n" if line.endswith("\n") else ""
            lines[index] = task_line(task) + newline
    return "".join(lines)


def replace_task(md: str, task: dict[str, str]) -> str:
    pattern = re.compile(r"^\| " + re.escape(task["id"]) + r" \|.*$", re.MULTILINE)
    match = pattern.search(md)
    if not match:
        raise ValueError(f"task {task['id']} non trovato nella tabella")
    return md[:match.start()] + task_line(task) + md[match.end():]


def get_current(md: str) -> dict[str, str | None]:
    current: dict[str, str | None] = {}
    match = re.search(r"^## Current \(.*?\)\n((?:- .*\n)*)", md, re.MULTILINE)
    if not match:
        match = re.search(r"^## Current.*\n((?:- .*\n)*)", md, re.MULTILINE)
    block = match.group(1) if match else ""
    for line in block.splitlines():
        item = re.match(r"- (\w[\w ]*?):\s*(.*)", line)
        if item:
            current[item.group(1).strip().lower()] = item.group(2).strip()
    focus = current.get("focus") or ""
    focus_match = re.match(r"(T\d+)", focus)
    current["focus_id"] = focus_match.group(1) if focus_match else None
    return current


def set_current(md: str, focus: dict[str, str] | None, next_task: dict[str, str] | None,
                wip_count: int, wip_limit: int, note_ids: str) -> str:
    now = datetime.datetime.now().strftime("%H:%M")
    focus_text = f"{focus['id']} ({focus['task']})" if focus else "-"
    next_text = f"{next_task['id']} ({next_task['task']})" if next_task else "-"
    block = ("## Current (fast path — read this, not the log)\n"
             f"- Focus: {focus_text}\n- Next: {next_text}\n"
             f"- WIP: {wip_count}/{wip_limit} ({note_ids})\n- Last update: {now}\n")
    pattern = re.compile(r"^## Current \(.*?\)\n(?:- .*\n)*", re.MULTILINE)
    if not pattern.search(md):
        pattern = re.compile(r"^## Current.*\n(?:- .*\n)*", re.MULTILINE)
    if pattern.search(md):
        return pattern.sub(block, md)
    return md.replace("## Tasks", block + "\n## Tasks", 1)


def wip_info(tasks: list[dict[str, str]]) -> tuple[int, str]:
    active = [task for task in tasks if task["status"] not in {"todo", "done"}]
    return len(active), ", ".join(f"{task['id']} {task['status']}" for task in active) or "none"


def get_wip_limit(md: str) -> int:
    match = re.search(r"- WIP limit:\s*(\d+)", md)
    return int(match.group(1)) if match else 3


def update_wip_limit(path: str, limit: int) -> int:
    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 99:
        raise ValueError("Il limite WIP deve essere un numero tra 1 e 99.")
    md, tasks = load(path)
    match = re.search(r"(?m)^(-\s*WIP limit:\s*)\d+([ \t]*(?:<!--.*?-->)?)[ \t]*$", md)
    if match:
        md = md[:match.start()] + match.group(1) + str(limit) + match.group(2) + md[match.end():]
    else:
        session = re.search(r"(?m)^## Session\s*$", md)
        if not session:
            raise ValueError("Sezione '## Session' non trovata nel piano.")
        insert_at = session.end()
        md = md[:insert_at] + f"\n- WIP limit: {limit}" + md[insert_at:]

    current = get_current(md)
    focus_id = current.get("focus_id")
    focus = next((task for task in tasks if task["id"] == focus_id and task["status"] != "done"), None)
    priorities = plan_config(md, tasks)["priorities"]
    next_task = pick_after(tasks, focus_id, priorities) if focus else pick_next(tasks, priorities=priorities)
    count, task_ids = wip_info(tasks)
    write_plan(path, set_current(md, focus, next_task, count, limit, task_ids))
    return limit


def get_config_value(md: str, key: str, default: str) -> str:
    match = re.search(r"^\s*-\s*" + re.escape(key) + r":\s*(.*?)\s*$", md, re.IGNORECASE | re.MULTILINE)
    return match.group(1).strip() if match else default


def parse_priorities(md: str, tasks: list[dict[str, str]] | None = None) -> list[dict[str, int | str]]:
    raw = get_config_value(md, "Priorities", "")
    priorities: dict[str, int] = {}
    for name, weight in re.findall(r"([A-Za-z][\w-]*)\s*=\s*(-?\d+)", raw):
        priorities[name] = int(weight)
    if not priorities:
        priorities = dict(DEFAULT_PRIORITIES)
    fallback_weight = min(priorities.values(), default=0) - 1
    for task in tasks or []:
        name = task["pri"]
        if name not in priorities:
            priorities[name] = fallback_weight
    return [{"name": name, "weight": weight} for name, weight in
            sorted(priorities.items(), key=lambda item: (-item[1], item[0]))]


def priority_weights(priorities: list[dict[str, int | str]]) -> dict[str, int]:
    return {str(priority["name"]): int(priority["weight"]) for priority in priorities}


def plan_config(md: str, tasks: list[dict[str, str]] | None = None) -> dict:
    editor_uri = get_config_value(md, "Editor URI", "vscode://file").rstrip("/")
    editor_scheme = re.match(r"^([A-Za-z][A-Za-z0-9+.-]*)://[^/\s]+$", editor_uri)
    if not editor_scheme or editor_scheme.group(1).lower() not in {
        "vscode", "vscodium", "cursor", "zed", "subl", "atom", "idea", "jetbrains"
    }:
        editor_uri = "vscode://file"
    return {
        "priorities": parse_priorities(md, tasks),
        "work_minutes": max(1, min(180, int_or_default(get_config_value(md, "Work minutes", "25"), 25))),
        "short_break_minutes": max(1, min(60, int_or_default(get_config_value(md, "Short break minutes", "5"), 5))),
        "long_break_minutes": max(1, min(120, int_or_default(get_config_value(md, "Long break minutes", "15"), 15))),
        "long_break_every": max(1, min(20, int_or_default(get_config_value(md, "Long break every", "4"), 4))),
        "editor_uri": editor_uri,
    }


def int_or_default(value: str, default: int) -> int:
    try:
        return int(value)
    except ValueError:
        return default


def pick_next(tasks: list[dict[str, str]], current_id: str | None = None,
              priorities: list[dict[str, int | str]] | None = None) -> dict[str, str] | None:
    candidates = [task for task in tasks if task["status"] != "done"]
    if not candidates:
        return None
    weights = priority_weights(priorities or [dict(name=name, weight=weight) for name, weight in DEFAULT_PRIORITIES])

    def score(task: dict[str, str]) -> tuple[int, int]:
        status_score = STATUS_ORDER.get(task["status"], 9)
        if task["id"] == current_id:
            status_score += 10
        return -weights.get(task.get("pri", ""), 0), status_score

    return min(candidates, key=score)


def pick_after(tasks: list[dict[str, str]], focus_id: str | None,
               priorities: list[dict[str, int | str]] | None = None) -> dict[str, str] | None:
    candidates = [task for task in tasks if task["status"] != "done"]
    if not candidates:
        return None
    alternatives = [task for task in candidates if task["id"] != focus_id]
    if alternatives:
        candidates = alternatives
    focus_index = next((index for index, task in enumerate(tasks) if task["id"] == focus_id), -1)
    weights = priority_weights(priorities or [dict(name=name, weight=weight) for name, weight in DEFAULT_PRIORITIES])
    distances = {task["id"]: (index - focus_index) % len(tasks) or len(tasks)
                 for index, task in enumerate(tasks)}
    return min(candidates, key=lambda task: (
        -weights.get(task.get("pri", ""), 0),
        STATUS_ORDER.get(task["status"], 9),
        distances[task["id"]],
    ))


def format_task(task: dict[str, str] | None) -> str:
    if not task:
        return "Nessun task rimasto."
    return f"{task['id']} — {task['task']}"


def state(path: str) -> dict:
    md, tasks = load(path)
    current = get_current(md)
    settings = plan_config(md, tasks)
    focus_id = current.get("focus_id")
    focus = next((task for task in tasks if task["id"] == focus_id), None)
    next_task = pick_after(tasks, focus_id, settings["priorities"]) if focus_id else pick_next(tasks, priorities=settings["priorities"])
    wip_count, wip_tasks = wip_info(tasks)
    active_tasks = [task for task in tasks if task["status"] not in {"todo", "done"}]
    weights = priority_weights(settings["priorities"])
    active_tasks.sort(key=lambda task: -weights.get(task["pri"], 0))
    return {"tasks": tasks, "active": active_tasks,
            "focus_id": focus_id, "next_id": next_task["id"] if next_task else None,
            "wip": wip_count, "wip_limit": get_wip_limit(md), "wip_tasks": wip_tasks,
            "statuses": parse_statuses(md), "plan_path": os.path.abspath(path), **settings}


def advance(path: str) -> dict[str, str] | None:
    md, tasks = load(path)
    priorities = plan_config(md, tasks)["priorities"]
    focus_id = get_current(md).get("focus_id")
    if focus_id:
        for task in tasks:
            if task["id"] == focus_id and task["status"] == "todo":
                task["status"] = "in_progress"
                md = replace_task(md, task)
    selected = pick_after(tasks, focus_id, priorities)
    if not selected:
        return None
    if selected["status"] == "todo":
        selected["status"] = "in_progress"
        md = replace_task(md, selected)
    following = pick_after(tasks, selected["id"], priorities)
    wip_count, wip_tasks = wip_info(tasks)
    md = set_current(md, selected, following, wip_count, get_wip_limit(md), wip_tasks)
    write_plan(path, md)
    return selected


def take(path: str, task_id: str) -> dict[str, str]:
    md, tasks = load(path)
    priorities = plan_config(md, tasks)["priorities"]
    task = find_task(tasks, task_id)
    task["status"] = "in_progress"
    md = replace_task(md, task)
    following = pick_after(tasks, task["id"], priorities)
    wip_count, wip_tasks = wip_info(tasks)
    write_plan(path, set_current(md, task, following, wip_count, get_wip_limit(md), wip_tasks))
    return task


def complete(path: str, task_id: str) -> dict[str, str] | None:
    md, tasks = load(path)
    priorities = plan_config(md, tasks)["priorities"]
    task = find_task(tasks, task_id)
    task["status"] = "done"
    md = replace_task(md, task)
    following = pick_after(tasks, task["id"], priorities)
    if following and following["status"] == "todo":
        following["status"] = "in_progress"
        md = replace_task(md, following)
    after_following = pick_after(tasks, following["id"], priorities) if following else None
    wip_count, wip_tasks = wip_info(tasks)
    write_plan(path, set_current(md, following, after_following, wip_count, get_wip_limit(md), wip_tasks))
    return following


def wait_for(path: str, task_id: str) -> dict[str, str] | None:
    md, tasks = load(path)
    priorities = plan_config(md, tasks)["priorities"]
    task = find_task(tasks, task_id)
    task["status"] = "waiting_ai"
    md = replace_task(md, task)
    following = pick_after(tasks, task["id"], priorities)
    if following and following["status"] == "todo":
        following["status"] = "in_progress"
        md = replace_task(md, following)
    after_following = pick_after(tasks, following["id"], priorities) if following else None
    wip_count, wip_tasks = wip_info(tasks)
    write_plan(path, set_current(md, following, after_following, wip_count, get_wip_limit(md), wip_tasks))
    return following


def find_task(tasks: list[dict[str, str]], task_id: str) -> dict[str, str]:
    task = next((item for item in tasks if item["id"].lower() == task_id.lower()), None)
    if not task:
        raise ValueError(f"task {task_id} non trovato")
    return task


def add_task(path: str, title: str, pri: str, ctx: str, mode: str) -> dict[str, str]:
    md, tasks = load(path)
    priorities = {str(item["name"]) for item in plan_config(md, tasks)["priorities"]}

    def clean(value: str) -> str:
        return " ".join(value.replace("|", "/").split()).strip()

    title, ctx = clean(title), clean(ctx)
    pri, mode = pri.strip(), mode.upper().strip()
    if not title:
        raise ValueError("Inserisci il nome del task.")
    if len(title) > 200:
        raise ValueError("Il nome del task deve essere entro 200 caratteri.")
    if not ctx:
        raise ValueError("Inserisci il contesto del task.")
    if len(ctx) > 80:
        raise ValueError("Il contesto deve essere entro 80 caratteri.")
    if pri not in priorities:
        raise ValueError("La priorità deve essere definita in plan.md.")
    if mode not in {"FAST", "LONG"}:
        raise ValueError("La modalità deve essere FAST o LONG.")

    task_number = max((int(task["id"][1:]) for task in tasks), default=0) + 1
    task = {"id": f"T{task_number}", "pri": pri, "ctx": ctx, "mode": mode,
            "task": title, "status": "todo", "notes": "-"}
    lines = md.splitlines(keepends=True)
    task_line_indices = [i for i, line in enumerate(lines) if re.match(r"^\|\s*T\d+\s*\|", line)]
    first_done = next((i for i in task_line_indices if "| done |" in lines[i]), None)
    insert_at = first_done if first_done is not None else (task_line_indices[-1] + 1 if task_line_indices else None)
    if insert_at is None:
        marker = next((i for i, line in enumerate(lines) if line.startswith("## Tasks")), None)
        if marker is None:
            raise ValueError("Sezione '## Tasks' non trovata nel piano.")
        separator = next((i for i in range(marker + 1, len(lines)) if lines[i].startswith("|---")), None)
        if separator is None:
            raise ValueError("Tabella dei task non trovata nel piano.")
        insert_at = separator + 1
    lines.insert(insert_at, task_line(task) + "\n")
    write_plan(path, "".join(lines))
    return task


def update_note(path: str, task_id: str, note: str) -> dict[str, str]:
    md, tasks = load(path)
    task = find_task(tasks, task_id)
    note = " ".join(note.replace("|", "/").split()).strip()
    if len(note) > 500:
        raise ValueError("La nota deve essere entro 500 caratteri.")
    task["notes"] = note or "-"
    write_plan(path, replace_task(md, task))
    return task


def update_title(path: str, task_id: str, title: str) -> dict[str, str]:
    md, tasks = load(path)
    task = find_task(tasks, task_id)
    title = " ".join(title.replace("|", "/").split()).strip()
    if not title:
        raise ValueError("Il titolo non può essere vuoto.")
    if len(title) > 200:
        raise ValueError("Il titolo deve essere entro 200 caratteri.")
    task["task"] = title
    write_plan(path, replace_task(md, task))
    return task


def update_status(path: str, task_id: str, status: str) -> dict[str, str]:
    md, tasks = load(path)
    task = find_task(tasks, task_id)
    if status not in parse_statuses(md):
        raise ValueError("Stato del task non valido.")
    task["status"] = status
    write_plan(path, replace_task(md, task))
    return task


def update_priority(path: str, task_id: str, priority: str) -> dict[str, str]:
    md, tasks = load(path)
    task = find_task(tasks, task_id)
    allowed = {str(item["name"]) for item in plan_config(md, tasks)["priorities"]}
    if priority not in allowed:
        raise ValueError("Priorità non valida. Definiscila in plan.md.")
    task["pri"] = priority
    write_plan(path, replace_task(md, task))
    return task
