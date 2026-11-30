# SketchUp-like app for SolidCraft, Small: builder proposal

Prepared: 2026-11-30. Status: proposal only. No build has started. No build starts until Sumant approves this proposal in writing. This proposal follows the approved build pack `sketchup-like-small-build-pack-2026-11-30.md` (Small approved 2026-11-30) and the repo `~/workspace/solidcraft-text-to-cad`.

Labelling rule used throughout: FACT means verified on this machine and cited; ASSUMPTION means a judgement the builder must confirm at build start; INFERENCE means a conclusion drawn from stated facts. All effort figures are estimates, not quotes. No em dashes are used in this document.

## 1. The chosen stack

**Chosen stack in one line: three.js 0.187.0 (r187) pinned exact, served by a thin Python stdlib local server that spawns the existing repo CLI, packaged as one command in the repo, with OpenCode driving the same CLI over MCP.**

### 1.1 Viewer comparison

| Criterion | three.js | Babylon.js | `<model-viewer>` |
|---|---|---|---|
| GLB support | FACT: GLTFLoader is a first class addon, loads GLB with PBR materials and baseColorFactor colours. Proven here: the courtyard viewer loads a 1,009 mesh GLB and a 52 mesh room GLB. | FACT: loads GLB through its glTF loader, full PBR support. Heavier feature set than Small needs. | FACT: loads GLB, renders with three.js under the hood. Built for product display, not for custom camera flights. |
| Orbit controls | FACT: OrbitControls addon, proven in the courtyard viewer (drag orbit, scroll zoom, right drag pan, preset camera flights). | FACT: ArcRotateCamera gives orbit out of the box, and is a good control. | FACT: orbit, zoom and pan are built in, but preset camera flights and a palette toggle need custom code around it. |
| Bundle size | ASSUMPTION: three core plus GLTFLoader and OrbitControls is roughly 600 to 700 KB minified, the smallest of the three for what Small needs. Exact bytes to be measured at build start and recorded in the build report. | ASSUMPTION: `@babylonjs/core` plus loaders is roughly 1 MB or more minified, larger than three.js for the same job. | ASSUMPTION: the web component bundle is roughly 300 to 500 KB, small, but it buys less control over cameras and version switching. |
| Offline / local first fit | FACT: three.js can be vendored as files in the repo and served locally with no CDN call, which matches the local first rule. | FACT: can also be vendored, same as three.js. | FACT: can be vendored, same as the others. |
| What the courtyard viewer already proved | FACT: three.js plus OrbitControls, bundled GLB, five preset camera flights, an Original / Colourful palette toggle, and an auto orbit toggle, all working in the artifact the user already has. That is the Small viewer core, already demonstrated. | INFERENCE: Babylon.js would need the same flights and toggle rebuilt from scratch, with no proven artifact on this machine. | INFERENCE: `<model-viewer>` would need custom code for the preset flights and the version toggle, which removes its simplicity advantage. |

**Pick: three.js.** Reason: it is the only option with a working proof on this machine (the courtyard viewer), it is the smallest bundle that still gives full control of cameras and version switching, and its GLB support is proven against the exact GLBs this engine produces. The risk is three.js API churn between revisions (FACT: three.js ships breaking changes per revision). Mitigation: pin the exact version, vendor the files in the repo, never load three.js from a CDN, and record the pinned revision in the build report.

**Version pin: `three@0.187.0` (r187), published 30 October 2026, MIT licence.** Installed once with npm and copied into `app/static/vendor/three/`, with the lockfile committed. Upgrades are a separate decision, never a side effect of a build.

### 1.2 Backend: how the page calls the CLI

**Thin local server, Python standard library only.** A new small module in the repo, `src/solidcraft_text_to_cad/serve.py`, runs `http.server` on `http://127.0.0.1:8123` and exposes three endpoints: `POST /api/plan` (prompt to spec), `POST /api/build` (spec to verified model), `GET /api/jobs/<id>` (poll build status). Each endpoint spawns the existing CLI as a subprocess (`python -m solidcraft_text_to_cad plan-interior`, `build-interior`), never reimplements modelling. One build runs at a time; a second request queues. Builds are long (FACT: a live build plus verification takes minutes, and AGENTS.md requires a per call timeout over 330 s), so the page polls job status instead of holding one HTTP request open.

Why not a direct spawn from the page: a browser page cannot spawn a local process, and a browser extension would add a second install. Why not FastAPI or Flask: a new framework is a new dependency for three endpoints that the standard library already covers, and the server must run on the same machine as the repo with no extra install. Why not a hosted server: the engine, the SolidCraft binary and the models are local, and the pack is local first.

### 1.3 Packaging: how he runs it

One command from the repo root, after `pip install -e .`:

```bash
python -m solidcraft_text_to_cad serve
```

It prints the URL, opens `http://127.0.0.1:8123` in the browser, and serves the page, the vendored three.js files, and the outputs folder. No Docker, no cloud account, no build step at run time. The only build time dependency is npm, used once to vendor three.js 0.187.0. ASSUMPTION: Node 20 or newer is available on the build machine; if it is not, the builder installs it or vendors three.js from the npm tarball by hand and records which.

### 1.4 How OpenCode / MCP drives the same engine

Unchanged. `opencode.json` in the repo already wires SolidCraft over MCP (`solidcraft-cli mcp`), and OpenCode calls the same CLI commands the page calls (`plan-interior`, `build-interior`). Both write to the same projects folder: a spec is `projects/<name>/spec.json`, a build writes `report.json` and the exports beside it. FACT: the page and OpenCode therefore produce the same verified model from the same spec, because there is only one engine and one spec format. The acceptance test for this is in milestone M5: the same prompt in OpenCode and in the page must produce identical `report.json` volumes and the same GLB mesh count.

## 2. Architecture

One line per step, in order:

```text
Prompt box (web page)
  -> POST /api/plan -> plan-interior -> InteriorSpec (spec.json, saved)
  -> POST /api/build -> build-interior -> shell batch -> furniture batch
     -> colour batch -> live measure vs analytic volumes
     -> appearance.list colour check -> gated export (STEP / GLB / STL / .sc)
     -> iso + top screenshots + report.json
  -> GLB served to the page -> three.js viewer (orbit, presets, palette toggle)
```

Palette swap and furniture swap never edit the GLB by hand. A swap edits the spec (new `style`, or a furniture item added or removed), re-runs `build-interior` with the new spec, and the viewer loads the new GLB only after the gated verification passes. If verification fails, the page keeps showing the last good model and shows the error. This is the lockstep rule: one spec, one engine, one verified GLB.

Data the page keeps per project: `spec.json`, `report.json`, the four exports, the two screenshots, and a version list (v1, v2, v3) so a palette swap can be compared with the version it came from instead of overwriting it. This follows the bounded edit rule in `docs/CREATION_GUIDELINES.md`: one change at a time, approve, then use the approved version as the next reference.

## 3. Milestones and effort

ASSUMPTION for all figures: one builder, working alone, on this VM, with the repo CLI unchanged except the thin server wrapper in M1. No textures, no freeform modelling, no new furniture shapes beyond the proven pieces. Figures are person days of focused work, not calendar days, and they are estimates, not quotes. A calendar estimate needs the builder's start date and availability, which are not known yet.

| Milestone | Work | Effort |
|---|---|---|
| M1 | Local server and API wrapper. `serve.py`, the three endpoints, job queue and polling, one build at a time, CLI spawned as a subprocess, errors surfaced to the page. | 3 days |
| M2 | Viewer core. Vendored three.js 0.187.0, GLB load, OrbitControls, iso and top preset flights, auto orbit toggle, loading and error states, version label. Reuses the courtyard viewer pattern. | 3 days |
| M3 | Prompt flow and spec editing. Prompt box plus room size inputs, plan display with the read back gate, palette swap across the 6 styles, furniture add and remove from the proven library, re-build on every change with the gated verification. | 4 days |
| M4 | Export and versions. GLB, STEP and STL download buttons, screenshots shown beside the model, version list with compare (v1 vs v2), project save and reopen. | 2 days |
| M5 | OpenCode / MCP parity and docs. Same prompt in OpenCode and in the page, identical report check, user guide in the repo, `AGENTS.md` and procedure notes updated. | 2 days |
| M6 | Verification and acceptance. Full acceptance run (see below), bug fixes found by it, final build report with measured numbers. | 3 days |
| **Total** | | **17 person days** |

INFERENCE: 17 person days of focused work is about three and a half weeks for one builder at five days a week, or about four calendar weeks with review gaps. That calendar figure is an inference from the person day total, not a commitment.

### Acceptance criteria (FACT: from the approved build pack)

- Type "forest living room, 5.4 x 4.4 m" and get the same verified room the CLI produces today: 52 bodies, 52 of 52 coloured, GLB parses, viewable and orbitable in the browser.
- Swap palette forest to warm-terracotta and see the colours change without retyping the prompt.
- Add or remove one furniture piece and re-export GLB, STEP and STL with the gated verification passing.
- OpenCode drives the same flow over MCP and the web page shows the same result (identical volumes in `report.json`, same GLB mesh count).

Each criterion is checked by the builder in M6 and recorded with the measured numbers in the build report. A criterion that fails is a failed milestone, not a note.

## 4. Risks and mitigations

| Risk | Mitigation |
|---|---|
| Viewer and CLI drift out of lockstep: the page shows a model the CLI did not verify, or a stale GLB after a failed rebuild. | The page never edits a GLB. Every change re-runs `build-interior` and the viewer loads a new GLB only after verification passes. A failed build keeps the last good model on screen with the error shown. |
| Scope creep into Medium: click to place, drag to resize, textures, a bigger library. | The out of scope list in section 5 is part of this approval. Any Medium feature needs a new written approval, not a verbal addition during the build. |
| SolidCraft version drift: tool and command names move fast between releases (FACT: the repo already carries live test fixes for this). | Pin SolidCraft 0.51.2, the version every live verification on this machine used. `doctor` records the version on first run. Upgrading SolidCraft is a separate decision with a re-run of the live tests. |
| three.js API churn between revisions. | Pin `three@0.187.0` exact, vendor it in the repo, no CDN. Upgrade only by a separate decision. |
| Browser GLB size and load time. | FACT: the room GLB is small (52 meshes); the courtyard house GLB is 2.0 MB at 1,009 meshes and already loads in the viewer. Small stays at room scale, so GLB size is bounded by the room. If a future room exceeds 5 MB, lazy loading and a loading indicator are already in M2. |
| Long builds blocking the page. | Async jobs with polling (M1). The page never holds one request open for a build. |

## 5. Out of scope (restated from the approved build pack)

- No freeform Push/Pull, Follow Me, curved roofs or terrain. SolidCraft is parametric solids.
- No textures. SolidCraft colours are flat; wood and fabric texture stays a Blender step after export.
- No 3D Warehouse style library. The v1 library is the proven pieces only: sofa, coffee table, two armchairs, bookshelf, floor lamp, tree in a pot, rug, artwork.
- No LayOut style dimensioned floor plans, elevations or PDFs.
- No copying SketchUp code, UI or assets. SketchUp is proprietary (Trimble, paid). This is a similar idea built on open pieces, with SolidCraft as the engine.
- No multi-room layouts, no roof, no stairs, no second storey. One room, one floor, as InteriorSpec defines it today.
- No photoreal rendering in the page. The Blender interior render skill covers that after export.

## 6. Decision gate: what Sumant approves next

Approve this proposal, and the build starts at M1. The approval covers: the three.js 0.187.0 stack above, the thin local server, the 17 person day estimate as an estimate (not a quote), and the out of scope list in section 5. It does not cover any Medium feature, any SolidCraft upgrade, or any hosted deployment; each of those needs its own approval.

What the builder delivers at the end of M6, before the app is called done: the working app in the repo, the acceptance run with measured numbers, and a build report recording the pinned versions (three.js 0.187.0, SolidCraft 0.51.2), the test results, and any deviations from this proposal. The repo copy of this proposal is left uncommitted until that point, so the approved text and the built result can be compared without rewriting history.

## Sources

- Build pack: `~/workspace/goals/solidcraft-text-to-cad-super-repository/files/sketchup-like-small-build-pack-2026-11-30.md` (Small approved 2026-11-30).
- Interior engine: `docs/INTERIOR_DESIGN.md`, `src/solidcraft_text_to_cad/interior.py`, `src/solidcraft_text_to_cad/palette.py` in `~/workspace/solidcraft-text-to-cad`.
- Viewer proof: "Courtyard House 3D Viewer" artifact (three.js plus OrbitControls, bundled GLB, preset camera flights, Original / Colourful palette toggle).
- three.js version: r187, npm `three@0.187.0`, published 30 October 2026 (checked 2026-11-30). Babylon.js latest at the same check: 9.38.0, 26 November 2026.
- Standing rule: no build starts without approval of the written proposal; SolidCraft pinned at 0.51.2 for all live verification on this machine.
