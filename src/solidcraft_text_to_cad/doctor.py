"""Doctor: check SolidCraft, Python, and the MCP handshake.

Exit codes: 0 healthy, 1 failure, 3 not checked (SolidCraft not installed).

SolidCraft may be installed as `solidcraft-cli` on PATH, as the `solidcraft`
PyPI wrapper (which downloads the real CLI into
~/.cache/solidcraft/cli/<version>/solidcraft-cli), or via the desktop app.
All three are checked.
"""
from __future__ import annotations

import subprocess
import sys

from .solidcraft_client import SolidCraftClient, _find_cli


def main() -> int:
    print(f"Python: {sys.version.split()[0]} (need >= 3.11)")
    if sys.version_info < (3, 11):
        print("FAIL: Python 3.11 or newer is required")
        return 1
    cli = _find_cli()
    if cli is None:
        print("NOT CHECKED (exit 3): no SolidCraft CLI found.")
        print("Install one of: pip install solidcraft, or the desktop app from")
        print("https://solidcraft.io/download, then run: solidcraft-cli mcp setup --client opencode")
        print("Python-only checks (planner, spec, verify) still work without it.")
        return 3
    print(f"SolidCraft CLI: {cli}")
    try:
        proc = subprocess.run([cli, "--version"], capture_output=True, text=True, timeout=60)
        print(f"SolidCraft version: {(proc.stdout or proc.stderr).strip()}")
    except Exception as exc:  # noqa: BLE001
        print(f"Could not read SolidCraft version: {exc}")
    try:
        with SolidCraftClient(timeout=60) as client:
            tools = client.list_tools()
            version = client.version()
        print(f"MCP handshake OK. Tools offered: {len(tools)}")
        print(f"Server version: {version}")
        return 0
    except Exception as exc:  # noqa: BLE001
        print(f"MCP handshake failed: {exc}")
        return 1
