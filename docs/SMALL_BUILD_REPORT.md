# Small Build Report: SketchUp-like app

Build of the Small SketchUp-like app for SolidCraft, per the approved
proposal `docs/SKETCHUP_LIKE_SMALL_PROPOSAL.md`. Pinned versions:
three.js 0.187.0, SolidCraft 0.51.2. No em dashes are used in this
document.

## M2-M4: viewer + UI (frontend), 2026-11-30

Owner: frontend subagent (M2, M3, M4). The server (M1, `serve.py`,
`__main__.py`, Python engine) was not touched.

### Files created

- `app/static/index.html` (8,481 bytes): single page, no CDN, no build
  step, plain CSS, no framework. Left panel: prompt box, room
  length/width inputs in mm prefilled 5400 x 4400, style dropdown
  populated from GET /api/styles, Plan button, read-back panel with a
  Confirm button before any build, Build button, project name input,
  status/error area. Centre: 3D viewer canvas, Iso / Top / Front
  buttons, Auto-orbit toggle, version label, iso and top screenshots
  beside the model. Right panel: palette swap buttons for the 6
  styles, furniture checklist with the 10 proven pieces, version list
  with v1/v2 compare selects, export links (GLB/STEP/STL + both
  screenshots), project save/reopen via project name input and the
  GET /api/projects list.
- `app/static/app.js` (25,067 bytes): ES module. three.js viewer with
  GLTFLoader and OrbitControls (drag orbit, scroll zoom, right-drag
  pan), preset camera flights Iso / Top / Front (eased tween),
  auto-orbit toggle, loading and error overlay states, version label
  (for example "v2 \u00b7 forest").

### How each acceptance element is wired

- Plan flow: Plan posts prompt, style and mood to POST /api/plan.
  The room length/width inputs are appended to the prompt as
  "Room 5400 x 4400 mm" when the prompt does not already carry
  dimensions, because the plan contract takes no separate dims field.
  The read back (rooms, openings, style, assumptions, missing,
  unsupported) is rendered verbatim, and Build stays disabled until
  Confirm is pressed.
- Lockstep rule: the viewer loads a GLB only after GET /api/jobs/<id>
  reports status "done" AND report.passed is true. Polling is every
  2 s. On a failed build the last good model stays on screen and the
  error (job.error, or report mismatches) is shown in the status area.
- Palette swap: a style button posts {spec, style} to
  POST /api/spec/edit, then posts the returned spec to POST /api/build,
  polls, and loads the new GLB only on a passed job. The current style
  button is highlighted; buttons are disabled while a build runs or
  before any confirmed plan.
- Furniture toggle: unticking posts {spec, remove_furniture: [name]};
  ticking posts {spec, add_furniture: [type]}. Type mapping from the
  10 proven pieces in interior.py: floor_finish to "floor", rug to
  "rug", sofa to "sofa", coffee_table to "table", chair1/chair2 to
  "chair", bookshelf to "shelf", floor_lamp to "lamp", tree to "tree",
  artwork to "art". If the server rejects an edit (400), the checkbox
  reverts and the error is shown; the spec is unchanged.
- Versions: every successful build appends its version (from the job
  response, or vN by count) to the version list; no version is ever
  overwritten. Clicking a version loads that version's verified GLB.
  Compare: two selects (A/B, defaulting to the last two versions)
  show the two versions' iso screenshots side by side, with View A /
  View B buttons to load each in 3D.
- Exports: plain links to /projects/<name>/<version>/room.glb,
  room.step, room.stl, room_iso.png and room_top.png, updated on every
  version switch.
- Projects: GET /api/projects lists name and versions; clicking a
  project reopens its latest version and restores its spec.json so the
  palette and furniture controls match. The project name input is used
  for the next build.
- Server down: every API failure shows "Cannot reach the server.
  Start it from the repo root with: python -m solidcraft_text_to_cad
  serve". The style dropdown falls back to the six built-in styles
  from palette.py so the page stays usable.

### Verification (headless, 2026-11-30)

- `python3 -m http.server` from app/static: index.html 200, app.js
  200, vendor three.module.js 200, loaders/GLTFLoader.js 200,
  controls/OrbitControls.js 200, served title "SolidCraft Room
  Builder (Small)", served app.js 25,067 bytes.
- `node --check` on a temp .mjs copy of app.js: OK (parses as an ES
  module). Node v24.22.1.
- CDN grep (`grep -E "https?://"`) over index.html and app.js: no
  matches. No external URL is referenced anywhere in either file.
- No em dashes in either file (grep count 0).
- Live server check: at the time of the check, GET
  http://127.0.0.1:8123/api/styles returned 200 and GET / returned
  200. About a minute later the same host refused connections (curl
  exit 7), apparently because the M1 agent restarted or stopped the
  server. No live POST /api/plan or /api/build was run from this
  milestone, so no project or version was created by the frontend;
  end-to-end plan/build/load against the live server is still to be
  run in M6.

### Deviations and blockers

- BLOCKER, vendor incomplete (M1 side): the vendored three.js is
  missing `three.core.js`. FACT: app/static/vendor/three/three.module.js
  imports only from './three.core.js', and that file is absent, so the
  viewer cannot load three.js in a browser yet. Verified by curl:
  /vendor/three/three.core.js returns 404 while the other vendor
  files return 200. Fix for M1: copy package/build/three.core.js from
  the three@0.187.0 npm package into app/static/vendor/three/. This
  file was NOT copied by this milestone, per the task instruction not
  to vendor three.js itself.
- Deviation, vendor filenames: the task specified
  three.module.min.js plus GLTFLoader.js and OrbitControls.js flat in
  vendor/three/. The M1 agent vendored the standard npm layout
  instead: three.module.js (not minified) with loaders/GLTFLoader.js
  and controls/OrbitControls.js. The code follows the actual layout:
  importmap maps "three" to ./vendor/three/three.module.js and
  "three/addons/" to ./vendor/three/, and app.js imports
  "three/addons/loaders/GLTFLoader.js" and
  "three/addons/controls/OrbitControls.js". Also FACT: the
  three@0.187.0 npm tarball contains no three.module.min.js at all
  (build files are three.cjs, three.core.js, three.module.js,
  three.webgpu.js, three.webgpu.nodes.js), verified by inspecting the
  tarball in /tmp, so the minified filename in the task cannot be
  vendored as specified.
- Race note: while this milestone was writing, the M1 agent created
  app/static/ with a placeholder index.html that overwrote the first
  copy of the real index.html. The file was rewritten afterwards and
  re-verified (8,481 bytes, served title confirmed). The two agents
  should not write app/static/index.html at the same time again.
- Not committed, not pushed, per the task.

## M1: local server and API wrapper (2026-11-30)

Owner: M1 subagent. Status: complete. No commit made; the coordinator commits.

### Pinned versions

- FACT: three.js 0.187.0 exact, installed from npm 10.9.4 with Node v24.22.1, integrity sha512-Qiu7R+Cmh8CstZsY1uJOSWnVlfo7ZtNLV7mF8Jltk3LB3AtDu9cRZlcnRKkAk8Y4z6KKw35z7Y7Urd7jWY8etA==, MIT licence.
- FACT: SolidCraft 0.51.2, the version the live smoke build used (see below).

### Measured bundle bytes (FACT, measured 2026-11-30 with wc -c)

| File | Bytes |
|---|---|
| app/static/vendor/three/three.core.js | 1,474,799 |
| app/static/vendor/three/three.module.js | 658,900 |
| app/static/vendor/three/loaders/GLTFLoader.js | 119,861 |
| app/static/vendor/three/controls/OrbitControls.js | 40,918 |
| app/static/vendor/three/utils/BufferGeometryUtils.js | 39,153 |
| app/static/vendor/three/utils/SkeletonUtils.js | 11,535 |
| Total vendored | 2,345,166 |

### Deviations from the task and the proposal

1. DEVIATION: three.js 0.187.0 ships no `build/three.module.min.js`. FACT: the npm package build directory contains only `three.cjs`, `three.core.js`, `three.module.js`, `three.tsl.js`, `three.webgpu.js`, and `three.webgpu.nodes.js`. The vendored core entry is therefore `three.module.js`, not a minified file.
2. DEVIATION, found by the frontend milestone and fixed in M1: in r187 `three.module.js` is a thin re-export layer over `./three.core.js` (1,474,799 bytes), so the viewer could not load until `three.core.js` was also vendored. It is now vendored and served, and a test asserts both files return 200 and that the module references `./three.core.js`. Total vendored bytes are therefore 2,345,166, not the roughly 600 to 700 KB the proposal assumed; the assumption predates the r187 core split.
3. ADDITION: GLTFLoader imports two relative utilities, `../utils/BufferGeometryUtils.js` and `../utils/SkeletonUtils.js`, so both are vendored under `app/static/vendor/three/utils/` to keep the relative imports working. Both import only from `three`, which the page importmap resolves.
4. The importmap in the page maps `three` to `./vendor/three/three.module.js` and `three/addons/` to `./vendor/three/`, so `three/addons/loaders/GLTFLoader.js` resolves to the vendored file. No CDN is used.
5. The M1 placeholder `index.html` was created, then replaced at 13:15 by the frontend agent's real viewer (`app/static/index.html`, 8,481 bytes, plus `app.js`, 25,067 bytes), which reuses the same importmap paths. The placeholder is gone because the real page arrived during M1; the server root returns 200 with the real page.
6. `app/package.json` and `app/package-lock.json` carry the exact pin `three: 0.187.0` (not the `^0.187.0` range npm wrote), name `solidcraft-small-viewer`.

### Server

`src/solidcraft_text_to_cad/serve.py`, Python standard library only (`http.server` ThreadingHTTPServer on 127.0.0.1:8123). Endpoints: GET `/`, `/static/...`, `/projects/<name>/...`, `/api/styles`, `/api/projects`, `/api/jobs/<id>`; POST `/api/plan`, `/api/build`, `/api/spec/edit`. Builds run one at a time in a worker thread with a 900 s subprocess timeout; each build writes `spec.json` into a new version directory (`v1`, `v2`, ...) before running `python -m solidcraft_text_to_cad build-interior <spec.json> --export-dir app/projects/<project>/<version>/`, and a failed build never touches an earlier version. A spec that fails InteriorSpec validation fails the job before any version directory is created. `POST /api/spec/edit` validates by constructing `InteriorSpec(**new spec)`, refuses removing `floor_finish` with 400, and never runs SolidCraft. Entry point: `python -m solidcraft_text_to_cad serve` (`--host` default 127.0.0.1, `--port` default 8123). `plan-interior` and `build-interior` behaviour is unchanged.

### Tests

FACT: `python -m pytest -q` passes 84 tests in 1.43 s: the 70 pre-existing tests plus 14 new tests in `tests/test_serve.py`. The new tests run a live server on an ephemeral port with stdlib urllib only and cover: styles list (6 styles), plan for "forest living room, 5.4 x 4.4 m" with style forest and readback, plan with unknown style (400), spec edit style swap, spec edit remove tree then add tree back, refusal to remove `floor_finish` (400), build with a deliberately bad spec failing cleanly without touching a previous version, unknown job (404), and the vendored three.js files including `three.core.js`. No test runs SolidCraft.

### Live verification (FACT, 2026-11-30, server on port 8123)

- GET `/` returned 200.
- GET `/api/styles` returned `{"styles": ["warm-terracotta", "forest", "coastal", "desert", "monochrome", "jewel"], "moods": ["airy", "bold", "bright", "calm", "cosy", "cozy", "dramatic", "earthy", "fresh", "minimal", "modern", "neutral", "peaceful", "relaxing", "rich", "serene", "sunny", "warm"]}`.
- POST `/api/plan` for "forest living room, 5.4 x 4.4 m" returned style forest, room 5400 x 4400 mm, wall thickness 200 mm, wall height 2700 mm, slab 150 mm, openings door 1000x2200 south and window 2400x1500 north, with 4 assumptions recorded and no missing or unsupported items.
- POST `/api/build` for that spec returned 202 with job `job-1`, project `smoke`, version `v1`. The job ran a real live build through the server queue: it passed, 52 bodies, 52 of 52 coloured, total volume 17,633,132,237.95 mm3, GLB 52 meshes, exports room.step, room.glb, room.stl, room.sc, room_iso.png, room_top.png, plus report.json. The smoke project directory was deleted after verification, so `app/projects/` is empty again.
- NOTE: the verification server was stopped while that build was still running (a cleanup command matched its own shell), so the job status was never recorded as done by the server. The build subprocess itself finished normally and its report.json confirms the pass. The job recording path is covered by the bad-spec test; the done path for a live build was observed in the report file, not through GET /api/jobs.

### Files created or changed in M1

- Created: `app/package.json`, `app/package-lock.json`, `app/static/vendor/three/three.core.js`, `app/static/vendor/three/three.module.js`, `app/static/vendor/three/loaders/GLTFLoader.js`, `app/static/vendor/three/controls/OrbitControls.js`, `app/static/vendor/three/utils/BufferGeometryUtils.js`, `app/static/vendor/three/utils/SkeletonUtils.js`, `src/solidcraft_text_to_cad/serve.py`, `tests/test_serve.py`.
- Changed: `src/solidcraft_text_to_cad/__main__.py` (added the `serve` subcommand only).
- Not changed by M1: `app/static/index.html` and `app/static/app.js` belong to the frontend agent; `plan-interior` and `build-interior` behaviour is unchanged.

## M5: OpenCode / MCP parity and docs (2026-11-30)

- AGENTS.md: added the `serve` command and a Small app status entry
  with the acceptance numbers. docs/3D_CREATION_PROCEDURE.md step 7:
  added the Small app as the same viewer pattern with a prompt box
  in front, and the lockstep rule restated.
- .gitignore: added `app/projects/` (per-run project outputs are
  never committed; the app code under app/static and app/package.json
  is committed).
- Parity (measured in M6, see below): the same prompt run through
  the CLI (the OpenCode path) and through the server gives identical
  report volumes and the same GLB mesh count.

## M6: verification and acceptance (2026-11-30, live server on 127.0.0.1:8123)

All four acceptance criteria passed, driven through the real API
(plan, spec edit, build, job poll), SolidCraft 0.51.2, three.js
0.187.0 vendored. Acceptance project `acceptance` is kept locally
under app/projects/ (git-ignored, not committed).

1. Plan and build "forest living room, 5.4 x 4.4 m": POST /api/plan
   returned style forest, room 5400 x 4400 mm, wall 200 mm, height
   2700 mm, slab 150 mm, door 1000x2200 south, window 2400x1500
   north, 4 assumptions, no missing or unsupported. Job job-1, v1:
   passed, 52 bodies expected and measured, 52/52 coloured, total
   volume 17,633,132,237.95 mm3, GLB 52 meshes, 19 materials, all
   palette hexes present, exports room.step, room.glb, room.stl,
   room.sc, room_iso.png, room_top.png, report.json. Note: this is
   the 5400 x 4400 mm room, so the volume differs from the 5000 x
   4000 mm showcase (16,081,932,237.95 mm3); the criterion is the
   CLI producing the same room, which criterion 4 confirms.
2. Palette swap forest to warm-terracotta without retyping the
   prompt: POST /api/spec/edit with style warm-terracotta, then
   build job-2, v2: passed, 52 bodies, total volume identical
   17,633,132,237.95 mm3 (geometry unchanged, colours changed:
   terracotta #C96F4A, coral #E2725B, mustard #E9B44C present, forest
   greens gone), GLB 52 meshes, v1 files untouched (different GLB
   md5). Prompt was not retyped.
3. Furniture remove: POST /api/spec/edit remove tree, then build
   job-3, v3: passed, 47 bodies (52 minus the 5 tree parts), total
   volume 16,795,604,580.46 mm3, 47/47 coloured, GLB 47 meshes,
   all six exports written. Add-back of the tree is covered by the
   API test in tests/test_serve.py (remove then add, spec validates).
4. OpenCode parity: the same prompt run through the CLI
   (`plan-interior` then `build-interior --export-dir
   outputs/opencode-parity/build`, the path OpenCode drives over
   MCP) gives report volume 17,633,132,237.95 mm3, identical to the
   server v1 report to the last decimal, 52 bodies, GLB 52 meshes,
   passed. Both paths run the same engine on the same spec.

Tests: FACT, `.venv/bin/python -m pytest -q` passes 84 tests
(70 pre-existing plus 14 new serve tests), no SolidCraft needed
for the suite.

### Deviations from the proposal

1. DEVIATION (already in M1/M2): three.js 0.187.0 ships no
   three.module.min.js; vendored three.module.js plus three.core.js
   (the r187 core split), total vendored 2,345,166 bytes, not the
   roughly 600 to 700 KB the proposal assumed. The viewer loads
   from the vendored files only; no CDN.
2. DEVIATION, minor, FIXED 2026-11-30 after the build: the server
   saved spec.json with a derived `palette` field
   (InteriorSpec.to_dict), while the CLI run folder saves the spec
   without it. Fixed in serve.py: the server now saves
   _spec_file_data(spec), which is spec.model_dump(), the same shape
   history.save_run writes for a CLI run folder. New test
   test_saved_spec_shape_matches_cli_run_folder checks the saved
   shape matches the CLI file exactly and round-trips through
   InteriorSpec. The API responses (/api/plan, /api/spec/edit) still
   return to_dict() with the derived palette, matching what
   plan-interior prints; that is a display shape, not a saved file.
   Old acceptance project files in app/projects/ still carry the
   extra field (they are run outputs, gitignored); new builds will
   not.
3. UNCONFIRMED, not broken: the viewer was verified headless
   (page and app.js serve 200, node --check passes, no CDN
   references, vendor files serve 200), but no live browser
   session drove the page and watched the GLB render, because this
   VM has no live browser run for the app. The courtyard viewer
   artifact proved the same three.js pattern in a browser; the
   app page needs one live click-through (plan, build, orbit,
   palette swap) in a real browser before it is called fully
   verified.

### Honest flaws remaining

- The app is local only (127.0.0.1); there is no hosted
  deployment, per the proposal.
- One room, one floor only; no roof, stairs, multi-room, textures,
  or freeform modelling, per the proposal.
- Builds take tens of seconds each and run one at a time; a second
  build queues. The page polls every 2 s.
