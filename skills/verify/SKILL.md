---
name: verify
description: Gated verification of a built CAD part against its DesignSpec. Use after any build, edit, or parameter change, before export or delivery.
---

# Verify

## What it is
Independent checks that the built part matches the Spec: measured volume,
area, centre of mass and bounding box against analytic expectations, hole
count from body topology, DFM rules as data, and a screenshot review.

## What it is NOT for
Do not use to build or edit geometry. Do not use to approve a part by eye
alone; the screenshot is one check among several, never the only one.

## Workflow
1. Run DFM checks from the Spec alone:
   `python -m solidcraft_text_to_cad verify <spec.json>`.
2. With a live build, call `measure` and `body_topology` on the active
   design and compare against `builder.expected_after_build(spec)`.
3. Take a `screenshot` and compare it with the intent (see
   `prompts/vision-review.md`). Use `compare_picture` where offered.
4. Write `report.json` into the run folder. Exit codes: 0 pass, 1 fail,
   3 not checked.
5. Gated delivery: if any check FAILs, refuse export. Fix the Spec or the
   build, rebuild, and re-verify from scratch. Never edit a report to pass.

## Rules
- Volume tolerance 2 percent relative; bbox tolerance 0.1 mm.
- Min wall 1.0 mm, min hole diameter 1.0 mm, min thickness 0.5 mm.
- Every number in the report comes from a measurement or the Spec;
  nothing is estimated. Mark anything unmeasured NOT_CHECKED, never PASS.

## References
- `docs/VERIFICATION.md`
- `src/solidcraft_text_to_cad/verify.py`
