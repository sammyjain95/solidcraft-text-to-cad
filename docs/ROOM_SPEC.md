# RoomSpec

A single room shell as validated data: floor slab, four walls, and
rectangular openings (doors, windows) cut through the walls. See
`src/solidcraft_text_to_cad/room.py` for the schema and the builder,
and `docs/ROOM_TEST_2026-11-28.md` for the live test that proved it.

## Schema (RoomSpec)

- kind: "room"
- name: string
- units: "mm"
- length, width: clear internal dimensions in mm (X, Y)
- wall_thickness: mm, same for all four walls
- wall_height: mm, above the slab top
- slab_thickness: mm
- openings: [{wall: south|north|east|west, kind: door|window,
  width, height, sill, offset}]
  - sill is the height above the slab top. Doors must have sill 0.
  - offset is the centre offset from the wall centre along the wall
    axis, in mm. Default 0 (centred).
- assumptions: [strings, each starting "ASSUMPTION:"]
- missing: [dimension names not stated in the prompt]
- unsupported: [requested features no schema can represent]

## Geometry (FACT: verified live against SolidCraft 0.51.2)

- External footprint is (length + 2t) by (width + 2t), where t is the
  wall thickness. Overall height is slab_thickness + wall_height.
- South wall is y 0..t, north wall is y (W+t)..(W+2t). East and west
  walls span the clear width only, so corners are not double counted.
- Each body is a sketch rectangle on XY plus solid.extrude, with an
  explicit body_name: floor_slab, wall_south, wall_north, wall_east,
  wall_west.
- Each opening is a sketch rectangle plus an extrude cut with
  operation "cut" and direction "positive". The cutter overshoots the
  wall by 100 mm on each face so the cut goes clean through.
- Analytic volumes are exact: for the 4000 x 3000 mm room with 150 mm
  walls, 2700 mm height, 150 mm slab, one 900 x 2100 mm door and one
  1200 x 1200 mm window, the expected total is 7,542,000,000 mm3 and
  the live measured total matched it exactly, per body and in total.

## CLI

```bash
# Plan a room from words (routes automatically from `plan` too)
python -m solidcraft_text_to_cad plan-room "a room 4000 by 3000 mm, 2700 mm high, walls 150 mm thick, slab 150 mm thick, door 900 wide by 2100 high in the south wall, window 1200 wide by 1200 high with a 900 mm sill in the north wall"

# Dry run: print the batch commands, no server needed
python -m solidcraft_text_to_cad build <room-spec.json> --dry-run

# Live build: one atomic batch, then measure, verify, and export
# STEP/STL/GLB plus .sc and screenshots, all in the same session.
# Export is refused when any measured check FAILs.
python -m solidcraft_text_to_cad build <room-spec.json> --export-dir outputs/room-test-v2

# Spec-only verification (DFM rules, no live CAD)
python -m solidcraft_text_to_cad verify <room-spec.json>
```

`export` on a room spec refuses with a message: rooms have no
CadQuery fallback, so export happens through `build --export-dir`.

## Planner rules for rooms

- A prompt mentioning a room, or walls with a door or window, is
  planned as a RoomSpec, never collapsed into a single plate.
- Missing dimensions go in `missing`. The slab thickness, wall
  thickness, and wall height are never invented.
- A door or window whose wall is not stated is placed by default
  (door south, window north) and recorded as an ASSUMPTION.
- Features no schema can represent (roof, ceiling, stairs,
  multi-room layout, door leaf, window frame, glass, plumbing,
  electrical, IFC/BIM) go in `unsupported`. The room shell is still
  built; the unsupported features are flagged, not built and not
  dropped silently. For a mechanical part, a non-empty `unsupported`
  list refuses the build instead.
- A door sill must be 0. Sill plus height must not exceed wall
  height. Openings must fit inside their wall span and must not
  overlap on the same wall.

## Limits

- One room shell only: no roof, ceiling, door leaf, window frame,
  glass, stairs, multi-room layout, or second storey.
- No IFC or BIM export (SolidCraft exports STEP, not IFC).
- No dimensioned drawing output yet.
- Interior camera views are unreliable in SolidCraft headless renders;
  iso and top views are the trusted screenshots.
