# SolidCraft MCP reference

Claim labels: FACT for statements verified against the research reports,
UNVERIFIED where a figure comes from a single unconfirmed source.

## What it is

FACT: SolidCraft is a parametric CAD application with a built-in MCP
server. The server speaks stdio JSON-RPC 2.0 and exposes CAD operations
as MCP tools. An OpenCode agent connects to it as a local MCP server and
drives modelling, measurement, verification, and export by tool calls.

## Version pinning

SolidCraft moves fast and tool names change between releases. Pin the
version you tested against, and re-verify tool names on every upgrade
with `list_commands` and `tools/list`. This repo was built against the
tool surface described in the research reports; the exact tested version
is UNVERIFIED until `python -m solidcraft_text_to_cad doctor` runs
against a real install. Record the version in the run folder when you do.

## Tool table

| Tool | Purpose |
|---|---|
| `version` | Server and app version |
| `list_commands` | Commands the current build offers |
| `describe_command` | Schema and arguments for one command |
| `execute` | Run one command |
| `batch` | Run a list of commands atomically; rolls back on failure |
| `inspect_design` | Current design state (bodies, features) |
| `measure` | Volume, area, centre of mass, bounding box |
| `body_topology` | Faces, edges, cylindrical faces (hole check) |
| `set_parameter` | Change a named parameter value |
| `check_parameters` | Validate parameters and expressions |
| `screenshot` | Render the current view to an image |
| `compare_picture` | Compare a picture against the current view |
| `export` | Export STEP, IGES, 3MF, STL, OBJ, GLB, USD, 3DM, URDF, MJCF, SDF |
| `undo` / `redo` | History navigation |
| `new_design` / `open` / `save` | Design lifecycle (one active design) |
| `skill_reference` | Built-in skill text (modeling, sheetmetal, editing, checking, mechanisms, reporting) |

## Config

### OpenCode (primary)
Run once: `solidcraft-cli mcp setup --client opencode`
Or add to `opencode.json` (see the repo root `opencode.json`):
```json
{
  "mcp": {
    "solidcraft": {
      "type": "local",
      "command": ["solidcraft-cli", "mcp"],
      "enabled": true
    }
  }
}
```
Use an absolute path to `solidcraft-cli` when it is not on PATH.

### Headless variant
```json
{
  "mcp": {
    "solidcraft": {
      "type": "local",
      "command": ["solidcraft-cli", "mcp", "--allow-path", "/path/to/work"],
      "enabled": true
    }
  }
}
```
Headless runs need `--allow-path` for every directory read or written.
Add `--require-allow-path` to enforce the allow-list.

### Claude Code / Cursor
Both accept the same local stdio MCP server entry: command
`solidcraft-cli`, args `["mcp"]`. Add the `--allow-path` entries the
same way. Verify the exact config key in each client's docs, since MCP
config shapes differ by client.

## Modes

| Mode | When to use |
|---|---|
| GUI plus MCP (default) | Interactive modelling, screenshots, visual review |
| Headless (`--allow-path`) | Agent runs, CI, batch builds with no display |
| Bridged | The MCP server bridges to a running SolidCraft app. FACT: the bridged port is 27878 on current builds and 7878 on older builds. Per-call timeouts exceed 330 s. A `pending` or `running` reply means wait, never resend. |
| HTTP | Some builds expose an HTTP transport; prefer stdio unless the installed version documents HTTP. UNVERIFIED for the current release. |

## Auth and sandbox

FACT: the local stdio server needs no auth token; it runs as the local
user. Treat `--allow-path` as the sandbox boundary: the server should
only read and write inside allowed paths. Do not pass secrets, tokens,
or credentials through MCP tool arguments. Keep run outputs under the
repo `outputs/` directory or an explicitly allowed path.

## Conventions

- Units are millimetres. Z is up. Modelling angles are degrees, camera
  angles are radians.
- Always pass an explicit `body_name` (default `main` in this repo).
- One active design at a time: `new_design` or `open` before building.
- Parametric dimensions are expression strings where supported
  (for example `length / 2`); keep the numeric value in the Spec too.
- Batch is the build unit: one atomic batch per build, rollback on error.
