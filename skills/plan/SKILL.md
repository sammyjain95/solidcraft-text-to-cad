---
name: plan
description: Turn a natural-language CAD request into a validated DesignSpec. Use at the start of any text-to-CAD task, before building.
---

# Plan

## What it is
Convert the user's words into a `DesignSpec` JSON object: named parts,
features, dimensions in millimetres, holes, material, tolerances, plus two
honesty fields, `assumptions` and `missing`.

## What it is NOT for
Do not use to build geometry or to verify a finished part.

## Workflow
1. Run the deterministic extractor first:
   `python -m solidcraft_text_to_cad plan "<prompt>"`.
   It finds mm/cm dimensions, hole diameters and counts, and thickness.
2. Read the resulting `spec.json`. If `missing` is non-empty, ask the user
   for those dimensions. Do not guess.
3. If the user cannot or will not supply a value, record an explicit
   ASSUMPTION with a default and the reason, using
   `planner.apply_assumption`. The assumption stays visible in the Spec
   and in the run folder.
4. Validate the Spec: positive dims, hole diameter no larger than the part,
   min wall 1.0 mm. Fix the Spec, never the validator.
5. Save the run folder (`outputs/<slug>-N/` with `prompt.md` and
   `spec.json`) before any build starts. Files are exports, not state;
   the Spec JSON is the state.

## Rules
- Units are millimetres; convert cm to mm (x10). Z is up.
- Never invent a missing dimension silently. Ask, or record an ASSUMPTION.
- Keep feature names stable and deterministic: `base_plate`, `hole_0`.
- One Spec per part. A second part is a second Spec and a second run.

## References
- `prompts/planner.md` for the LLM planner prompt.
- `src/solidcraft_text_to_cad/planner.py`
- `src/solidcraft_text_to_cad/spec.py`
