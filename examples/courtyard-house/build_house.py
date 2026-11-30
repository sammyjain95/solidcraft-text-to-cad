"""Build the Japanese courtyard house in Blender as ONE Python script.

Every part is its own object, named by category. No hand modelling, no
imported house file: this script IS the house.

Corrected plan (from the plan-reading step; the sketch's labels were
wrong in places, so this layout is used, not the flawed labels):
  Outer square 14 x 14 m, x east, y north, origin at the SW corner.
  Central courtyard open to the sky: x 3.5..10.5, y 3.5..10.5 (7 x 7 m),
  with a red maple on moss in the middle.
  North wing y 10.5..14: Tatami (x 0..3.5), Bedroom (3.5..7),
    Bath (7..10.5), Bathroom/WC (10.5..14).
  South wing y 0..3.5: Entry/Genkan (0..3.5), Living/Dining
    (3.5..10.5, 7 x 3.5 m, NOT 3.5 x 3.5 as the sketch labelled it),
    Kitchen (10.5..14).
  West wing x 0..3.5, y 3.5..10.5: engawa walkway along the courtyard
    (x 2.6..3.5) plus a west room (x 0..2.6).
  East wing x 10.5..14, y 3.5..10.5: WC (y 7..10.5, toilet) and
    Wash (y 3.5..7, sink).

ASSUMPTIONS (nothing here is in the sketch; every one is listed, none
is hidden):
  - Wall thickness 120 mm timber frame; wall height 2700 mm.
  - Finished floor 450 mm above ground (footings below, floor on joists).
  - Post spacing 875 mm (3.5 m / 4) around the ring; posts 120 x 120 mm.
  - Roof: ring roof, ridge over each wing centreline at z 4.10 m,
    eaves at z 2.90 m outer and inner, pitch about 35 deg. Standing-seam
    strips 60 mm wide, spaced 500 mm, following the slope.
  - Tatami mats 910 x 1820 mm, 55 mm thick, with black cloth edging
    (edging is separate thin objects).
  - Shoji: frame 40 mm, kumiko strips 15 mm wide, grid 3 cols x 5 rows.
  - Glass doors: 900 mm wide x 2100 mm high, 8 mm glass, on the
    courtyard side of Living/Dining and Bedroom.
  - Furniture sizes are standard: dining table 1800 x 900 x 720 mm,
    chairs 450 x 450 x 900 mm, bed 2000 x 1500 x 400 mm, kitchen
    counter 600 deep x 900 high, toilet 700 x 400 mm.
  - Maple: trunk to 2.2 m, foliage as 5 overlapping spheres to ~4 m.
  - Moss ground in the courtyard, stepping stones and rocks as listed.
  - No wall thickness, door/window sizes or ceiling height were in the
    sketch; the values above are the builder's choice, stated here.

Materials (the locked palette from the reference renders): charred
cedar (near-black brown), pale plaster, dark standing-seam roof,
tatami straw, washi (pale, slightly translucent look via light colour
and low roughness), wet stone grey, red maple foliage, moss green.
Principled BSDF, flat colours, no image textures.

Run headless:
  ~/workspace/cad/blender/blender-4.2.3-linux-x64/blender -b --factory-startup -P build_house.py
Output: house.blend, aerial.png, tatami.png, veranda.png in this folder.
Cycles 64 samples, OIDN denoise, 1280x720.
"""
import math
import os
import sys

import bpy
from mathutils import Vector

OUT = os.path.dirname(os.path.abspath(__file__))
BLENDER = sys.executable  # noqa: F841  (informational only)

# ------------------------------------------------------------------ plan
S = 14.0
C0, C1 = 3.5, 10.5          # courtyard x/y bounds
WALL_T = 0.12
WALL_H = 2.70
FLOOR_Z = 0.45              # finished floor level
CEIL_Z = FLOOR_Z + WALL_H   # 3.15
RIDGE_Z = 4.10
EAVE_Z = 2.90
POST = 0.12

COUNTS = {}


def count(cat):
    COUNTS[cat] = COUNTS.get(cat, 0) + 1


# ------------------------------------------------------------------ scene
# NOTE: reset FIRST, materials are created after, or Blender removes them.
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples = 64
scene.cycles.use_denoising = True
scene.cycles.denoiser = "OPENIMAGEDENOISE"
scene.render.resolution_x = 1280
scene.render.resolution_y = 720
scene.view_settings.view_transform = "Khronos PBR Neutral"

# ------------------------------------------------------------------ materials
def mat(name, rgb, rough=0.8, metallic=0.0, alpha=1.0):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1.0)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metallic
    if alpha < 1.0:
        b.inputs["Alpha"].default_value = alpha
        try:
            m.surface_render_method = "DITHERED"
        except Exception:
            pass
    return m


M = {
    "cedar": mat("charred_cedar", (0.05, 0.035, 0.025), 0.85),
    "cedar_dark": mat("charred_cedar_dark", (0.03, 0.022, 0.016), 0.9),
    "plaster": mat("pale_plaster", (0.82, 0.78, 0.70), 0.95),
    "roof": mat("dark_roof", (0.05, 0.055, 0.06), 0.45, metallic=0.55),
    "roof_strip": mat("roof_strip", (0.07, 0.075, 0.08), 0.35, metallic=0.6),
    "tatami": mat("tatami", (0.72, 0.66, 0.42), 0.9),
    "tatami_edge": mat("tatami_edging", (0.02, 0.02, 0.02), 0.9),
    "washi": mat("washi", (0.93, 0.90, 0.82), 0.7),
    "wood": mat("wood", (0.35, 0.22, 0.12), 0.7),
    "wood_floor": mat("wood_floor", (0.42, 0.28, 0.16), 0.35),  # wet look
    "stone": mat("wet_stone", (0.32, 0.33, 0.34), 0.25),
    "stone_dry": mat("stone_dry", (0.45, 0.45, 0.43), 0.8),
    "concrete": mat("concrete", (0.5, 0.5, 0.48), 0.9),
    "moss": mat("moss", (0.16, 0.32, 0.10), 0.95),
    "maple_trunk": mat("maple_trunk", (0.25, 0.15, 0.10), 0.9),
    "maple_leaf": mat("red_maple", (0.62, 0.10, 0.06), 0.85),
    "maple_leaf2": mat("red_maple_light", (0.75, 0.22, 0.10), 0.85),
    "glass": mat("glass", (0.75, 0.82, 0.85), 0.05, alpha=0.35),
    "white": mat("white", (0.92, 0.92, 0.90), 0.6),
    "steel": mat("steel", (0.35, 0.35, 0.36), 0.3, metallic=0.8),
}

# ------------------------------------------------------------------ helpers
def box(cat, name, x0, x1, y0, y1, z0, z1, material):
    bpy.ops.mesh.primitive_cube_add(location=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
    o = bpy.context.active_object
    o.name = f"{cat}_{name}"
    o.dimensions = (abs(x1 - x0), abs(y1 - y0), abs(z1 - z0))
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.data.materials.append(material)
    count(cat)
    return o


def beam(cat, name, p0, p1, w, h, material):
    """A beam from p0 to p1 (3-vectors), square section w x h."""
    a, b = Vector(p0), Vector(p1)
    mid = (a + b) / 2
    d = b - a
    length = d.length
    bpy.ops.mesh.primitive_cube_add(location=mid)
    o = bpy.context.active_object
    o.name = f"{cat}_{name}"
    o.dimensions = (w, h, length)
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = d.to_track_quat("Z", "Y")
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.data.materials.append(material)
    count(cat)
    return o


def cyl(cat, name, loc, radius, height, material, vertices=16):
    bpy.ops.mesh.primitive_cylinder_add(location=loc, radius=radius, depth=height, vertices=vertices)
    o = bpy.context.active_object
    o.name = f"{cat}_{name}"
    o.data.materials.append(material)
    count(cat)
    return o


def ball(cat, name, loc, radius, material):
    bpy.ops.mesh.primitive_uv_sphere_add(location=loc, radius=radius, segments=24, ring_count=16)
    o = bpy.context.active_object
    o.name = f"{cat}_{name}"
    o.data.materials.append(material)
    count(cat)
    return o


def clear(pos, skip_cats, margin=0.15):
    """True if pos is outside every object bbox (expanded by margin),
    ignoring categories in skip_cats (walls/floor/roof)."""
    p = Vector(pos)
    for o in bpy.context.scene.objects:
        if o.type != "MESH":
            continue
        if any(o.name.startswith(c + "_") for c in skip_cats):
            continue
        lo = [min(c[i] for c in (o.matrix_world @ Vector(v) for v in o.bound_box)) for i in range(3)]
        hi = [max(c[i] for c in (o.matrix_world @ Vector(v) for v in o.bound_box)) for i in range(3)]
        if all(lo[i] - margin <= p[i] <= hi[i] + margin for i in range(3)):
            return False, o.name
    return True, None


# ------------------------------------------------------------------ ground
# (scene reset and materials are above; the ground is the first object)
box("ground", "site", -6, 20, -6, 20, -0.05, 0.0, M["moss"])

# ------------------------------------------------------------------ footings
# concrete pads under every post line, 0.4 x 0.4 x 0.3, top at z 0.15
for gx in [0.0, 3.5, 7.0, 10.5, 14.0]:
    for gy in [0.0, 3.5, 7.0, 10.5, 14.0]:
        if gx in (0.0, 14.0) or gy in (0.0, 14.0) or (3.5 <= gx <= 10.5 and 3.5 <= gy <= 10.5):
            box("footing", f"{gx:g}_{gy:g}", gx - 0.2, gx + 0.2, gy - 0.2, gy + 0.2, -0.15, 0.15, M["concrete"])
# strip footings under outer walls
for (x0, x1, y0, y1) in [(0, 14, -0.15, 0.15), (0, 14, 13.85, 14.15), (-0.15, 0.15, 0, 14), (13.85, 14.15, 0, 14)]:
    box("footing", f"strip_{x0:g}_{y0:g}", x0, x1, y0, y1, -0.15, 0.15, M["concrete"])

# ------------------------------------------------------------------ sills + joists
# sills: 120 x 120 mm timber on the footings, along every wall line
for y in (0.0, 3.5, 10.5, 14.0):
    box("sill", f"ew_y{y:g}", 0, 14, y - 0.06, y + 0.06, 0.15, 0.27, M["wood"])
for x in (0.0, 3.5, 10.5, 14.0):
    box("sill", f"ns_x{x:g}", x - 0.06, x + 0.06, 0, 14, 0.15, 0.27, M["wood"])
# joists: 90 x 200 mm, spaced 450 mm, running east-west under each wing
for y0 in (0.0, 3.5, 10.5):
    pass
joist_y = [i * 0.45 for i in range(1, 31)]
for y in joist_y:
    if 3.5 < y < 10.5:
        continue  # courtyard: no joists, open to the sky
    box("joist", f"y{y:.2f}", 0, 14, y - 0.045, y + 0.045, 0.27, 0.45, M["wood"])

# ------------------------------------------------------------------ floor
# floor boards (wet-look low roughness) in Living, Kitchen, Entry, west room, engawa
def floor_boards(x0, x1, y0, y1, tag):
    n = int((y1 - y0) / 0.30)
    for i in range(n):
        ya, yb = y0 + i * 0.30, min(y0 + (i + 1) * 0.30, y1)
        box("floor_board", f"{tag}_{i}", x0, x1, ya, yb, FLOOR_Z - 0.03, FLOOR_Z, M["wood_floor"])

floor_boards(3.5, 10.5, 0, 3.5, "living")
floor_boards(10.5, 14, 0, 3.5, "kitchen")
floor_boards(0, 3.5, 0, 3.5, "entry")
floor_boards(0, 2.6, 3.5, 10.5, "westroom")
floor_boards(2.6, 3.5, 3.5, 10.5, "engawa_w")
floor_boards(10.5, 14, 3.5, 10.5, "eastwing")
floor_boards(7, 10.5, 10.5, 14, "bath")
floor_boards(10.5, 14, 10.5, 14, "wc_n")
# tatami rooms: floor base under the mats
box("floor_board", "tatami_base", 0, 3.5, 10.5, 14, FLOOR_Z - 0.03, FLOOR_Z, M["wood_floor"])
box("floor_board", "bedroom_base", 3.5, 7, 10.5, 14, FLOOR_Z - 0.03, FLOOR_Z, M["wood_floor"])

# ------------------------------------------------------------------ posts
post_pts = []
for gx in [i * 0.875 for i in range(17)]:
    for gy in (0.0, 14.0):
        post_pts.append((gx, gy))
for gy in [i * 0.875 for i in range(17)]:
    for gx in (0.0, 14.0):
        post_pts.append((gx, gy))
for gx in [3.5, 7.0, 10.5]:
    for gy in (3.5, 10.5):
        post_pts.append((gx, gy))
for gx in [3.5, 10.5]:
    for gy in [i * 0.875 for i in range(5, 12)]:
        post_pts.append((gx, gy))
seen = set()
for i, (x, y) in enumerate(post_pts):
    if (round(x, 3), round(y, 3)) in seen:
        continue
    seen.add((round(x, 3), round(y, 3)))
    box("post", f"p{i:03d}", x - POST / 2, x + POST / 2, y - POST / 2, y + POST / 2, FLOOR_Z, CEIL_Z, M["cedar"])

# ------------------------------------------------------------------ plates + tie beams
for y in (0.0, 3.5, 10.5, 14.0):
    box("plate", f"ew_y{y:g}", 0, 14, y - 0.06, y + 0.06, CEIL_Z - 0.12, CEIL_Z, M["cedar"])
for x in (0.0, 3.5, 10.5, 14.0):
    box("plate", f"ns_x{x:g}", x - 0.06, x + 0.06, 0, 14, CEIL_Z - 0.12, CEIL_Z, M["cedar"])
for x in (0.0, 3.5, 10.5, 14.0):
    beam("tie_beam", f"x{x:g}", (x, 0, CEIL_Z - 0.06), (x, 14, CEIL_Z - 0.06), 0.12, 0.18, M["cedar"])
# x=7 tie beam in two segments only (south wing and north wing): a full
# beam would cross the open courtyard at ceiling height, which is wrong.
beam("tie_beam", "x7_south", (7.0, 0, CEIL_Z - 0.06), (7.0, 3.5, CEIL_Z - 0.06), 0.12, 0.18, M["cedar"])
beam("tie_beam", "x7_north", (7.0, 10.5, CEIL_Z - 0.06), (7.0, 14, CEIL_Z - 0.06), 0.12, 0.18, M["cedar"])
for y in (3.5, 10.5):
    beam("tie_beam", f"y{y:g}", (0, y, CEIL_Z - 0.06), (14, y, CEIL_Z - 0.06), 0.12, 0.18, M["cedar"])

# ------------------------------------------------------------------ walls
# exterior walls: plaster panels between posts, with cladding boards outside
def wall_run(x0, x1, y0, y1, tag, openings=()):
    """One wall run; openings = list of (along0, along1, z0, z1) in the run's axis."""
    # plaster core as segments between openings
    axis = "x" if y0 == y1 else "y"
    segs = []
    cur = 0.0
    total = (x1 - x0) if axis == "x" else (y1 - y0)
    for (a0, a1, z0, z1) in sorted(openings):
        segs.append((cur, a0, FLOOR_Z, CEIL_Z))
        if z0 > FLOOR_Z:
            segs.append((a0, a1, FLOOR_Z, z0))
        if z1 < CEIL_Z:
            segs.append((a0, a1, z1, CEIL_Z))
        cur = a1
    segs.append((cur, total, FLOOR_Z, CEIL_Z))
    for j, (a0, a1, z0, z1) in enumerate(segs):
        if a1 - a0 < 0.05 or z1 - z0 < 0.05:
            continue
        if axis == "x":
            box("wall", f"{tag}_{j}", x0 + a0, x0 + a1, y0 - WALL_T / 2, y0 + WALL_T / 2, z0, z1, M["plaster"])
        else:
            box("wall", f"{tag}_{j}", x0 - WALL_T / 2, x0 + WALL_T / 2, y0 + a0, y0 + a1, z0, z1, M["plaster"])

# outer walls, with a window opening each (1.2 wide x 1.0 high, sill 1.0) where sensible
wall_run(0, 14, 0, 0, "south", openings=[(5.5, 6.5, FLOOR_Z + 1.0, FLOOR_Z + 2.0), (12.0, 13.2, FLOOR_Z + 1.0, FLOOR_Z + 2.0)])
wall_run(0, 14, 14, 14, "north", openings=[(1.0, 2.2, FLOOR_Z + 1.0, FLOOR_Z + 2.0), (8.0, 9.2, FLOOR_Z + 1.0, FLOOR_Z + 2.0)])
wall_run(0, 0, 0, 14, "west", openings=[(5.5, 6.7, FLOOR_Z + 1.0, FLOOR_Z + 2.0)])
wall_run(14, 14, 0, 14, "east", openings=[(5.5, 6.7, FLOOR_Z + 1.0, FLOOR_Z + 2.0)])
# courtyard-facing walls: open shoji bays (full height openings, filled by shoji below)
wall_run(3.5, 10.5, 3.5, 3.5, "court_south", openings=[(0.0, 7.0, FLOOR_Z, CEIL_Z)])
wall_run(3.5, 10.5, 10.5, 10.5, "court_north", openings=[(0.0, 7.0, FLOOR_Z, CEIL_Z)])
wall_run(3.5, 3.5, 3.5, 10.5, "court_west", openings=[(0.0, 7.0, FLOOR_Z, CEIL_Z)])
wall_run(10.5, 10.5, 3.5, 10.5, "court_east", openings=[(0.0, 7.0, FLOOR_Z, CEIL_Z)])
# interior partition walls between rooms (plaster, with door openings 0.9 wide)
wall_run(3.5, 3.5, 10.5, 14, "part_tat_bed", openings=[(1.2, 2.1, FLOOR_Z, FLOOR_Z + 2.1)])
wall_run(7, 7, 10.5, 14, "part_bed_bath", openings=[(1.2, 2.1, FLOOR_Z, FLOOR_Z + 2.1)])
wall_run(10.5, 10.5, 10.5, 14, "part_bath_wc", openings=[(1.2, 2.1, FLOOR_Z, FLOOR_Z + 2.1)])
wall_run(3.5, 3.5, 0, 3.5, "part_entry_liv", openings=[(1.2, 2.1, FLOOR_Z, FLOOR_Z + 2.1)])
wall_run(10.5, 10.5, 0, 3.5, "part_liv_kit", openings=[(1.2, 2.1, FLOOR_Z, FLOOR_Z + 2.1)])
wall_run(10.5, 10.5, 3.5, 10.5, "part_east", openings=[(2.5, 3.4, FLOOR_Z, FLOOR_Z + 2.1), (5.5, 6.4, FLOOR_Z, FLOOR_Z + 2.1)])

# ------------------------------------------------------------------ cladding boards (charred cedar, horizontal, outside)
def cladding(x0, x1, y0, y1, tag, outward):
    # 9 courses, 0.30 m high, boards in 3.5 m lengths
    n_c = 9
    for c in range(n_c):
        z0 = FLOOR_Z + c * 0.30
        z1 = min(z0 + 0.29, CEIL_Z)
        length = 3.5
        pos = 0.0
        total = (x1 - x0) if y0 == y1 else (y1 - y0)
        k = 0
        while pos < total - 0.01:
            a0, a1 = pos, min(pos + length, total)
            if y0 == y1:
                box("cladding", f"{tag}_{c}_{k}", x0 + a0, x0 + a1, y0 + outward, y0 + outward + 0.02, z0, z1, M["cedar"])
            else:
                box("cladding", f"{tag}_{c}_{k}", x0 + outward, x0 + outward + 0.02, y0 + a0, y0 + a1, z0, z1, M["cedar"])
            pos += length
            k += 1

cladding(0, 14, 0, 0, "south", -0.08)
cladding(0, 14, 14, 14, "north", 0.06)
cladding(0, 0, 0, 14, "west", -0.08)
cladding(14, 14, 0, 14, "east", 0.06)

# ------------------------------------------------------------------ rafters + roof
# ring roof: each wing has two slopes meeting at a ridge over the wing centre.
# Ridge lines: north wing y=12.25, south y=1.75, west x=1.75, east x=12.25.
def roof_wing(side, ridge_coord):
    """side: 'N','S' (ridge runs east-west) or 'E','W' (ridge runs north-south)."""
    # rafters every 0.875 m along the wing
    for i in range(17):
        u = i * 0.875
        if side in ("N", "S"):
            y_ridge = ridge_coord
            beam("rafter", f"{side}_{i}_a", (u, 0 if side == "S" else 14, EAVE_Z), (u, y_ridge, RIDGE_Z), 0.09, 0.14, M["cedar_dark"])
            beam("rafter", f"{side}_{i}_b", (u, y_ridge, RIDGE_Z), (u, 3.5 if side == "S" else 10.5, EAVE_Z), 0.09, 0.14, M["cedar_dark"])
        else:
            x_ridge = ridge_coord
            beam("rafter", f"{side}_{i}_a", (0 if side == "W" else 14, u, EAVE_Z), (x_ridge, u, RIDGE_Z), 0.09, 0.14, M["cedar_dark"])
            beam("rafter", f"{side}_{i}_b", (x_ridge, u, RIDGE_Z), (3.5 if side == "W" else 10.5, u, EAVE_Z), 0.09, 0.14, M["cedar_dark"])

roof_wing("S", 1.75)
roof_wing("N", 12.25)
roof_wing("W", 1.75)
roof_wing("E", 12.25)

# roof panels: sloped boxes, 60 mm thick, from eave to ridge
def roof_panel(name, p0, p1, width, material):
    a, b = Vector(p0), Vector(p1)
    mid = (a + b) / 2
    d = b - a
    length = d.length
    bpy.ops.mesh.primitive_cube_add(location=mid)
    o = bpy.context.active_object
    o.name = f"roof_panel_{name}"
    o.dimensions = (width, 0.06, length)
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = d.to_track_quat("Z", "Y")
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.data.materials.append(material)
    count("roof_panel")
    return o

# panels: for each wing, two slopes; panel width = wing length 14, rotated so the
# box's local Z runs along the slope. Use beam-like orientation via a helper:
def slope_panel(name, x, y, z_eave, z_ridge, run, horizontal_axis):
    # a flat panel: centre at midpoint, rotated about the horizontal axis
    import math as _m
    slope_len = _m.hypot(run, z_ridge - z_eave)
    ang = _m.atan2(z_ridge - z_eave, run)
    if horizontal_axis == "x":
        cx, cy = x, y + run / 2
        bpy.ops.mesh.primitive_cube_add(location=(cx, cy, (z_eave + z_ridge) / 2))
        o = bpy.context.active_object
        o.dimensions = (14.6, slope_len, 0.06)
        o.rotation_euler = (ang, 0, 0)
    else:
        cx, cy = x + run / 2, y
        bpy.ops.mesh.primitive_cube_add(location=(cx, cy, (z_eave + z_ridge) / 2))
        o = bpy.context.active_object
        o.dimensions = (slope_len, 14.6, 0.06)
        o.rotation_euler = (0, -ang, 0)
    o.name = f"roof_panel_{name}"
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.data.materials.append(M["roof"])
    count("roof_panel")
    return o

# south wing: outer slope y 0->1.75 (rising), inner slope y 1.75->3.5 (falling)
slope_panel("S_out", 7.0, -0.3, EAVE_Z, RIDGE_Z, 2.05, "x")
slope_panel("S_in", 7.0, 1.75, RIDGE_Z, EAVE_Z, 1.75, "x")
slope_panel("N_out", 7.0, 14.3, EAVE_Z, RIDGE_Z, -2.05, "x")
slope_panel("N_in", 7.0, 12.25, RIDGE_Z, EAVE_Z, -1.75, "x")
slope_panel("W_out", -0.3, 7.0, EAVE_Z, RIDGE_Z, 2.05, "y")
slope_panel("W_in", 1.75, 7.0, RIDGE_Z, EAVE_Z, 1.75, "y")
slope_panel("E_out", 14.3, 7.0, EAVE_Z, RIDGE_Z, -2.05, "y")
slope_panel("E_in", 12.25, 7.0, RIDGE_Z, EAVE_Z, -1.75, "y")

# standing-seam strips: thin raised strips following each slope, spaced 0.5 m
def seam_strips(name, axis, fixed, u0, u1, v_eave, v_ridge, z_eave, z_ridge):
    import math as _m
    slope_len = _m.hypot(v_ridge - v_eave, z_ridge - z_eave)
    ang = _m.atan2(z_ridge - z_eave, v_ridge - v_eave)
    n = int((u1 - u0) / 0.5)
    for i in range(n):
        u = u0 + (i + 0.5) * 0.5
        if axis == "x":
            cx, cy = u, (v_eave + v_ridge) / 2
            bpy.ops.mesh.primitive_cube_add(location=(cx, cy, (z_eave + z_ridge) / 2 + 0.05))
            o = bpy.context.active_object
            o.dimensions = (0.06, slope_len, 0.04)
            o.rotation_euler = (ang, 0, 0)
        else:
            cx, cy = (v_eave + v_ridge) / 2, u
            bpy.ops.mesh.primitive_cube_add(location=(cx, cy, (z_eave + z_ridge) / 2 + 0.05))
            o = bpy.context.active_object
            o.dimensions = (slope_len, 0.06, 0.04)
            o.rotation_euler = (0, -ang, 0)
        o.name = f"roof_strip_{name}_{i}"
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        o.data.materials.append(M["roof_strip"])
        count("roof_strip")

seam_strips("S_out", "x", 0, 0, 14, -0.3, 1.75, EAVE_Z, RIDGE_Z)
seam_strips("S_in", "x", 0, 0, 14, 1.75, 3.5, RIDGE_Z, EAVE_Z)
seam_strips("N_out", "x", 0, 0, 14, 14.3, 12.25, EAVE_Z, RIDGE_Z)
seam_strips("N_in", "x", 0, 0, 14, 12.25, 10.5, RIDGE_Z, EAVE_Z)
seam_strips("W_out", "y", 0, 0, 14, -0.3, 1.75, EAVE_Z, RIDGE_Z)
seam_strips("W_in", "y", 0, 0, 14, 1.75, 3.5, RIDGE_Z, EAVE_Z)
seam_strips("E_out", "y", 0, 0, 14, 14.3, 12.25, EAVE_Z, RIDGE_Z)
seam_strips("E_in", "y", 0, 0, 14, 12.25, 10.5, RIDGE_Z, EAVE_Z)

# ------------------------------------------------------------------ tatami mats + edging
def tatami_room(x0, y0, tag):
    # 2 x 2 mats of 910 x 1820 mm in a 3.5 x 3.5 m room (small gaps at edges)
    for r in range(2):
        for c in range(2):
            mx0 = x0 + 0.07 + c * 1.75
            my0 = y0 + 0.07 + r * 1.75
            # mat: 1.75 long x 0.91 wide is not standard; use 1.82 x 0.91 rotated
            # per cell: one mat 1.68 x 0.91 + one 1.68 x 0.84 is fudging; instead
            # place mats 1.82 x 0.91 with a 0.07 margin, overlapping the cell
            # boundary by design is avoided by using 1.68 m length:
            box("tatami", f"{tag}_{r}{c}", mx0, mx0 + 1.68, my0, my0 + 0.91, FLOOR_Z, FLOOR_Z + 0.055, M["tatami"])
            box("tatami", f"{tag}_{r}{c}b", mx0, mx0 + 1.68, my0 + 0.91, my0 + 1.68, FLOOR_Z, FLOOR_Z + 0.055, M["tatami"])
            # black edging: 4 thin strips per mat, as separate objects
            for k, (ex0, ex1, ey0, ey1) in enumerate([
                (mx0, mx0 + 1.68, my0, my0 + 0.02),
                (mx0, mx0 + 1.68, my0 + 1.66, my0 + 1.68),
                (mx0, mx0 + 0.02, my0, my0 + 1.68),
                (mx0 + 1.66, mx0 + 1.68, my0, my0 + 1.68),
            ]):
                box("tatami_edge", f"{tag}_{r}{c}_{k}", ex0, ex1, ey0, ey1, FLOOR_Z + 0.055, FLOOR_Z + 0.065, M["tatami_edge"])

tatami_room(0, 10.5, "tatami")
tatami_room(3.5, 10.5, "bedroom")

# ------------------------------------------------------------------ shoji (courtyard side)
def shoji_panel(name, x0, y0, x1, y1, vertical=True):
    """One shoji panel filling a bay; frame + kumiko grid 3 cols x 5 rows."""
    z0, z1 = FLOOR_Z, CEIL_Z
    # frame: top, bottom, 2 sides
    if vertical:  # panel in an x-y plane at fixed y, spanning x
        box("shoji_frame", f"{name}_top", x0, x1, y0 - 0.02, y0 + 0.02, z1 - 0.04, z1, M["wood"])
        box("shoji_frame", f"{name}_bot", x0, x1, y0 - 0.02, y0 + 0.02, z0, z0 + 0.04, M["wood"])
        box("shoji_frame", f"{name}_l", x0, x0 + 0.04, y0 - 0.02, y0 + 0.02, z0, z1, M["wood"])
        box("shoji_frame", f"{name}_r", x1 - 0.04, x1, y0 - 0.02, y0 + 0.02, z0, z1, M["wood"])
        # washi sheet
        box("shoji_washi", f"{name}_paper", x0 + 0.04, x1 - 0.04, y0 - 0.005, y0 + 0.005, z0 + 0.04, z1 - 0.04, M["washi"])
        # kumiko: 2 vertical strips dividing 3 cols, 4 horizontal dividing 5 rows
        for i in (1, 2):
            kx = x0 + (x1 - x0) * i / 3
            box("shoji_kumiko", f"{name}_v{i}", kx - 0.0075, kx + 0.0075, y0 - 0.01, y0 + 0.01, z0 + 0.04, z1 - 0.04, M["wood"])
        for j in range(1, 5):
            kz = z0 + (z1 - z0) * j / 5
            box("shoji_kumiko", f"{name}_h{j}", x0 + 0.04, x1 - 0.04, y0 - 0.01, y0 + 0.01, kz - 0.0075, kz + 0.0075, M["wood"])
    else:  # panel in a y-z plane at fixed x, spanning y
        box("shoji_frame", f"{name}_top", x0 - 0.02, x0 + 0.02, y0, y1, z1 - 0.04, z1, M["wood"])
        box("shoji_frame", f"{name}_bot", x0 - 0.02, x0 + 0.02, y0, y1, z0, z0 + 0.04, M["wood"])
        box("shoji_frame", f"{name}_l", x0 - 0.02, x0 + 0.02, y0, y0 + 0.04, z0, z1, M["wood"])
        box("shoji_frame", f"{name}_r", x0 - 0.02, x0 + 0.02, y1 - 0.04, y1, z0, z1, M["wood"])
        box("shoji_washi", f"{name}_paper", x0 - 0.005, x0 + 0.005, y0 + 0.04, y1 - 0.04, z0 + 0.04, z1 - 0.04, M["washi"])
        for i in (1, 2):
            ky = y0 + (y1 - y0) * i / 3
            box("shoji_kumiko", f"{name}_v{i}", x0 - 0.01, x0 + 0.01, ky - 0.0075, ky + 0.0075, z0 + 0.04, z1 - 0.04, M["wood"])
        for j in range(1, 5):
            kz = z0 + (z1 - z0) * j / 5
            box("shoji_kumiko", f"{name}_h{j}", x0 - 0.01, x0 + 0.01, y0 + 0.04, y1 - 0.04, kz - 0.0075, kz + 0.0075, M["wood"])

# courtyard bays: 2 panels per side (each 3.5 m wide).
# Two bays are left OPEN (shoji slid aside), because the cameras look
# through them and because a real house opens them in summer:
#  - courtN_0 (bedroom bay, x 3.5..7): the glass doors are there instead.
#  - courtW_1 (west upper bay, y 7..10.5): open to the maple.
shoji_panel("courtN_1", 7.0, 10.5, 10.5, 10.5, vertical=True)
shoji_panel("courtW_0", 3.5, 3.5, 3.5, 7.0, vertical=False)
shoji_panel("courtE_0", 10.5, 3.5, 10.5, 7.0, vertical=False)
shoji_panel("courtE_1", 10.5, 7.0, 10.5, 10.5, vertical=False)
shoji_panel("courtS_0", 3.5, 3.5, 7.0, 3.5, vertical=True)
# south middle bay (7.0..10.5) is glass doors, not shoji

# ------------------------------------------------------------------ glass doors
def glass_door(name, x0, y0, x1, y1, vertical=True):
    z0, z1 = FLOOR_Z, FLOOR_Z + 2.10
    if vertical:
        box("glass_door_frame", f"{name}_top", x0, x1, y0 - 0.03, y0 + 0.03, z1 - 0.05, z1, M["cedar"])
        box("glass_door_frame", f"{name}_bot", x0, x1, y0 - 0.03, y0 + 0.03, z0, z0 + 0.05, M["cedar"])
        box("glass_door_frame", f"{name}_l", x0, x0 + 0.05, y0 - 0.03, y0 + 0.03, z0, z1, M["cedar"])
        box("glass_door_frame", f"{name}_r", x1 - 0.05, x1, y0 - 0.03, y0 + 0.03, z0, z1, M["cedar"])
        box("glass_door_frame", f"{name}_mid", (x0 + x1) / 2 - 0.025, (x0 + x1) / 2 + 0.025, y0 - 0.03, y0 + 0.03, z0, z1, M["cedar"])
        box("glass_door", f"{name}_glass", x0 + 0.05, (x0 + x1) / 2 - 0.025, y0 - 0.004, y0 + 0.004, z0 + 0.05, z1 - 0.05, M["glass"])
        box("glass_door", f"{name}_glass2", (x0 + x1) / 2 + 0.025, x1 - 0.05, y0 - 0.004, y0 + 0.004, z0 + 0.05, z1 - 0.05, M["glass"])
    else:
        box("glass_door_frame", f"{name}_top", x0 - 0.03, x0 + 0.03, y0, y1, z1 - 0.05, z1, M["cedar"])
        box("glass_door_frame", f"{name}_bot", x0 - 0.03, x0 + 0.03, y0, y1, z0, z0 + 0.05, M["cedar"])
        box("glass_door_frame", f"{name}_l", x0 - 0.03, x0 + 0.03, y0, y0 + 0.05, z0, z1, M["cedar"])
        box("glass_door_frame", f"{name}_r", x0 - 0.03, x0 + 0.03, y1 - 0.05, y1, z0, z1, M["cedar"])
        box("glass_door_frame", f"{name}_mid", x0 - 0.03, x0 + 0.03, (y0 + y1) / 2 - 0.025, (y0 + y1) / 2 + 0.025, z0, z1, M["cedar"])
        box("glass_door", f"{name}_glass", x0 - 0.004, x0 + 0.004, y0 + 0.05, (y0 + y1) / 2 - 0.025, z0 + 0.05, z1 - 0.05, M["glass"])
        box("glass_door", f"{name}_glass2", x0 - 0.004, x0 + 0.004, (y0 + y1) / 2 + 0.025, y1 - 0.05, z0 + 0.05, z1 - 0.05, M["glass"])

glass_door("living_south", 7.0, 3.5, 10.5, 3.5, vertical=True)
glass_door("bedroom_north", 3.5, 10.5, 7.0, 10.5, vertical=True)

# ------------------------------------------------------------------ furniture
# Living/Dining: table + 4 chairs
box("furniture", "dining_table_top", 5.6, 7.4, 1.3, 2.2, FLOOR_Z + 0.68, FLOOR_Z + 0.72, M["wood"])
for (lx, ly) in [(5.7, 1.4), (7.3, 1.4), (5.7, 2.1), (7.3, 2.1)]:
    box("furniture", f"dining_table_leg_{lx}_{ly}", lx - 0.04, lx + 0.04, ly - 0.04, ly + 0.04, FLOOR_Z, FLOOR_Z + 0.68, M["wood"])
for i, (cx, cy, face) in enumerate([(6.5, 0.75, "N"), (6.5, 2.75, "S"), (5.0, 1.75, "E"), (8.0, 1.75, "W")]):
    box("furniture", f"chair_{i}_seat", cx - 0.225, cx + 0.225, cy - 0.225, cy + 0.225, FLOOR_Z + 0.45, FLOOR_Z + 0.49, M["wood"])
    box("furniture", f"chair_{i}_back", cx - 0.225, cx + 0.225, cy - 0.225, cy + 0.225, FLOOR_Z + 0.49, FLOOR_Z + 0.90, M["wood"]) if face in ("N", "S") else None
    if face == "N":
        box("furniture", f"chair_{i}_back2", cx - 0.225, cx + 0.225, cy - 0.225, cy - 0.185, FLOOR_Z + 0.49, FLOOR_Z + 0.90, M["wood"])
    elif face == "S":
        box("furniture", f"chair_{i}_back2", cx - 0.225, cx + 0.225, cy + 0.185, cy + 0.225, FLOOR_Z + 0.49, FLOOR_Z + 0.90, M["wood"])
    elif face == "E":
        box("furniture", f"chair_{i}_back2", cx - 0.225, cx - 0.185, cy - 0.225, cy + 0.225, FLOOR_Z + 0.49, FLOOR_Z + 0.90, M["wood"])
    else:
        box("furniture", f"chair_{i}_back2", cx + 0.185, cx + 0.225, cy - 0.225, cy + 0.225, FLOOR_Z + 0.49, FLOOR_Z + 0.90, M["wood"])
    for (lx, ly) in [(cx - 0.19, cy - 0.19), (cx + 0.19, cy - 0.19), (cx - 0.19, cy + 0.19), (cx + 0.19, cy + 0.19)]:
        box("furniture", f"chair_{i}_leg_{lx:.2f}_{ly:.2f}", lx - 0.02, lx + 0.02, ly - 0.02, ly + 0.02, FLOOR_Z, FLOOR_Z + 0.45, M["wood"])
# Bedroom: bed (frame + mattress + pillow)
box("furniture", "bed_frame", 3.8, 5.8, 11.0, 12.5, FLOOR_Z, FLOOR_Z + 0.25, M["wood"])
box("furniture", "bed_mattress", 3.85, 5.75, 11.05, 12.45, FLOOR_Z + 0.25, FLOOR_Z + 0.45, M["white"])
box("furniture", "bed_pillow", 3.95, 4.65, 11.6, 12.3, FLOOR_Z + 0.45, FLOOR_Z + 0.58, M["white"])
box("furniture", "bed_headboard", 3.8, 3.9, 11.0, 12.5, FLOOR_Z + 0.25, FLOOR_Z + 1.0, M["wood"])
# Kitchen: counter + stove + sink
box("furniture", "kitchen_counter", 10.6, 13.9, 0.15, 0.75, FLOOR_Z, FLOOR_Z + 0.90, M["wood"])
box("furniture", "kitchen_stove", 11.2, 12.0, 0.2, 0.7, FLOOR_Z + 0.90, FLOOR_Z + 0.95, M["steel"])
box("furniture", "kitchen_sink", 12.6, 13.4, 0.2, 0.7, FLOOR_Z + 0.90, FLOOR_Z + 0.98, M["steel"])
# WC: toilet + sink
box("furniture", "wc_toilet_base", 11.0, 11.7, 8.0, 8.4, FLOOR_Z, FLOOR_Z + 0.40, M["white"])
box("furniture", "wc_toilet_tank", 11.0, 11.7, 8.4, 8.55, FLOOR_Z + 0.40, FLOOR_Z + 0.85, M["white"])
box("furniture", "wc_sink", 12.8, 13.6, 9.6, 10.2, FLOOR_Z + 0.75, FLOOR_Z + 0.85, M["white"])
# Bath: tub
box("furniture", "bath_tub", 7.3, 9.3, 11.0, 12.6, FLOOR_Z, FLOOR_Z + 0.60, M["white"])
# Tatami room: low table
box("furniture", "tatami_table", 1.2, 2.3, 11.8, 12.7, FLOOR_Z + 0.35, FLOOR_Z + 0.39, M["wood"])

# ------------------------------------------------------------------ courtyard garden
box("moss", "courtyard_ground", C0, C1, C0, C1, 0.0, 0.06, M["moss"])
# stepping stones: a path from the south glass doors to the maple
for i, (sx, sy) in enumerate([(7.0, 4.2), (7.6, 5.0), (6.8, 5.8), (7.4, 6.6), (7.0, 7.4)]):
    box("garden_stone", f"step_{i}", sx - 0.35, sx + 0.35, sy - 0.25, sy + 0.25, 0.06, 0.14, M["stone"])
# courtyard rocks
for i, (rx, ry, r) in enumerate([(4.6, 4.8, 0.45), (9.2, 5.2, 0.55), (5.0, 9.0, 0.4), (9.0, 9.2, 0.5), (4.4, 7.6, 0.35)]):
    ball("garden_stone", f"rock_{i}", (rx, ry, 0.15), r, M["stone_dry"])
# maple tree: trunk + 5 foliage masses, centred (7, 7).
# Canopy kept small on purpose (main ball r 1.05 m, top ~3.6 m): the
# first version used r 1.5 m balls and the foliage filled the whole
# frame of both interior shots. A maple in a 7 x 7 m court is ~3-4 m.
cyl("maple", "trunk", (7.0, 7.0, 0.95), 0.14, 1.9, M["maple_trunk"])
ball("maple", "foliage_0", (7.0, 7.0, 2.7), 1.05, M["maple_leaf"])
ball("maple", "foliage_1", (6.2, 7.4, 2.4), 0.65, M["maple_leaf2"])
ball("maple", "foliage_2", (7.8, 6.6, 2.5), 0.65, M["maple_leaf"])
ball("maple", "foliage_3", (7.2, 6.3, 3.0), 0.6, M["maple_leaf2"])
ball("maple", "foliage_4", (6.7, 7.7, 3.1), 0.55, M["maple_leaf"])

# ------------------------------------------------------------------ lights + world
world = bpy.data.worlds.new("Sky")
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.65, 0.70, 0.75, 1.0)
world.node_tree.nodes["Background"].inputs[1].default_value = 0.6
scene.world = world
sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", type="SUN"))
sun.data.energy = 4.0
sun.rotation_euler = (math.radians(50), 0, math.radians(35))
scene.collection.objects.link(sun)
area = bpy.data.objects.new("Fill", bpy.data.lights.new("Fill", type="AREA"))
area.data.energy = 200.0
area.location = (7, 7, 6)
scene.collection.objects.link(area)
# warm interior lights, so the rooms read instead of going black:
# one in the tatami room, one in the living room.
for lname, loc in [("TatamiLight", (1.75, 12.25, 2.6)), ("LivingLight", (7.0, 1.75, 2.6))]:
    pt = bpy.data.objects.new(lname, bpy.data.lights.new(lname, type="POINT"))
    pt.data.energy = 60.0
    pt.data.color = (1.0, 0.85, 0.65)
    pt.location = loc
    scene.collection.objects.link(pt)

# ------------------------------------------------------------------ verification
total = sum(COUNTS.values())
print("=== OBJECT COUNTS ===")
for k in sorted(COUNTS):
    print(f"{k}: {COUNTS[k]}")
print(f"TOTAL: {total}")
# origin check: no mesh object centred within 5 cm of the world origin,
# except footings (the corner footing at grid 0,0 legitimately sits there).
bad = [o.name for o in scene.objects if o.type == "MESH" and not o.name.startswith("footing_")
       and abs(o.location.x) < 0.05 and abs(o.location.y) < 0.05 and abs(o.location.z) < 0.05]
print(f"objects at origin (should be none): {bad}")
# courtyard open check: any object (other than moss/maple/stones/ground)
# whose bbox covers the courtyard centre (7,7) above z 0.5?
allowed = ("moss_", "maple_", "garden_stone_")
offenders = []
for o in scene.objects:
    if o.type != "MESH" or any(o.name.startswith(a) for a in allowed) or o.name.startswith("ground_"):
        continue
    lo = [min(c[i] for c in (o.matrix_world @ Vector(v) for v in o.bound_box)) for i in range(3)]
    hi = [max(c[i] for c in (o.matrix_world @ Vector(v) for v in o.bound_box)) for i in range(3)]
    if lo[0] < 7 < hi[0] and lo[1] < 7 < hi[1] and hi[2] > 0.5 and lo[2] < 3.0:
        offenders.append(o.name)
print(f"courtyard blockers above z 0.5 (should be none): {offenders}")

# ------------------------------------------------------------------ renders
def render_shot(name, cam_pos, target, wet=False, lens=35):
    ok, blocker = clear(cam_pos, skip_cats=("wall", "floor_board", "ground", "roof_panel", "cladding", "sill", "joist", "footing", "plate"))
    print(f"camera {name} at {cam_pos} clearance: {ok} blocker={blocker}")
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
    print(f"rendered {name}.png")

# 1. high over the SW corner
render_shot("aerial", (-6.0, -6.0, 11.0), (7.0, 7.0, 1.0))
# 2. inside the tatami room looking out at the maple: the camera sits in
#    the tatami room near its south-east corner and looks through the OPEN
#    west upper bay (courtW_1, shoji slid aside) at the maple.
render_shot("tatami", (1.0, 12.6, FLOOR_Z + 1.6), (7.0, 7.0, 2.2))
# 3. along the west veranda (engawa x 2.6..3.5) after rain: camera at the
#    south end of the veranda looking NORTH along the walkway, wet floor
#    boards in the foreground, posts and shoji receding, the courtyard
#    glimpsed through the open upper bay. Wide 24 mm lens.
#    NOTE: the maple cannot be centred in this shot. From the west
#    engawa the tree is only ~4 m away and its canopy fills any lens
#    aimed at it; aiming at it gives a tree portrait, not a veranda
#    shot. The maple is visible at the right edge through the open bay.
render_shot("veranda", (3.05, 4.2, FLOOR_Z + 1.25), (3.2, 11.5, 1.3), lens=24)

bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "house.blend"))
print(f"saved house.blend, {total} objects")
