#!/usr/bin/env python3
"""CLI for the shared task-plan operations in plan_core.py.

Usage:
  python3 plan.py next
  python3 plan.py where
  python3 plan.py active
  python3 plan.py take T1
  python3 plan.py done T1
  python3 plan.py waiting T1
  python3 plan.py update-messages < messages.json
  python3 plan.py add-task < task.json
  python3 plan.py edit-task < changes.json
  python3 plan.py set-config < setting.json
  python3 plan.py set-wip-limit 4
  python3 plan.py create-plan new-plan.md
"""
from __future__ import annotations

import json
import os
import sys

import plan_core as core

PLAN = os.environ.get("PLAN_FILE") or os.path.join(os.getcwd(), "plan.md")


def cmd_where() -> None:
    state = core.state(PLAN)
    tasks = state["tasks"]
    focus = next((task for task in tasks if task["id"] == state["focus_id"]), None)
    next_task = next((task for task in tasks if task["id"] == state["next_id"]), None)
    print(f"Dove eri: {core.format_task(focus) if focus else '(nessun focus)'}")
    print(f"Prossimo:  {core.format_task(next_task)}")
    print(f"WIP: {state['wip']}/{state['wip_limit']} ({state['wip_tasks']})")


def main() -> None:
    args = sys.argv[1:] or ["next"]
    command = args[0].lower()
    try:
        if command in ("next", "n"):
            selected = core.advance(PLAN)
            print(core.format_task(selected))
        elif command in ("where", "dove", "status", "s"):
            cmd_where()
        elif command == "active":
            active = core.state(PLAN)["active"]
            if not active:
                print("Nessun task attivo.")
            else:
                for task in active:
                    print(core.format_task(task))
        elif command == "take" and len(args) >= 2:
            print(core.format_task(core.take(PLAN, args[1])))
        elif command == "done" and len(args) >= 2:
            following = core.complete(PLAN, args[1])
            print(f"Chiuso {args[1]}.")
            print(f"Next: {core.format_task(following)}")
        elif command in ("waiting", "wait") and len(args) >= 2:
            following = core.wait_for(PLAN, args[1])
            print(f"{args[1]} -> waiting_ai.")
            print(f"Next: {core.format_task(following)}")
        elif command == "update-messages":
            pools = json.load(sys.stdin)
            if not isinstance(pools, dict):
                raise ValueError("Fornisci un oggetto JSON con generated e fallback.")
            generated = pools.get("generated")
            fallback = pools.get("fallback")
            if (not isinstance(generated, list) or not isinstance(fallback, list)
                    or any(not isinstance(message, str) for message in [*generated, *fallback])):
                raise ValueError("generated e fallback devono essere array JSON di stringhe.")
            count = core.update_break_messages(PLAN, generated, fallback)
            print(f"Aggiornati {count} messaggi in plan.md.")
        elif command == "add-task":
            data = json.load(sys.stdin)
            if not isinstance(data, dict):
                raise ValueError("Fornisci i dati del task come oggetto JSON.")
            task = core.add_task(
                PLAN, str(data.get("task", "")), str(data.get("priority", "P2")),
                str(data.get("context", "")), str(data.get("mode", "FAST")), str(data.get("minutes", "")),
            )
            note = data.get("note")
            if note:
                core.update_note(PLAN, task["id"], str(note))
            print(core.format_task(task))
        elif command == "edit-task":
            data = json.load(sys.stdin)
            if not isinstance(data, dict) or not data.get("id"):
                raise ValueError("Fornisci l'ID del task e i campi da modificare come JSON.")
            task_id = str(data["id"])
            changed = False
            for field, update in (("title", core.update_title), ("note", core.update_note),
                                  ("status", core.update_status), ("priority", core.update_priority)):
                if field in data:
                    update(PLAN, task_id, str(data[field]))
                    changed = True
            if "minutes" in data:
                core.update_task_minutes(PLAN, task_id, str(data["minutes"]))
                changed = True
            if not changed:
                raise ValueError("Specifica almeno uno tra title, note, status, priority o minutes.")
            print(core.format_task(core.find_task(core.load(PLAN)[1], task_id)))
        elif command == "set-config":
            data = json.load(sys.stdin)
            if not isinstance(data, dict) or not data.get("key") or "value" not in data:
                raise ValueError("Fornisci key e value come oggetto JSON.")
            value = core.update_config_setting(PLAN, str(data["key"]), str(data["value"]))
            print(f"{data['key']}: {value}")
        elif command == "set-wip-limit" and len(args) >= 2:
            print(f"WIP limit: {core.update_wip_limit(PLAN, int(args[1]))}")
        elif command == "create-plan" and len(args) >= 2:
            print(core.create_plan(PLAN, args[1]))
        else:
            print(__doc__)
            raise SystemExit(1)
    except (FileNotFoundError, ValueError) as error:
        print(error, file=sys.stderr)
        raise SystemExit(1) from error


if __name__ == "__main__":
    main()
