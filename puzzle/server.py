from __future__ import annotations

import argparse
import json
import mimetypes
import re
import threading
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from puzzle.solver import GOAL, MAX_STEPS, solve, validate_board

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
JOBS: dict[str, "SolveJob"] = {}
JOBS_LOCK = threading.Lock()


class SolveJob:
    def __init__(self, board: tuple[int, ...], max_steps: int):
        self.board = board
        self.max_steps = max_steps
        self.data: dict[str, Any] = {
            "status": "running",
            "path": [],
            "steps": 0,
            "expanded": 0,
            "frontier": 0,
            "depth": 0,
            "bound": 0,
            "nodes": [],
            "max_steps": max_steps,
        }
        self.lock = threading.Lock()

    def update(self, result: dict) -> None:
        with self.lock:
            self.data = result

    def snapshot(self) -> dict:
        with self.lock:
            return dict(self.data)


class PuzzleHandler(BaseHTTPRequestHandler):
    server_version = "PuzzleServer/1.0"

    def _send_json(self, status: int, data: dict) -> None:
        body = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        path = self.path.split("?", 1)[0]
        match = re.fullmatch(r"/api/solve/([a-f0-9-]{36})", path)
        if match:
            with JOBS_LOCK:
                job = JOBS.get(match.group(1))
            if job is None:
                self._send_json(404, {"error": "No se encontró esta búsqueda."})
            else:
                self._send_json(200, job.snapshot())
            return

        assets = {
            "/": "index.html",
            "/static/app.js": "app.js",
            "/static/styles.css": "styles.css",
        }
        filename = assets.get(path)
        if filename is None:
            self.send_error(404)
            return
        body = (STATIC_DIR / filename).read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", mimetypes.guess_type(filename)[0] + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self) -> None:
        if self.path != "/api/solve":
            self._send_json(404, {"error": "Ruta no encontrada."})
            return
        try:
            content_length = int(self.headers.get("Content-Length", "0"))
            if not 0 < content_length <= 4096:
                raise ValueError("La solicitud debe contener un JSON de hasta 4 KB.")
            payload = json.loads(self.rfile.read(content_length))
            if not isinstance(payload, dict):
                raise ValueError("El cuerpo debe ser un objeto JSON.")
            board = validate_board(payload.get("board"))
            max_steps = payload.get("max_steps", 50)
            if type(max_steps) is not int or not 0 <= max_steps <= MAX_STEPS:
                raise ValueError(f"El límite debe ser un entero entre 0 y {MAX_STEPS}.")
        except (ValueError, UnicodeDecodeError) as error:
            self._send_json(400, {"error": str(error)})
            return

        job_id = str(uuid.uuid4())
        job = SolveJob(board, max_steps)
        with JOBS_LOCK:
            JOBS[job_id] = job

        def run_search() -> None:
            job.update(solve(board, max_steps, GOAL, job.update))

        threading.Thread(target=run_search, daemon=True).start()
        self._send_json(202, {"job_id": job_id})

    def log_message(self, format: str, *args: Any) -> None:
        print(f"{self.address_string()} - {format % args}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Servidor local del rompecabezas 15.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    server = ThreadingHTTPServer((args.host, args.port), PuzzleHandler)
    print(f"Abre http://{args.host}:{args.port} para jugar. Ctrl+C para terminar.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServidor detenido.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
