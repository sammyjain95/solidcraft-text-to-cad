# Best practices: what was borrowed, and what was deliberately not copied

Claim labels follow Sumant's standing rule: FACT for verified statements,
ASSUMPTION for stated premises, INFERENCE for reasoned conclusions.
Figures without a source are marked UNVERIFIED.

## Source by source

### SolidCraft MCP (official)
FACT: SolidCraft ships a built-in MCP server (`solidcraft-cli mcp`, stdio
JSON-RPC) with tools for version, list_commands, describe_command, execute,
batch with rollback, inspect_design, measure, body_topology, set_parameter,
check_parameters, screenshot, compare_picture, export, undo/redo, new_design,
open, save, and skill_reference. Units are mm, Z is up.
Borrowed: the MCP-first architecture, batch as the atomic build unit,
explicit body_name, per-call timeouts over 330 s, headless `--allow-path`,
and the skill set (modeling, sheetmetal, editing, checking, mechanisms,
reporting).
Not copied: nothing; this is the primary backend, used as documented.
Caveat: SolidCraft moves fast, so tool names are verified per release at
runtime (`list_tools` refuses unknown tools). Pin the version in
`docs/SOLIDCRAFT_MCP.md` and re-verify on upgrade.

### earthtojake/text-to-cad (27k stars, MIT)
FACT: the repo is MIT licensed and organised around skills plus a CLI.
Borrowed: the model contract (code is the model), verification first with
exit codes (0 pass, 1 fail, 3 not checked), deterministic ids, provenance
(prompt plus Spec plus commands plus report per run), DFM/FEA/drawings as
verification layers, files are exports not state, design laws as data, and
one-command install plus a doctor command.
Not copied: its specific CAD kernel choices; this repo targets SolidCraft
MCP first and keeps build123d/CadQuery only as a fallback.

### ishan-parihar/AI-CAD (MIT)
FACT: the repo is MIT licensed.
Borrowed: LLM as advisor with deterministic code owning geometry, a tool
registry with JSON Schema plus a ToolResult envelope, Shapely-first
reasoning for 2D layout, a layer standard, domain rules as data, background
tasks with progress, persist before announce, and an AGENTS.md operating
manual.
Deliberately NOT copied (known defects in that repo): its NL input does not
exist, its LLM calls are broken by signature mismatches, its geometry is
rectangles only, it uses unseeded random values, and it has no tests.
This repo ships a real NL extractor, typed LLM prompts, no randomness, and
a pytest suite that must pass.

### jpizzzel/AI-CAD-Project (NO LICENSE)
FACT: the repo carries no license file, so its code cannot be reused.
Borrowed patterns only, no code copied verbatim: async submit then poll,
viewer auto-fit from bounding box centre/scale/camera, prompt-derived
collision-proof filenames, session history, a thin provider adapter, and
the dual STEP plus viewable GLTF export contract.
Not copied: any source code, any prompt text, any UI code.

## Synthesis table

| Practice | Source | Where it lives here |
|---|---|---|
| MCP batch as atomic build | SolidCraft | `builder.py`, `solidcraft_client.py` |
| Verification first, exit codes 0/1/3 | earthtojake | `verify.py` |
| Gated delivery (no export on FAIL) | earthtojake | `verify.gated_export` |
| Deterministic ids and provenance | earthtojake | `history.py` |
| DFM rules as data | earthtojake, ishan-parihar | `verify.DFM_RULES` |
| LLM advisor, code owns geometry | ishan-parihar | `planner.py`, `spec.py` |
| Tool registry, JSON Schema, ToolResult | ishan-parihar | `spec.py` (Pydantic), MCP tools |
| Persist before announce | ishan-parihar | `history.save_run` |
| Submit then poll, never blind resend | jpizzzel (pattern) | `solidcraft_client._request` |
| Prompt-derived collision-proof names | jpizzzel (pattern) | `history.next_run_dir` |
| Dual STEP plus viewable GLTF | jpizzzel (pattern) | `examples/*/expected-checks.md` |
| Doctor command | earthtojake | `scripts/doctor.py` |
| Never invent a missing dimension | this repo (standing rule) | `planner.py`, `AGENTS.md` |

## License notes
- earthtojake/text-to-cad: MIT. ishan-parihar/AI-CAD: MIT. Both permit
  reuse with attribution; this repo is original code written fresh, so no
  attribution block is required, but the borrowings are recorded here.
- jpizzzel/AI-CAD-Project: no license. Patterns only, no code, no text.
- This repo: MIT, Copyright (c) 2026 Sumant Jain.
