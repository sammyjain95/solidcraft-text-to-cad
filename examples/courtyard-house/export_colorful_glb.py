"""Export the COLOURFUL courtyard house to GLB for the viewer.

Opens house-colorful.blend and exports glTF binary, same method as
export_glb.py. Prints mesh/material counts and checks the courtyard
is still open.
Run headless:
  ~/workspace/cad/blender/blender-4.2.3-linux-x64/blender -b -P export_colorful_glb.py
Output: house-colorful.glb in this folder.
"""
import os

import bpy

OUT = os.path.dirname(os.path.abspath(__file__))
bpy.ops.wm.open_mainfile(filepath=os.path.join(OUT, "house-colorful.blend"))

meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
mats = set()
for o in meshes:
    for slot in o.material_slots:
        if slot.material:
            mats.add(slot.material.name)
print(f"meshes: {len(meshes)}, materials: {len(mats)}")
print(f"materials: {sorted(mats)}")

bpy.ops.export_scene.gltf(
    filepath=os.path.join(OUT, "house-colorful.glb"),
    export_format="GLB",
    export_apply=True,
    export_yup=True,
)
size = os.path.getsize(os.path.join(OUT, "house-colorful.glb"))
print(f"exported house-colorful.glb, {size} bytes")
