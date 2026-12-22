"""Shared plan parsing, rotation, and state updates for the CLI and local UI."""
from __future__ import annotations

import datetime
import os
import re

DEFAULT_STATUSES = ["todo", "in_progress", "waiting_ai", "ready_to_check", "done", "blocked"]
DEFAULT_PRIORITIES = [("P1", 3), ("P2", 2), ("P3", 1)]
PLAN_VERSION = 1
NEW_PLAN_TEMPLATE = """# Work Session Plan

## Session
- Goal: <define goal>
- Pomodoro: configurable in `## Config`
- WIP limit: 3  <!-- started-not-closed tasks; adjust to user's capacity -->
- Current pomodoro: 1
- Mode: block  <!-- agentic | collaborative | block -->

## Config
- Plan version: v1
- Priorities: P1=3, P2=2, P3=1  <!-- higher number = higher priority -->
- Work minutes: 25
- Short break minutes: 5
- Long break minutes: 15
- Long break every: 4
- Plan polling minutes: 1
- Editor URI: vscode://file
- Timer bell: on
- Bell seconds: 7
- Break messages: on
- Generate break messages: on

## Current (fast path — read this, not the log)
- Focus: -
- Next: -
- WIP: 0/3 (none)
- Last update: -

## Tasks
<!-- Choose a configured priority. Context: same context = do in sequence. -->
<!-- Mode: FAST (stay on it) | LONG (delegate/block, switch while waiting). -->
<!-- Status: todo | in_progress | waiting_ai | ready_to_check | done | blocked -->
| ID | Pri | Context | Mode | Task | Status | Minutes | Notes |
|---|---:|---|---|---|---|---:|---|

## Break Messages
- Update: yes
### Generated
### Fallback

## Log
"""

def read_plan(path: str) -> str:
    if not os.path.exists(path):
        raise FileNotFoundError(f"plan non trovato: {path}\nCrea plan.md nella cartella del progetto o imposta PLAN_FILE.")
    with open(path, encoding="utf-8") as file:
        return file.read()


def write_plan(path: str, content: str) -> None:
    content = normalize_plan(content)
    previous = read_plan(path) if os.path.exists(path) else ""
    if content == previous:
        return
    entries = describe_plan_changes(previous, content) if previous else ["plan:created"]
    content = append_activity_log(content, entries)
    with open(path, "w", encoding="utf-8") as file:
        file.write(content)


def _section_body(md: str, heading: str) -> str:
    match = re.search(r"(?ms)^## " + re.escape(heading) + r"\b[^\n]*\n(.*?)(?=^## |\Z)", md)
    return match.group(1) if match else ""


def _config_values(md: str) -> dict[str, str]:
    values = {}
    for line in _section_body(md, "Config").splitlines():
        item = re.match(r"^\s*-\s*([^:]+):\s*(.*?)\s*$", line)
        if item:
            values[item.group(1).strip()] = item.group(2).strip()
    return values


def describe_plan_changes(previous: str, updated: str) -> list[str]:
    """Describe plan edits as compact, machine-readable activity log entries."""
    entries: list[str] = []
    old_tasks = {task["id"]: task for task in parse_tasks(previous)}
    new_tasks = {task["id"]: task for task in parse_tasks(updated)}
    for task_id in dict.fromkeys([*old_tasks, *new_tasks]):
        old, new = old_tasks.get(task_id), new_tasks.get(task_id)
        if old is None:
            entries.append(f"task:{task_id} added")
            continue
        if new is None:
            entries.append(f"task:{task_id} removed")
            continue
        fields = [key for key in ("task", "pri", "ctx", "mode", "status", "minutes", "notes")
                  if old.get(key) != new.get(key)]
        if fields:
            if old.get("status") != new.get("status"):
                old_status = re.sub(r"\s+", "_", old.get("status", ""))
                new_status = re.sub(r"\s+", "_", new.get("status", ""))
                entries.append(f"task:{task_id} status:{old_status}->{new_status} fields:{','.join(fields)}")
            else:
                entries.append(f"task:{task_id} updated fields:{','.join(fields)}")

    old_config, new_config = _config_values(previous), _config_values(updated)
    for key in dict.fromkeys([*old_config, *new_config]):
        if old_config.get(key) != new_config.get(key):
            entries.append(f"config:{re.sub(r'\s+', '_', key)} changed")

    if _section_body(previous, "Session") != _section_body(updated, "Session"):
        entries.append("session:updated")
    if get_current(previous) != get_current(updated):
        entries.append("current:updated")
    if _section_body(previous, "Break Messages") != _section_body(updated, "Break Messages"):
        entries.append("break_messages:updated")
    if _section_body(previous, "Log") != _section_body(updated, "Log") and not entries:
        entries.append("log:updated")
    return entries or ["plan:updated"]


def append_activity_log(md: str, entries: list[str]) -> str:
    timestamp = datetime.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z")
    lines = "\n".join(f"- [{timestamp}] {entry}" for entry in entries)
    section = re.search(r"(?ms)^## Log\s*\n(.*?)(?=^## |\Z)", md)
    if section:
        body = section.group(1).rstrip()
        replacement = (body + "\n" if body else "") + lines + "\n"
        return md[:section.start(1)] + replacement + md[section.end(1):]
    suffix = "\n\n" if md.strip() else ""
    return md.rstrip() + suffix + "## Log\n" + lines + "\n"


def activity_by_day(md: str, days: int = 14) -> list[dict[str, int | str]]:
    """Return recent logged plan edits and task completions by local date."""
    counts: dict[str, dict[str, int]] = {}
    timestamp_pattern = re.compile(r"^- \[(\d{4}-\d{2}-\d{2}) \d{2}:\d{2}:\d{2} [+-]\d{4}\] ")
    completion_pattern = re.compile(r"\btask:T\d+ status:[^\s]*->done(?:\s|$)")
    for line in _section_body(md, "Log").splitlines():
        match = timestamp_pattern.match(line)
        if not match:
            continue
        day = match.group(1)
        summary = counts.setdefault(day, {"changes": 0, "completed": 0})
        summary["changes"] += 1
        if completion_pattern.search(line):
            summary["completed"] += 1
    today = datetime.datetime.now().astimezone().date()
    first_day = today - datetime.timedelta(days=max(1, days) - 1)
    return [{"date": (first_day + datetime.timedelta(days=offset)).isoformat(),
             **counts.get((first_day + datetime.timedelta(days=offset)).isoformat(), {"changes": 0, "completed": 0})}
            for offset in range(max(1, days))]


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
            file.write(append_activity_log(NEW_PLAN_TEMPLATE, ["plan:created"]))
    except FileExistsError as error:
        raise ValueError(f"Esiste già un file chiamato {filename}.") from error
    return new_path


def load(path: str) -> tuple[str, list[dict[str, str]]]:
    ensure_plan_config(path)
    content = read_plan(path)
    return content, parse_tasks(content)


def parse_tasks(md: str) -> list[dict[str, str]]:
    tasks = []
    headers: list[str] = []
    for line in md.splitlines():
        if not line.startswith("|"):
            continue
        parts = [part.strip() for part in line.strip().strip("|").split("|")]
        if parts and parts[0].lower() == "id":
            headers = [part.lower() for part in parts]
            continue
        if not parts or all(re.fullmatch(r":?-+:?", part) for part in parts):
            continue
        if headers:
            row = {header: parts[index] for index, header in enumerate(headers) if index < len(parts)}
            tid = row.get("id", "")
            pri, ctx, mode = row.get("pri", ""), row.get("context", ""), row.get("mode", "")
            task, status = row.get("task", ""), row.get("status", "")
            minutes, notes = row.get("minutes", "-") or "-", row.get("notes", "-") or "-"
        elif len(parts) >= 7:
            tid, pri, ctx, mode, task, status, notes = parts[:7]
            minutes = "-"
        else:
            continue
        if re.match(r"^T\d+$", tid):
            tasks.append({"id": tid, "pri": pri, "ctx": ctx, "mode": mode, "task": task,
                          "status": status, "minutes": minutes, "notes": notes})
    return tasks


def parse_statuses(md: str) -> list[str]:
    match = re.search(r"<!--\s*Status:\s*(.*?)\s*-->", md, re.IGNORECASE)
    declared = [status.strip() for status in match.group(1).split("|") if status.strip()] if match else DEFAULT_STATUSES.copy()
    present = [task["status"] for task in parse_tasks(md)]
    return list(dict.fromkeys([*declared, *present, "done"]))


def task_line(task: dict[str, str]) -> str:
    minutes = task.get("minutes", "-") or "-"
    return f"| {task['id']} | {task['pri']} | {task['ctx']} | {task['mode']} | {task['task']} | {task['status']} | {minutes} | {task['notes']} |"


def normalize_plan(md: str) -> str:
    lines = md.splitlines(keepends=True)
    source_headers: list[str] = []
    for index, line in enumerate(lines):
        if line.startswith("|") and line.strip().strip("|").split("|")[0].strip().lower() == "id":
            source_headers = [part.strip().lower() for part in line.strip().strip("|").split("|")]
            lines[index] = "| ID | Pri | Context | Mode | Task | Status | Minutes | Notes |\n"
            continue
        if line.startswith("|---"):
            newline = "\n" if line.endswith("\n") else ""
            lines[index] = "|---|---:|---|---|---|---|---:|---|" + newline
            continue
        if not re.match(r"^\|\s*T\d+\s*\|", line):
            continue
        parts = [part.strip() for part in line.strip().strip("|").split("|")]
        row = {header: parts[pos] for pos, header in enumerate(source_headers) if pos < len(parts) and header != "waiting for / next check"}
        task = {"id": row.get("id", parts[0]), "pri": row.get("pri", parts[1] if len(parts) > 1 else "P2"),
                "ctx": row.get("context", parts[2] if len(parts) > 2 else ""),
                "mode": row.get("mode", parts[3] if len(parts) > 3 else "FAST"),
                "task": row.get("task", parts[4] if len(parts) > 4 else ""),
                "status": row.get("status", parts[5] if len(parts) > 5 else "todo"),
                "minutes": row.get("minutes", "-") or "-",
                "notes": row.get("notes", parts[-1] if len(parts) > 6 else "-")}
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
    active = [task for task in tasks if task["status"] not in {"todo", "done"} and not is_waiting(task)]
    return len(active), ", ".join(f"{task['id']} {task['status']}" for task in active) or "none"


def is_waiting(task: dict[str, str]) -> bool:
    return task["status"].strip().lower() in {"waiting_ai", "waiting", "in attesa"}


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
    focus = next((task for task in tasks if task["id"] == focus_id
                  and task["status"] != "done" and not is_waiting(task)), None)
    priorities = plan_config(md, tasks)["priorities"]
    next_task = pick_after(tasks, focus_id, priorities) if focus else pick_next(tasks, priorities=priorities)
    count, task_ids = wip_info(tasks)
    write_plan(path, set_current(md, focus, next_task, count, limit, task_ids))
    return limit


def update_config_setting(path: str, key: str, value: str) -> str:
    limits = {
        "Work minutes": (1, 180),
        "Short break minutes": (1, 60),
        "Long break minutes": (1, 120),
        "Long break every": (1, 20),
        "Bell seconds": (1, 30),
    }
    flags = {"Timer bell", "Break messages", "Generate break messages"}
    if key in limits:
        try:
            parsed = int(value)
        except ValueError as error:
            raise ValueError(f"{key} deve essere un numero.") from error
        low, high = limits[key]
        if not low <= parsed <= high:
            raise ValueError(f"{key} deve essere tra {low} e {high}.")
        value = str(parsed)
    elif key in flags:
        normalized = value.strip().lower()
        if normalized not in {"on", "off", "true", "false", "yes", "no", "1", "0"}:
            raise ValueError(f"{key} deve essere on oppure off.")
        value = "on" if normalized in {"on", "true", "yes", "1"} else "off"
    else:
        raise ValueError("Impostazione non modificabile tramite questo comando.")

    md, _ = load(path)
    config = re.search(r"(?ms)^## Config\s*\n(.*?)(?=^## |\Z)", md)
    if not config:
        raise ValueError("Sezione '## Config' non trovata nel piano.")
    body = config.group(1)
    item = re.search(r"(?im)^(-\s*" + re.escape(key) + r"\s*:\s*)(.*)$", body)
    if item:
        old_value = item.group(2)
        comment = re.search(r"\s+(<!--.*)$", old_value)
        suffix = " " + comment.group(1) if comment else ""
        body = body[:item.start()] + item.group(1) + value + suffix + body[item.end():]
    else:
        body = body.rstrip() + f"\n- {key}: {value}\n"
    md = md[:config.start(1)] + body + md[config.end(1):]
    write_plan(path, md)
    return value


def ensure_plan_config(path: str) -> bool:
    """Migrate the plan's config according to its schema version, preserving values."""
    md = read_plan(path)
    original = md
    defaults = [
        ("Priorities", "P1=3, P2=2, P3=1"),
        ("Work minutes", "25"),
        ("Short break minutes", "5"),
        ("Long break minutes", "15"),
        ("Long break every", "4"),
        ("Plan polling minutes", "1"),
        ("Editor URI", "vscode://file"),
        ("Timer bell", "on"),
        ("Bell seconds", "7"),
        ("Break messages", "on"),
        ("Generate break messages", "on"),
    ]
    section = re.search(r"(?ms)^## Config\s*\n(.*?)(?=^## |\Z)", md)
    if section:
        body = section.group(1)
        version_match = re.search(r"(?im)^-\s*Plan version\s*:\s*v?(\d+)(?:\.\d+)*(?:\s*<!--.*?-->)?\s*$", body)
        if version_match:
            version = int(version_match.group(1))
            if version > PLAN_VERSION:
                raise ValueError(f"Il piano usa Plan version v{version}, non supportata da questa versione della skill.")
            if version < 1:
                raise ValueError("Plan version deve essere almeno v1.")
        else:
            # Plans without a version are the v1 format.
            version = 1
            body = f"- Plan version: v{version}\n" + body
        for key, value in defaults:
            if not re.search(r"(?im)^-\s*" + re.escape(key) + r"\s*:", body):
                body = body.rstrip() + f"\n- {key}: {value}\n"
        # Adding the optional Minutes column is backward-compatible, so it does
        # not require a plan schema version bump.
        md = md[:section.start(1)] + body + md[section.end(1):]
    else:
        block = f"## Config\n- Plan version: v{PLAN_VERSION}\n" + "".join(f"- {key}: {value}\n" for key, value in defaults)
        marker = re.search(r"(?m)^## (?:Current|Tasks)\b", md)
        if marker:
            before, after = md[:marker.start()].rstrip(), md[marker.start():].lstrip("\n")
            md = before + "\n\n" + block + "\n" + after
        else:
            md = md.rstrip() + "\n\n" + block

    if not re.search(r"(?im)^<!--\s*Status\s*:", md):
        default_statuses = "<!-- Status: todo | in_progress | waiting_ai | ready_to_check | done | blocked -->"
        mode_comment = re.search(r"(?m)^<!--\s*Mode:.*-->\s*$", md)
        tasks_heading = re.search(r"(?m)^## Tasks\s*$", md)
        insert_at = mode_comment.end() if mode_comment else tasks_heading.end() if tasks_heading else len(md)
        md = md[:insert_at] + "\n" + default_statuses + md[insert_at:]

    md = normalize_plan(md)
    if md != original:
        write_plan(path, md)
    return md != original


def get_config_value(md: str, key: str, default: str) -> str:
    match = re.search(r"^\s*-\s*" + re.escape(key) + r":\s*(.*?)\s*$", md, re.IGNORECASE | re.MULTILINE)
    return match.group(1).strip() if match else default


def get_config_flag(md: str, key: str, default: bool) -> bool:
    value = get_config_value(md, key, "on" if default else "off").strip().lower()
    return value in {"on", "true", "yes", "1", "enabled", "si", "sì"}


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
        "plan_poll_minutes": max(1, min(1440, int_or_default(get_config_value(md, "Plan polling minutes", "1"), 1))),
        "bell_seconds": max(1, min(30, int_or_default(get_config_value(md, "Bell seconds", "7"), 7))),
        "editor_uri": editor_uri,
        "timer_bell": get_config_flag(md, "Timer bell", True),
        "break_messages": get_config_flag(md, "Break messages", True),
        "generate_break_messages": get_config_flag(md, "Generate break messages", True),
    }


def break_message_entries(md: str, pool: str = "Generated") -> tuple[bool, list[tuple[str, bool]]]:
    section = re.search(r"(?ms)^## Break Messages\s*\n(.*?)(?=^## |\Z)", md)
    if not section:
        return True, []
    body = section.group(1)
    update = re.search(r"(?im)^-\s*Update:\s*(yes|no)\s*$", body)
    update_needed = update.group(1).lower() == "yes" if update else True
    subsection = re.search(r"(?ms)^### " + re.escape(pool) + r"\s*\n(.*?)(?=^### |\Z)", body)
    if not subsection:
        return update_needed, []
    entries = [(match.group(2).strip(), match.group(1).lower() == "x")
               for match in re.finditer(r"(?m)^-\s*\[([ xX])\]\s*(.+?)\s*$", subsection.group(1))]
    return update_needed, entries


def set_break_message_update(md: str, needed: bool) -> str:
    value = "yes" if needed else "no"
    section = re.search(r"(?ms)^## Break Messages\s*\n(.*?)(?=^## |\Z)", md)
    if section:
        body = section.group(1)
        update = re.search(r"(?im)^-\s*Update:\s*(?:yes|no)\s*$", body)
        if update:
            body = body[:update.start()] + f"- Update: {value}" + body[update.end():]
        else:
            body = f"- Update: {value}\n" + body
        return md[:section.start(1)] + body + md[section.end(1):]
    section_text = "## Break Messages\n- Update: " + value + "\n"
    return md.rstrip() + "\n\n" + section_text


def replace_break_messages(md: str, messages: list[str] | None, fallback_messages: list[str] | None = None,
                           update_needed: bool = False) -> str:
    clean_messages = ([re.sub(r"\s+", " ", message).strip() for message in messages]
                      if messages is not None else None)
    if clean_messages is not None:
        clean_messages = [message for message in clean_messages if message]
    clean_fallbacks = ([re.sub(r"\s+", " ", message).strip() for message in fallback_messages]
                       if fallback_messages is not None else None)
    if clean_fallbacks is not None:
        clean_fallbacks = [message for message in clean_fallbacks if message]
    if not re.search(r"(?m)^## Break Messages\s*$", md):
        md = md.rstrip() + "\n\n## Break Messages\n- Update: yes\n### Generated\n### Fallback\n"
    section = re.search(r"(?ms)^## Break Messages\s*\n.*?(?=^## |\Z)", md)
    if section:
        body = md[section.start():section.end()]
        update = re.search(r"(?im)^-\s*Update:\s*(?:yes|no)\s*$", body)
        if update:
            body = body[:update.start()] + f"- Update: {'yes' if update_needed else 'no'}" + body[update.end():]
        else:
            body = body.replace("## Break Messages\n", "## Break Messages\n- Update: " + ("yes" if update_needed else "no") + "\n", 1)
        for label, content in (("Generated", clean_messages), ("Fallback", clean_fallbacks)):
            if content is None:
                continue
            subsection_text = f"### {label}\n" + "".join(f"- [ ] {message}\n" for message in content)
            subsection = re.search(r"(?ms)^### " + label + r"\s*\n.*?(?=^### |\Z)", body)
            if subsection:
                body = body[:subsection.start()] + subsection_text + body[subsection.end():]
            else:
                body = body.rstrip() + "\n" + subsection_text
        return md[:section.start()] + body + md[section.end():]
    body = "## Break Messages\n- Update: " + ("yes" if update_needed else "no") + "\n"
    for label, content in (("Generated", clean_messages), ("Fallback", clean_fallbacks)):
        if content is not None:
            body += f"### {label}\n" + "".join(f"- [ ] {message}\n" for message in content)
    return md.rstrip() + "\n\n" + body


def append_break_message_pool(md: str, pool: str, messages: list[str]) -> str:
    """Append new unique messages while preserving saved text and used flags."""
    md = ensure_break_message_fallback(md)
    section = re.search(r"(?ms)^## Break Messages\s*\n(.*?)(?=^## |\Z)", md)
    if not section:
        return md
    body = section.group(1)
    subsection = re.search(r"(?ms)^### " + re.escape(pool) + r"\s*\n(.*?)(?=^### |\Z)", body)
    existing = {message for message, _ in break_message_entries(md, pool)[1]}
    additions = [message for message in messages if message and message not in existing]
    if not additions:
        return md
    added_text = "".join(f"- [ ] {message}\n" for message in additions)
    if subsection:
        body = body[:subsection.end(1)] + added_text + body[subsection.end(1):]
    else:
        body = body.rstrip() + f"\n### {pool}\n" + added_text
    return md[:section.start(1)] + body + md[section.end(1):]


def ensure_break_message_fallback(md: str) -> str:
    section = re.search(r"(?ms)^## Break Messages\s*\n(.*?)(?=^## |\Z)", md)
    if not section:
        return md.rstrip() + "\n\n## Break Messages\n- Update: yes\n### Generated\n### Fallback\n"
    body = section.group(1)
    if re.search(r"(?m)^### Fallback\s*$", body):
        return md
    return md[:section.end(1)] + "\n### Fallback\n" + md[section.end(1):]


def ensure_break_message_config(md: str) -> str:
    section = re.search(r"(?ms)^## Config\s*\n(.*?)(?=^## |\Z)", md)
    if not section:
        return md
    body = section.group(1)
    defaults = (("Plan version", "v1"), ("Timer bell", "on"), ("Bell seconds", "7"), ("Break messages", "on"), ("Generate break messages", "on"))
    for key, value in defaults:
        if not re.search(r"(?im)^-\s*" + re.escape(key) + r"\s*:", body):
            body = body.rstrip() + f"\n- {key}: {value}\n"
    return md[:section.start(1)] + body + md[section.end(1):]


def mark_break_message_used(md: str, pool: str, message: str) -> str:
    section = re.search(r"(?ms)^## Break Messages\s*\n(.*?)(?=^## |\Z)", md)
    if not section:
        return md
    body = section.group(1)
    subsection = re.search(r"(?ms)^### " + re.escape(pool) + r"\s*\n(.*?)(?=^### |\Z)", body)
    if not subsection:
        return md
    entry = re.search(r"(?m)^-\s*\[ \]\s*" + re.escape(message) + r"\s*$", subsection.group(1))
    if not entry:
        return md
    updated = subsection.group(1)[:entry.start()] + entry.group(0).replace("[ ]", "[x]", 1) + subsection.group(1)[entry.end():]
    body = body[:subsection.start(1)] + updated + body[subsection.end(1):]
    return md[:section.start(1)] + body + md[section.end(1):]


def reset_break_message_pool(md: str, pool: str) -> str:
    section = re.search(r"(?ms)^## Break Messages\s*\n(.*?)(?=^## |\Z)", md)
    if not section:
        return md
    body = section.group(1)
    subsection = re.search(r"(?ms)^### " + re.escape(pool) + r"\s*\n(.*?)(?=^### |\Z)", body)
    if not subsection:
        return md
    updated = re.sub(r"(?m)^(-\s*)\[x\]", r"\1[ ]", subsection.group(1), flags=re.IGNORECASE)
    body = body[:subsection.start(1)] + updated + body[subsection.end(1):]
    return md[:section.start(1)] + body + md[section.end(1):]


def next_break_message(path: str) -> str | None:
    md = read_plan(path)
    settings = plan_config(md, parse_tasks(md))
    if not settings["break_messages"]:
        return None
    md = ensure_break_message_config(ensure_break_message_fallback(md))
    _, entries = break_message_entries(md, "Generated")
    if settings["generate_break_messages"]:
        for message, used in entries:
            if not used:
                md = mark_break_message_used(md, "Generated", message)
                _, remaining = break_message_entries(md, "Generated")
                if not any(not was_used for _, was_used in remaining):
                    md = set_break_message_update(md, True)
                write_plan(path, md)
                return message
        md = set_break_message_update(md, True)
    _, fallback_entries = break_message_entries(md, "Fallback")
    if not any(not used for _, used in fallback_entries):
        md = reset_break_message_pool(md, "Fallback")
        _, fallback_entries = break_message_entries(md, "Fallback")
        if not settings["generate_break_messages"]:
            md = set_break_message_update(md, False)
    for message, used in fallback_entries:
        if not used:
            md = mark_break_message_used(md, "Fallback", message)
            write_plan(path, md)
            return message
    write_plan(path, md)
    return None


def update_break_messages(path: str, messages: list[str], fallback_messages: list[str]) -> int:
    md, tasks = load(path)
    can_generate = plan_config(md, tasks)["generate_break_messages"]
    if can_generate and not 1 <= len(messages) <= 20:
        raise ValueError("Fornisci da 1 a 20 messaggi generati.")
    if not can_generate and messages:
        raise ValueError("La generazione dei messaggi è disattivata in plan.md.")
    if not 1 <= len(fallback_messages) <= 20:
        raise ValueError("Fornisci da 1 a 20 messaggi di riserva.")
    all_messages = [*messages, *fallback_messages]
    clean_messages = [re.sub(r"\s+", " ", message).strip() for message in all_messages]
    if any(not message or len(message) > 240 for message in clean_messages):
        raise ValueError("Ogni messaggio deve contenere da 1 a 240 caratteri.")
    md = ensure_break_message_config(ensure_break_message_fallback(md))
    if can_generate:
        md = append_break_message_pool(md, "Generated", clean_messages[:len(messages)])
    md = append_break_message_pool(md, "Fallback", clean_messages[len(messages):])
    md = set_break_message_update(md, False)
    write_plan(path, md)
    return len(messages)


def int_or_default(value: str, default: int) -> int:
    try:
        return int(value)
    except ValueError:
        return default


def pick_next(tasks: list[dict[str, str]], current_id: str | None = None,
              priorities: list[dict[str, int | str]] | None = None) -> dict[str, str] | None:
    candidates = [task for task in tasks if task["status"] != "done" and not is_waiting(task)]
    if not candidates:
        return None
    weights = priority_weights(priorities or [dict(name=name, weight=weight) for name, weight in DEFAULT_PRIORITIES])

    return min(candidates, key=lambda task: -weights.get(task.get("pri", ""), 0))


def pick_after(tasks: list[dict[str, str]], focus_id: str | None,
               priorities: list[dict[str, int | str]] | None = None) -> dict[str, str] | None:
    if not tasks or all(task["status"] == "done" or is_waiting(task) for task in tasks):
        return None
    weights = priority_weights(priorities or [dict(name=name, weight=weight) for name, weight in DEFAULT_PRIORITIES])
    ranked = sorted(enumerate(tasks), key=lambda entry: (
        -weights.get(entry[1].get("pri", ""), 0),
        entry[0],
    ))
    focus_index = next((index for index, (_, task) in enumerate(ranked)
                        if task["id"] == focus_id), -1)
    for distance in range(1, len(ranked) + 1):
        task = ranked[(focus_index + distance) % len(ranked)][1]
        if task["status"] != "done" and not is_waiting(task):
            return task
    return None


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
    # Waiting tasks are parked outside both WIP and the active rotation/sidebar.
    active_tasks = [task for task in tasks if task["status"] not in {"todo", "done"} and not is_waiting(task)]
    weights = priority_weights(settings["priorities"])
    active_tasks.sort(key=lambda task: -weights.get(task["pri"], 0))
    return {"tasks": tasks, "active": active_tasks,
            "focus_id": focus_id, "next_id": next_task["id"] if next_task else None,
            "wip": wip_count, "wip_limit": get_wip_limit(md), "wip_tasks": wip_tasks,
            "statuses": parse_statuses(md), "plan_path": os.path.abspath(path),
            "activity_by_day": activity_by_day(md), **settings}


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


def add_task(path: str, title: str, pri: str, ctx: str, mode: str, minutes: str = "") -> dict[str, str]:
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
    if len(ctx) > 1000:
        raise ValueError("Il contesto deve essere entro 1000 caratteri.")
    if pri not in priorities:
        raise ValueError("La priorità deve essere definita in plan.md.")
    if mode not in {"FAST", "LONG"}:
        raise ValueError("La modalità deve essere FAST o LONG.")
    minutes = str(minutes).strip()
    if minutes and minutes != "-" and (not minutes.isdigit() or not 1 <= int(minutes) <= 180):
        raise ValueError("Il micro timer deve essere tra 1 e 180 minuti, oppure vuoto.")

    task_number = max((int(task["id"][1:]) for task in tasks), default=0) + 1
    task = {"id": f"T{task_number}", "pri": pri, "ctx": ctx, "mode": mode,
            "task": title, "status": "todo", "minutes": minutes or "-", "notes": "-"}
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


def update_task_minutes(path: str, task_id: str, minutes: str) -> dict[str, str]:
    md, tasks = load(path)
    task = find_task(tasks, task_id)
    minutes = str(minutes).strip()
    if minutes and minutes != "-" and (not minutes.isdigit() or not 1 <= int(minutes) <= 180):
        raise ValueError("Il micro timer deve essere tra 1 e 180 minuti, oppure vuoto.")
    task["minutes"] = minutes or "-"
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
