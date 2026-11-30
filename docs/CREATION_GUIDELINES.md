# Guidelines for creating things like this, learned the hard way

Date: 2026-11-30. Source: the whole exercise from 2026-11-28 to
2026-11-30, building the SolidCraft text-to-CAD super-repo, the
interior rooms, the Blueprint courtyard house in Blender, its
renders, and its interactive viewer. Every rule below cost us a
failed run, a bad render, or a wrong claim. Follow them before
building, not after. The step-by-step procedure this file's rules
belong to is `docs/3D_CREATION_PROCEDURE.md`: that file says what
to do, this file says what not to do and why.

## 1. Read the plan into numbers before you build anything

- Trust dimension labels over pixels. A generated sketch can draw a
  room twice its label and still look plausible.
- List every room with its corners in metres, every wall with its
  thickness, every door and window with width and height, and every
  piece of furniture with where it stands.
- Then list what does not add up, in writing, before any build.
  In our case: Bathroom labelled 3.5 x 3.5 m drawn 7 m wide,
  Living / Dining labelled 3.5 x 3.5 m drawn 7 x 3.5 m, Entry /
  Genkan drawn twice, two areas with no labels at all, no wall
  thickness, no door or window sizes, no heights, and a "BED" box
  in the Bathroom.
- Do not build from a flawed plan. Build from a corrected layout,
  and write down that the corrected layout is the source of truth,
  not the sketch.

## 2. Never invent a number silently

- A missing dimension is a question or an explicit ASSUMPTION,
  never a quiet default. List every assumption in the header of
  the build script, with the value and the reason.
- Label substantive claims FACT, ASSUMPTION, or INFERENCE. Mark
  unverified figures UNVERIFIED. Never fill a gap with an estimate
  and then quote it as if it were measured.
- If a prompt asks for something the schema cannot represent
  (roof, stairs, door leaf, glass, gears, threads, assemblies),
  put it in `unsupported`, never drop it silently. A planner that
  collapses a room prompt into a single plate with `missing: []`
  is a bug, not a simplification. We shipped that bug once, then
  fixed it with RoomSpec.

## 3. Determinism and naming

- No randomness anywhere. Same prompt, same Spec, same commands,
  same build.
- Every part is its own object, named by category. If a count is
  claimed, it must be countable: footings, sills, joists, posts,
  plates, tie beams, rafters, roof strips, cladding boards, floor
  boards, tatami mats with their black edging as separate objects,
  shoji frames with every kumiko strip as its own object, glass
  doors, furniture, garden stones.
- Units are millimetres in the CAD pipeline, metres in the Blender
  house script. Say which, in the file header. Z is up.

## 4. Verify like engineering, judge like design

- Verification is gated and numeric: measured volume, bbox, hole
  count, topology, colour coverage, GLB mesh and material counts.
  Exit codes 0 pass, 1 fail, 3 not checked. Export is refused on
  any FAIL. Never edit a report to pass, never widen a tolerance
  to make a failure pass. A vision pass never overrides a numeric
  FAIL.
- A live test beats a dry run. The repo's first live SolidCraft
  test found 8 bugs the dry runs never showed, including the most
  dangerous one: a failed batch returning exit 0.
- Check the thing yourself, with your own eyes, before reporting
  it. View every render. Read back every file you push. Check
  Gmail Sent before reporting a hold. A reported hold has
  repeatedly turned out to have gone out already.
- Say plainly when a render is bad. "Acceptable" is a verdict,
  not a shrug: say what is in frame, what is missing, and what
  the flaw is. The tatami mats not being in frame, the maple
  filling the frame, a blank plaster wall taking half the shot,
  milky glass hiding the maple, chairs reading as plain boxes,
  these are all findings, not footnotes to hide.

## 5. Blender, headless, on this VM

- `blender` is not on PATH. Use the portable Blender 4.2.3 at
  `~/workspace/cad/blender/blender-4.2.3-linux-x64/blender`.
- Eevee does not work headless here (missing libEGL). Use Cycles,
  64 samples, OIDN denoise, 1280x720 as the standard.
- Create materials AFTER the factory-settings scene reset, or
  the reset deletes them. This cost us a full failed run.
- Black render means the camera is inside an object, or aiming
  through a solid wall or a closed shoji panel. Do a clearance
  check before rendering, and re-aim through an open bay instead
  of rendering black twice.
- A tie beam, a rafter, or any member must not cross an open
  courtyard. Check for courtyard blockers above z 0.5 before
  rendering.
- Scale the hero object to the room, not to the frame. The maple
  at foliage r 1.5 m filled both interior shots; at r 1.05 m it
  still dominates from 4 m away. From the west engawa the tree is
  only about 4 m away, so any lens aimed at it gives a tree
  portrait, not a veranda shot. Choose the camera for the shot
  you want, do not aim at the maple and hope for a veranda.
- Cameras inside rooms go at eye height, about 1.6 m above the
  floor, with warm interior lights added, or the room reads dark
  and empty. And check the distance to the nearest furniture: a
  camera 0.2 m from a bed corner turns the bed into a cropped
  white slab. Re-shoot from the other corner if the first angle
  fails, and say you did.
- Flat colours are a choice, and they look like it. Principled
  BSDF flat colours give clean shaded renders, not photographs.
  No wood grain, no tatami weave, no fabric, no real glass: glass
  is a flat alpha material and reads milky, the maple is five
  overlapping spheres, roof corners are overlapping panels, not
  true hips. If the brief wants photoreal, say so up front and
  budget for textures, lighting, and real glazing. Do not call a
  flat-colour render photoreal.
- Tatami mats do not divide a 3.5 m room evenly into standard
  910 x 1820 mm mats. State the actual mat size used, do not
  claim standard mats.
- Two shoji bays slid open are omitted, not modelled stacked.
  Say that, do not let the viewer assume they are there.

## 6. Reference images and prompts

- Keep the material lock identical across every prompt for one
  house: charred cedar, pale plaster, dark standing-seam roof,
  tatami, washi, wet stone, red maple on moss. One changed
  material in one prompt breaks the set.
- Keep the reference images next to the build, with the prompts
  that made them, in the same folder. A render judged against a
  reference nobody can see is unverifiable.
- The Blender renders are a design preview, not the photoreal
  reference images. Say which is which, every time.

## 7. The interactive viewer

- Export to GLB and verify it: mesh count, material count, and
  that the courtyard stays open. Our export was 2.0 MB, 1,009
  meshes, 20 materials.
- Bundle the GLB into the viewer itself. Never link to a local
  path the browser cannot reach.
- Preset camera flights must be verified by actually driving
  them. A preset that shares code with a verified one is
  unconfirmed, not verified. Say which presets were clicked live
  and which were not.
- State the limits in the viewer's own caption: flat colours,
  not textures; maple is five spheres. The user should not have
  to discover that by orbiting.
- Minimum zoom must let the user push inside the rooms, or the
  viewer is just an exterior turntable with extra steps.

## 8. Pushing to GitHub from this VM

- `git push` does not work here (no credential helper). Bulk
  `push_files` fails 403. The route that works is the single-file
  contents API, one file per commit, verified by read-back: blob
  SHA must match local `git hash-object`.
- The contents API takes text only. It states not to base64-encode,
  and it builds a UTF-8 snapshot. Binary files (PNG, WebP, GLB)
  cannot go up through it without corruption, so do not attempt
  them there. Binaries need `git push` from a machine with
  credentials, or the GitHub web UI upload.
- `.github/workflows/ci.yml` is blocked 403 on the contents API
  too, because the GitHub App installation lacks the `workflows`
  permission. Do not keep retrying it. The file goes in manually
  on github.com, or the permission gets granted.
- Content pushed as separate per-file commits matches local HEAD
  file by file, but the commit history differs. Say that, do not
  claim the local commit is on GitHub.
- Keep `*.blend` and `*.glb` out of the repo by design. They are
  build outputs. The script regenerates the blend, the viewer
  carries its own GLB copy.

## 9. Tokens and cost, honestly

- There is no per-task token meter. The usage record gives
  input and output per agent, and input is gross: every turn
  re-sends the whole context, so the same tokens are counted
  again and again. Quote both numbers and say which is which.
  In this exercise, this chat's tree totalled about 89.7M input
  tokens gross and 319k output tokens, while the unique content
  in the window was about 234k tokens.
- Image generations and Blender renders are compute, not tokens
  in the same sense. Do not fold them into a token total.

## 10. When the user corrects you, or stops you

- Accept a correction plainly and answer from the corrected
  referent, without defending the first reading. SolidCraft is
  not ArtCraft. The Bathroom is 3.5 x 3.5 m, not 7 m wide.
  The 12 November Emcure nudge was sent, not draft-only.
- On a Stop, halt at once, confirm only what stopped and what
  cannot be undone, then wait without proposing a next step.
  On "forget that for now", halt and do not restart without an
  explicit instruction.
- A terse green light ("go ahead", "build it", "yes, both") is
  complete authorisation for exactly what was proposed. Do not
  re-ask, do not invent new restrictions, and do not narrow it
  after the fact.
- When a figure or a plan needs the user's call before it can
  move, put the question to them plainly instead of deciding for
  them. SketchUp-like app size, HVS Phase 3 fee, wall thickness:
  all of these were his call, not ours.

## 11. The colourful variant: a colour lock must cover the whole house

Why the original courtyard house read muted: its palette was a
deliberately restrained Japanese one, near-black charred cedar,
pale plaster, dark grey roof, so only the red maple and the green
moss popped, while the rooms read beige. The room was colourful
(the furnished interior test) and the house was not, because the
colour lock stopped at the room.

- A colour lock must cover the WHOLE house, exterior as well as
  interior, not just the room. Cladding, posts, plates, roof,
  plaster, floors, shoji, furniture: every material category
  changes, or the frame stays muted and only the furniture pops.
- A variant is a new lock, not a tweak. The colourful variant
  (`recolour_house.py`, `house-colorful.blend`) uses terracotta
  cladding and posts, a deep teal roof, sage plaster, honey-oak
  floors, teal chairs, a mustard bed and a coral pillow, with the
  red maple kept red and the moss kept green.
- Recolour procedure: open the original blend, reassign materials
  (plus object-level furniture accents), save as
  `house-colorful.blend`, never overwrite the original. Print a
  before/after material table (old sRGB hex to new sRGB hex) so
  the change is auditable. Render the same four shots as the
  original, same cameras, so the two versions compare directly.
- Judge a render on the whole frame, not just the room. The
  colourful aerial is genuinely colourful; the colourful tatami
  shot is still half blank sage wall. A colourful room inside a
  muted frame is still a muted render.

## 12. Bounded edits: one change at a time

- Every edit is one change at a time, with three parts: where is
  the change, what replaces it, what must remain.
- Approve one edit, then use the approved version as the next
  reference. Never edit a rejected output repeatedly; restart
  from the original.
- Branch alternatives from the same original, so comparisons
  stay fair. Label versions (original, colourful, cutaway), and
  never let two variants share a filename.
- This applies to renders, to the viewer, and to the docs: one
  change, one approval, one new reference.

## 13. The short version, for the next build

1. Read the plan into numbers. List what does not add up.
2. List every assumption. Invent nothing silently.
3. Build deterministic, every part its own named object.
4. Verify numerically, then look at it yourself.
5. Cameras inside, at eye height, with lights, clearance-checked.
6. Say what is flat, milky, missing, or out of frame. Plainly.
7. Push text file by file with SHA read-back. Binaries by web
   upload or real git push, never through the text API.
8. If it is not verified, say it is not verified.
9. Colour must cover the whole house, not just the room.
10. One edit at a time: where, what replaces it, what remains.
