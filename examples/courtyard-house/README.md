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
