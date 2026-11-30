// SolidCraft Room Builder (Small), viewer + UI, milestones M2, M3, M4.
//
// No CDN: three.js is vendored at ./vendor/three/ (three@0.187.0,
// three.module.js plus loaders/GLTFLoader.js and
// controls/OrbitControls.js) and resolved through the importmap in
// index.html. All API calls are same-origin relative fetches to the
// local server on 127.0.0.1:8123.
//
// Lockstep rule (non-negotiable): the viewer loads a GLB only after
// GET /api/jobs/<id> reports status "done" AND report.passed is true.
// On a failed build the last good model stays on screen and the error
// is shown. Every change (palette swap, furniture toggle) edits the
// spec, rebuilds, and creates a new version, never overwriting one.
import * as THREE from "three";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";

// Fallback styles, used only if GET /api/styles is unreachable. They
// match the six palettes in src/solidcraft_text_to_cad/palette.py.
const FALLBACK_STYLES = [
  "warm-terracotta",
  "forest",
  "coastal",
  "desert",
  "monochrome",
  "jewel",
];

// The 10 proven furniture pieces from interior.py default_furniture().
// `type` is the value POST /api/spec/edit expects in add_furniture;
// `name` is the value it expects in remove_furniture.
const FURNITURE_PIECES = [
  { name: "floor_finish", label: "Floor finish", type: "floor" },
  { name: "rug", label: "Rug", type: "rug" },
  { name: "sofa", label: "Sofa", type: "sofa" },
  { name: "coffee_table", label: "Coffee table", type: "table" },
  { name: "chair1", label: "Armchair 1", type: "chair" },
  { name: "chair2", label: "Armchair 2", type: "chair" },
  { name: "bookshelf", label: "Bookshelf", type: "shelf" },
  { name: "floor_lamp", label: "Floor lamp", type: "lamp" },
  { name: "tree", label: "Tree in a pot", type: "tree" },
  { name: "artwork", label: "Artwork", type: "art" },
];

const POLL_MS = 2000;
const SERVER_HINT = "Cannot reach the server. Start it from the repo root with: python -m solidcraft_text_to_cad serve";

// --- DOM ---------------------------------------------------------------
const $ = (id) => document.getElementById(id);
const els = {
  prompt: $("prompt"),
  roomLength: $("room-length"),
  roomWidth: $("room-width"),
  styleSelect: $("style-select"),
  moodSelect: $("mood-select"),
  planBtn: $("plan-btn"),
  readback: $("readback"),
  confirmBtn: $("confirm-btn"),
  projectName: $("project-name"),
  buildBtn: $("build-btn"),
  status: $("status"),
  viewer: $("viewer"),
  overlay: $("viewer-overlay"),
  versionLabel: $("version-label"),
  autoOrbitBtn: $("auto-orbit-btn"),
  styleButtons: $("style-buttons"),
  furnitureList: $("furniture-list"),
  versionList: $("version-list"),
  compareA: $("compare-a"),
  compareB: $("compare-b"),
  compareBtn: $("compare-btn"),
  compareViewA: $("compare-view-a"),
  compareViewB: $("compare-view-b"),
  compareShots: $("compare-shots"),
  compareAImg: $("compare-a-img"),
  compareBImg: $("compare-b-img"),
  compareACap: $("compare-a-cap"),
  compareBCap: $("compare-b-cap"),
  shotIso: $("shot-iso"),
  shotTop: $("shot-top"),
  exportGlb: $("export-glb"),
  exportStep: $("export-step"),
  exportStl: $("export-stl"),
  exportIso: $("export-iso"),
  exportTop: $("export-top"),
  refreshProjectsBtn: $("refresh-projects-btn"),
  projectList: $("project-list"),
};

// --- state -------------------------------------------------------------
let styles = [...FALLBACK_STYLES];
let moods = [];
let currentSpec = null; // confirmed InteriorSpec dict, or null
let pendingSpec = null; // spec from the last Plan, awaiting Confirm
let currentProject = "living_room";
let currentVersion = null; // e.g. "v1"
let currentStyle = null;
let versions = []; // version name strings for currentProject, e.g. ["v1", "v2"]
let lastGood = null; // { project, version } of the GLB on screen
let building = false;
let pollTimer = null;

// --- status ------------------------------------------------------------
function setStatus(message, kind) {
  els.status.textContent = message || "";
  els.status.className = kind === "error" ? "error" : kind === "ok" ? "ok" : "";
}
function showOverlay(message) {
  els.overlay.textContent = message;
  els.overlay.classList.remove("hidden");
}
function hideOverlay() {
  els.overlay.classList.add("hidden");
}

// --- three.js viewer (M2) ----------------------------------------------
const renderer = new THREE.WebGLRenderer({ canvas: els.viewer, antialias: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
const scene = new THREE.Scene();
scene.background = new THREE.Color(0xe8e4dc);
const camera = new THREE.PerspectiveCamera(45, 1, 0.01, 1000);
const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.autoRotateSpeed = 1.0;

scene.add(new THREE.HemisphereLight(0xffffff, 0x8a7f6d, 1.1));
const sun = new THREE.DirectionalLight(0xffffff, 1.6);
sun.position.set(5, 8, 6);
scene.add(sun);
const grid = new THREE.GridHelper(20, 20, 0xb9903f, 0xcfc4ae);
scene.add(grid);

let modelGroup = null; // scaled, centred group holding the loaded GLB
let modelSize = new THREE.Vector3(6, 3, 5); // metres, updated on load
let modelCentre = new THREE.Vector3(0, 1, 0);
let tween = null; // active camera flight, or null

function resizeViewer() {
  const wrap = els.viewer.parentElement;
  const w = wrap.clientWidth;
  const h = wrap.clientHeight;
  if (w === 0 || h === 0) return;
  renderer.setSize(w, h, false);
  camera.aspect = w / h;
  camera.updateProjectionMatrix();
}
window.addEventListener("resize", resizeViewer);

function animate() {
  requestAnimationFrame(animate);
  if (tween) {
    const now = performance.now();
    const t = Math.min(1, (now - tween.start) / tween.durationMs);
    const eased = 1 - Math.pow(1 - t, 3);
    camera.position.lerpVectors(tween.fromPos, tween.toPos, eased);
    controls.target.lerpVectors(tween.fromTarget, tween.toTarget, eased);
    if (t >= 1) tween = null;
  }
  controls.update();
  renderer.render(scene, camera);
}

function flyTo(position, target, durationMs) {
  tween = {
    start: performance.now(),
    durationMs: durationMs || 800,
    fromPos: camera.position.clone(),
    toPos: position.clone(),
    fromTarget: controls.target.clone(),
    toTarget: target.clone(),
  };
}

function presetFlight(name) {
  const s = Math.max(modelSize.x, modelSize.y, modelSize.z);
  const c = modelCentre;
  if (name === "top") {
    flyTo(new THREE.Vector3(c.x, c.y + s * 1.6, c.z + 0.01), c.clone());
  } else if (name === "front") {
    flyTo(new THREE.Vector3(c.x, c.y + s * 0.25, c.z - s * 1.4), c.clone());
  } else {
    // Iso: from the south-east, above, the default showcase view.
    flyTo(new THREE.Vector3(c.x + s * 1.1, c.y + s * 0.9, c.z - s * 1.1), c.clone());
  }
}

const gltfLoader = new GLTFLoader();
function loadGlb(url, label) {
  showOverlay("Loading model...");
  gltfLoader.load(
    url,
    (gltf) => {
      if (modelGroup) {
        scene.remove(modelGroup);
        modelGroup = null;
      }
      // The engine models in millimetres, Z up. Scale to metres and
      // rotate Z-up to Y-up for three.js.
      const group = new THREE.Group();
      const inner = gltf.scene;
      inner.rotation.x = -Math.PI / 2;
      inner.scale.setScalar(0.001);
      group.add(inner);
      const box = new THREE.Box3().setFromObject(group);
      const size = box.getSize(new THREE.Vector3());
      const centre = box.getCenter(new THREE.Vector3());
      group.position.sub(centre);
      group.position.y += size.y / 2;
      scene.add(group);
      modelGroup = group;
      modelSize = size;
      modelCentre = new THREE.Vector3(0, size.y / 2, 0);
      grid.position.y = 0.001;
      hideOverlay();
      presetFlight("iso");
      setStatus("Loaded " + label + ".", "ok");
    },
    undefined,
    (error) => {
      showOverlay("Could not load the model file. " + (error && error.message ? error.message : ""));
      setStatus("GLB load failed for " + url + ". The last good model, if any, is unchanged.", "error");
    },
  );
}

function projectFileUrl(project, version, file) {
  return "/projects/" + encodeURIComponent(project) + "/" + encodeURIComponent(version) + "/" + file;
}

function showVersion(project, version, style) {
  currentProject = project;
  currentVersion = version;
  if (style) currentStyle = style;
  const label = version + (style ? " \u00b7 " + style : "");
  els.versionLabel.textContent = label;
  const glbUrl = projectFileUrl(project, version, "room.glb");
  loadGlb(glbUrl, label);
  lastGood = { project, version };
  els.shotIso.src = projectFileUrl(project, version, "room_iso.png");
  els.shotTop.src = projectFileUrl(project, version, "room_top.png");
  els.exportGlb.href = projectFileUrl(project, version, "room.glb");
  els.exportStep.href = projectFileUrl(project, version, "room.step");
  els.exportStl.href = projectFileUrl(project, version, "room.stl");
  els.exportIso.href = projectFileUrl(project, version, "room_iso.png");
  els.exportTop.href = projectFileUrl(project, version, "room_top.png");
  renderVersionList();
  refreshStyleButtons();
}

// --- API helpers ---------------------------------------------------------
async function apiJson(path, options) {
  let response;
  try {
    response = await fetch(path, options);
  } catch (error) {
    throw new Error(SERVER_HINT);
  }
  let data = null;
  try {
    data = await response.json();
  } catch (error) {
    data = null;
  }
  if (!response.ok) {
    const detail = (data && data.error) || ("HTTP " + response.status);
    throw new Error(detail);
  }
  return data;
}

// --- styles and moods ----------------------------------------------------
function renderStyleControls() {
  els.styleSelect.innerHTML = "";
  for (const style of styles) {
    const option = document.createElement("option");
    option.value = style;
    option.textContent = style;
    els.styleSelect.appendChild(option);
  }
  if (currentStyle && styles.includes(currentStyle)) {
    els.styleSelect.value = currentStyle;
  }
  els.moodSelect.innerHTML = '<option value="">No mood</option>';
  for (const mood of moods) {
    const option = document.createElement("option");
    option.value = mood;
    option.textContent = mood;
    els.moodSelect.appendChild(option);
  }
  refreshStyleButtons();
}

function refreshStyleButtons() {
  els.styleButtons.innerHTML = "";
  for (const style of styles) {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = style;
    button.className = "secondary" + (style === currentStyle ? " active-style" : "");
    button.disabled = building || !currentSpec;
    button.title = currentSpec ? "Swap palette to " + style + " and rebuild" : "Plan and build a room first";
    button.addEventListener("click", () => swapPalette(style));
    els.styleButtons.appendChild(button);
  }
}

async function loadStyles() {
  try {
    const data = await apiJson("/api/styles");
    if (Array.isArray(data.styles) && data.styles.length > 0) styles = data.styles;
    if (Array.isArray(data.moods)) moods = data.moods;
  } catch (error) {
    setStatus("Styles could not be loaded from the server (" + error.message + "). Using the built-in style list.", "error");
  }
  renderStyleControls();
}

// --- furniture checklist ---------------------------------------------------
function furnitureInSpec(spec) {
  if (!spec || !Array.isArray(spec.furniture)) return new Set(FURNITURE_PIECES.map((p) => p.name));
  return new Set(spec.furniture.map((piece) => piece.name));
}

function renderFurnitureList() {
  const present = furnitureInSpec(currentSpec);
  els.furnitureList.innerHTML = "";
  for (const piece of FURNITURE_PIECES) {
    const label = document.createElement("label");
    const box = document.createElement("input");
    box.type = "checkbox";
    box.checked = present.has(piece.name);
    box.disabled = building || !currentSpec;
    box.addEventListener("change", () => toggleFurniture(piece, box.checked, box));
    label.appendChild(box);
    label.appendChild(document.createTextNode(piece.label + " (" + piece.name + ")"));
    els.furnitureList.appendChild(label);
  }
}

// --- plan flow (M3) ---------------------------------------------------------
function formatReadback(readback) {
  if (!readback) return "No read back returned.";
  const lines = [];
  const rooms = readback.rooms;
  if (rooms !== undefined) lines.push("Rooms: " + JSON.stringify(rooms));
  const openings = readback.openings;
  if (openings !== undefined) lines.push("Openings: " + JSON.stringify(openings));
  if (readback.style) lines.push("Style: " + readback.style);
  for (const key of ["assumptions", "missing", "unsupported"]) {
    const items = readback[key];
    if (Array.isArray(items)) {
      lines.push(key.charAt(0).toUpperCase() + key.slice(1) + ": " + (items.length ? items.join(" | ") : "none"));
    } else if (items !== undefined) {
      lines.push(key.charAt(0).toUpperCase() + key.slice(1) + ": " + items);
    }
  }
  return lines.join("\n") || "No read back returned.";
}

function promptWithDims() {
  const base = els.prompt.value.trim();
  const length = els.roomLength.value;
  const width = els.roomWidth.value;
  const dims = "Room " + length + " x " + width + " mm";
  if (!base) return dims;
  if (base.toLowerCase().includes(" x ") && /\d/.test(base)) return base;
  return base + ", " + dims;
}

async function planRoom() {
  const prompt = promptWithDims();
  const style = els.styleSelect.value || undefined;
  const mood = els.moodSelect.value || undefined;
  els.planBtn.disabled = true;
  setStatus("Planning...");
  try {
    const data = await apiJson("/api/plan", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ prompt, style, mood }),
    });
    pendingSpec = data.spec || null;
    els.readback.textContent = formatReadback(data.readback);
    if (pendingSpec) {
      els.confirmBtn.disabled = false;
      currentStyle = pendingSpec.style || style || null;
      renderStyleControls();
      setStatus("Plan ready. Review the read back, then Confirm.", "ok");
    } else {
      setStatus("Plan returned no spec.", "error");
    }
  } catch (error) {
    setStatus("Plan failed: " + error.message, "error");
  } finally {
    els.planBtn.disabled = false;
  }
}

function confirmPlan() {
  if (!pendingSpec) return;
  currentSpec = pendingSpec;
  pendingSpec = null;
  els.confirmBtn.disabled = true;
  els.buildBtn.disabled = false;
  currentProject = els.projectName.value.trim() || "living_room";
  renderFurnitureList();
  refreshStyleButtons();
  setStatus("Plan confirmed. Press Build to create version v1.", "ok");
}

// --- build + job polling ------------------------------------------------------
function setBuilding(active) {
  building = active;
  els.buildBtn.disabled = active || !currentSpec;
  els.planBtn.disabled = active;
  renderFurnitureList();
  refreshStyleButtons();
}

async function startBuild(spec) {
  const project = els.projectName.value.trim() || "living_room";
  currentProject = project;
  setBuilding(true);
  setStatus("Build queued for project " + project + "...");
  showOverlay("Build running. The viewer keeps showing the last good model until the new one passes verification.");
  let job;
  try {
    job = await apiJson("/api/build", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ project, spec }),
    });
  } catch (error) {
    setBuilding(false);
    hideOverlayIfNoModel();
    setStatus("Build request failed: " + error.message, "error");
    return;
  }
  const jobId = job.job_id || job.id;
  if (!jobId) {
    setBuilding(false);
    hideOverlayIfNoModel();
    setStatus("Build request returned no job id.", "error");
    return;
  }
  pollJob(jobId, spec);
}

function hideOverlayIfNoModel() {
  if (!modelGroup) showOverlay("No model loaded yet. Plan a room, confirm it, then build.");
  else hideOverlay();
}

function pollJob(jobId, specForBuild) {
  if (pollTimer) clearInterval(pollTimer);
  pollTimer = setInterval(async () => {
    let job;
    try {
      job = await apiJson("/api/jobs/" + encodeURIComponent(jobId));
    } catch (error) {
      setStatus("Could not poll job " + jobId + ": " + error.message, "error");
      return;
    }
    const status = job.status;
    if (status === "queued" || status === "running") {
      setStatus("Build " + status + " (job " + jobId + ")...");
      return;
    }
    clearInterval(pollTimer);
    pollTimer = null;
    setBuilding(false);
    if (status === "done" && job.report && job.report.passed === true) {
      // Lockstep: only now may the viewer load the new GLB.
      currentSpec = specForBuild;
      const version = job.version || nextVersionName();
      if (!versions.includes(version)) versions.push(version);
      currentStyle = specForBuild.style || currentStyle;
      renderFurnitureList();
      showVersion(job.project || currentProject, version, currentStyle);
      await refreshProjects();
      setStatus("Build passed verification. Now showing " + version + ".", "ok");
    } else {
      // Failed build: keep the last good model on screen, show error.
      hideOverlayIfNoModel();
      const detail = job.error || (job.report && job.report.mismatches ? job.report.mismatches.join("; ") : "verification did not pass");
      setStatus("Build failed, keeping the last good model: " + detail, "error");
    }
  }, POLL_MS);
}

function nextVersionName() {
  return "v" + (versions.length + 1);
}

// --- spec edits: palette swap and furniture toggle (M3) -----------------------
async function swapPalette(style) {
  if (!currentSpec || building) return;
  if (style === currentSpec.style) {
    setStatus("Already using style " + style + ".", "ok");
    return;
  }
  setStatus("Swapping palette to " + style + "...");
  let data;
  try {
    data = await apiJson("/api/spec/edit", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ spec: currentSpec, style }),
    });
  } catch (error) {
    setStatus("Palette swap rejected: " + error.message, "error");
    return;
  }
  if (!data.spec) {
    setStatus("Palette swap returned no spec.", "error");
    return;
  }
  await startBuild(data.spec);
}

async function toggleFurniture(piece, checked, checkbox) {
  if (!currentSpec || building) return;
  const body = checked
    ? { spec: currentSpec, add_furniture: [piece.type] }
    : { spec: currentSpec, remove_furniture: [piece.name] };
  setStatus((checked ? "Adding " : "Removing ") + piece.label + "...");
  let data;
  try {
    data = await apiJson("/api/spec/edit", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
  } catch (error) {
    // Revert the tick: the edit was rejected, the spec is unchanged.
    checkbox.checked = !checked;
    setStatus("Furniture change rejected: " + error.message, "error");
    return;
  }
  if (!data.spec) {
    checkbox.checked = !checked;
    setStatus("Furniture change returned no spec.", "error");
    return;
  }
  await startBuild(data.spec);
}

// --- versions and compare (M4) -------------------------------------------------
function versionName(entry) {
  if (typeof entry === "string") return entry;
  if (entry && typeof entry === "object") return entry.version || entry.name || String(entry);
  return String(entry);
}

function renderVersionList() {
  els.versionList.innerHTML = "";
  for (const version of versions) {
    const item = document.createElement("li");
    item.textContent = version + (version === currentVersion ? " (showing)" : "");
    if (version === currentVersion) item.className = "current";
    item.addEventListener("click", () => {
      // Switching versions loads that version's verified GLB.
      showVersion(currentProject, version, currentStyle);
      setStatus("Showing " + version + ".", "ok");
    });
    els.versionList.appendChild(item);
  }
  for (const select of [els.compareA, els.compareB]) {
    const previous = select.value;
    select.innerHTML = "";
    for (const version of versions) {
      const option = document.createElement("option");
      option.value = version;
      option.textContent = version;
      select.appendChild(option);
    }
    if (versions.includes(previous)) select.value = previous;
  }
  if (versions.length >= 2) {
    els.compareA.value = versions[versions.length - 2];
    els.compareB.value = versions[versions.length - 1];
  }
}

function compareVersions() {
  if (versions.length < 2) {
    setStatus("Need at least two versions to compare. Build once more first.", "error");
    return;
  }
  const a = els.compareA.value;
  const b = els.compareB.value;
  if (a === b) {
    setStatus("Pick two different versions to compare.", "error");
    return;
  }
  els.compareAImg.src = projectFileUrl(currentProject, a, "room_iso.png");
  els.compareBImg.src = projectFileUrl(currentProject, b, "room_iso.png");
  els.compareACap.textContent = a + " (iso screenshot)";
  els.compareBCap.textContent = b + " (iso screenshot)";
  els.compareShots.classList.add("visible");
  setStatus("Comparing " + a + " vs " + b + " (iso screenshots). Use View A / View B to see each in 3D.", "ok");
}

// --- projects (M4) ---------------------------------------------------------------
async function refreshProjects() {
  let data;
  try {
    data = await apiJson("/api/projects");
  } catch (error) {
    setStatus("Project list could not be loaded: " + error.message, "error");
    return;
  }
  const projects = Array.isArray(data) ? data : data.projects || [];
  els.projectList.innerHTML = "";
  for (const entry of projects) {
    const name = typeof entry === "string" ? entry : entry.name;
    const entryVersions = (entry && Array.isArray(entry.versions) ? entry.versions : []).map(versionName);
    const item = document.createElement("li");
    item.textContent = name + (entryVersions.length ? " (" + entryVersions.join(", ") + ")" : "");
    item.addEventListener("click", () => reopenProject(name, entryVersions));
    els.projectList.appendChild(item);
  }
  // Keep the version list for the current project in sync.
  const current = projects.find((entry) => (typeof entry === "string" ? entry : entry.name) === currentProject);
  if (current && Array.isArray(current.versions)) {
    versions = current.versions.map(versionName);
    renderVersionList();
  }
}

async function reopenProject(name, entryVersions) {
  els.projectName.value = name;
  currentProject = name;
  const list = entryVersions.length ? entryVersions : versions;
  if (!list.length) {
    setStatus("Project " + name + " has no versions yet.", "error");
    return;
  }
  const latest = list[list.length - 1];
  versions = [...list];
  // Restore the spec so palette and furniture controls match the reopened version.
  try {
    const response = await fetch(projectFileUrl(name, latest, "spec.json"));
    if (response.ok) {
      const spec = await response.json();
      currentSpec = spec;
      currentStyle = spec.style || currentStyle;
      els.buildBtn.disabled = false;
      renderFurnitureList();
    }
  } catch (error) {
    // Spec file is a nice-to-have here; the GLB still loads below.
  }
  showVersion(name, latest, currentStyle);
  setStatus("Reopened project " + name + ", " + latest + ".", "ok");
}

// --- wiring -----------------------------------------------------------------------
els.planBtn.addEventListener("click", planRoom);
els.confirmBtn.addEventListener("click", confirmPlan);
els.buildBtn.addEventListener("click", () => {
  if (currentSpec) startBuild(currentSpec);
});
els.projectName.addEventListener("change", () => {
  currentProject = els.projectName.value.trim() || "living_room";
});
$("view-iso").addEventListener("click", () => presetFlight("iso"));
$("view-top").addEventListener("click", () => presetFlight("top"));
$("view-front").addEventListener("click", () => presetFlight("front"));
els.autoOrbitBtn.addEventListener("click", () => {
  controls.autoRotate = !controls.autoRotate;
  els.autoOrbitBtn.textContent = "Auto-orbit: " + (controls.autoRotate ? "on" : "off");
  els.autoOrbitBtn.setAttribute("aria-pressed", String(controls.autoRotate));
});
els.compareBtn.addEventListener("click", compareVersions);
els.compareViewA.addEventListener("click", () => {
  if (els.compareA.value) showVersion(currentProject, els.compareA.value, currentStyle);
});
els.compareViewB.addEventListener("click", () => {
  if (els.compareB.value) showVersion(currentProject, els.compareB.value, currentStyle);
});
els.refreshProjectsBtn.addEventListener("click", refreshProjects);

// --- init ---------------------------------------------------------------------------
resizeViewer();
renderFurnitureList();
renderVersionList();
animate();
loadStyles().then(() => refreshProjects());
