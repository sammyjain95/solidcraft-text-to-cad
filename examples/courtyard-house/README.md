# Courtyard house: a single-storey Japanese house, built in Blender as one Python script

This is the house example for the repo. It is NOT built through the
SolidCraft pipeline, and that is deliberate: a whole house with a roof,
shoji, furniture and a garden is outside what the SolidCraft RoomSpec
can represent (roof, door leaf, glass and assemblies are in
`unsupported` there). So the house is built in Blender, as code, one
Python script, every part its own object. The SolidCraft pipeline is
still the right tool for single parts and single room shells.

## The house

14 x 14 m, single storey, 7 x 7 m central courtyard open to the sky,
with a red maple on moss in the middle. Corrected layout, see
`docs/BLUEPRINT_HOUSE.md`: the hand-drawn sketch this started from
had two rooms labelled 3.5 x 3.5 m that were drawn 7 m wide, a
duplicated entry label, and no wall thickness or door and window
sizes, so the build uses the corrected layout, not the sketch labels.

- North wing: Tatami, Bedroom, Bath, Bathroom/WC
- South wing: Entry/Genkan, Living/Dining (7 x 3.5 m), Kitchen
- West wing: engawa walkway along the courtyard plus a west room
- East wing: WC and Wash

Materials, locked across the reference images and the build: charred
cedar, pale plaster, dark standing-seam roof, tatami, washi, wet
stone, red maple on moss.

## Run it

```bash
# Blender 4.2.3 portable, on this VM:
~/workspace/cad/blender/blender-4.2.3-linux-x64/blender -b --factory-startup -P build_house.py
```

Output, in this folder: `house.blend`, `renders/aerial.png`,
`renders/tatami.png`, `renders/veranda.png`. Cycles, 64 samples,
OIDN denoise, 1280x720. `blender` is not on PATH on this VM, use the
full path above. Eevee does not work headless here, use Cycles.

## What is verified (FACT, 2026-11-30, Blender 4.2.3 headless)

1,009 objects, every part its own object. Per-category counts:
cladding 144, floor_board 126, footing 29, furniture 43,
garden_stone 10, glass_door 4, glass_door_frame 10, ground 1,
joist 14, maple 6, moss 1, plate 8, post 84, rafter 136,
roof_panel 8, roof_strip 224, shoji_frame 20, shoji_kumiko 30,
shoji_washi 5, sill 8, tatami 16, tatami_edge 32, tie_beam 8,
wall 42. Checks: 0 objects at the origin, 0 courtyard blockers
above z 0.5, all three camera clearance checks passed.

## The renders, honestly

- `renders/aerial.png`: good. The ring roof with standing seams,
  open courtyard, maple and shoji all read. Cosmetic flaws: roof
  corners have overlapping triangular flaps, and the inner-slope
  seam strips read as white ticks along the inner eaves.
- `renders/tatami.png`: acceptable. Maple, moss, stepping stones,
  shoji and posts read, but the tatami mats are not in frame, and
  the left half is a large blank plaster wall. The maple is five
  low-poly spheres, not real foliage.
- `renders/veranda.png`: a good image, but not the brief's image.
  It reads as a dark walkway ending in a sunlit tatami room, the
  maple is out of frame, and the wet look after rain is subtle.
  From the west engawa the tree is only about 4 m away, so any lens
  aimed at it gives a tree portrait, not a veranda shot.

## True interior renders (2026-11-30)

`render_interiors.py` opens the existing `house.blend` (it does not
rebuild the house) and renders three cameras inside rooms at eye
height, 1.6 m above the floor (z 2.05), with warm interior lights.
Run it the same way as the build script.

- `renders/interior-living.png`: good. Dining table in the
  foreground, chairs, glass doors to the courtyard on the left with
  moss visible through them, doorway to the kitchen on the right.
  Flaws: the chairs read as plain boxes with black slab backs, and
  the glass is milky, so the maple is not visible through it.
- `renders/interior-bedroom.png`: good, after a re-shoot. The first
  version (SW corner looking NE) read badly: the camera sat 0.2 m
  from the bed's corner, so the bed was a cropped white slab and the
  rest was blank plaster wall. `render_bedroom_v2.py` re-shot it from
  the NE corner looking SW across the full bed toward the courtyard
  glass doors, and that is the version in `renders/`. The bed,
  pillow, headboard and glass doors with moss and garden rocks
  beyond all read. Flaw: the glass is milky, so the maple is not
  visible through it, and the pillow is a plain white block.
- `renders/interior-tatami.png`: good. The tatami mats fill the
  lower half with their black edging visible, the low table is in
  the centre, and the window shows the roof strips outside. This
  fixes the old `tatami.png`, where the mats were not in frame at
  all. Flaw: the left half is still mostly blank plaster wall and
  black posts, and the table is a plain brown slab.

## Interactive 3D viewer

`export_glb.py` exports the house to `house.glb` (2.0 MB, 1009
meshes, 20 materials, verified 2026-11-30). The interactive viewer
is the web artifact "Courtyard House 3D Viewer" (slug
`courtyard-house-3d-viewer`): a three.js viewer with the GLB bundled
in, OrbitControls (drag to orbit, scroll to zoom, including going
inside the rooms), and preset view buttons for Aerial, Tatami,
Living, Bedroom and Veranda. The GLB is not committed to the repo
(`*.glb` stays ignored); the viewer artifact carries its own copy.

## Reference images

`reference/` holds the AI-generated reference images this build was
judged against, plus the original hand-drawn plan sketch:
`plan-sketch.webp`, `aerial-reference.webp`,
`tatami-reference.webp`, `veranda-reference.webp`. The prompts that
made them are in `docs/BLUEPRINT_HOUSE.md`. The Blender renders are
a design preview, not the photoreal reference images.

## Assumptions

All of them are listed in the header of `build_house.py`, none hidden:
wall thickness 120 mm, wall height 2700 mm, floor 450 mm above
ground, ridge 4.10 m, eaves 2.90 m, posts 120 mm at 875 mm spacing,
tatami 910 x 1820 mm, shoji kumiko grid 3 x 5, glass doors
900 x 2100 mm, standard furniture sizes. No wall thickness, door or
window size, or ceiling height was in the sketch; the values above
are the builder's choice, stated in the script.

## Simplifications, stated plainly

- Tatami mats are 1.68 x 0.91 m and 1.68 x 0.77 m per cell, not true
  910 x 1820 mm mats, because a 3.5 m room does not divide evenly
  into standard mats.
- The maple is 5 overlapping spheres, not real foliage; the roof
  corners are overlapping panels, not true hips; glass is a flat
  alpha material, not real glazing; the "after rain" look is
  low-roughness floor boards and grey light only, no rain or puddles.
- Two shoji bays are omitted entirely (slid open) rather than
  modelled stacked at the sides.
- `house.blend` (6.3 MB) is a build output and is NOT committed;
  rerun the script to regenerate it.

## Colourful variant (2026-11-30)

The original palette read muted: near-black charred cedar, pale
plaster, dark grey roof, only the red maple and green moss popping.
`recolour_house.py` reassigns every material to a vibrant but still
Japanese palette across the whole house, exterior as well as
interior, and saves `house-colorful.blend` (original untouched).
Terracotta cladding and posts #C1502E, deep teal roof #0F5E6B,
sage plaster #9CAF88, honey-oak floors #D9A45B, teal chairs,
mustard bed, coral pillow, red maple kept red, moss kept green.
Glass is clearer (alpha 0.18, was 0.35). Full before/after table
is printed by the script; 1,009 meshes, 24 materials.

Renders, same cameras as the original: `renders/aerial-colorful.png`
(teal roof, terracotta cladding, genuinely colourful), 
`renders/interior-living-colorful.png` (teal chairs, honey table,
sage walls; right half still a large sage wall and dark doorway),
`renders/interior-bedroom-colorful.png` (mustard mattress, coral
pillow, garden rocks and moss through the glass; maple still not
visible), `renders/interior-tatami-colorful.png` (golden mats, teal
table, sage walls; left half still blank wall and dark posts).
`export_colorful_glb.py` exports `house-colorful.glb` (2.0 MB,
1,009 meshes, 24 materials) for the viewer's Original/Colourful
toggle. `house-colorful.blend` and `house-colorful.glb` are build
outputs and are NOT committed.

## Dollhouse cutaway (2026-11-30)

`render_cutaway.py` hides the roof (368 objects) and the front
(south) outer walls, and renders one isometric shot from the SW
corner, camera (-6, -6, 13.5) looking at (7, 7, 0.5).
`renders/cutaway-colorful.png` and `renders/cutaway.png` (same shot,
original blend) let the two versions compare directly. Every room
reads as a space in both. Honest flaw: the bed and the bath tub
and toilet are low and on the far side, and are not clearly
visible from this angle; they hide behind the courtyard walls.
