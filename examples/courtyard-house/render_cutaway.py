"""Dollhouse cutaway render of the courtyard house.

Opens a house .blend, hides the roof (roof_panel, roof_strip, rafter)
and omits the front (south, y=0) outer walls and cladding, so the
whole 14 x 14 m floor reads in one isometric shot from the SW corner.
Soft daylight, neutral background, Cycles 64 samples OIDN 1280x720.

Usage:
  blender -b -P render_cutaway.py -- <blend-file> <output-png>
e.g. blender -b -P render_cutaway.py -- house-colorful.blend cutaway-colorful.png
     blender -b -P render_cutaway.py -- house.blend cutaway.png
The source .blend is opened read-only in effect: nothing is saved
back to it.
"""
import os
import sys

import bpy
from mathutils import Vector

OUT = os.path.dirname(os.path.abspath(__file__))
argv = sys.argv[sys.argv.index("--") + 1:]
BLEND = os.path.join(OUT, argv[0]) if len(argv) > 0 else os.path.join(OUT, "house.blend")
OUTPNG = os.path.join(OUT, argv[1]) if len(argv) > 1 else os.path.join(OUT, "cutaway.png")

bpy.ops.wm.open_mainfile(filepath=BLEND)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples = 64
scene.cycles.use_denoising = True
scene.cycles.denoiser = "OPENIMAGEDENOISE"
scene.render.resolution_x = 1280
scene.render.resolution_y = 720

hidden = []
for o in scene.objects:
    if o.type != "MESH":
        continue
    # Roof off: panels, standing-seam strips, rafters.
    if o.name.startswith(("roof_panel_", "roof_strip_", "rafter_")):
        o.hide_render = True
        hidden.append(o.name)
        continue
    # Front (south) outer walls and cladding off: centre y near 0.
    if o.name.startswith(("wall_", "cladding_")):
        cx = o.matrix_world.translation
        if cx.y < 0.3:
            o.hide_render = True
            hidden.append(o.name)
print(f"hidden for cutaway: {len(hidden)} objects (roof + south outer walls)")

# Isometric from the SW corner: azimuth 45 deg, elevation ~35 deg,
# far enough for the whole 14 m floor to fit.
cam_pos = (-6.0, -6.0, 13.5)
target = (7.0, 7.0, 0.5)
cam_data = bpy.data.cameras.new("Cam_cutaway")
cam_data.lens = 35
cam = bpy.data.objects.new("Cam_cutaway", cam_data)
scene.collection.objects.link(cam)
cam.location = cam_pos
direction = Vector(target) - cam.location
cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
scene.camera = cam
scene.render.filepath = OUTPNG
bpy.ops.render.render(write_still=True)
print(f"rendered {os.path.basename(OUTPNG)} from {BLEND}")
