#!/usr/bin/env python3
"""Local-only HTML interface for the task plan."""
from __future__ import annotations

import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import urlparse

import plan_core as core

ROOT = Path(__file__).resolve().parent
PLAN = os.environ.get("PLAN_FILE") or os.path.join(os.getcwd(), "plan.md")
HOST = "127.0.0.1"
PORT = int(os.environ.get("TASK_SCHEDULE_PORT", "8765"))


def choose_plan_file(current_path: str) -> str | None:
    try:
        import tkinter as tk
        from tkinter import filedialog
    except ImportError as error:
        raise ValueError("Tkinter non è disponibile per aprire il selettore file nativo.") from error

    root = None
    try:
        root = tk.Tk()
        root.withdraw()
        try:
            root.attributes("-topmost", True)
        except tk.TclError:
            pass
        selected = filedialog.askopenfilename(
            parent=root,
            title="Apri piano di lavoro",
            initialdir=os.path.dirname(os.path.abspath(current_path)),
            filetypes=(("Piani Markdown", "*.md"), ("Tutti i file", "*")),
        )
    except tk.TclError as error:
        raise ValueError(f"Selettore file non disponibile: {error}") from error
    finally:
        if root is not None:
            root.destroy()
    if not selected:
        return None
    if Path(selected).suffix.lower() != ".md":
        raise ValueError("Seleziona un file Markdown (.md).")
    core.read_plan(selected)
    return os.path.abspath(selected)


class Handler(BaseHTTPRequestHandler):
    server_version = "TaskScheduleUI/1.0"

    def log_message(self, fmt: str, *args: object) -> None:
        print(f"[ui] {self.address_string()} {fmt % args}")

    def _json(self, data: dict, status: int = 200) -> None:
        payload = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)

    def _local_request(self) -> bool:
        host = self.headers.get("Host", "").split(":", 1)[0].strip("[]").lower()
        if host not in {"127.0.0.1", "localhost"}:
            return False
        origin = self.headers.get("Origin")
        if origin and urlparse(origin).netloc != self.headers.get("Host"):
            return False
        return True

    def do_GET(self) -> None:
        if not self._local_request():
            self._json({"error": "Richiesta consentita solo dall'interfaccia locale."}, 403)
            return
        path = urlparse(self.path).path
        if path == "/api/state":
            try:
                self._json(core.state(PLAN))
            except (FileNotFoundError, ValueError) as error:
                self._json({"error": str(error)}, 400)
            return
        if path == "/favicon.svg":
            icon = (ROOT / "favicon.svg").read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "image/svg+xml; charset=utf-8")
            self.send_header("Content-Length", str(len(icon)))
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            self.wfile.write(icon)
            return
        if path != "/":
            self._json({"error": "Pagina non trovata."}, 404)
            return
        page = (ROOT / "ui.html").read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(page)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(page)

    def do_POST(self) -> None:
        global PLAN
        if not self._local_request():
            self._json({"error": "Richiesta consentita solo dall'interfaccia locale."}, 403)
            return
        if urlparse(self.path).path != "/api/action":
            self._json({"error": "Endpoint non trovato."}, 404)
            return
        if self.headers.get_content_type() != "application/json":
            self._json({"error": "Il corpo deve essere JSON."}, 415)
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length < 1 or length > 16_384:
                raise ValueError("Dimensione della richiesta non valida.")
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict):
                raise ValueError("Il corpo JSON deve essere un oggetto.")
            action = data.get("action")
            task_id = str(data.get("id", ""))
            if action == "next":
                core.advance(PLAN)
            elif action == "take":
                core.take(PLAN, task_id)
            elif action == "done":
                core.complete(PLAN, task_id)
            elif action == "waiting":
                core.wait_for(PLAN, task_id)
            elif action == "add":
                core.add_task(
                    PLAN,
                    str(data.get("task", "")),
                    str(data.get("pri", "P2")),
                    str(data.get("ctx", "")),
                    str(data.get("mode", "FAST")),
                    str(data.get("minutes", "")),
                )
            elif action == "minutes":
                core.update_task_minutes(PLAN, task_id, str(data.get("minutes", "")))
            elif action == "note":
                core.update_note(PLAN, task_id, str(data.get("note", "")))
            elif action == "title":
                core.update_title(PLAN, task_id, str(data.get("title", "")))
            elif action == "status":
                core.update_status(PLAN, task_id, str(data.get("status", "")))
            elif action == "priority":
                core.update_priority(PLAN, task_id, str(data.get("priority", "")))
            elif action == "wip_limit":
                core.update_wip_limit(PLAN, data.get("wip_limit"))
            elif action == "reload_config":
                initialized = core.ensure_plan_config(PLAN)
                response = core.state(PLAN)
                response["config_initialized"] = initialized
                self._json(response)
                return
            elif action == "break_message":
                response = core.state(PLAN)
                response["break_message"] = core.next_break_message(PLAN)
                self._json(response)
                return
            elif action == "open_plan":
                selected_plan = choose_plan_file(PLAN)
                if selected_plan:
                    PLAN = selected_plan
            elif action == "create_plan":
                PLAN = core.create_plan(PLAN, str(data.get("filename", "")))
            else:
                raise ValueError("Azione non riconosciuta.")
            self._json(core.state(PLAN))
        except (FileNotFoundError, ValueError, json.JSONDecodeError, OSError) as error:
            self._json({"error": str(error)}, 400)


def main() -> None:
    try:
        if core.ensure_plan_config(PLAN):
            print(f"Configurazione predefinita aggiunta a {os.path.abspath(PLAN)}")
    except (OSError, ValueError) as error:
        print(f"[ui] Configurazione non inizializzata in {os.path.abspath(PLAN)}: {error}")
    server = HTTPServer((HOST, PORT), Handler)
    print(f"UI del piano: http://{HOST}:{PORT}/")
    print(f"Piano: {os.path.abspath(PLAN)}")
    print("Premi Ctrl+C per fermare il server.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServer fermato.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
