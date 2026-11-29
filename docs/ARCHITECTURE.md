# Architecture

## Pipeline

```
Natural language
  -> Plan (planner.py: deterministic extraction + LLM prompt)
  -> DesignSpec (spec.py) or RoomSpec (room.py: slab, walls, openings)
  -> Build (builder.py / room.py: Spec -> SolidCraft batch commands)
  -> SolidCraft MCP (solidcraft_client.py: stdio JSON-RPC 2.0)
  -> Verify (verify.py: measure + topology + DFM + screenshot, gated)
  -> Export (STEP + viewable GLTF, only on PASS)
  -> Fallback (fallback_cadquery.py: build123d/CadQuery, same Spec;
     parts only, rooms have no fallback)
```

Every run is recorded under `outputs/<slug>-N/` with `prompt.md`,
`spec.json`, `commands.json`, and `report.json`. Files are exports, not
state: the Spec JSON is the state, and any step can be replayed from it.

## Components

| Module | Responsibility |
|---|---|
| `spec.py` | DesignSpec: features, dimensions, holes, assumptions, missing, unsupported. Validation: positive dims, hole fits part, thickness floor. Analytic volume and bbox. |
| `room.py` | RoomSpec: clear length/width, wall thickness/height, slab thickness, openings (wall, kind, width, height, sill, offset). Validation: openings fit their wall, no overlap, door sill 0. Analytic per-body volumes and bbox. RoomSpec to SolidCraft batch commands (sketch plus extrude per body, extrude cuts for openings). |
| `planner.py` | Deterministic NL extraction (mm/cm/m, holes, counts, room dims, openings) plus the LLM planner prompt. Missing dims are listed, never invented. Room prompts route to RoomSpec; unrepresentable features go in `unsupported`, never dropped silently. |
| `builder.py` | Pure Spec to SolidCraft batch commands. Dry run returns commands without a server. Live build checks command names first. |
| `solidcraft_client.py` | MCP stdio JSON-RPC client: initialize, tools/list, tools/call, wrappers for every SolidCraft tool, batch rollback, pending/running handling. |
| `verify.py` | Gated verification: DFM rules as data, measured volume/bbox comparison, topology hole count, exit codes 0/1/3, gated export refusal. Room checks: per-body volume, bbox, closed bodies, plus room DFM (wall/slab floors, opening size and edge distance). |
| `fallback_cadquery.py` | Same Spec to build123d/CadQuery STEP export. Optional import, clear error when not installed. Parts only: rooms have no fallback, export goes through a live `build --export-dir`. |
| `history.py` | Prompt-derived slug plus collision counter for run folders. |
| `doctor.py` | Environment checks: Python version, solidcraft-cli on PATH, MCP handshake. |
| `__main__.py` | CLI: plan, plan-room, build, verify, export, doctor. `build` refuses a part whose spec lists `unsupported` features, and `build --export-dir` measures and verifies a room in the same live session before exporting. |

## Design decisions

- SolidCraft MCP is primary because it is a real parametric modeller with
  a documented MCP surface, not a mesh generator.
- The Spec is the contract between every stage. The planner, builder,
  verifier, and fallback all read the same object, so a dimension cannot
  drift between planning and export.
- The planner never silently drops a requested feature. A room prompt
  becomes a RoomSpec, never a plate, and anything no schema can
  represent is listed in `unsupported` for the user to see.
- The builder is a pure function (Spec to commands) so it is testable
  without a SolidCraft install.
- Verification is gated: export is refused on any FAIL. A report is never
  edited to pass.
- The fallback exists because SolidCraft is early software. If the MCP
  server is unavailable, the same Spec still produces a STEP file.
- No randomness anywhere. Same prompt, same Spec, same commands.
