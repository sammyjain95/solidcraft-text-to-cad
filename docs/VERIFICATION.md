# Verification

## Exit codes

| Code | Meaning |
|---|---|
| 0 | PASS: every check passed |
| 1 | FAIL: at least one check failed |
| 3 | NOT CHECKED: a check could not run (no measurement, no topology) |

## Checks

### DFM rules (Spec only, no CAD kernel needed)
Rules live as data in `verify.DFM_RULES`:
- Min thickness 0.5 mm
- Min hole diameter 1.0 mm
- Min wall 1.0 mm (hole edge to nearest plate edge, centred hole)
- Volume tolerance 2 percent relative
- Bbox tolerance 0.1 mm

### Measured checks (live build)
- `measure_volume`: SolidCraft `measure` volume against the analytic
  volume from the Spec (box minus through holes).
- `measure_bbox`: measured bounding box against Spec length, width,
  thickness.
- `topology_holes`: `body_topology` cylindrical face count against the
  Spec hole count.

### Screenshot
- `screenshot` after the build, reviewed against `prompts/vision-review.md`.
- `compare_picture` where the server offers it.
- A vision pass never overrides a numeric FAIL.

## Gated delivery

Export is refused when any check FAILs (`verify.gated_export` raises
`ValueError`). The fix loop is: diagnose, minimal fix, rebuild, re-verify
from scratch. Never edit a report to pass, never widen a tolerance to
make a failure pass.

## What "verified" means here

- `verify_spec_only` (the CLI `verify` command) checks DFM rules from
  the Spec alone. It does not prove the built solid is correct.
- Full verification needs a live SolidCraft build plus `measure` and
  `body_topology` results. Until that runs, volume and bbox checks are
  NOT_CHECKED (exit 3), not PASS.
- Every number in a report comes from a measurement or the Spec.
  Anything unmeasured is NOT_CHECKED, never PASS.
