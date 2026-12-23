from __future__ import annotations

import argparse
import json
import threading
import uuid
from pathlib import Path
from typing import Any

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from puzzle.solver import GOALS, MAX_STEPS, solve, validate_board

STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
JOBS: dict[str, "SolveJob"] = {}
JOBS_LOCK = threading.Lock()

app = FastAPI(title="Rompecabezas 15")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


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


@app.get("/", include_in_schema=False)
def home() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/solve/{job_id}")
def get_solve(job_id: str) -> dict[str, Any]:
    with JOBS_LOCK:
        job = JOBS.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="No se encontró esta búsqueda.")
    return job.snapshot()


@app.post("/api/solve", status_code=202)
async def start_solve(request: Request) -> dict[str, str]:
    try:
        content_length = int(request.headers.get("content-length", "0"))
        if not 0 < content_length <= 4096:
            raise ValueError("La solicitud debe contener un JSON de hasta 4 KB.")
        payload = json.loads(await request.body())
        if not isinstance(payload, dict):
            raise ValueError("El cuerpo debe ser un objeto JSON.")
        board = validate_board(payload.get("board"))
        goal_name = payload.get("goal", "horizontal")
        if not isinstance(goal_name, str) or goal_name not in GOALS:
            raise ValueError("La configuración objetivo no es válida.")
        max_steps = payload.get("max_steps", 50)
        if type(max_steps) is not int or not 0 <= max_steps <= MAX_STEPS:
            raise ValueError(f"El límite debe ser un entero entre 0 y {MAX_STEPS}.")
    except (ValueError, UnicodeDecodeError) as error:
        raise HTTPException(status_code=400, detail=str(error)) from error

    job_id = str(uuid.uuid4())
    job = SolveJob(board, max_steps)
    with JOBS_LOCK:
        JOBS[job_id] = job

    def run_search() -> None:
        job.update(solve(board, max_steps, GOALS[goal_name], job.update))

    threading.Thread(target=run_search, daemon=True).start()
    return {"job_id": job_id}


def main() -> None:
    parser = argparse.ArgumentParser(description="Servidor local del rompecabezas 15.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    uvicorn.run(app, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
