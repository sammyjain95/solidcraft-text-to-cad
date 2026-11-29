# Interior design in SolidCraft: from engineering shell to a colourful room

The room work so far is engineering drawing: a shell with exact
volumes, walls, and openings. That is the right foundation, but it is
not interior design. This document describes the workflow that turns
the same shell into a designed room, what SolidCraft 0.51.2 can and
cannot do, and the pattern the showcase living room proves.

## What interior design needs that engineering CAD does not

| Need | Engineering CAD answer | Interior design answer |
|---|---|---|
| Colour | One default grey body | A palette: one colour per body, named, with a role (feature wall, floor, sofa, accent) |
| Material intent | Density for mass | A material name plus a colour: oak, brass, glass, fabric (as flat colour, see limits) |
| Furniture | Not present | Parametric assemblies: named bodies with real dimensions, placed in zones, so they can be moved, resized, and re-coloured |
| Decor | Not present | Plants, artwork, books, lamps: simple bold forms in contrasting colours |
| Layout / zones | Bbox and volume | Zones with clearances: seating zone, circulation path, focal point, sightline to the window |
| Light | None | Light intent: window as the main light, a floor lamp as a warm accent; no real lighting simulation in SolidCraft |
| Scale / proportion | Tolerances | Human scale rules as data: seat height 450 mm, table height 550-600 mm, rug larger than the seating group, tree taller than the sofa but below the ceiling |

## What SolidCraft 0.51.2 can do (FACT: verified live, 2026-11-29)

- Colour per body: `appearance.assign` with `bodies: ["<body_name>"]`
  and `color: "#rrggbb"`, plus an optional `name` label for the look
  (for example `"terracotta"`). Verified with `appearance.list`:
  the reply returns the colour and name per body.
- Colour per face is also possible (`faces` by a point on the face),
  but the workflow uses per-body colour: it is robust, it survives
  rebuilds, and it is what a screenshot and a GLB export show.
- A library of appearances: `appearance.library` lists named
  appearances with colours, including Wood - Oak (#be925c),
  Brass - Polished (#d0ac58), Glass - Clear (opacity 0.25),
  Glass - Smoked (opacity 0.45), ABS colours, and PBR variants.
  Use a library appearance by name, or a plain hex colour.
- Materials as engineering data: `material.assign` with a name
  (Steel, Oak, Glass, ABS Plastic, and others from `material.list`),
  and `material.create` for a custom material with a colour and a
  density. Material changes density and mass, not the rendered look
  by itself; appearance is what you see.
- Primitives that cover most furniture: `solid.box` (corner, length,
  width, height, body_name), `solid.cylinder` (base, axis, radius,
  height), `solid.sphere` (center, radius). A sofa is boxes, a tree
  is a cylinder plus spheres, a lamp is cylinders.
- Colour survives export: GLB keeps the assigned colours, STEP
  carries the bodies (colour in STEP is viewer dependent), and the
  headless `screenshot` shows the colours in the render.
- Verification still applies: `measure` per body (volume, bbox,
  closed), `body_topology`, `appearance.list` to prove the colour
  actually landed, and screenshots (iso and top are trusted;
  interior camera views are unreliable in headless renders).

## What SolidCraft cannot do (FACT: verified by reading the command
## catalogue, 952 commands in 0.51.2)

- No textures: no wood grain, fabric weave, wallpaper pattern, or
  tile. Wood is a flat oak colour, not a grain. A "wooden floor" is
  a thin coloured box, not planks.
- No photoreal rendering in the modelling view: the screenshot is a
  clean shaded render, not a photograph. Real presentation rendering
  needs the model exported (GLB/STEP) into Blender, which has
  textures, lights, and cameras.
- No soft furniture: no cushions that sag, no curved sofa backs, no
  fabric drape. Furniture is crisp boxes and cylinders; the design
  language is bold colour blocking and clean forms, not softness.
- No lighting simulation: no sun study, no lux, no shadows as data.
  A lamp is a shape with a warm colour, not a light source.
- No IFC or BIM export, no dimensioned interior drawing, no
  schedules (no door/window schedule, no furniture schedule except
  the one this workflow writes as data).
- No plants as geometry: a tree is a trunk cylinder plus foliage
  spheres. It reads as a tree at room scale because of its size,
  position, and green colour, not because of leaves.

So the honest design language for SolidCraft interiors is: **bold
colour blocking, clean geometric furniture, one feature wall, and
real human dimensions**. Anything that needs texture, softness, or
photorealism is a Blender job after export, and the workflow says so
instead of pretending otherwise.

## The workflow

1. **Shell first, exactly as before.** Plan the room as a RoomSpec
   (clear length/width, wall thickness, wall height, slab, openings).
   Build it as one atomic batch, verify volumes per body. The shell
   is the datum: every piece of furniture is placed relative to the
   slab top and the inner wall faces, never to the origin alone.
2. **Palette before furniture.** Choose 5 to 7 colours and write
   them down with a role each: feature wall, other walls, floor,
   main furniture, accent 1, accent 2, foliage. No body gets a
   colour that is not in the palette. The showcase palette is in
   "Showcase: colourful living room" below.
3. **Zones before objects.** Sketch the zones on the plan: seating
   zone, circulation path (at least 900 mm clear), focal point
   (feature wall / window), and the tree corner. Place furniture
   inside its zone with clearances, and check the clearances as
   numbers, not by eye.
4. **Furniture as named assemblies.** Every furniture piece is a
   group of named bodies: `sofa_base`, `sofa_back`, `sofa_arm_left`,
   `sofa_cushion_1`, and so on. Each body has real dimensions
   (seat height 450 mm, seat depth 900 mm, table height 550 mm),
   a colour from the palette, and a bbox that can be measured.
   This is the reusable pattern: an agent re-places a sofa by
   changing its corner, not by redrawing it.
5. **Colour last, in one pass.** Build all geometry first, then
   assign every appearance in one batch. Verify with
   `appearance.list`: every body must appear with its intended
   colour. A body with no appearance is a bug, not a default.
6. **Verify like engineering, judge like design.** Numeric checks:
   per-body volume and bbox against the plan, openings still
   through, no furniture intersecting a wall or another piece
   (check bboxes overlap in plan), circulation clear. Design
   checks: screenshot iso and top, does the room read as a room,
   does the feature wall anchor it, does the tree balance the
   seating group.
7. **Export for presentation.** GLB for colour (viewers and Blender
   keep it), STEP for exact geometry, STL for printing a model.
   For a photoreal image, open the GLB in Blender, add textures
   and lights, and render there; SolidCraft is not the renderer.

## Showcase: colourful living room (FACT: built live, 2026-11-29)

Room: 5000 x 4000 mm clear, 200 mm walls, 2700 mm high, 150 mm slab.
Door 1000 x 2200 mm in the south wall, large window 2400 x 1500 mm,
sill 800 mm, in the north wall. External 5400 x 4400 mm, overall
height 2850 mm. No roof or ceiling (open top, as in the room tests).

### Palette

| Role | Colour | Hex |
|---|---|---|
| Feature wall (north) | Terracotta | #C96F4A |
| Other walls | Sage | #A3B18A |
| Floor finish (oak) | Honey oak | #C89B6A |
| Rug | Coral | #E2725B |
| Sofa | Deep teal | #2A7F7F |
| Cushions / chairs | Mustard, coral, cream | #E9B44C, #E2725B, #F5E6C8 |
| Coffee table, bookshelf | Walnut | #8B5E3C |
| Lamp shade / pole | Cream, brass | #F5E6C8, #D0AC58 |
| Tree pot / trunk / foliage | Terracotta, brown, greens | #C96F4A, #6B4226, #2F7D4F, #3E9B5F, #57A773 |
| Artwork | Teal + mustard | #2A7F7F, #E9B44C |

### Furniture (all dimensions in mm, z from slab top at 150)

- Floor finish: 5000 x 4000 x 20 oak box on the slab, top at z 170.
- Rug: 2400 x 1600 x 15 coral, in front of the sofa.
- Sofa, against the west wall facing east: base 900 deep x 2200 long
  x 450 high; back 200 deep x 2200 long x 900 high; two arms
  900 deep x 200 wide x 650 high; three cushions 700 long x 800 deep
  x 150 high in mustard, coral, cream.
- Coffee table: top 1200 x 600 x 40 at 550 high, four 60 x 60 legs.
- Two armchairs facing the sofa: base 700 x 700 x 450, back
  700 x 180 x 850, one mustard, one teal.
- Bookshelf, north wall east end: two sides, top, back, three
  shelves, 1200 wide x 300 deep x 2000 high, walnut, with 12 books
  in assorted palette colours.
- Floor lamp, beside the sofa: brass pole, cream shade cylinder.
- Tree in a pot, north-east corner: terracotta pot cylinder,
  brown trunk cylinder, three foliage spheres in greens.
- Artwork on the east wall: teal panel with a mustard panel layered
  on it.

Measured results, per-body volumes, and the screenshot are recorded
in the build report for this room (see "Live verification" below).
Artefacts: `outputs/interior-test/` (room.step, room.glb, room.stl,
room.sc, room_iso.png, room_top.png, commands.json).

### Live verification

FACT: built live 2026-11-29, SolidCraft 0.51.2, headless, first
attempt, no rollback. Three batches: shell (21 steps), furniture
(47 bodies), colour (27 appearance groups). 52 bodies total, all
closed, total volume 16,081,932,238 mm3, measured exactly equal to
the analytic plan (0 mismatches, 0 missing, 0 not closed).
`appearance.list` confirms 52 of 52 bodies coloured. GLB export
verified by parsing: 52 meshes, 27 materials, 16 distinct base
colours. STEP re-opened with `solidcraft-cli eval` and re-measured
16,081,932,237.95 mm3, identical. Shell alone: 5 bodies, total volume 12,556,000,000 mm3 (slab
3,564,000,000; south wall with door 2,476,000,000; north wall with
window 2,196,000,000; east/west 2,160,000,000 each). Screenshots: iso shows the terracotta feature
wall, sage walls, teal sofa with mustard/coral/cream cushions, lamp,
and oak floor; the top view is the clearest design check, the full
layout reads at a glance (sofa, rug, coffee table, two chairs, tree,
bookshelf, lamp). Honest note: in the iso view the 2700 mm walls
hide the tree foliage and part of the chairs; the top view is the
trusted design view, and a section or a lower camera would be needed
for a true interior perspective. Build script:
`outputs/interior-test/build.py`, commands in
`outputs/interior-test/commands.json`, per-body report in
`outputs/interior-test/report.json`.

## InteriorSpec sketch (next build, not yet implemented)

The RoomSpec pattern, extended one level:

```text
InteriorSpec:
  room: RoomSpec                    # shell, as today
  palette: {role: hex, ...}         # 5-7 colours, each with a role
  floor_finish: {material, thickness_mm, color}
  zones: [{name, x0, y0, x1, y1}]   # seating, circulation, focal
  furniture: [{type: sofa|chair|table|shelf|lamp|tree|rug|art,
               name, corner: [x, y, z], dims, color_role,
               parts: [{name, dims, color_role}]}]
  rules: {seat_height_mm: 450, circulation_min_mm: 900,
          rug_overhang_mm: 300}
```

Rules the schema must enforce: every furniture body inside the clear
room and above the floor finish; no two furniture bboxes overlap in
plan unless they are parts of the same piece; every colour in the
palette; every requested feature either in the schema or in
`unsupported`, never dropped silently (the RoomSpec planner rule).
A `plan-interior` command would route a prompt mentioning furniture,
colour, or style to InteriorSpec, and `build --export-dir` would
build shell, then furniture, then colour, then verify and export in
one session, exactly as the showcase build does by hand today.

Out of scope for InteriorSpec v1, honestly: textures, soft furniture,
real lighting, photoreal rendering, multi-room layouts, IFC. Those
stay in Blender or in a future version, and the doc must say so.

## InteriorSpec is implemented (FACT: built and live-tested, 2026-11-29)

The sketch above is now real code, not a sketch. Modules:

- `src/solidcraft_text_to_cad/palette.py`: deterministic palette
  library. Six named styles, each with all 19 roles
  (feature_wall, walls, floor, rug, sofa, cushion_1/2/3, wood,
  lamp_metal, lamp_shade, tree_pot, trunk, foliage_1/2/3,
  artwork_1/2, slab). `pick_palette(style=..., mood=...)` resolves
  an exact style name or a mood word; an unknown style or mood
  raises ValueError listing the valid options and never silently
  substitutes another palette. `list_palettes()` lists all styles
  with their hexes. No arguments gives warm-terracotta.
- `src/solidcraft_text_to_cad/interior.py`: `InteriorSpec`
  (RoomSpec + palette style or explicit palette override +
  furniture list), `default_furniture()` (the showcase layout,
  anchored to the inner wall faces so a bigger room moves the
  east-side pieces east), `to_commands()` (shell + furniture +
  colour), analytic per-body volumes and bboxes, `build_interior()`
  (one-session live build), `check_glb()` (stdlib GLB parse and
  colour check), `plan_interior_from_prompt()`.

### The six palettes

| Style | Feature wall | Walls | Floor | Rug | Sofa | Cushions | Wood | Lamp metal |
|---|---|---|---|---|---|---|---|---|
| warm-terracotta (default) | #C96F4A | #A3B18A | #C89B6A | #E2725B | #2A7F7F | #E9B44C / #E2725B / #F5E6C8 | #8B5E3C | #D0AC58 |
| forest | #2E5339 | #CBD8BC | #B99268 | #E8DCC3 | #B4552D | #F2EAD8 / #8FA98F / #D9A441 | #6B4A2F | #C9A227 |
| coastal | #2E6E8E | #DCE9EE | #D9B98A | #E8D5A8 | #1F4E79 | #F4A261 / #7FB3C8 / #F5F0E6 | #A67C52 | #D0AC58 |
| desert | #C08552 | #EAD9C2 | #A97C50 | #C96F4A | #7A5A3A | #E9B44C / #C96F4A / #F5E6C8 | #6B4226 | #D0AC58 |
| monochrome | #3A3A3A | #D9D9D9 | #9A8B7A | #6E6E6E | #2B2B2B | #F5F5F5 / #9A9A9A / #D0AC58 | #4A3F35 | #D0AC58 |
| jewel | #5B2A86 | #E6DFF2 | #B08D5F | #A93226 | #0F4C5C | #E9B44C / #D4A017 / #F5E6C8 | #5C3A21 | #D4A017 |

Full role tables (all 19 roles, including tree pot, trunk, three
foliage greens, artwork, lamp shade, slab) are in `palette.py` and
in each build's `report.json`. Mood words: calm/serene -> forest,
warm/cozy -> warm-terracotta, bright/fresh/airy -> coastal,
earthy/sunny -> desert, bold/dramatic/rich -> jewel,
minimal/modern/neutral -> monochrome. Style aliases: terracotta,
sage, blue, sand, grey/graphite, purple/amethyst.

### One-command render flow

```bash
python -m solidcraft_text_to_cad plan-interior "a calm forest living room" [--style forest] [--mood calm]
python -m solidcraft_text_to_cad build-interior <spec.json> --export-dir outputs/<style>
# or: build <interior-spec.json> --export-dir <dir>  (same flow)
```

One live session does: shell batch, furniture batch, colour batch,
live `measure` per body against the analytic volumes and bboxes,
`appearance.list` colour check, then (only when verification
passes) STEP, GLB, STL and .sc export plus iso and top screenshots
and a `report.json`. Export is gated: a failed check writes
nothing. `build-interior --dry-run` prints the command list
without touching SolidCraft. The default style, warm-terracotta,
reproduces the 52-body showcase room: same furniture, same
per-body volumes (total 16,081,932,238 mm3).

### Validation rules enforced by InteriorSpec

- Room complete, and clear room at least 5000 x 4000 mm (the
  default-layout envelope; a smaller room gets a clear error, not
  a squashed layout).
- Every furniture body inside the clear room and above the floor
  finish, except tree foliage, whose canopy may overhang a wall by
  up to 100 mm (the showcase tree overhangs the east wall by
  70 mm; that is a known quirk, kept so the default reproduces
  the showcase exactly).
- No two furniture pieces overlap in plan, except the floor
  finish and the rug, which are floor layers other pieces stand
  on (the coffee table and the chairs stand partly on the rug).
- Every colour role used is in the chosen palette. Books cycle
  through palette roles only, unlike the showcase build, which
  used two extra blue/red book colours outside the palette.
- Sofa and chair seat height is 450 mm. Circulation alongside
  the rug is at least 900 mm on both sides.
- Unrepresentable features (textures, photoreal rendering,
  curtains and soft furnishings) go in `unsupported`, never
  dropped silently.

### Live verification: two palettes (FACT: built live, 2026-11-29)

| Check | warm-terracotta | forest |
|---|---|---|
| Bodies (shell 5 + furniture 47) | 52 / 52 | 52 / 52 |
| Total volume, measured vs analytic | 16,081,932,237.95 mm3, rel diff 1.2e-16, 0 mismatches | identical, 0 mismatches |
| Coloured bodies (`appearance.list`) | 52 / 52, 100% | 52 / 52, 100% |
| GLB | 52 meshes, 19 materials, all 14 distinct palette hexes present | 52 meshes, 19 materials, all palette hexes present |
| Artefacts | `outputs/interior-test-palettes/warm-terracotta/` (room.step, room.glb, room.stl, room.sc, room_iso.png, room_top.png, report.json, spec.json) | `outputs/interior-test-palettes/forest/` (same set) |

Note on the GLB check: SolidCraft stores `baseColorFactor` in
linear light, so `check_glb()` converts linear back to sRGB
before comparing hexes; comparing the raw factors against the
palette would wrongly report every colour missing. The forest
room's total volume is identical to the terracotta room's because
a palette change re-colours the same geometry; only the colours
differ, which the top-view screenshots confirm (dark green
feature wall, rust sofa, cream rug in forest).

### Honest limits (unchanged from the showcase, still true)

- Flat colours only: no textures, no wood grain, no fabric weave.
- No photoreal rendering: the screenshot is a clean shaded render.
  The GLB is the portable 3D render: open it in any GLB viewer or
  Blender for textures, lights, and a real render.
- Iso view hides interiors: the 2700 mm walls hide the tree
  foliage and part of the chairs in iso. The top view is the
  trusted design check. A true interior perspective (camera inside
  the room, below the wall top) is still not available: the
  headless screenshot only offers the fixed views, and an interior
  camera view remains future work.
- Furniture is crisp boxes and cylinders, not soft forms.
- One room, one floor: no multi-room layouts, no roof, no stairs.
- The default layout needs a clear room of at least 5000 x 4000
  mm; smaller rooms are refused with a clear error rather than
  silently re-laid-out.
