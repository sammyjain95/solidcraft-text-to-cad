"""Session history: prompt-derived, collision-proof run folders.

outputs/<slug>-N/ holds prompt.md, spec.json, commands.json, report.json.
Files are exports, not state: the Spec JSON is the state.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

OUTPUTS_DIR = Path("outputs")


def slugify(prompt: str, max_len: int = 40) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", prompt.lower()).strip("-")
    slug = re.sub(r"-+", "-", slug)
    return slug[:max_len].strip("-") or "part"


def next_run_dir(prompt: str, base: Path | None = None) -> Path:
    """Collision-proof folder: <slug>-1, <slug>-2, ..."""
    base = base or OUTPUTS_DIR
    slug = slugify(prompt)
    n = 1
    while True:
        candidate = base / f"{slug}-{n}"
        if not candidate.exists():
            candidate.mkdir(parents=True)
            return candidate
        n += 1


def save_run(run_dir: Path, prompt: str, spec=None, commands=None, report=None) -> Path:
    run_dir = Path(run_dir)
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "prompt.md").write_text(prompt, encoding="utf-8")
    if spec is not None:
        data = spec.model_dump() if hasattr(spec, "model_dump") else spec
        (run_dir / "spec.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
    if commands is not None:
        (run_dir / "commands.json").write_text(json.dumps(commands, indent=2), encoding="utf-8")
    if report is not None:
        data = report.to_dict() if hasattr(report, "to_dict") else report
        (run_dir / "report.json").write_text(json.dumps(data, indent=2), encoding="utf-8")
    return run_dir
