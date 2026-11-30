# AGENTS.md: operating manual for the OpenCode agent

## Commands

```bash
pip install -e .                         # install (Python >= 3.11)
pip install -e ".[cadquery]"             # plus the fallback kernel
python -m solidcraft_text_to_cad doctor  # environment + MCP handshake
python -m solidcraft_text_to_cad plan "<prompt>" [--name part]
python -m solidcraft_text_to_cad plan-room "<prompt>" [--name room]
python -m solidcraft_text_to_cad plan-interior "<prompt>" [--style forest] [--mood calm]
python -m solidcraft_text_to_cad build <spec.json> --dry-run
python -m solidcraft_text_to_cad build <spec.json>   # live SolidCraft
python -m solidcraft_text_to_cad build <room-spec.json> --export-dir outputs/room
python -m solidcraft_text_to_cad build-interior <interior-spec.json> --export-dir outputs/interior
python -m solidcraft_text_to_cad serve  # Small app: local web UI on http://127.0.0.1:8123
python -m solidcraft_text_to_cad verify <spec.json>
python -m solidcraft_text_to_cad export <spec.json> --output outputs/part.step
python -m pytest -q
```

## Conventions

- Units are millimetres. Z is up. Modelling angles are degrees, camera
  angles are radians.
- Always pass an explicit `body_name` (default `main`).
- Parametric dims are expression strings where the server supports them
  (for example `length / 2`); keep the numeric value in the Spec too.
- Sketch on XY, extrude along +Z. Holes are sketch plus extrude with
  `operation: "cut"`.
- One active design at a time. One Spec per part.
- No randomness anywhere. Same prompt, same Spec, same commands.
- No em dashes in docs or drafts. Use commas, periods, or colons.
- Label substantive claims FACT, ASSUMPTION, or INFERENCE where numbers
  are claimed. Never invent a number or estimate; mark unverified
  figures UNVERIFIED.

## Workflow

1. Plan first (`skills/plan/SKILL.md`, `prompts/planner.md`).
   Deterministic extraction, then the LLM prompt. Save the run folder
   before building.
2. Never invent a missing dimension. Ask the user, or record an explicit
   ASSUMPTION with a default value and the reason, using
   `planner.apply_assumption`. The assumption stays visible in the Spec.
   A prompt that asks for a room is planned as a RoomSpec, never
   collapsed into a single plate. Any feature no schema can represent
   (roof, stairs, threads, gears, assemblies) goes in `unsupported`:
   for a room the shell is still built and the extras are flagged;
   for a part the build is refused. Never drop a requested feature
   silently.
3. Build with one atomic SolidCraft `batch`
   (`skills/solidcraft-modeling/SKILL.md`). Check command names with
   `list_commands` and `describe_command` first; tool names move fast
   between releases. On batch failure SolidCraft rolls back; read the
   error, fix the Spec, rebuild. Do not resend blindly.
4. Verify (`skills/verify/SKILL.md`, `docs/VERIFICATION.md`).
   DFM from the Spec, then `measure` and `body_topology` from the live
   build, then a screenshot review. Exit codes: 0 pass, 1 fail,
   3 not checked.
5. Gated delivery: export is refused on any FAIL. Fix, rebuild, and
   re-verify from scratch. Never edit a report to pass, never widen a
   tolerance to make a failure pass.
6. Long bridged calls may return `pending` or `running`. Wait; never
   resend the same call. Per-call timeout is over 330 s.
7. Headless runs need `--allow-path` for every directory read or written.

## Verification gates

- DFM: min thickness 0.5 mm, min hole diameter 1.0 mm, min wall 1.0 mm.
- Volume tolerance 2 percent relative; bbox tolerance 0.1 mm.
- Topology hole count must equal the Spec hole count.
- A report with NOT_CHECKED volume or bbox is not a pass.
- A vision pass never overrides a numeric FAIL.
- Judge the finished part independently (`prompts/judge.md`) before
  calling the task done.

## Repo status

- Tests pass without SolidCraft installed (fake in-process MCP server).
- Live MCP build, measurement, screenshot, and export ARE verified
  against SolidCraft 0.51.2 (2026-11-28, headless, Linux x86_64):
  bracket, mounting-plate, and enclosure all built, measured volume
  matching the Spec to <0.001 percent, STEP/STL/GLB exported, STEP
  re-opened and re-measured identical. See docs/LIVE_TEST_2026-11-28.md.
  Record the version from `doctor` on first live run on a new machine.
- Rooms ARE verified live the same way (2026-11-28, SolidCraft 0.51.2):
  a 4000 x 3000 mm room and a 5000 x 4000 mm room, both built through
  the repo CLI (`plan-room`, then `build --export-dir`), measured
  volume matching the RoomSpec exactly per body and in total, STEP
  re-opened and re-measured identical. See docs/ROOM_SPEC.md and
  docs/ROOM_TEST_2026-11-28.md. One room shell only: no roof, door
  leaf, glass, stairs, or multi-room layout.
- Interiors ARE verified live (2026-11-29, SolidCraft 0.51.2):
  `plan-interior` + `build-interior --export-dir` builds the
  52-body furnished room in one session (shell, furniture, colour,
  measure, appearance.list, gated export, screenshots) for two
  palettes, warm-terracotta and forest, each 52/52 bodies, total
  volume 16,081,932,238 mm3 exact, 100% coloured, GLB parses with
  all palette hexes present. See docs/INTERIOR_DESIGN.md and
  outputs/interior-test-palettes/. GLB baseColorFactor is linear
  light: convert back to sRGB before comparing hexes.
- Courtyard house IS built in Blender, not SolidCraft (2026-11-30):
  `examples/courtyard-house/build_house.py` is one script, 1,009
  objects, every part its own object, verified headless in Blender
  4.2.3 (Cycles 64 samples, OIDN, 1280x720). Renders in
  `examples/courtyard-house/renders/`; reference images and the plan
  sketch in `reference/`; full notes in docs/BLUEPRINT_HOUSE.md.
  The sketch did not add up, so the build uses the corrected layout
  in the script. A whole house is outside RoomSpec by design.
  No Blueprint build has been run yet; the skill is installed at
  ~/.claude/skills/blueprint/ and its courtyard assets are fetched.
- Small app IS built (2026-11-30, proposal docs/SKETCHUP_LIKE_SMALL_PROPOSAL.md,
  report docs/SMALL_BUILD_REPORT.md): `python -m solidcraft_text_to_cad serve`
  runs a stdlib-only server on http://127.0.0.1:8123 serving app/static/
  (three.js 0.187.0 vendored, no CDN) and POST /api/plan, /api/build,
  /api/spec/edit, GET /api/jobs/<id>, /api/styles, /api/projects.
  Every palette or furniture change edits the spec and re-runs
  build-interior; the viewer loads a new GLB only after gated
  verification passes. Acceptance run 2026-11-30: forest 5.4 x 4.4 m
  room, 52 bodies, 52/52 coloured, total volume 17,633,132,237.95 mm3;
  palette swap to warm-terracotta passed with identical volume;
  tree removed, 47 bodies, passed; CLI (OpenCode path) and server
  builds give identical report volumes and 52 GLB meshes. Projects
  live in app/projects/<name>/<version>/ (v1, v2, ...), never
  overwritten. 84 tests pass (70 + 14 serve tests).
- 3D creation procedure: the end-to-end methodology is
  docs/3D_CREATION_PROCEDURE.md (steps 0-10: choose the pipeline,
  read the plan into numbers, fix the material lock, plan, build,
  gated verify, render, viewer, record, push, checklist). The
  rules behind it are docs/CREATION_GUIDELINES.md. Before
  starting a 3D, read the procedure; before reporting one done,
  run its checklist.
