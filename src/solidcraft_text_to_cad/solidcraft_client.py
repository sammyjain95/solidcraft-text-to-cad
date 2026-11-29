"""SolidCraft MCP client over stdio JSON-RPC 2.0.

One JSON message per line on stdin/stdout. Long bridged calls may return
`pending`/`running`: do NOT blindly resend, poll the same request id instead.
Tool names are verified per SolidCraft release (see docs/SOLIDCRAFT_MCP.md);
this client lists tools at runtime and refuses unknown tool names.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from pathlib import Path

DEFAULT_TIMEOUT = 360.0  # seconds; SolidCraft calls can exceed 330 s


def _find_cli() -> str | None:
    """Locate a SolidCraft CLI binary.

    Order: solidcraft-cli on PATH, then the `solidcraft` PyPI wrapper
    (which downloads the real CLI into ~/.cache/solidcraft/cli/<ver>/),
    then that cache directly. Returns the binary/command name or None.
    """
    for name in ("solidcraft-cli", "solidcraft"):
        if shutil.which(name):
            return name
    cache = Path.home() / ".cache" / "solidcraft" / "cli"
    if cache.is_dir():
        for version_dir in sorted(cache.iterdir(), reverse=True):
            candidate = version_dir / "solidcraft-cli"
            if candidate.is_file() and os.access(candidate, os.X_OK):
                return str(candidate)
    return None


def _default_command() -> list[str]:
    cli = _find_cli()
    if cli is None:
        return ["solidcraft-cli", "mcp", "--headless"]
    return [cli, "mcp", "--headless"]


def parse_tool_json(result: dict) -> dict:
    """Parse a SolidCraft tool reply: text JSON block, or a plain dict.

    SolidCraft 0.51.2 returns most tool results as a single text content
    block holding JSON. Returns {} when nothing parses.
    """
    if not isinstance(result, dict):
        return {}
    for c in result.get("content", []):
        if isinstance(c, dict) and c.get("type") == "text":
            try:
                parsed = json.loads(c.get("text", ""))
            except json.JSONDecodeError:
                return {}
            return parsed if isinstance(parsed, dict) else {}
    return result


class MCPError(RuntimeError):
    pass


class ToolNotFoundError(MCPError):
    pass


class SolidCraftClient:
    def __init__(
        self,
        command: list[str] | None = None,
        timeout: float = DEFAULT_TIMEOUT,
        allow_paths: list[str] | None = None,
    ):
        self.command = command or _default_command()
        if allow_paths:
            # --allow-path goes after `mcp` (and --headless).
            self.command = [*self.command, "--allow-path", *allow_paths]
        self.timeout = timeout
        self.proc: subprocess.Popen | None = None
        self._next_id = 1
        self._tools: list[str] | None = None

    def __enter__(self) -> "SolidCraftClient":
        self.start()
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def start(self) -> None:
        if "/" in self.command[0] and shutil.which(self.command[0]) is None:
            raise MCPError(f"SolidCraft binary not found: {self.command[0]}")
        try:
            self.proc = subprocess.Popen(
                self.command,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1,
            )
        except FileNotFoundError as exc:
            raise MCPError(
                "solidcraft-cli not found on PATH. Install SolidCraft and "
                "re-run `python -m solidcraft_text_to_cad doctor`."
            ) from exc
        self.initialize()

    def close(self) -> None:
        if self.proc is not None:
            try:
                self.proc.stdin.close()  # type: ignore[union-attr]
            except Exception:
                pass
            try:
                self.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self.proc.kill()
            self.proc = None

    # -- JSON-RPC plumbing -------------------------------------------------
    def _send(self, payload: dict) -> None:
        assert self.proc is not None and self.proc.stdin is not None
        self.proc.stdin.write(json.dumps(payload) + "\n")
        self.proc.stdin.flush()

    def _recv(self, deadline: float) -> dict:
        assert self.proc is not None and self.proc.stdout is not None
        while True:
            if time.monotonic() > deadline:
                raise MCPError("Timed out waiting for SolidCraft MCP response")
            line = self.proc.stdout.readline()
            if not line:
                raise MCPError("SolidCraft MCP process closed stdout (crashed?)")
            line = line.strip()
            if not line:
                continue
            try:
                return json.loads(line)
            except json.JSONDecodeError:
                # Non-JSON log line on stdout: ignore and keep reading.
                continue

    def _request(self, method: str, params: dict | None = None) -> dict:
        req_id = self._next_id
        self._next_id += 1
        self._send({"jsonrpc": "2.0", "id": req_id, "method": method, "params": params or {}})
        deadline = time.monotonic() + self.timeout
        while True:
            msg = self._recv(deadline)
            if msg.get("id") != req_id:
                continue
            if "error" in msg:
                raise MCPError(f"{method} failed: {msg['error']}")
            result = msg.get("result", {})
            # Long bridged calls: pending/running means wait, never resend.
            status = result.get("status") if isinstance(result, dict) else None
            if status in ("pending", "running"):
                time.sleep(2.0)
                continue
            return result

    def initialize(self) -> dict:
        result = self._request(
            "initialize",
            {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "solidcraft-text-to-cad", "version": "0.1.0"},
            },
        )
        # MCP handshake completion notification (no id, no reply expected).
        self._send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        return result

    def list_tools(self) -> list[str]:
        if self._tools is None:
            result = self._request("tools/list")
            tools = result.get("tools", [])
            self._tools = [t.get("name") for t in tools if isinstance(t, dict)]
        return self._tools

    def call_tool(self, name: str, arguments: dict | None = None) -> dict:
        tools = self.list_tools()
        if tools and name not in tools:
            raise ToolNotFoundError(
                f"Tool {name!r} not offered by this SolidCraft version. "
                f"Available: {tools}. Verify tool names per release."
            )
        result = self._request("tools/call", {"name": name, "arguments": arguments or {}})
        if isinstance(result, dict) and result.get("isError"):
            texts = [
                c.get("text", "")
                for c in result.get("content", [])
                if isinstance(c, dict) and c.get("type") == "text"
            ]
            raise MCPError(f"tool {name!r} failed: {'; '.join(texts) or result}")
        return result

    def _tool_result_text(self, result: dict) -> str:
        """First text content block of a tool result, or ''."""
        for c in result.get("content", []) if isinstance(result, dict) else []:
            if isinstance(c, dict) and c.get("type") == "text":
                return c.get("text", "")
        return ""

    # -- SolidCraft tool wrappers ------------------------------------------
    # Argument names verified live against SolidCraft 0.51.2 (2026-11-28):
    # describe_command takes `id`, execute takes {command, params},
    # body_topology takes `body`, check_parameters requires `set`,
    # compare_picture requires `reference`.
    def version(self) -> dict:
        return self.call_tool("version")

    def list_commands(self, compact: bool = False, **kwargs) -> dict:
        args: dict = {"compact": compact} if compact else {}
        args.update(kwargs)
        return self.call_tool("list_commands", args)

    def describe_command(self, command_name: str) -> dict:
        return self.call_tool("describe_command", {"id": command_name})

    def execute(self, command: str, arguments: dict | None = None) -> dict:
        return self.call_tool("execute", {"command": command, "params": arguments or {}})

    def batch(self, commands: list[dict]) -> dict:
        """Atomic batch: on any failure SolidCraft rolls the batch back."""
        result = self.call_tool("batch", {"commands": commands})
        if isinstance(result, dict) and result.get("status") == "error":
            raise MCPError(f"batch rolled back: {result}")
        # Without --structured the reply is a text JSON block, not a dict.
        text = self._tool_result_text(result)
        if text:
            try:
                parsed = json.loads(text)
            except json.JSONDecodeError:
                parsed = None
            if isinstance(parsed, dict) and parsed.get("ok") is False:
                raise MCPError(f"batch rolled back: {text}")
            if isinstance(parsed, dict):
                return parsed
        return result

    def inspect_design(self) -> dict:
        return self.call_tool("inspect_design")

    def measure(self, **kwargs) -> dict:
        return self.call_tool("measure", kwargs)

    def body_topology(self, body_name: str, faces: str | None = None) -> dict:
        args: dict = {"body": body_name}
        if faces:
            args["faces"] = faces
        return self.call_tool("body_topology", args)

    def set_parameter(self, name: str, value: float) -> dict:
        return self.call_tool("set_parameter", {"name": name, "value": value})

    def check_parameters(self, values: dict) -> dict:
        return self.call_tool("check_parameters", {"set": values})

    def screenshot(self, path: str | None = None) -> dict:
        return self.call_tool("screenshot", {"path": path} if path else {})

    def compare_picture(self, path: str) -> dict:
        return self.call_tool("compare_picture", {"reference": path})

    def export(self, path: str, format: str = "step") -> dict:
        return self.call_tool("export", {"path": path, "format": format})

    def undo(self) -> dict:
        return self.call_tool("undo")

    def redo(self) -> dict:
        return self.call_tool("redo")

    def new_design(self, name: str | None = None) -> dict:
        return self.call_tool("new_design", {"name": name} if name else {})

    def open_design(self, path: str) -> dict:
        return self.call_tool("open", {"path": path})

    def save(self, path: str | None = None, overwrite: bool = False) -> dict:
        args: dict = {}
        if path:
            args["path"] = path
        if overwrite:
            args["overwrite"] = True
        return self.call_tool("save", args)
