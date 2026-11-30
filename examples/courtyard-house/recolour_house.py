"""Recolour the Japanese courtyard house: whole-house colourful variant.

Opens house.blend (the restrained original: near-black charred cedar,
pale plaster, dark grey roof, so only the red maple and green moss pop)
and reassigns EVERY material to a vibrant but still Japanese palette,
exterior as well as interior. Saves as house-colorful.blend; the
original house.blend is never overwritten.

New palette (sRGB hex, converted to linear for Blender's Principled
BSDF so the rendered colour matches the hex):
  cladding / posts / plates / tie beams / glass-door frames:
      terracotta-vermilion #C1502E (was near-black charred cedar)
  rafters: darker terracotta #8C3B22
  roof panels: deep teal #0F5E6B (was dark grey)
  roof strips: bright teal #0E7C86
  plaster walls: sage green #9CAF88 (was pale beige)
  tatami: warm golden straw #D9B45B (kept straw, warmed)
  tatami edging: deep indigo #1F2A44 (was black)
  washi: warm cream #F7E8C3
  wood (shoji frames, sills, joists, furniture): honey oak #C08A3E
  floor boards: honey-oak #D9A45B
  wet stone: blue-grey slate #5B7A8C
  dry stone: warm sandstone #C9A86A
  concrete footings: warm grey #9C8F80
  ground / moss: vivid green #3E9B4F
  maple trunk: warm brown #6B4226; foliage scarlet #D9261C / coral #F2600C
  glass: clearer aqua #BFE3E8, alpha 0.18 (was milky 0.35) so the
      maple is visible through it from inside
  white (mattress, pillow, toilet, tub): split by object, see below

Object-level accents (furniture must be colourful too, not just the
shell): dining chairs -> deep teal #2A7F7F, bed mattress -> mustard
#E9B44C, bed pillow -> coral #E2725B, tatami low table -> deep teal,
kitchen counter -> sage #7A9B6D, bath tub -> deep teal, WC toilet and
sink stay warm cream #FFF3D6.

Run headless:
  ~/workspace/cad/blender/blender-4.2.3-linux-x64/blender -b -P recolour_house.py
Output: house-colorful.blend in this folder, plus a printed
before/after material table (old sRGB hex -> new sRGB hex) so the
change is auditable.
"""
import os

import bpy

OUT = os.path.dirname(os.path.abspath(__file__))
bpy.ops.wm.open_mainfile(filepath=os.path.join(OUT, "house.blend"))


def srgb_to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def linear_to_srgb(c):
    return 12.92 * c if c <= 0.0031308 else 1.055 * (c ** (1.0 / 2.4)) - 0.055


def hex_to_linear(h):
    h = h.lstrip("#")
    return tuple(srgb_to_linear(int(h[i:i + 2], 16) / 255.0) for i in (0, 2, 4))


def to_hex(rgb):
    return "#" + "".join(f"{max(0, min(255, round(linear_to_srgb(c) * 255))):02X}" for c in rgb)


def set_mat(name, hex_color, rough=None, metallic=None, alpha=None):
    m = bpy.data.materials.get(name)
    if m is None:
        print(f"WARNING: material {name} not found, skipping")
        return None
    b = m.node_tree.nodes["Principled BSDF"]
    old = tuple(b.inputs["Base Color"].default_value[:3])
    b.inputs["Base Color"].default_value = (*hex_to_linear(hex_color), 1.0)
    if rough is not None:
        b.inputs["Roughness"].default_value = rough
    if metallic is not None:
        b.inputs["Metallic"].default_value = metallic
    if alpha is not None:
        b.inputs["Alpha"].default_value = alpha
    print(f"{name}: {to_hex(old)} -> {hex_color}")
    return m


NEW = {
    "charred_cedar": ("#C1502E", None, None, None),
    "charred_cedar_dark": ("#8C3B22", None, None, None),
    "pale_plaster": ("#9CAF88", None, None, None),
    "dark_roof": ("#0F5E6B", 0.4, 0.55, None),
    "roof_strip": ("#0E7C86", 0.3, 0.6, None),
    "tatami": ("#D9B45B", None, None, None),
    "tatami_edging": ("#1F2A44", None, None, None),
    "washi": ("#F7E8C3", None, None, None),
    "wood": ("#C08A3E", None, None, None),
    "wood_floor": ("#D9A45B", 0.35, None, None),
    "wet_stone": ("#5B7A8C", 0.25, None, None),
    "stone_dry": ("#C9A86A", None, None, None),
    "concrete": ("#9C8F80", None, None, None),
    "moss": ("#3E9B4F", None, None, None),
    "maple_trunk": ("#6B4226", None, None, None),
    "red_maple": ("#D9261C", None, None, None),
    "red_maple_light": ("#F2600C", None, None, None),
    "glass": ("#BFE3E8", 0.05, None, 0.18),
    "white": ("#FFF3D6", None, None, None),
    "steel": ("#4A6B7A", 0.3, 0.8, None),
}

print("=== MATERIAL RECOLOUR: old sRGB hex -> new sRGB hex ===")
for name, (hex_color, rough, metallic, alpha) in NEW.items():
    set_mat(name, hex_color, rough, metallic, alpha)

# --- object-level furniture accents -------------------------------------
def accent_mat(name, hex_color, rough=0.7):
    m = bpy.data.materials.get(name)
    if m is None:
        m = bpy.data.materials.new(name)
        m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*hex_to_linear(hex_color), 1.0)
    b.inputs["Roughness"].default_value = rough
    return m


TEAL = accent_mat("accent_teal", "#2A7F7F")
MUSTARD = accent_mat("accent_mustard", "#E9B44C")
CORAL = accent_mat("accent_coral", "#E2725B")
SAGE_DARK = accent_mat("accent_sage", "#7A9B6D")
CREAM = bpy.data.materials.get("white")

ACCENTS = [
    ("chair_", TEAL),
    ("bed_mattress", MUSTARD),
    ("bed_pillow", CORAL),
    ("tatami_table", TEAL),
    ("kitchen_counter", SAGE_DARK),
    ("bath_tub", TEAL),
]
for o in bpy.context.scene.objects:
    if o.type != "MESH":
        continue
    for key, mat in ACCENTS:
        if key in o.name:
            o.data.materials.clear()
            o.data.materials.append(mat)
            print(f"accent: {o.name} -> {mat.name}")
            break

# Brighten the world a touch so the colours read.
world = bpy.context.scene.world
if world and world.use_nodes:
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.75, 0.80, 0.85, 1.0)
    bg.inputs[1].default_value = 0.7

meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
mats = sorted({s.material.name for o in meshes for s in o.material_slots if s.material})
print(f"meshes: {len(meshes)}, materials: {len(mats)}")
print(f"materials: {mats}")

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "house-colorful.blend"))
print("saved house-colorful.blend (original house.blend untouched)")
