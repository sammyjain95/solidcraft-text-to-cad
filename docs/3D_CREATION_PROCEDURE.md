# 3D creation procedure: the methodology, step by step

Date: 2026-11-30. This is the procedure actually followed, in
order, for every 3D thing in this repo, from a single bracket to
the whole courtyard house. The rules behind it, and the mistakes
that taught them, are in `docs/CREATION_GUIDELINES.md`. Read both:
this file says what to do, that file says what not to do and why.

## 0. Choose the pipeline first

| What you are making | Pipeline | Why |
|---|---|---|
| A single part: bracket, plate, enclosure, holes, fillets, chamfers | SolidCraft, via the repo CLI (`plan`, `build`, `verify`, `export`) | Parametric, measured volume, gated export, STEP + GLB |
| A single room shell: slab, four walls, door and window openings | RoomSpec, via `plan-room` and `build --export-dir` | Same gated verification, per-body volumes |
| A furnished room, one palette, one layout | InteriorSpec, via `plan-interior` and `build-interior` | Shell + furniture + colour in one session, 52 bodies verified |
| A whole house: roof, shoji, furniture, garden, multiple rooms | Blender, one Python script, every part its own object | SolidCraft cannot represent roofs, door leaves, glass, or assemblies; those go in `unsupported` there, so do not force it |
| A house from a sketch or reference images, built as a film | Blueprint skill (`~/.claude/skills/blueprint/`, `/blueprint`) | House as code in Blender, with assets; no Blueprint build has been run yet in this repo, so treat it as unproven here |

Do not choose the pipeline after building. A whole house started
in SolidCraft will stall at the roof; a single part built in
Blender loses the measured-volume gate.

## 1. Read the source into numbers

Input: a prompt in words, a sketch, a reference image, or all three.
Output: a written plan, before any geometry.

1. Find the scale. Trust dimension labels over pixels.
2. List every room with its corners in metres, every wall with
   its thickness, every door and window with width and height,
   every piece of furniture with where it stands.
3. List what does not add up, in writing. See
   `docs/BLUEPRINT_HOUSE.md` for the worked example: two rooms
   drawn twice their labels, a duplicated entry, unlabelled areas,
   no wall thickness, no door or window sizes, a "BED" in the
   Bathroom.
4. Write the corrected layout, and name it the source of truth.
   The sketch is not the source of truth after this point.
5. List every assumption, with the value and the reason, in the
   build script header. Nothing hidden. Wall thickness 120 mm,
   wall height 2700 mm, floor 450 mm above ground, ridge 4.10 m,
   tatami 910 x 1820 mm, shoji kumiko grid 3 x 5: all of these
   were assumptions in the courtyard house, because none of them
   were in the sketch.

Exit criterion: a reader who has never seen the sketch can rebuild
the layout from your numbers alone. If they cannot, the plan is
not finished.

## 2. Fix the material lock

Write the material list once, use it everywhere, change it
nowhere without saying so. For the courtyard house: charred cedar,
pale plaster, dark standing-seam roof, tatami, washi, wet stone,
red maple on moss. The same lock goes in the image prompts, the
Blender materials, and the viewer caption. One changed material
in one prompt breaks the set.

For reference images, write one prompt per view, with the material
lock in every prompt. The courtyard house prompts are in
`docs/BLUEPRINT_HOUSE.md`: high over one corner, inside the tatami
room looking out at the maple, along the veranda after rain.
Keep the generated reference images next to the build, in
`examples/courtyard-house/reference/`, with the prompts that made
them.

## 3. Plan (SolidCraft pipeline only)

```bash
pip install -e .
python -m solidcraft_text_to_cad doctor
python -m solidcraft_text_to_cad plan "<prompt>"
python -m solidcraft_text_to_cad plan-room "<prompt>"
python -m solidcraft_text_to_cad plan-interior "<prompt>" [--style forest] [--mood calm]
```

Deterministic extraction first, LLM prompt second. Missing
dimensions go in `missing`, never invented. Unrepresentable
features go in `unsupported`, never dropped silently. Save the run
folder (`prompt.md`, `spec.json`) before building. One Spec per
part, one active design at a time, explicit `body_name`, mm, Z up.

Exit criterion: the Spec validates, and every missing dimension
is either asked about or recorded as an explicit assumption.

## 4. Build

### 4a. SolidCraft part, room, or interior

```bash
python -m solidcraft_text_to_cad build <spec.json> --dry-run
python -m solidcraft_text_to_cad build <spec.json>
python -m solidcraft_text_to_cad build <room-spec.json> --export-dir outputs/room
python -m solidcraft_text_to_cad build-interior <interior-spec.json> --export-dir outputs/interior
```

One atomic MCP batch. Check command names with `list_commands`
and `describe_command` first; tool names move fast between
releases. On batch failure SolidCraft rolls back; read the error,
fix the Spec, rebuild. Do not resend blindly. Per-call timeout
is over 330 s; long calls may return `pending` or `running`, wait,
never resend the same call.

### 4b. Blender house (whole house only)

```bash
~/workspace/cad/blender/blender-4.2.3-linux-x64/blender -b --factory-startup -P build_house.py
```

Blender is not on PATH on this VM; use the portable 4.2.3 path
above. Eevee does not work headless here; the script uses Cycles.
One self-contained Python script, plain bpy, no kit dependency.
Every part is its own object, named by category: footings, sills,
joists, posts, plates, tie beams, rafters, roof strips, cladding
boards, floor boards, tatami mats with black edging as separate
objects, shoji frames with every kumiko strip as its own object,
glass doors, furniture, garden stones, maple, moss.

Order inside the script: materials AFTER the factory-settings
scene reset (the reset deletes materials made before it), then
ground and footings, then structure (sills, joists, posts, plates,
tie beams, rafters), then roof (panels, standing-seam strips),
then walls and cladding, then floors and tatami, then shoji and
glass, then furniture, then garden and maple. A tie beam must
never cross the open courtyard; build it in segments over the
wings only.

Output: `house.blend` in the same folder. `house.blend` is a build
output and is NOT committed; rerun the script to regenerate it.

Exit criterion: the script exits 0, prints per-category object
counts, and the total matches the plan. The courtyard house is
1,009 objects. Checks: 0 objects at the origin, 0 courtyard
blockers above z 0.5.

## 5. Verify (gated, numeric)

SolidCraft pipeline:

```bash
python -m solidcraft_text_to_cad verify <spec.json>
python -m solidcraft_text_to_cad export <spec.json> --output outputs/part.step
```

Measured volume, bbox, and hole count against the Spec, DFM
rules as data, screenshot review. Exit codes 0 pass, 1 fail,
3 not checked. Export is refused on any FAIL. A report with
NOT_CHECKED volume or bbox is not a pass. A vision pass never
overrides a numeric FAIL.

Blender house: the script itself prints the counts and the
checks above. There is no measured-volume gate for a whole house
in Blender; the gate is the object count, the courtyard check,
and the renders in step 6. Say that plainly, do not claim a
SolidCraft-style verification for the Blender build.

## 6. Render

Standard: Cycles, 64 samples, OIDN denoise, 1280x720.

### 6a. Exterior and overview

`build_house.py` renders three views in the same run: high over
one corner, inside the tatami room looking out at the maple, and
along the veranda after rain. Camera clearance check before each
render: a black render means the camera is inside an object or
aiming through a solid wall or a closed shoji panel. Re-aim
through an open bay, do not render black twice.

### 6b. True interior renders

`render_interiors.py` opens the existing `house.blend` (it does
not rebuild the house) and renders three cameras inside rooms
at eye height, 1.6 m above the floor (floor z 0.45, eye z 2.05),
with warm interior lights added:

```bash
~/workspace/cad/blender/blender-4.2.3-linux-x64/blender -b -P render_interiors.py
```

Shots: Living / Dining from its SW corner looking NE across the
table toward the courtyard glass doors; Bedroom across the bed
toward the glass doors (re-shot from the NE corner after the first
SW-corner version put the camera 0.2 m from the bed and cropped
it to a white slab); Tatami room from its SE corner looking NW
across the mats, target tilted down so the mats fill the
foreground. Judge each shot on what is in frame: the mats must
be visible in the tatami shot, the table in the living shot, the
full bed in the bedroom shot. If the hero object is not in frame,
the shot failed, however good the rest looks.

View every render yourself before reporting it. Record the
verdict per render in `examples/courtyard-house/README.md`,
including the flaws: milky glass hiding the maple, plain-box
chairs and pillow, blank plaster wall taking half a frame, maple
as five low-poly spheres. The renders are a design preview, not
the photoreal reference images.

## 7. Interactive viewer

```bash
~/workspace/cad/blender/blender-4.2.3-linux-x64/blender -b -P export_glb.py
```

This exports `house.glb` (2.0 MB, 1,009 meshes, 20 materials)
and checks the courtyard is still open in the export. Then build
the web artifact "Courtyard House 3D Viewer" (slug
`courtyard-house-3d-viewer`): three.js, the GLB bundled into the
artifact itself (never a local path the browser cannot reach),
OrbitControls (drag to orbit, scroll to zoom, right-drag to pan,
minimum zoom 0.35 m so the user can push inside the rooms),
preset view buttons for Aerial, Tatami, Living, Bedroom and
Veranda that fly the camera to those spots, plus an Auto-orbit
toggle. The caption states the limits: flat colours, not
textures; maple is five spheres.

Verify the viewer by driving it: click each preset and confirm
the camera lands inside the right room with the right objects in
frame. A preset that shares code with a verified one is
unconfirmed, not verified. Record which presets were clicked
live and which were not. The GLB is not committed to the repo
(`*.glb` stays ignored); the viewer carries its own copy.

## 8. Record it in the repo

- The build script, the render scripts, and the export script
  live in `examples/courtyard-house/`, with `README.md` holding
  the run instructions, the counts, and the per-render verdicts.
- The plan reading, the prompts, and the build history live in
  `docs/BLUEPRINT_HOUSE.md`. The SolidCraft pipeline history
  lives in `docs/LIVE_TEST_2026-11-28.md`,
  `docs/ROOM_TEST_2026-11-28.md`, `docs/ROOM_SPEC.md`, and
  `docs/INTERIOR_DESIGN.md`.
- The rules live in `docs/CREATION_GUIDELINES.md`. This file
  lives in `docs/3D_CREATION_PROCEDURE.md` and says what to do;
  that file says what not to do and why.
- Renders and reference images in `examples/courtyard-house/`
  are committed (the `.gitignore` exception allows them).
  `house.blend` and `house.glb` are not committed.
- Tests: `python -m pytest -q` must pass before committing.
  The suite is 70 tests at the time of writing.
- Commit locally with a message that names what was built and
  what was verified, not just what was added.

## 9. Push to GitHub

- `git push` does not work from this VM. Bulk `push_files`
  fails 403. Push text files one by one with the single-file
  contents API, one commit per file, then verify by read-back:
  blob SHA must match local `git hash-object`.
- Binary files (PNG, WebP, GLB) cannot go up through the
  contents API; it takes text only and would corrupt them.
  They go up by the GitHub web UI upload, or by `git push` from
  a machine with credentials.
- `.github/workflows/ci.yml` is blocked 403 on the contents API
  (the GitHub App lacks the `workflows` permission). Do not
  retry it. It goes in manually on github.com.
- Content pushed as separate per-file commits matches local HEAD
  file by file, but the commit history differs. Say that.

## 10. The checklist, before calling a 3D done

- [ ] Plan read into numbers, inconsistencies listed, corrected
      layout named as source of truth
- [ ] Assumptions listed, material lock fixed
- [ ] Build exits 0, counts printed, courtyard check passed
- [ ] Gated verification passed, or the Blender limitation
      stated plainly
- [ ] Every render viewed by the builder, verdict per render
      recorded, flaws named
- [ ] Viewer driven live, presets clicked, unconfirmed ones
      marked unconfirmed
- [ ] Repo notes updated, tests pass, committed locally
- [ ] GitHub push verified by SHA read-back, binaries accounted
      for separately
