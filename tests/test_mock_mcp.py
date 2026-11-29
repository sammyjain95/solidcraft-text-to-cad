"""Fake in-process MCP server: proves the client speaks JSON-RPC 2.0
over stdio without a SolidCraft binary installed."""
import json
import subprocess
import sys
import textwrap

import pytest

FAKE_SERVER = textwrap.dedent(
    '''
    import json, sys
    TOOLS = ["version", "list_commands", "describe_command", "execute",
             "batch", "inspect_design", "measure", "body_topology",
             "set_parameter", "check_parameters", "screenshot",
             "compare_picture", "export", "undo", "redo", "new_design",
             "open", "save"]
    for line in sys.stdin:
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue
        method = msg.get("method")
        mid = msg.get("id")
        if method == "initialize":
            result = {"protocolVersion": "2024-11-05", "capabilities": {}}
        elif method == "tools/list":
            result = {"tools": [{"name": t} for t in TOOLS]}
        elif method == "tools/call":
            name = msg["params"]["name"]
            if name == "version":
                result = {"content": [{"text": "solidcraft 0.1-fake"}]}
            elif name == "batch":
                result = {"status": "ok", "applied": len(msg["params"]["arguments"]["commands"])}
            elif name == "measure":
                result = {"volume": 4498.0, "bbox": [40.0, 20.0, 6.0]}
            elif name == "export":
                result = {"isError": True, "content": [{"type": "text", "text": "boom"}]}
            elif name == "describe_command":
                result = {"echo": msg["params"]["arguments"]}
            elif name == "body_topology":
                result = {"echo": msg["params"]["arguments"]}
            elif name == "check_parameters":
                result = {"echo": msg["params"]["arguments"]}
            elif name == "compare_picture":
                result = {"echo": msg["params"]["arguments"]}
            elif name == "execute":
                result = {"echo": msg["params"]["arguments"]}
            else:
                result = {"status": "ok"}
        else:
            result = {}
        sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": mid, "result": result}) + "\\n")
        sys.stdout.flush()
    '''
)


def _fake_client():
    from solidcraft_text_to_cad.solidcraft_client import SolidCraftClient

    proc = subprocess.Popen(
        [sys.executable, "-c", FAKE_SERVER],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
        bufsize=1,
    )
    client = SolidCraftClient.__new__(SolidCraftClient)
    client.command = [sys.executable, "-c", FAKE_SERVER]
    client.timeout = 30.0
    client.proc = proc
    client._next_id = 1
    client._tools = None
    client.initialize()
    return client, proc


def test_initialize_and_list_tools():
    client, proc = _fake_client()
    try:
        tools = client.list_tools()
        assert "batch" in tools
        assert "export" in tools
    finally:
        client.close()


def test_batch_and_measure_roundtrip():
    client, proc = _fake_client()
    try:
        result = client.batch([{"command": "solid.extrude", "params": {}}])
        assert result["applied"] == 1
        measured = client.measure(body_name="main")
        assert measured["volume"] == pytest.approx(4498.0)
    finally:
        client.close()


def test_tool_argument_names_match_solidcraft_0_51():
    """Verified live against SolidCraft 0.51.2: describe_command takes `id`,
    body_topology takes `body`, check_parameters requires `set`,
    compare_picture requires `reference`, execute takes {command, params}."""
    client, proc = _fake_client()
    try:
        assert client.describe_command("solid.box")["echo"] == {"id": "solid.box"}
        assert client.body_topology("main")["echo"] == {"body": "main"}
        assert client.check_parameters({"wall": 2.0})["echo"] == {"set": {"wall": 2.0}}
        assert client.compare_picture("ref.png")["echo"] == {"reference": "ref.png"}
        assert client.execute("solid.box", {"length": 1})["echo"] == {
            "command": "solid.box", "params": {"length": 1},
        }
    finally:
        client.close()


def test_tool_error_raises():
    from solidcraft_text_to_cad.solidcraft_client import MCPError

    client, proc = _fake_client()
    try:
        with pytest.raises(MCPError):
            client.export("/tmp/x.step")
    finally:
        client.close()


def test_unknown_tool_refused():
    from solidcraft_text_to_cad.solidcraft_client import ToolNotFoundError

    client, proc = _fake_client()
    try:
        with pytest.raises(ToolNotFoundError):
            client.call_tool("no_such_tool")
    finally:
        client.close()
