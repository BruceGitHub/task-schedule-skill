#!/usr/bin/env python3
"""CLI for the shared task-plan operations in plan_core.py.

Usage:
  python3 plan.py next
  python3 plan.py where
  python3 plan.py active
  python3 plan.py take T1
  python3 plan.py done T1
  python3 plan.py waiting T1 "waiting for agent X"
"""
from __future__ import annotations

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
            following = core.wait_for(PLAN, args[1], " ".join(args[2:]))
            print(f"{args[1]} -> waiting_ai.")
            print(f"Next: {core.format_task(following)}")
        else:
            print(__doc__)
            raise SystemExit(1)
    except (FileNotFoundError, ValueError) as error:
        print(error, file=sys.stderr)
        raise SystemExit(1) from error


if __name__ == "__main__":
    main()
