# solidcraft-text-to-cad

Natural language to high-quality parametric CAD, driven by an AI agent
through the SolidCraft MCP server, with a build123d/CadQuery fallback.

## What it is

You describe a part in plain words. The agent plans it into a validated
`DesignSpec`, builds it in SolidCraft as one atomic MCP batch, verifies
it against the Spec with gated checks, and exports STEP plus a viewable
GLTF only when verification passes. The same pipeline also plans a
single room shell as a `RoomSpec` (slab, four walls, door and window
openings cut through the walls), with the same gated verification.

## Quickstart

```bash
# 1. Install SolidCraft, then register its MCP server with OpenCode
solidcraft-cli mcp setup --client opencode

# 2. Install this package
pip install -e .

# 3. Check the environment
python -m solidcraft_text_to_cad doctor

# 4. Plan a part from words
python -m solidcraft_text_to_cad plan "40 by 20 mm mounting bracket, 6 mm thick, with an 8 mm hole"

# 4b. Or plan a room from words (also routed automatically from `plan`)
python -m solidcraft_text_to_cad plan-room "a room 4000 by 3000 mm, 2700 mm high, walls 150 mm thick, slab 150 mm thick, door 900 wide by 2100 high in the south wall, window 1200 wide by 1200 high with a 900 mm sill in the north wall"

# 5b. Build the room live: measure, verify, then export in one session
python -m solidcraft_text_to_cad build <room-spec.json> --export-dir outputs/room-test-v2

# 5. Build it (dry run first, no server needed)
python -m solidcraft_text_to_cad build outputs/40-by-20-mm-mounting-bracket-6-mm-thick-1/spec.json --dry-run

# 6. Verify, then export (export is refused if verification fails)
python -m solidcraft_text_to_cad verify outputs/40-by-20-mm-mounting-bracket-6-mm-thick-1/spec.json
python -m solidcraft_text_to_cad export outputs/40-by-20-mm-mounting-bracket-6-mm-thick-1/spec.json --output outputs/part.step
```

## Architecture

```
Natural language
  -> Plan (planner: extraction + LLM prompt)
  -> DesignSpec (Pydantic, validated, spec.json)
  -> Build (builder: Spec -> SolidCraft batch)
  -> SolidCraft MCP (stdio JSON-RPC 2.0)
  -> Verify (measure + topology + DFM + screenshot, gated)
  -> Export (STEP + viewable GLTF, only on PASS)
  -> Fallback (build123d/CadQuery, same Spec)
```

See `docs/ARCHITECTURE.md`. Every run lands in `outputs/<slug>-N/`
with `prompt.md`, `spec.json`, `commands.json`, and `report.json`.

## Workflow

1. NL to Spec: deterministic extraction first, LLM prompt second.
   Missing dimensions are listed in `missing`, never invented.
2. Spec to Plan: validate (positive dims, hole fits part, min wall).
3. Build: one atomic SolidCraft `batch`. Rollback on failure.
4. Verify (gated): measured volume, bbox, and hole count against the
   Spec, DFM rules as data, screenshot review. Exit codes 0 pass,
   1 fail, 3 not checked.
5. Export: STEP plus viewable GLTF. Refused on any FAIL.

## Best-practices synthesis

| Practice | Source |
|---|---|
| MCP batch as atomic build, explicit body_name, mm, Z-up | SolidCraft MCP |
| Verification first, exit codes 0/1/3, gated delivery | earthtojake/text-to-cad (MIT) |
| Deterministic ids, provenance, files are exports not state | earthtojake/text-to-cad (MIT) |
| LLM advisor, deterministic code owns geometry | ishan-parihar/AI-CAD (MIT) |
| Tool registry, DFM rules as data, persist before announce | ishan-parihar/AI-CAD (MIT) |
| Submit then poll, prompt-derived filenames, dual STEP+GLTF | jpizzzel/AI-CAD-Project (patterns only, no license, no code copied) |

Full table with what was deliberately NOT copied:
`docs/BEST_PRACTICES.md`.

## Fallbacks

- No SolidCraft installed: `doctor` reports NOT CHECKED (exit 3).
  Planning, Spec validation, DFM checks, and dry-run builds still work.
- SolidCraft unavailable at build time: the same Spec builds a STEP
  file through build123d/CadQuery (`pip install -e ".[cadquery]"`).

## Limits

- SolidCraft is early software. FACT (from the research reports): it is
  usable for simple parts, and the reference set cited in research is
  75 of 76 parts, a figure marked UNVERIFIED here because it comes from
  a single unconfirmed source.
- Tool names move fast between SolidCraft releases. This client lists
  tools at runtime and refuses unknown names; re-verify on upgrade.
- The planner handles plates, boxes, holes, fillets, and chamfers,
  plus single room shells (RoomSpec). A prompt that asks for a room
  is planned as a RoomSpec, never collapsed into a plate, and any
  feature no schema can represent (roof, stairs, threads, gears,
  assemblies) is listed in `unsupported`, never dropped silently.
  Complex mechanisms, sheet metal, multi-room layouts, and roofs are
  future work; the SolidCraft skills for those exist, the Spec
  schemas do not yet cover them.
- Live MCP build, measurement, and export ARE verified against a real
  SolidCraft install (0.51.2, 2026-11-28, headless Linux). See
  `docs/LIVE_TEST_2026-11-28.md`, `docs/ROOM_TEST_2026-11-28.md`,
  and `docs/ROOM_SPEC.md`, and the repo status in `AGENTS.md`.

## Courtyard house (Blender, not SolidCraft)

A whole house is outside what the SolidCraft pipeline can represent
(roof, door leaf, glass, assemblies are `unsupported` there), so the
14 x 14 m single-storey Japanese courtyard house is built in Blender
as one Python script, every part its own object: 1,009 objects,
verified 2026-11-30. See `examples/courtyard-house/` and
`docs/BLUEPRINT_HOUSE.md`. The plan sketch it started from did not
add up (two rooms labelled 3.5 x 3.5 m drawn 7 m wide, a duplicated
entry label, no wall thickness or door sizes), so the build uses the
corrected layout in the script. Renders are a design preview, not
the photoreal reference images in `examples/courtyard-house/reference/`.

## Layout

- `src/solidcraft_text_to_cad/`: spec, room, planner, builder, MCP client,
  verify, fallback, history, doctor, CLI
- `skills/`: plan, solidcraft-modeling, verify (agent skill files)
- `prompts/`: planner, repair, judge, vision-review
- `examples/`: bracket, enclosure, mounting-plate (prompt, spec,
  commands, expected checks), courtyard-house (Blender build script,
  renders, reference images)
- `docs/`: best practices, architecture, SolidCraft MCP, verification,
  room spec, live test, room test, Blueprint courtyard house,
  creation guidelines, 3D creation procedure
- `scripts/doctor.py`, `tests/`, `.github/workflows/ci.yml`

## License

MIT, Copyright (c) 2026 Sumant Jain.
