#!/usr/bin/env python3
"""Fast task scheduler for plan.md (R/D-style session planning).

Usage:
  python3 plan.py next          # print next task, mark it in_progress, update Current
  python3 plan.py where         # print where you left off (from Current only)
  python3 plan.py take T1       # mark task as in_progress/focus
  python3 plan.py done T3       # mark task done and advance
  python3 plan.py waiting T1 "waiting for agent X"  # mark waiting_ai
  python3 plan.py status        # compact status
"""
from __future__ import annotations
import re, sys, os, datetime

# Default: plan.md in current working directory (so it works from any repo).
# Override with PLAN_FILE=/path/to/plan.md
PLAN = os.environ.get("PLAN_FILE") or os.path.join(os.getcwd(), "plan.md")

STATUS_ORDER = {"ready_to_check": 0, "blocked": 1, "todo": 2, "waiting_ai": 3, "in_progress": 4, "done": 5}
ACTIVE = {"in_progress", "waiting_ai", "ready_to_check", "blocked"}


def read():
    if not os.path.exists(PLAN):
        raise SystemExit(f"plan non trovato: {PLAN}\nSuggerimento: crea plan.md nella cartella corrente o usa PLAN_FILE=/path/plan.md")
    with open(PLAN, encoding="utf-8") as f:
        return f.read()


def write(s):
    with open(PLAN, "w", encoding="utf-8") as f:
        f.write(s)


def parse_tasks(md):
    tasks = []
    for line in md.splitlines():
        if not line.startswith("|") or line.startswith("| ID ") or line.startswith("|---"):
            continue
        parts = [p.strip() for p in line.strip().strip("|").split("|")]
        if len(parts) < 8:
            continue
        tid, pri, ctx, mode, task, status, wait, notes = parts[:8]
        if not re.match(r"^T\d+$", tid):
            continue
        tasks.append({
            "id": tid, "pri": pri, "ctx": ctx, "mode": mode, "task": task,
            "status": status, "wait": wait, "notes": notes,
        })
    return tasks


def task_line(t):
    return f"| {t['id']} | {t['pri']} | {t['ctx']} | {t['mode']} | {t['task']} | {t['status']} | {t['wait']} | {t['notes']} |"


def replace_task(md, t):
    # replace the row for this task id
    pattern = re.compile(r"^\| " + re.escape(t["id"]) + r" \|.*$", re.MULTILINE)
    m = pattern.search(md)
    if not m:
        raise SystemExit(f"task {t['id']} not found in table")
    return md[:m.start()] + task_line(t) + md[m.end():]


def get_current(md):
    cur = {}
    m = re.search(r"^## Current \(.*?\)\n((?:- .*\n)*)", md, re.MULTILINE)
    if not m:
        # try simpler
        m = re.search(r"^## Current.*\n((?:- .*\n)*)", md, re.MULTILINE)
    block = m.group(1) if m else ""
    for line in block.splitlines():
        mm = re.match(r"- (\w[\w ]*?):\s*(.*)", line)
        if mm:
            cur[mm.group(1).strip().lower()] = mm.group(2).strip()
    # also parse focus id
    focus = cur.get("focus", "")
    mm = re.match(r"(T\d+)", focus)
    cur["focus_id"] = mm.group(1) if mm else None
    return cur


def set_current(md, focus_t, next_t, wip_count, wip_limit, note_ids):
    now = datetime.datetime.now().strftime("%H:%M")
    focus_s = f"{focus_t['id']} ({focus_t['task']})" if focus_t else "-"
    next_s = f"{next_t['id']} ({next_t['task']})" if next_t else "-"
    block = (
        "## Current (fast path — read this, not the log)\n"
        f"- Focus: {focus_s}\n"
        f"- Next: {next_s}\n"
        f"- WIP: {wip_count}/{wip_limit} ({note_ids})\n"
        f"- Last update: {now}\n"
    )
    pattern = re.compile(r"^## Current \(.*?\)\n(?:- .*\n)*", re.MULTILINE)
    if not pattern.search(md):
        pattern = re.compile(r"^## Current.*\n(?:- .*\n)*", re.MULTILINE)
    if pattern.search(md):
        return pattern.sub(block, md)
    # insert before ## Tasks
    return md.replace("## Tasks", block + "\n## Tasks", 1)


def wip_info(tasks):
    active = [t for t in tasks if t["status"] in ACTIVE]
    return len(active), ", ".join(f"{t['id']} {t['status']}" for t in active) or "none"


def get_wip_limit(md):
    m = re.search(r"- WIP limit:\s*(\d+)", md)
    return int(m.group(1)) if m else 3


def pick_next(tasks, current_id=None):
    # rotation candidates: not done. prefer ready_to_check > blocked > todo > in_progress
    candidates = [t for t in tasks if t["status"] != "done"]
    if not candidates:
        return None
    # if there's a todo/ready/blocked, prefer those over in_progress (except current)
    def score(t):
        s = STATUS_ORDER.get(t["status"], 9)
        # deprioritize current
        if t["id"] == current_id:
            s += 10
        # priority P1 < P2
        p = 0
        mm = re.match(r"P(\d+)", t.get("pri", "P9"))
        if mm:
            p = int(mm.group(1))
        return (s, p)
    candidates.sort(key=score)
    return candidates[0]


def pick_after(tasks, focus_id):
    # next after focus: prefer other non-done task, round-robin by list order
    others = [t for t in tasks if t["status"] != "done" and t["id"] != focus_id]
    if not others:
        t = next((x for x in tasks if x["id"] == focus_id), None)
        return t
    # prefer ready_to_check/blocked/todo then other in_progress
    def score(t):
        s = STATUS_ORDER.get(t["status"], 9)
        p = int(re.match(r"P(\d+)", t.get("pri","P9")).group(1)) if re.match(r"P(\d+)", t.get("pri","P9")) else 9
        return (s, p)
    others.sort(key=score)
    return others[0]


def fmt_next(t):
    if not t:
        return "Nessun task rimasto."
    nxt = t['wait']
    if nxt.lower().startswith('next:'):
        nxt = nxt[5:].strip()
    return f"{t['id']} — {t['task']} ({t['pri']}, {t['mode']}, {t['ctx']}) | Next: {nxt}"


def cmd_where(md, tasks):
    cur = get_current(md)
    focus_id = cur.get("focus_id")
    focus = next((t for t in tasks if t["id"] == focus_id), None)
    n = pick_after(tasks, focus_id) if focus_id else pick_next(tasks)
    wip, note = wip_info(tasks)
    limit = get_wip_limit(md)
    print(f"Dove eri: {fmt_next(focus) if focus else '(nessun focus)'}")
    print(f"Prossimo:  {fmt_next(n)}")
    print(f"WIP: {wip}/{limit} ({note})")


def cmd_next(md, tasks):
    cur = get_current(md)
    focus_id = cur.get("focus_id")
    # mark current focus as in_progress (implicit "next means I'm on it/moving")
    if focus_id:
        for t in tasks:
            if t["id"] == focus_id and t["status"] == "todo":
                t["status"] = "in_progress"
                if t["wait"].startswith("Next: "):
                    pass
                md = replace_task(md, t)
    # pick next
    n = pick_after(tasks, focus_id)
    if not n:
        print("Nessun task rimasto.")
        return
    # mark next as in_progress (implicit)
    if n["status"] == "todo":
        n["status"] = "in_progress"
        md = replace_task(md, n)
    # compute next-after
    n2 = pick_after(tasks, n["id"])
    wip, note = wip_info(tasks)
    limit = get_wip_limit(md)
    md = set_current(md, n, n2, wip, limit, note)
    write(md)
    print(fmt_next(n))


def cmd_take(md, tasks, tid):
    t = next((x for x in tasks if x["id"].lower() == tid.lower()), None)
    if not t:
        raise SystemExit(f"task {tid} non trovato")
    t["status"] = "in_progress"
    md = replace_task(md, t)
    n2 = pick_after(tasks, t["id"])
    wip, note = wip_info(tasks)
    limit = get_wip_limit(md)
    md = set_current(md, t, n2, wip, limit, note)
    write(md)
    print(fmt_next(t))


def cmd_done(md, tasks, tid):
    t = next((x for x in tasks if x["id"].lower() == tid.lower()), None)
    if not t:
        raise SystemExit(f"task {tid} non trovato")
    t["status"] = "done"
    t["wait"] = "-"
    md = replace_task(md, t)
    # advance to next
    n = pick_next(tasks, current_id=t["id"])
    if n and n["status"] == "todo":
        n["status"] = "in_progress"
        md = replace_task(md, n)
    n2 = pick_after(tasks, n["id"]) if n else None
    wip, note = wip_info(tasks)
    limit = get_wip_limit(md)
    md = set_current(md, n, n2, wip, limit, note)
    write(md)
    print(f"Chiuso {tid}.")
    print(f"Next: {fmt_next(n)}")


def cmd_waiting(md, tasks, tid, reason):
    t = next((x for x in tasks if x["id"].lower() == tid.lower()), None)
    if not t:
        raise SystemExit(f"task {tid} non trovato")
    t["status"] = "waiting_ai"
    if reason:
        t["wait"] = f"Waiting: {reason}"
    md = replace_task(md, t)
    n = pick_next(tasks, current_id=t["id"])
    if n and n["status"] == "todo":
        n["status"] = "in_progress"
        md = replace_task(md, n)
    n2 = pick_after(tasks, n["id"]) if n else None
    wip, note = wip_info(tasks)
    limit = get_wip_limit(md)
    md = set_current(md, n, n2, wip, limit, note)
    write(md)
    print(f"{tid} -> waiting_ai.")
    print(f"Next: {fmt_next(n)}")


def main():
    args = sys.argv[1:] or ["next"]
    cmd = args[0].lower()
    md = read()
    tasks = parse_tasks(md)
    if cmd in ("next", "n"):
        cmd_next(md, tasks)
    elif cmd in ("where", "dove", "status", "s"):
        cmd_where(md, tasks)
    elif cmd == "take" and len(args) >= 2:
        cmd_take(md, tasks, args[1])
    elif cmd == "done" and len(args) >= 2:
        cmd_done(md, tasks, args[1])
    elif cmd in ("waiting", "wait") and len(args) >= 2:
        cmd_waiting(md, tasks, args[1], " ".join(args[2:]))
    else:
        print(__doc__)
        sys.exit(1)

if __name__ == "__main__":
    main()
