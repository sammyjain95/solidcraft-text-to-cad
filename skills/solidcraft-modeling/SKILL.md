---
name: solidcraft-modeling
description: Build parametric CAD in SolidCraft from a DesignSpec via MCP batch commands. Use when building, editing, or exporting a part in SolidCraft.
---

# SolidCraft Modeling

## What it is
Build a part from a `DesignSpec` (see `src/solidcraft_text_to_cad/spec.py`) by
sending one atomic SolidCraft MCP `batch` of commands. One active design.
Units are millimetres, Z is up, angles in degrees for modelling.

## What it is NOT for
Do not use for verification (use the `verify` skill) or for planning an NL
request into a Spec (use the `plan` skill).

## Workflow
1. Load the Spec from `outputs/<slug>-N/spec.json`. Confirm it has no
   unresolved `missing` entries; if it does, stop and ask the user.
2. Generate commands with `builder.spec_to_commands(spec)` or
   `python -m solidcraft_text_to_cad build <spec> --dry-run` and read them.
3. Check command names against the live server first:
   `list_commands`, then `describe_command` for any name you have not used.
   Tool names move fast between SolidCraft releases; never assume.
4. Send the batch in ONE `batch` call. On failure SolidCraft rolls back;
   do not resend blindly, read the error, fix the Spec, rebuild.
5. After the batch, run `inspect_design` and `measure` before any export.
6. Export only after the `verify` skill reports PASS (gated delivery).

## Conventions
- Always pass an explicit `body_name` (default `main`).
- Parametric dims are expression strings where the server supports them
  (for example `length / 2`); keep the numeric value in the Spec as well.
- Sketch on XY, extrude along +Z. Holes are sketch plus extrude with
  `operation: "cut"`.
- Per-call timeout is over 330 s for bridged calls; a `pending`/`running`
  reply means wait, never resend the same call.
- Headless runs need `--allow-path` for every directory you read or write.

## References
- `docs/SOLIDCRAFT_MCP.md` for the full tool table and config.
- `docs/ARCHITECTURE.md` for the pipeline.
- `examples/` for valid batch JSON.
