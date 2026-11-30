"""Render the COLOURFUL variant of the courtyard house.

Opens house-colorful.blend (built by recolour_house.py, never the
original) and renders the same four shots as the original, same
camera positions and lights, so the two versions compare directly:
  aerial-colorful.png: high over the SW corner (-6,-6,11) -> (7,7,1)
  interior-living-colorful.png: Living/Dining SW corner (3.9,0.4,2.05)
      -> (9.5,3.0,1.2), across the table to the glass doors
  interior-bedroom-colorful.png: Bedroom NE corner (6.6,13.6,2.05)
      -> (4.0,10.8,0.9), across the full bed to the glass doors
      (the re-shot v2 angle; the SW-corner original cropped the bed)
  interior-tatami-colorful.png: Tatami room SE corner (3.1,10.9,2.05)
      -> (0.4,13.6,0.6), tilted down so the mats fill the frame
Interior cameras at eye height 1.6 m above the floor (z 2.05).
Camera clearance check before each render; a blocked camera refuses
to render rather than producing a black frame.
Cycles 64 samples, OIDN, 1280x720.

Run headless:
  ~/workspace/cad/blender/blender-4.2.3-linux-x64/blender -b -P render_colorful.py
"""
import os

import bpy
from mathutils import Vector

OUT = os.path.dirname(os.path.abspath(__file__))
bpy.ops.wm.open_mainfile(filepath=os.path.join(OUT, "house-colorful.blend"))
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples = 64
scene.cycles.use_denoising = True
scene.cycles.denoiser = "OPENIMAGEDENOISE"
scene.render.resolution_x = 1280
scene.render.resolution_y = 720

EYE_Z = 0.45 + 1.6  # 2.05


def clear(pos, skip_cats, margin=0.15):
    p = Vector(pos)
    for o in scene.objects:
        if o.type != "MESH":
            continue
        if any(o.name.startswith(c + "_") for c in skip_cats):
            continue
        lo = [min(c[i] for c in (o.matrix_world @ Vector(v) for v in o.bound_box)) for i in range(3)]
        hi = [max(c[i] for c in (o.matrix_world @ Vector(v) for v in o.bound_box)) for i in range(3)]
        if all(lo[i] - margin <= p[i] <= hi[i] + margin for i in range(3)):
            return False, o.name
    return True, None


def render_shot(name, cam_pos, target, lens=35):
    ok, blocker = clear(cam_pos, skip_cats=("wall", "floor_board", "ground", "roof_panel",
                                            "cladding", "sill", "joist", "footing", "plate"))
    print(f"camera {name} at {cam_pos} clearance: {ok} blocker={blocker}", flush=True)
    if not ok:
        raise SystemExit(f"camera {name} inside {blocker}, refusing to render black")
    cam_data = bpy.data.cameras.new(f"Cam_{name}")
    cam_data.lens = lens
    cam = bpy.data.objects.new(f"Cam_{name}", cam_data)
    scene.collection.objects.link(cam)
    cam.location = cam_pos
    direction = Vector(target) - cam.location
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    scene.camera = cam
    scene.render.filepath = os.path.join(OUT, f"{name}.png")
    bpy.ops.render.render(write_still=True)
    print(f"rendered {name}.png", flush=True)


render_shot("aerial-colorful", (-6.0, -6.0, 11.0), (7.0, 7.0, 1.0))
render_shot("interior-living-colorful", (3.9, 0.4, EYE_Z), (9.5, 3.0, 1.2))
render_shot("interior-bedroom-colorful", (6.6, 13.6, EYE_Z), (4.0, 10.8, 0.9))
render_shot("interior-tatami-colorful", (3.1, 10.9, EYE_Z), (0.4, 13.6, 0.6))
print("colourful renders done")
