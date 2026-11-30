"""Thin local server for the SolidCraft Small viewer (milestone M1).

Python standard library only. Serves the vendored three.js viewer
from app/static/, project outputs from app/projects/, and a small
JSON API that wraps the existing repo CLI:

  GET  /                  -> app/static/index.html
  GET  /static/...        -> files under app/static/
  GET  /projects/<name>/... -> files under app/projects/
  GET  /api/styles        -> the 6 valid palette styles and mood words
  GET  /api/projects      -> projects in app/projects/ with versions
  POST /api/plan          -> prompt to InteriorSpec, with a readback
  POST /api/build         -> queue a build-interior job (one at a time)
  GET  /api/jobs/<id>     -> build job status
  POST /api/spec/edit     -> style swap or furniture add/remove on a spec

Units are millimetres. No randomness: job ids are sequential
(job-1, job-2, ...) per server run. A failed build never deletes or
overwrites a previous version: each build writes into its own new
version directory (v1, v2, ...) and earlier versions are untouched.
"""
from __future__ import annotations

import json
import logging
import mimetypes
import queue
import re
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

from .interior import InteriorSpec, default_furniture, plan_interior_from_prompt
from .palette import MOOD_TO_STYLE, get_palette, valid_styles

logger = logging.getLogger("solidcraft.serve")

REPO_ROOT = Path(__file__).resolve().parents[2]
APP_DIR = REPO_ROOT / "app"
STATIC_DIR = APP_DIR / "static"
PROJECTS_DIR = APP_DIR / "projects"
BUILD_TIMEOUT_S = 900
MAX_BODY_BYTES = 10 * 1024 * 1024

_PROJECT_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]*$")


def _safe_project_name(name: object) -> str:
    if not isinstance(name, str) or not _PROJECT_NAME_RE.match(name):
        raise ValueError(
            f"invalid project name {name!r}: use letters, digits, '-' or '_'"
        )
    return name


def _next_version(project_dir: Path) -> str:
    taken = set()
    if project_dir.is_dir():
        for child in project_dir.iterdir():
            if child.is_dir() and re.fullmatch(r"v\d+", child.name):
                taken.add(int(child.name[1:]))
    n = 1
    while n in taken:
        n += 1
    return f"v{n}"


def _report_summary(report: dict) -> dict:
    verify = report.get("verify") or {}
    measured = report.get("measured") or {}
    return {
        "passed": report.get("passed"),
        "total_volume_mm3": verify.get("total_volume_mm3"),
        "bodies": verify.get("bodies_measured", len(measured)),
        "bodies_expected": verify.get("bodies_expected"),
    }


def _spec_file_data(spec: InteriorSpec) -> dict:
    """The spec as saved to spec.json in a version folder.

    Canonical CLI shape: model_dump() only, the same shape
    history.save_run writes for a CLI run folder. InteriorSpec.to_dict()
    adds a derived "palette" field (the resolved palette), which is a
    display convenience for API responses, not part of the spec, so it
    must never be saved to a file: a saved spec must round-trip
    through InteriorSpec(**data) and match the CLI file byte for byte
    in shape.
    """
    return spec.model_dump()


class JobStore:
    """One build at a time: a queue plus a single worker thread."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._jobs: dict[str, dict] = {}
        self._queue: queue.Queue[str] = queue.Queue()
        self._counter = 0
        self._worker = threading.Thread(
            target=self._run_worker, name="build-worker", daemon=True
        )
        self._worker.start()

    def create(self, project: str, spec: dict) -> dict:
        with self._lock:
            self._counter += 1
            job_id = f"job-{self._counter}"
            job = {
                "id": job_id,
                "status": "queued",
                "project": project,
                "version": None,
                "error": None,
                "report": None,
                "_spec": spec,
            }
            self._jobs[job_id] = job
        self._queue.put(job_id)
        logger.info("job %s queued for project %s", job_id, project)
        return job

    def get(self, job_id: str) -> dict | None:
        with self._lock:
            job = self._jobs.get(job_id)
            return dict(job) if job is not None else None

    def _set(self, job_id: str, **fields) -> None:
        with self._lock:
            self._jobs[job_id].update(fields)

    def _run_worker(self) -> None:
        while True:
            job_id = self._queue.get()
            try:
                self._run_job(job_id)
            except Exception as exc:  # worker must never die on one job
                logger.exception("job %s worker error: %s", job_id, exc)
                self._set(job_id, status="failed", error=str(exc))
            finally:
                self._queue.task_done()

    def _run_job(self, job_id: str) -> None:
        job = self.get(job_id)
        assert job is not None
        project = job["project"]
        project_dir = PROJECTS_DIR / project
        # Validate before creating any version directory, so a bad
        # spec fails cleanly and never touches a previous version.
        spec_data = self._spec_for(job_id)
        try:
            spec = InteriorSpec(**spec_data)
        except (ValueError, TypeError) as exc:
            self._set(job_id, status="failed", error=str(exc))
            logger.info("job %s failed validation: %s", job_id, exc)
            return
        version = _next_version(project_dir)
        version_dir = project_dir / version
        version_dir.mkdir(parents=True, exist_ok=True)
        self._set(job_id, status="running", version=version)
        spec_path = version_dir / "spec.json"
        spec_path.write_text(
            json.dumps(_spec_file_data(spec), indent=2), encoding="utf-8"
        )
        cmd = [
            sys.executable, "-m", "solidcraft_text_to_cad",
            "build-interior", str(spec_path),
            "--export-dir", str(version_dir),
        ]
        logger.info("job %s running: %s", job_id, " ".join(cmd))
        try:
            proc = subprocess.run(
                cmd, cwd=str(REPO_ROOT), capture_output=True, text=True,
                timeout=BUILD_TIMEOUT_S,
            )
        except subprocess.TimeoutExpired:
            self._set(
                job_id, status="failed",
                error=f"build timed out after {BUILD_TIMEOUT_S} s",
            )
            return
        stdout_tail = proc.stdout[-4000:] if proc.stdout else ""
        stderr_tail = proc.stderr[-4000:] if proc.stderr else ""
        report = None
        report_path = version_dir / "report.json"
        if report_path.is_file():
            try:
                report = _report_summary(
                    json.loads(report_path.read_text(encoding="utf-8"))
                )
            except (ValueError, KeyError) as exc:
                logger.warning("job %s: report.json unreadable: %s", job_id, exc)
        if proc.returncode == 0:
            self._set(job_id, status="done", report=report)
            logger.info("job %s done (%s)", job_id, version)
        else:
            detail = stderr_tail.strip() or stdout_tail.strip()
            self._set(
                job_id, status="failed",
                error=f"build-interior exited {proc.returncode}: {detail[-1000:]}",
                report=report,
            )
            logger.info("job %s failed: exit %s", job_id, proc.returncode)

    def _spec_for(self, job_id: str) -> dict:
        with self._lock:
            return dict(self._jobs[job_id]["_spec"])

    def create_with_spec(self, project: str, spec: dict) -> dict:
        return self.create(project, spec)

    def public(self, job: dict) -> dict:
        out = {k: v for k, v in job.items() if not k.startswith("_")}
        if out.get("error") is None:
            out.pop("error", None)
        if out.get("report") is None:
            out.pop("report", None)
        if out.get("version") is None:
            out.pop("version", None)
        return out


def _readback(spec: InteriorSpec) -> dict:
    room = spec.room
    return {
        "rooms": [{
            "name": room.name,
            "length_mm": room.length,
            "width_mm": room.width,
            "wall_height_mm": room.wall_height,
            "wall_thickness_mm": room.wall_thickness,
            "slab_thickness_mm": room.slab_thickness,
            "openings": [
                {
                    "wall": op.wall,
                    "kind": op.kind,
                    "width_mm": op.width,
                    "height_mm": op.height,
                    "offset_mm": op.offset,
                    "sill_mm": op.sill,
                }
                for op in room.openings
            ],
        }],
        "style": spec.palette_style,
        "assumptions": list(spec.assumptions),
        "missing": list(spec.missing),
        "unsupported": list(spec.unsupported),
    }


def _edit_spec(body: dict) -> dict:
    """Style swap and/or furniture add/remove on a spec dict.

    Returns the new spec as a dict. Raises ValueError on any problem.
    Never runs SolidCraft.
    """
    if not isinstance(body.get("spec"), dict):
        raise ValueError("POST /api/spec/edit needs a 'spec' object")
    spec = InteriorSpec(**body["spec"])
    data = spec.model_dump()
    if body.get("style") is not None:
        style = body["style"]
        if not isinstance(style, str):
            raise ValueError("style must be a string")
        get_palette(style)  # raises ValueError on an unknown style
        data["style"] = style
        data["palette_override"] = None
    add = body.get("add_furniture") or []
    remove = body.get("remove_furniture") or []
    if not isinstance(add, list) or not isinstance(remove, list):
        raise ValueError("add_furniture and remove_furniture must be lists")
    if any(not isinstance(n, str) for n in remove):
        raise ValueError("remove_furniture entries must be piece names")
    if any(not isinstance(t, str) for t in add):
        raise ValueError("add_furniture entries must be furniture types")
    if "floor_finish" in remove:
        raise ValueError(
            "refusing to remove 'floor_finish': the floor finish stays"
        )
    furniture = list(data["furniture"])
    names = {p["name"] for p in furniture}
    for name in remove:
        if name not in names:
            raise ValueError(f"no furniture piece named {name!r} in this spec")
    furniture = [p for p in furniture if p["name"] not in set(remove)]
    if add:
        defaults = default_furniture(spec.room)
        have_names = {p["name"] for p in furniture}
        default_types = {p.type for p in defaults}
        for ftype in add:
            if ftype not in default_types:
                raise ValueError(
                    f"unknown furniture type {ftype!r}: valid types are "
                    + ", ".join(sorted(default_types))
                )
            # Add every default piece of this type not already present
            # (a no-op when all of them are already in the spec).
            for piece in defaults:
                if piece.type == ftype and piece.name not in have_names:
                    furniture.append(piece.model_dump())
                    have_names.add(piece.name)
    data["furniture"] = furniture
    return InteriorSpec(**data).to_dict()


class Handler(BaseHTTPRequestHandler):
    jobs = JobStore()
    protocol_version = "HTTP/1.1"

    # -- plumbing ------------------------------------------------------
    def log_message(self, fmt: str, *args) -> None:
        logger.info("%s - %s", self.address_string(), fmt % args)

    def _send_json(self, status: int, payload: dict) -> None:
        raw = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _send_error_json(self, status: int, message: str) -> None:
        self._send_json(status, {"error": message})

    def _read_json_body(self) -> dict:
        length = int(self.headers.get("Content-Length") or 0)
        if length > MAX_BODY_BYTES:
            raise ValueError("request body too large")
        raw = self.rfile.read(length) if length else b""
        if not raw:
            return {}
        try:
            data = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError) as exc:
            raise ValueError(f"invalid JSON body: {exc}") from exc
        if not isinstance(data, dict):
            raise ValueError("JSON body must be an object")
        return data

    def _serve_file(self, base: Path, rel: str) -> None:
        path = (base / unquote(rel)).resolve()
        if base.resolve() not in path.parents and path != base.resolve():
            self._send_error_json(403, "forbidden path")
            return
        if not path.is_file():
            self._send_error_json(404, "not found")
            return
        ctype, _ = mimetypes.guess_type(str(path))
        raw = path.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", ctype or "application/octet-stream")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    # -- routes --------------------------------------------------------
    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        path = parsed.path
        try:
            if path == "/":
                self._serve_file(STATIC_DIR, "index.html")
            elif path.startswith("/static/"):
                self._serve_file(STATIC_DIR, path[len("/static/"):])
            elif path.startswith("/projects/"):
                self._serve_file(PROJECTS_DIR, path[len("/projects/"):])
            elif path == "/api/styles":
                self._send_json(200, {
                    "styles": valid_styles(),
                    "moods": sorted(MOOD_TO_STYLE),
                })
            elif path == "/api/projects":
                self._send_json(200, {"projects": _list_projects()})
            elif path.startswith("/api/jobs/"):
                job_id = path[len("/api/jobs/"):]
                job = self.jobs.get(job_id)
                if job is None:
                    self._send_error_json(404, f"unknown job {job_id!r}")
                else:
                    self._send_json(200, self.jobs.public(job))
            else:
                self._send_error_json(404, "not found")
        except BrokenPipeError:
            pass
        except Exception as exc:  # noqa: BLE001
            logger.exception("GET %s failed: %s", path, exc)
            self._send_error_json(500, str(exc))

    def do_POST(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        path = parsed.path
        try:
            body = self._read_json_body()
        except ValueError as exc:
            self._send_error_json(400, str(exc))
            return
        try:
            if path == "/api/plan":
                self._handle_plan(body)
            elif path == "/api/build":
                self._handle_build(body)
            elif path == "/api/spec/edit":
                self._handle_spec_edit(body)
            else:
                self._send_error_json(404, "not found")
        except BrokenPipeError:
            pass
        except Exception as exc:  # noqa: BLE001
            logger.exception("POST %s failed: %s", path, exc)
            self._send_error_json(500, str(exc))

    def _handle_plan(self, body: dict) -> None:
        prompt = body.get("prompt")
        if not isinstance(prompt, str) or not prompt.strip():
            self._send_error_json(400, "POST /api/plan needs a non-empty 'prompt'")
            return
        style = body.get("style")
        mood = body.get("mood")
        if style is not None and not isinstance(style, str):
            self._send_error_json(400, "'style' must be a string")
            return
        if mood is not None and not isinstance(mood, str):
            self._send_error_json(400, "'mood' must be a string")
            return
        try:
            spec = plan_interior_from_prompt(
                prompt, style=style, mood=mood
            )
        except ValueError as exc:
            self._send_error_json(400, str(exc))
            return
        self._send_json(200, {"spec": spec.to_dict(), "readback": _readback(spec)})

    def _handle_build(self, body: dict) -> None:
        try:
            project = _safe_project_name(body.get("project"))
        except ValueError as exc:
            self._send_error_json(400, str(exc))
            return
        if not isinstance(body.get("spec"), dict):
            self._send_error_json(400, "POST /api/build needs a 'spec' object")
            return
        job = self.jobs.create_with_spec(project, body["spec"])
        self._send_json(202, self.jobs.public(job))

    def _handle_spec_edit(self, body: dict) -> None:
        try:
            new_spec = _edit_spec(body)
        except (ValueError, TypeError) as exc:
            self._send_error_json(400, str(exc))
            return
        self._send_json(200, {"spec": new_spec})


def _list_projects() -> list[dict]:
    projects = []
    if PROJECTS_DIR.is_dir():
        for child in sorted(PROJECTS_DIR.iterdir()):
            if not child.is_dir():
                continue
            versions = sorted(
                (v.name for v in child.iterdir()
                 if v.is_dir() and re.fullmatch(r"v\d+", v.name)),
                key=lambda v: int(v[1:]),
            )
            projects.append({"name": child.name, "versions": versions})
    return projects


def create_server(host: str = "127.0.0.1", port: int = 8123) -> ThreadingHTTPServer:
    PROJECTS_DIR.mkdir(parents=True, exist_ok=True)
    STATIC_DIR.mkdir(parents=True, exist_ok=True)
    return ThreadingHTTPServer((host, port), Handler)


def run(host: str = "127.0.0.1", port: int = 8123) -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    server = create_server(host, port)
    actual_port = server.server_address[1]
    print(f"SolidCraft Small viewer at http://{host}:{actual_port}")
    print(f"Serving static files from {STATIC_DIR}")
    print(f"Projects in {PROJECTS_DIR}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    run()
