"""M1 server tests: stdlib urllib against a live server on an
ephemeral port. No SolidCraft is run here: the build test uses a
spec that fails InteriorSpec validation in the worker, so the
build-interior subprocess is never spawned.
"""
import json
import threading
import time
import urllib.error
import urllib.request

import pytest

from solidcraft_text_to_cad import serve as serve_mod
from solidcraft_text_to_cad.interior import plan_interior_from_prompt
from solidcraft_text_to_cad.palette import get_palette


@pytest.fixture(scope="module")
def base_url(tmp_path_factory):
    projects = tmp_path_factory.mktemp("projects")
    serve_mod.PROJECTS_DIR = projects
    server = serve_mod.create_server("127.0.0.1", 0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    port = server.server_address[1]
    yield f"http://127.0.0.1:{port}", projects
    server.shutdown()
    server.server_close()


def _req(base, method, path, body=None):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    request = urllib.request.Request(
        base + path, data=data, method=method,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=10) as resp:
            return resp.status, json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8")
        try:
            return exc.code, json.loads(raw)
        except ValueError:
            return exc.code, {"raw": raw}


def _req_text(base, path):
    with urllib.request.urlopen(base + path, timeout=10) as resp:
        return resp.status, resp.read().decode("utf-8")


def _poll_job(base, job_id, timeout=10.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        status, job = _req(base, "GET", f"/api/jobs/{job_id}")
        assert status == 200
        if job["status"] in ("done", "failed"):
            return job
        time.sleep(0.05)
    raise AssertionError(f"job {job_id} did not finish: {job}")


def _plan_spec(base):
    status, payload = _req(base, "POST", "/api/plan", {
        "prompt": "forest living room, 5.4 x 4.4 m",
    })
    assert status == 200, payload
    return payload["spec"]


# -- static root and styles ---------------------------------------------

def test_root_serves_index_with_vendored_three_importmap(base_url):
    base, _ = base_url
    status, text = _req_text(base, "/")
    assert status == 200
    assert "SolidCraft" in text
    assert "./vendor/three/three.module.js" in text


def test_vendor_three_served(base_url):
    base, _ = base_url
    status, text = _req_text(base, "/static/vendor/three/three.module.js")
    assert status == 200
    assert "THREE" in text or "WebGLRenderer" in text
    # r187 splits the core: three.module.js re-exports ./three.core.js,
    # so the core file must be vendored and served too.
    assert "./three.core.js" in text
    status, _ = _req_text(base, "/static/vendor/three/three.core.js")
    assert status == 200


def test_styles_list_has_6_styles(base_url):
    base, _ = base_url
    status, payload = _req(base, "GET", "/api/styles")
    assert status == 200
    assert payload["styles"] == [
        "warm-terracotta", "forest", "coastal",
        "desert", "monochrome", "jewel",
    ]
    assert "calm" in payload["moods"]
    assert "warm" in payload["moods"]


# -- plan -----------------------------------------------------------------

def test_plan_forest_room_with_readback(base_url):
    base, _ = base_url
    status, payload = _req(base, "POST", "/api/plan", {
        "prompt": "forest living room, 5.4 x 4.4 m",
    })
    assert status == 200, payload
    spec = payload["spec"]
    assert spec["style"] == "forest"
    assert spec["room"]["length"] == 5400.0
    assert spec["room"]["width"] == 4400.0
    readback = payload["readback"]
    assert readback["style"] == "forest"
    assert readback["rooms"][0]["length_mm"] == 5400.0
    assert readback["rooms"][0]["width_mm"] == 4400.0
    assert readback["rooms"][0]["openings"], "readback must list openings"
    for key in ("assumptions", "missing", "unsupported"):
        assert key in readback


def test_plan_unknown_style_returns_400(base_url):
    base, _ = base_url
    status, payload = _req(base, "POST", "/api/plan", {
        "prompt": "forest living room, 5.4 x 4.4 m",
        "style": "not-a-style",
    })
    assert status == 400
    assert "error" in payload


def test_plan_empty_prompt_returns_400(base_url):
    base, _ = base_url
    status, payload = _req(base, "POST", "/api/plan", {"prompt": "  "})
    assert status == 400
    assert "error" in payload


# -- spec edit ------------------------------------------------------------

def test_spec_edit_style_swap_validates(base_url):
    base, _ = base_url
    spec = _plan_spec(base)
    status, payload = _req(base, "POST", "/api/spec/edit", {
        "spec": spec, "style": "warm-terracotta",
    })
    assert status == 200, payload
    new = payload["spec"]
    assert new["style"] == "warm-terracotta"
    assert new["palette"]["feature_wall"] == get_palette("warm-terracotta")["feature_wall"]


def test_spec_edit_unknown_style_returns_400(base_url):
    base, _ = base_url
    spec = _plan_spec(base)
    status, payload = _req(base, "POST", "/api/spec/edit", {
        "spec": spec, "style": "not-a-style",
    })
    assert status == 400
    assert "error" in payload


def test_spec_edit_remove_and_add_tree(base_url):
    base, _ = base_url
    spec = _plan_spec(base)
    names = [p["name"] for p in spec["furniture"]]
    assert "tree" in names
    status, payload = _req(base, "POST", "/api/spec/edit", {
        "spec": spec, "remove_furniture": ["tree"],
    })
    assert status == 200, payload
    removed = payload["spec"]
    assert "tree" not in [p["name"] for p in removed["furniture"]]
    status, payload = _req(base, "POST", "/api/spec/edit", {
        "spec": removed, "add_furniture": ["tree"],
    })
    assert status == 200, payload
    added = payload["spec"]
    assert "tree" in [p["name"] for p in added["furniture"]]
    # Adding a piece that is already present is a no-op, not an error.
    status, payload = _req(base, "POST", "/api/spec/edit", {
        "spec": added, "add_furniture": ["tree"],
    })
    assert status == 200, payload
    assert [p["name"] for p in payload["spec"]["furniture"]].count("tree") == 1


def test_spec_edit_refuses_floor_finish_removal(base_url):
    base, _ = base_url
    spec = _plan_spec(base)
    status, payload = _req(base, "POST", "/api/spec/edit", {
        "spec": spec, "remove_furniture": ["floor_finish"],
    })
    assert status == 400
    assert "error" in payload


def test_spec_edit_unknown_piece_returns_400(base_url):
    base, _ = base_url
    spec = _plan_spec(base)
    status, payload = _req(base, "POST", "/api/spec/edit", {
        "spec": spec, "remove_furniture": ["no-such-piece"],
    })
    assert status == 400
    assert "error" in payload


# -- build jobs (no SolidCraft) -------------------------------------------

def test_saved_spec_shape_matches_cli_run_folder(tmp_path):
    """Saved spec.json must be the canonical CLI shape: model_dump()
    only, no derived "palette" field, exactly what history.save_run
    writes for a CLI run folder. A spec saved by the server must
    round-trip through InteriorSpec(**data) unchanged.
    """
    from solidcraft_text_to_cad.history import save_run
    from solidcraft_text_to_cad.interior import InteriorSpec

    spec = plan_interior_from_prompt("forest living room, 5.4 x 4.4 m")
    saved = serve_mod._spec_file_data(spec)
    assert "palette" not in saved, "derived palette must not be saved"
    assert saved == spec.model_dump()
    # Same shape as the CLI run folder.
    run_dir = save_run(tmp_path / "run", "forest living room", spec=spec)
    cli_saved = json.loads((run_dir / "spec.json").read_text(encoding="utf-8"))
    assert saved == cli_saved
    # Round-trips, and the rebuilt spec resolves the same palette.
    rebuilt = InteriorSpec(**saved)
    assert rebuilt.resolved_palette == spec.resolved_palette
    assert rebuilt.to_dict()["palette"] == spec.resolved_palette


def test_build_bad_spec_fails_cleanly_without_touching_previous(base_url):
    base, projects = base_url
    # A previous good version, with a sentinel file, must survive.
    prev = projects / "demo" / "v1"
    prev.mkdir(parents=True)
    (prev / "spec.json").write_text('{"sentinel": true}', encoding="utf-8")
    good = plan_interior_from_prompt("forest living room, 5.4 x 4.4 m")
    bad = good.model_dump()
    bad["room"]["length"] = 1000.0  # below the 5000 mm layout minimum
    status, payload = _req(base, "POST", "/api/build", {
        "project": "demo", "spec": bad,
    })
    assert status == 202, payload
    job_id = payload["id"]
    assert payload["status"] in ("queued", "running", "failed")
    job = _poll_job(base, job_id)
    assert job["status"] == "failed"
    assert job["error"], "failed job must carry an error message"
    assert "room" in job["error"].lower()
    assert (prev / "spec.json").read_text(encoding="utf-8") == '{"sentinel": true}'
    assert not (projects / "demo" / "v2").exists()
    status, payload = _req(base, "GET", "/api/projects")
    assert status == 200
    demo = [p for p in payload["projects"] if p["name"] == "demo"]
    assert demo and demo[0]["versions"] == ["v1"]


def test_build_missing_spec_returns_400(base_url):
    base, _ = base_url
    status, payload = _req(base, "POST", "/api/build", {"project": "demo"})
    assert status == 400
    assert "error" in payload


def test_unknown_job_returns_404(base_url):
    base, _ = base_url
    status, payload = _req(base, "GET", "/api/jobs/job-999999")
    assert status == 404
    assert "error" in payload
