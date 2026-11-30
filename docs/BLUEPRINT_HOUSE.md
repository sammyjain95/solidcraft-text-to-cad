# Blueprint courtyard house: plan reading, prompts, and Blender build

Date: 2026-11-30. Tool: Blueprint skill (Nyxera0x/blueprint, MIT),
installed at `~/.claude/skills/blueprint/` by direct clone after
`npx skills add Nyxera0x/blueprint -g -a claude-code` hung with no
output for over two minutes. Asset fetch for the courtyard house
completed cleanly: 15 Poly Haven models and 15 textures, 2.0 GB, in
`~/.blueprint/polyhaven/`. No Blueprint build has been run yet; this
house was built with a hand-written Blender script instead, in the
Blueprint style (house as code, every part its own object).

## The plan, read into numbers before building anything

Source: the hand-drawn sketch in
`examples/courtyard-house/reference/plan-sketch.webp`, generated
from the prompt below. Scale: trust the dimension labels over the
pixels. Outer size labelled 14 m x 14 m, scale written 1:100.
The plan is on a 3.5 m module, 4 x 3.5 m = 14 m. Courtyard labelled
7 m x 7 m, which is 2 modules. Origin: south-west corner = (0, 0),
x east, y north, metres.

Rooms, from the labels:

| Room | Corners (x, y) | Labelled size | Drawn size |
|---|---|---|---|
| Tatami Room | (0, 10.5) to (3.5, 14) | 3.5 x 3.5 m | 3.5 x 3.5 m, OK |
| Bedroom | (3.5, 10.5) to (7, 14) | 3.5 x 3.5 m | 3.5 x 3.5 m, OK |
| Bathroom | (7, 10.5) to (14, 14) | 3.5 x 3.5 m | 7 x 3.5 m, wrong |
| Courtyard | (3.5, 3.5) to (10.5, 10.5) | 7 x 7 m | 7 x 7 m, OK |
| Living / Dining | (3.5, 0) to (10.5, 3.5) | 3.5 x 3.5 m | 7 x 3.5 m, wrong |
| Kitchen | (10.5, 0) to (14, 3.5) | 3.5 x 3.5 m | 3.5 x 3.5 m, OK |
| Entry / Genkan | (0, 0) to (3.5, 3.5) | 3.5 x 3.5 m | 3.5 x 3.5 m, OK |
| West corridor / engawa | (0, 7) to (3.5, 10.5), hatched | no label, no size | about 3.5 x 3.5 m |
| East middle, WC + sink | (10.5, 3.5) to (14, 10.5) | no label, no size | about 3.5 x 7 m |

Walls: wall thickness is not labelled anywhere, unknown. The pen
lines are just thick strokes. Do not assume a number.

Doors and windows: sliding doors, marked "SD / SHOJI", on all four
courtyard sides. Width and height not labelled. Front door on the
south wall at the Entry / Genkan, width and height not labelled.
Door swing arcs are drawn at the Bedroom, Bathroom, WC and Kitchen,
no widths given. Windows are small rectangles on the north and east
outer walls, no widths, heights, or sill heights.

Furniture shown: Living / Dining has one rectangular table with
4 chairs. Kitchen has a 4-burner stove on the south wall and a sink
on the east wall. The WC area has one toilet and one small sink.
The Bathroom has a box labelled "BED" at the top of the room, almost
certainly a mislabel. Tatami Room, Bedroom and Courtyard have no
furniture, except the maple tree in the centre of the courtyard,
roughly (7, 7).

What does not add up:

1. Bathroom is twice its label. Label says 3.5 x 3.5 m, drawing is
   7 m wide. Either the room is 7 m wide or there is a missing wall
   at x = 10.5.
2. Living / Dining is twice its label. Same problem, label
   3.5 x 3.5 m, drawing 7 x 3.5 m.
3. Entry / Genkan is drawn twice. The label and the 3.5 x 3.5 m
   dimension appear twice, stacked, for the same cell.
4. Two areas have no labels at all. The west engawa strip and the
   east WC block have no room names and no dimensions.
5. No wall thickness, no door or window sizes, no heights. A build
   needs wall thickness, door widths and heights, window widths,
   sill heights and ceiling height. None of these are in the drawing.
6. The "BED" in the Bathroom. Either the bed belongs in the Bedroom
   and was drawn in the wrong room, or that box is a bath and is
   mislabelled.
7. Room count vs module. The 4 x 4 module gives 16 cells. Counting
   the courtyard as 4 cells, the labelled rooms only account for
   12 cells clearly. The other 4 cells are the unlabelled west and
   east strips.

The build uses the corrected layout: Bathroom 3.5 x 3.5 m in the
north-east corner, Living / Dining 7 x 3.5 m, west wing as an engawa
walkway plus a west room, east wing as WC and Wash. See
`examples/courtyard-house/build_house.py` for the exact corrected
layout and every assumption.

## Image prompts

The sketch prompt, as given:

```
Hand-drawn floor plan of a single-storey Japanese courtyard house,
14 x 14 m, a 7 x 7 m courtyard with a maple. Black pen on off-white
paper, shot straight down on a desk. Dimension lines with numbers,
room labels in English capitals, sliding doors drawn on the courtyard
side. Sparse, like an architect's quick sketch.
```

The finished-house prompts, one per view, same material lock in all
three: charred cedar, pale plaster, dark standing-seam roof, tatami,
washi, wet stone, red maple on moss.

1. High over one corner:

```
Finished single-storey Japanese courtyard house, 14 x 14 m with a
7 x 7 m central courtyard, high aerial view over one corner looking
down at the whole house. Materials: charred cedar walls, pale
plaster, a dark standing-seam roof, tatami, washi sliding doors, wet
stone, a red maple on moss in the courtyard. Photorealistic
architectural photograph, soft overcast daylight, no people, no text.
```

2. Inside the tatami room looking out at the maple:

```
Finished single-storey Japanese courtyard house, interior view inside
the tatami room looking out through open washi sliding doors at a red
maple on moss in the 7 x 7 m courtyard. Materials: charred cedar,
pale plaster, a dark standing-seam roof visible outside, tatami floor,
washi sliding doors, wet stone in the courtyard, a red maple on moss.
Photorealistic architectural photograph, soft daylight, no people,
no text.
```

3. Along the veranda after rain:

```
Finished single-storey Japanese courtyard house, view along the
wooden veranda after rain, looking down the engawa toward the
courtyard. Materials: charred cedar, pale plaster, a dark
standing-seam roof, tatami visible through washi sliding doors, wet
stone glistening, a red maple on moss in the courtyard.
Photorealistic architectural photograph, soft grey light after rain,
reflections on wet wood and stone, no people, no text.
```

The generated reference images are in
`examples/courtyard-house/reference/`. All three hold the materials
well; the veranda shot is the strongest.

## The Blender build

One script, `examples/courtyard-house/build_house.py` (689 lines,
plain bpy, no kit dependency), written after reading the Blueprint
skill's SKILL.md and `houses/courtyard/build.py` for conventions,
but not copied from them. Run headless with the portable Blender
4.2.3 at `~/workspace/cad/blender/blender-4.2.3-linux-x64/blender`;
`blender` is not on PATH on this VM. Eevee does not work headless
here (missing libEGL); Cycles is the engine.

Verified 2026-11-30: 1,009 objects, every part its own object,
per-category counts in `examples/courtyard-house/README.md`.
Checks: 0 objects at the origin, 0 courtyard blockers above z 0.5,
all three camera clearance checks passed. Renders are Cycles,
64 samples, OIDN, 1280x720, in `examples/courtyard-house/renders/`.

What went wrong and was fixed: materials were created before the
factory-settings reset, which deleted them; the tatami and veranda
shots first came out pure black because the cameras aimed through a
solid partition wall and a closed shoji panel; a tie beam crossed
the open courtyard at ceiling height; the maple was far too big
(foliage balls r 1.5 m) and filled both interior shots; a runtime
restart killed a run midway. The veranda shot still failed twice
aiming at the maple, and the final shot looks north along the
walkway instead, with the maple out of frame. That limitation is
written into the script.

## What is still open

- No Blueprint build has been run yet. The courtyard asset fetch is
  done, but no house has been built with the Blueprint skill itself.
- The renders are a design preview, not the photoreal reference
  images. The maple is five spheres, the roof corners are
  overlapping panels, not true hips, and the veranda shot does not
  show the maple.
- A true interior camera view inside the tatami room with the mats
  in frame, and a veranda shot with the maple in frame, both still
  need a re-aim, not a rebuild.
- The sketch flaws are not fixed in the sketch itself. Regenerate
  it cleaner only if a build misreads it; the corrected layout in
  the script is the source of truth for now.
