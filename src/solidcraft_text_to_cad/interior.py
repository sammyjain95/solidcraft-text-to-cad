"""InteriorSpec: a RoomSpec shell plus a palette plus furniture.

The layout reuses the showcase living room from
outputs/interior-test/build.py as its defaults, parameterised by room
size: furniture sizes are fixed (real human dimensions), positions
are anchored to the inner wall faces, so a bigger room moves the
east-side pieces east and widens the circulation, while the
5000 x 4000 mm showcase room reproduces the showcase exactly
(52 bodies, same per-body volumes).

Coordinates: absolute mm, same as RoomSpec. Inner faces at
(t, t), floor finish top at slab + 20. All furniture z is absolute.

Validation (raises ValueError, never silently drops a problem):
  - room complete, and clear room at least 5000 x 4000 mm (the
    default-layout envelope; smaller rooms need a different layout);
  - every furniture body inside the clear room and above the floor
    finish, except tree foliage, whose canopy may overhang a wall
    by up to 100 mm (the showcase tree does this by 70 mm);
  - no two furniture pieces overlap in plan, except the rug and the
    floor finish, which are floor layers other pieces stand on;
  - every colour role used is in the chosen palette;
  - sofa and chair seat height is 450 mm;
  - circulation alongside the rug is at least 900 mm on both sides;
  - every requested feature is either built or in `unsupported`.
"""
from __future__ import annotations

import json
import math
import re
import struct
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from .palette import (
    PALETTE_ROLES,
    get_palette,
    pick_palette,
    validate_palette,
    valid_styles,
)
from .room import RoomSpec, room_to_commands

# Default-layout envelope: clear room must be at least this big.
MIN_CLEAR_LENGTH_MM = 5000.0
MIN_CLEAR_WIDTH_MM = 4000.0
# Human-scale rules, as data.
SEAT_HEIGHT_MM = 450.0
CIRCULATION_MIN_MM = 900.0
FLOOR_FINISH_MM = 20.0
# Foliage canopy may overhang a wall by this much (showcase: 70 mm).
FOLIAGE_OVERHANG_MM = 100.0
# Repo verification gates (docs/VERIFICATION.md).
VOLUME_TOLERANCE_REL = 0.02
BBOX_TOLERANCE_MM = 0.1

# Book colours cycle through these palette roles only.
BOOK_ROLES = ["cushion_2", "sofa", "cushion_1", "foliage_3", "artwork_1", "artwork_2"]
BOOK_HEIGHTS = [250.0, 300.0, 280.0, 260.0]


class FurniturePart(BaseModel):
    """One solid body: a box, a cylinder, or a sphere, in absolute mm."""

    name: str
    shape: Literal["box", "cylinder", "sphere"]
    colour_role: str
    # Box: corner + size [lx, ly, lz].
    corner: list[float] | None = None
    size: list[float] | None = None
    # Cylinder: base + radius + height (axis is always +Z).
    base: list[float] | None = None
    radius: float | None = None
    height: float | None = None
    # Sphere: center + radius.
    center: list[float] | None = None

    @model_validator(mode="after")
    def _check_shape_fields(self) -> "FurniturePart":
        if self.shape == "box":
            if self.corner is None or self.size is None:
                raise ValueError(f"box part {self.name!r} needs corner and size")
            if len(self.corner) != 3 or len(self.size) != 3:
                raise ValueError(f"box part {self.name!r} needs 3-vectors")
            if any(v <= 0 for v in self.size):
                raise ValueError(f"box part {self.name!r} size must be positive")
        elif self.shape == "cylinder":
            if self.base is None or self.radius is None or self.height is None:
                raise ValueError(f"cylinder part {self.name!r} needs base, radius, height")
            if self.radius <= 0 or self.height <= 0:
                raise ValueError(f"cylinder part {self.name!r} radius/height must be positive")
        else:
            if self.center is None or self.radius is None:
                raise ValueError(f"sphere part {self.name!r} needs center and radius")
            if self.radius <= 0:
                raise ValueError(f"sphere part {self.name!r} radius must be positive")
        return self

    @property
    def volume_mm3(self) -> float:
        if self.shape == "box":
            assert self.size is not None
            lx, ly, lz = self.size
            return lx * ly * lz
        if self.shape == "cylinder":
            assert self.radius is not None and self.height is not None
            return math.pi * self.radius ** 2 * self.height
        assert self.radius is not None
        return 4.0 / 3.0 * math.pi * self.radius ** 3

    @property
    def bbox_min(self) -> list[float]:
        if self.shape == "box":
            assert self.corner is not None
            return list(self.corner)
        if self.shape == "cylinder":
            assert self.base is not None and self.radius is not None
            x, y, z = self.base
            return [x - self.radius, y - self.radius, z]
        assert self.center is not None and self.radius is not None
        return [c - self.radius for c in self.center]

    @property
    def bbox_max(self) -> list[float]:
        if self.shape == "box":
            assert self.corner is not None and self.size is not None
            return [c + s for c, s in zip(self.corner, self.size)]
        if self.shape == "cylinder":
            assert self.base is not None and self.radius is not None and self.height is not None
            x, y, z = self.base
            return [x + self.radius, y + self.radius, z + self.height]
        assert self.center is not None and self.radius is not None
        return [c + self.radius for c in self.center]

    def to_command(self) -> dict:
        if self.shape == "box":
            return {"command": "solid.box", "params": {
                "corner": self.corner, "length": self.size[0],  # type: ignore[index]
                "width": self.size[1], "height": self.size[2],  # type: ignore[index]
                "body_name": self.name}}
        if self.shape == "cylinder":
            return {"command": "solid.cylinder", "params": {
                "base": self.base, "axis": [0, 0, 1],
                "radius": self.radius, "height": self.height,
                "body_name": self.name}}
        return {"command": "solid.sphere", "params": {
            "center": self.center, "radius": self.radius,
            "body_name": self.name}}


class FurniturePiece(BaseModel):
    """One furniture item: a group of parts that move together."""

    name: str
    type: Literal["floor", "rug", "sofa", "table", "chair", "shelf", "lamp", "tree", "art"]
    parts: list[FurniturePart] = Field(default_factory=list)

    @property
    def plan_bbox(self) -> tuple[list[float], list[float]]:
        """Union of part bboxes in plan (x, y only)."""
        xs0 = [p.bbox_min[0] for p in self.parts]
        ys0 = [p.bbox_min[1] for p in self.parts]
        xs1 = [p.bbox_max[0] for p in self.parts]
        ys1 = [p.bbox_max[1] for p in self.parts]
        return [min(xs0), min(ys0)], [max(xs1), max(ys1)]


def _box(name, x, y, z, lx, ly, lz, role) -> FurniturePart:
    return FurniturePart(name=name, shape="box", colour_role=role,
                         corner=[x, y, z], size=[lx, ly, lz])


def _cyl(name, x, y, z, r, h, role) -> FurniturePart:
    return FurniturePart(name=name, shape="cylinder", colour_role=role,
                         base=[x, y, z], radius=r, height=h)


def _sph(name, x, y, z, r, role) -> FurniturePart:
    return FurniturePart(name=name, shape="sphere", colour_role=role,
                         center=[x, y, z], radius=r)


def default_furniture(room: RoomSpec) -> list[FurniturePiece]:
    """Showcase layout, anchored to the inner wall faces.

    Absolute coordinates. For the 5000 x 4000 mm showcase room these
    are exactly the coordinates in outputs/interior-test/build.py.
    """
    assert room.is_complete()
    assert room.length is not None and room.width is not None
    assert room.wall_thickness is not None and room.slab_thickness is not None
    t = room.wall_thickness
    L, W = room.length, room.width
    slab = room.slab_thickness
    ft = slab + FLOOR_FINISH_MM  # floor finish top
    cx = t + L / 2.0  # absolute room centre x
    cy = t + W / 2.0  # absolute room centre y
    pieces: list[FurniturePiece] = []

    pieces.append(FurniturePiece(name="floor_finish", type="floor", parts=[
        _box("floor_finish", t, t, slab, L, W, FLOOR_FINISH_MM, "floor"),
    ]))
    pieces.append(FurniturePiece(name="rug", type="rug", parts=[
        _box("rug", t + 1200, cy - 800, ft, 2400, 1600, 15, "rug"),
    ]))
    pieces.append(FurniturePiece(name="sofa", type="sofa", parts=[
        _box("sofa_base", t + 250, cy - 900, ft, 700, 1800, 450, "sofa"),
        _box("sofa_back", t + 50, cy - 1100, ft, 200, 2200, 900, "sofa"),
        _box("sofa_arm_left", t + 250, cy - 1100, ft, 700, 200, 650, "sofa"),
        _box("sofa_arm_right", t + 250, cy + 900, ft, 700, 200, 650, "sofa"),
        _box("sofa_cushion_1", t + 300, cy - 880, ft + 450, 650, 600, 150, "cushion_1"),
        _box("sofa_cushion_2", t + 300, cy - 260, ft + 450, 650, 600, 150, "cushion_2"),
        _box("sofa_cushion_3", t + 300, cy + 360, ft + 450, 650, 600, 150, "cushion_3"),
    ]))
    pieces.append(FurniturePiece(name="coffee_table", type="table", parts=[
        _box("coffee_top", t + 1700, cy - 300, 550, 1200, 600, 40, "wood"),
        _box("coffee_leg_1", t + 1700, cy - 300, ft, 60, 60, 380, "wood"),
        _box("coffee_leg_2", t + 2840, cy - 300, ft, 60, 60, 380, "wood"),
        _box("coffee_leg_3", t + 1700, cy + 240, ft, 60, 60, 380, "wood"),
        _box("coffee_leg_4", t + 2840, cy + 240, ft, 60, 60, 380, "wood"),
    ]))
    for i, (y0, role) in enumerate(((cy - 800, "cushion_1"), (cy + 300, "sofa"))):
        n = i + 1
        pieces.append(FurniturePiece(name=f"chair{n}", type="chair", parts=[
            _box(f"chair{n}_base", t + L - 1600, y0, ft, 520, 700, 450, role),
            _box(f"chair{n}_back", t + L - 1080, y0, ft, 180, 700, 850, role),
        ]))
    sx0, sy0 = t + L - 1200, t + W - 300
    shelf_parts: list[FurniturePart] = [
        _box("shelf_side_left", sx0, sy0, ft, 60, 300, 2000, "wood"),
        _box("shelf_side_right", sx0 + 1140, sy0, ft, 60, 300, 2000, "wood"),
        _box("shelf_top", sx0 + 60, sy0, ft + 1940, 1080, 300, 60, "wood"),
        _box("shelf_back", sx0 + 60, sy0 + 260, ft, 1080, 40, 1940, "wood"),
    ]
    for i, z in enumerate((ft + 500, ft + 1000, ft + 1500)):
        shelf_parts.append(_box(f"shelf_{i+1}", sx0 + 60, sy0, z, 1080, 260, 40, "wood"))
    for si, z in enumerate((ft + 540, ft + 1040, ft + 1540)):
        for j in range(4):
            shelf_parts.append(_box(
                f"book_s{si+1}_{j+1}", sx0 + 100 + j * 100, sy0 + 20, z,
                80, 200, BOOK_HEIGHTS[j], BOOK_ROLES[(si * 4 + j) % len(BOOK_ROLES)]))
    pieces.append(FurniturePiece(name="bookshelf", type="shelf", parts=shelf_parts))
    lamp_x, lamp_y = t + 700, t + W - 600
    pieces.append(FurniturePiece(name="floor_lamp", type="lamp", parts=[
        _cyl("lamp_base", lamp_x, lamp_y, ft, 150, 30, "lamp_metal"),
        _cyl("lamp_pole", lamp_x, lamp_y, ft + 30, 25, 1400, "lamp_metal"),
        _cyl("lamp_shade", lamp_x, lamp_y, ft + 1430, 200, 300, "lamp_shade"),
    ]))
    tree_x, tree_y = t + L - 450, t + 500
    pieces.append(FurniturePiece(name="tree", type="tree", parts=[
        _cyl("tree_pot", tree_x, tree_y, ft, 250, 400, "tree_pot"),
        _cyl("tree_trunk", tree_x, tree_y, ft + 400, 60, 900, "trunk"),
        _sph("tree_foliage_1", tree_x, tree_y, ft + 1580, 450, "foliage_1"),
        _sph("tree_foliage_2", tree_x - 200, tree_y + 150, ft + 1880, 380, "foliage_2"),
        _sph("tree_foliage_3", tree_x + 200, tree_y - 150, ft + 1930, 320, "foliage_3"),
    ]))
    pieces.append(FurniturePiece(name="artwork", type="art", parts=[
        _box("art_panel", t + L - 40, cy - 600, 1200, 40, 1000, 700, "artwork_1"),
        _box("art_accent", t + L - 20, cy - 300, 1450, 20, 400, 300, "artwork_2"),
    ]))
    return pieces


# Shell body -> palette role for the colour pass.
SHELL_COLOUR_ROLES = {
    "floor_slab": "slab",
    "wall_north": "feature_wall",
    "wall_south": "walls",
    "wall_east": "walls",
    "wall_west": "walls",
}


class InteriorSpec(BaseModel):
    kind: Literal["interior"] = "interior"
    name: str = Field(default="living_room", min_length=1)
    room: RoomSpec
    style: str = "warm-terracotta"
    # Explicit palette override: a full role -> hex dict. When set, it
    # wins over `style` (style is then only a label).
    palette_override: dict[str, str] | None = None
    furniture: list[FurniturePiece] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    missing: list[str] = Field(default_factory=list)
    unsupported: list[str] = Field(default_factory=list)

    @property
    def resolved_palette(self) -> dict[str, str]:
        if self.palette_override is not None:
            problems = validate_palette(self.palette_override)
            if problems:
                raise ValueError(
                    "palette_override is not a complete palette: " + "; ".join(problems)
                )
            return dict(self.palette_override)
        return get_palette(self.style)

    @property
    def palette_style(self) -> str:
        return "custom" if self.palette_override is not None else self.style

    @model_validator(mode="after")
    def _check_interior(self) -> "InteriorSpec":
        room = self.room
        if not room.is_complete():
            raise ValueError(
                f"InteriorSpec room is incomplete, missing: {room.missing}"
            )
        assert room.length is not None and room.width is not None
        assert room.wall_thickness is not None and room.slab_thickness is not None
        assert room.wall_height is not None
        if room.length < MIN_CLEAR_LENGTH_MM or room.width < MIN_CLEAR_WIDTH_MM:
            raise ValueError(
                f"default interior layout needs a clear room of at least "
                f"{MIN_CLEAR_LENGTH_MM:.0f} x {MIN_CLEAR_WIDTH_MM:.0f} mm, "
                f"got {room.length:.0f} x {room.width:.0f} mm"
            )
        palette = self.resolved_palette  # raises on unknown style / bad override
        if not self.furniture:
            raise ValueError("InteriorSpec needs furniture (use InteriorSpec.default)")
        t = room.wall_thickness
        L, W = room.length, room.width
        slab = room.slab_thickness
        floor_top = slab + FLOOR_FINISH_MM
        overall_top = slab + room.wall_height
        inner = (t, t, t + L, t + W)  # x0, y0, x1, y1 of the clear room
        seen: set[str] = set()
        for piece in self.furniture:
            for part in piece.parts:
                if part.name in seen:
                    raise ValueError(f"duplicate furniture body name {part.name!r}")
                seen.add(part.name)
                if part.colour_role not in palette:
                    raise ValueError(
                        f"part {part.name!r} uses colour role {part.colour_role!r}, "
                        f"not in the {self.palette_style!r} palette "
                        f"(roles: {', '.join(PALETTE_ROLES)})"
                    )
                bmin, bmax = part.bbox_min, part.bbox_max
                overhang = FOLIAGE_OVERHANG_MM if part.shape == "sphere" else 0.0
                if (
                    bmin[0] < inner[0] - overhang or bmin[1] < inner[1] - overhang
                    or bmax[0] > inner[2] + overhang or bmax[1] > inner[3] + overhang
                ):
                    raise ValueError(
                        f"part {part.name!r} bbox {bmin}..{bmax} is outside the "
                        f"clear room {inner}"
                    )
                z_floor = slab if piece.type == "floor" else floor_top
                if bmin[2] < z_floor - 1e-9:
                    raise ValueError(
                        f"part {part.name!r} sits below the floor finish "
                        f"(z {bmin[2]} < {z_floor})"
                    )
                if bmax[2] > overall_top + 1e-9:
                    raise ValueError(
                        f"part {part.name!r} is taller than the room "
                        f"(top {bmax[2]} > {overall_top})"
                    )
            # Seat height: sofa and chair bases are 450 mm high, on the floor.
            if piece.type in ("sofa", "chair"):
                bases = [p for p in piece.parts if p.name.endswith("_base")]
                for base in bases:
                    if base.shape != "box" or base.size is None or abs(base.size[2] - SEAT_HEIGHT_MM) > 1e-9:
                        raise ValueError(
                            f"{piece.name} seat height must be {SEAT_HEIGHT_MM:.0f} mm, "
                            f"got {base.size[2] if base.size else '?'}"
                        )
        # No two pieces overlap in plan, except floor layers (floor, rug).
        solid = [p for p in self.furniture if p.type not in ("floor", "rug")]
        for i, a in enumerate(solid):
            (ax0, ay0), (ax1, ay1) = a.plan_bbox
            for b in solid[i + 1:]:
                (bx0, by0), (bx1, by1) = b.plan_bbox
                if ax0 < bx1 and bx0 < ax1 and ay0 < by1 and by0 < ay1:
                    raise ValueError(
                        f"furniture pieces {a.name!r} and {b.name!r} overlap "
                        f"in plan: {a.plan_bbox} vs {b.plan_bbox}"
                    )
        # Circulation alongside the rug, both sides, at least 900 mm.
        rugs = [p for p in self.furniture if p.type == "rug"]
        for rug in rugs:
            (_, ry0), (_, ry1) = rug.plan_bbox
            south_gap = ry0 - inner[1]
            north_gap = inner[3] - ry1
            if min(south_gap, north_gap) < CIRCULATION_MIN_MM - 1e-9:
                raise ValueError(
                    f"circulation alongside the rug is {min(south_gap, north_gap):.0f} mm, "
                    f"below the {CIRCULATION_MIN_MM:.0f} mm minimum"
                )
        return self

    @classmethod
    def default(
        cls,
        room: RoomSpec,
        style: str = "warm-terracotta",
        name: str = "living_room",
        palette_override: dict[str, str] | None = None,
        assumptions: list[str] | None = None,
        unsupported: list[str] | None = None,
    ) -> "InteriorSpec":
        """Build the default layout for a room and a palette style."""
        # Resolve the style now so an unknown name fails fast, here.
        if palette_override is None:
            get_palette(style)
        return cls(
            name=name,
            room=room,
            style=style,
            palette_override=palette_override,
            furniture=default_furniture(room),
            assumptions=list(assumptions or []),
            unsupported=list(unsupported or []),
        )

    # -- analytic expectations ---------------------------------------------
    def furniture_bodies(self) -> dict[str, FurniturePart]:
        return {p.name: p for piece in self.furniture for p in piece.parts}

    def expected_bodies(self) -> dict[str, dict] | None:
        """Per body: volume plus bbox, shell plus furniture."""
        shell = self.room.expected_bodies()
        if shell is None:
            return None
        out = dict(shell)
        for name, part in self.furniture_bodies().items():
            out[name] = {
                "volume_mm3": part.volume_mm3,
                "bbox_min": part.bbox_min,
                "bbox_max": part.bbox_max,
            }
        return out

    def expected_total_volume_mm3(self) -> float | None:
        bodies = self.expected_bodies()
        return sum(b["volume_mm3"] for b in bodies.values()) if bodies else None

    def body_count(self) -> int:
        bodies = self.expected_bodies()
        return len(bodies) if bodies else 0

    # -- commands ------------------------------------------------------------
    def colour_groups(self) -> dict[tuple[str, str], list[str]]:
        """(hex, role label) -> body names, shell plus furniture."""
        palette = self.resolved_palette
        groups: dict[tuple[str, str], list[str]] = {}
        for body, role in SHELL_COLOUR_ROLES.items():
            groups.setdefault((palette[role], role), []).append(body)
        for piece in self.furniture:
            for part in piece.parts:
                groups.setdefault((palette[part.colour_role], part.colour_role), []).append(part.name)
        return groups

    def furniture_commands(self) -> list[dict]:
        return [p.to_command() for piece in self.furniture for p in piece.parts]

    def colour_commands(self) -> list[dict]:
        return [
            {"command": "appearance.assign",
             "params": {"bodies": bodies, "color": colour, "name": role}}
            for (colour, role), bodies in self.colour_groups().items()
        ]

    def to_commands(self) -> list[dict]:
        """Shell + furniture + colour, in build order."""
        return room_to_commands(self.room) + self.furniture_commands() + self.colour_commands()

    def to_dict(self) -> dict:
        data = self.model_dump()
        data["palette"] = self.resolved_palette
        return data


# -- planner ----------------------------------------------------------------

_SHOWCASE_DEFAULTS = {
    "length": 5000.0,
    "width": 4000.0,
    "wall_thickness": 200.0,
    "wall_height": 2700.0,
    "slab_thickness": 150.0,
}
_INTERIOR_UNSUPPORTED: list[tuple[str, str]] = [
    (r"\btexture", "textures"),
    (r"\bphotoreal", "photoreal rendering"),
    (r"\bcurtain", "curtains / soft furnishings"),
    (r"\bcarpet\s+tile", "carpet tiles"),
]


def _detect_style_words(prompt: str) -> tuple[str | None, str | None]:
    """Style name or mood word found in the prompt, if any."""
    from .palette import _STYLE_ALIASES, MOOD_TO_STYLE  # noqa: PLC0415

    text = prompt.lower()
    for alias, style in _STYLE_ALIASES.items():
        if re.search(rf"\b{re.escape(alias)}\b", text):
            return style, None
    for name in valid_styles():
        if re.search(rf"\b{re.escape(name)}\b", text):
            return name, None
    for mood in MOOD_TO_STYLE:
        if re.search(rf"\b{re.escape(mood)}\b", text):
            return None, mood
    return None, None


def plan_interior_from_prompt(
    prompt: str,
    name: str = "living_room",
    style: str | None = None,
    mood: str | None = None,
) -> InteriorSpec:
    """Deterministic NL prompt to InteriorSpec.

    Room dims come from the RoomSpec planner; anything unstated falls
    back to the showcase room (5000 x 4000 mm, 200 mm walls, 2700 mm
    high, 150 mm slab, door south, window north) and is recorded as
    an ASSUMPTION. Style: explicit --style wins, then --mood, then a
    style or mood word in the prompt, then the warm-terracotta
    default. An unknown explicit style or mood raises ValueError
    listing the valid options.
    """
    from .planner import plan_room_from_prompt  # noqa: PLC0415
    from .room import RoomOpening  # noqa: PLC0415

    room = plan_room_from_prompt(prompt, name=name)
    assumptions = list(room.assumptions)
    data = room.model_dump()
    for key, default in _SHOWCASE_DEFAULTS.items():
        if data[key] is None:
            data[key] = default
            assumptions.append(
                f"ASSUMPTION: {key} = {default:.0f} mm (showcase default, not stated in prompt)"
            )
    if not data["openings"]:
        data["openings"] = [
            RoomOpening(wall="south", kind="door", width=1000.0, height=2200.0, offset=-1300.0),
            RoomOpening(wall="north", kind="window", width=2400.0, height=1500.0, sill=800.0),
        ]
        assumptions.append(
            "ASSUMPTION: door 1000x2200 south, window 2400x1500 north (showcase openings, not stated in prompt)"
        )
    room = RoomSpec(**data)
    unsupported = list(room.unsupported)
    for pattern, label in _INTERIOR_UNSUPPORTED:
        if re.search(pattern, prompt, re.IGNORECASE) and label not in unsupported:
            unsupported.append(label)
    if style is None and mood is None:
        style, mood = _detect_style_words(prompt)
    if style is not None or mood is not None:
        resolved_style, _ = pick_palette(style=style, mood=mood)
    else:
        resolved_style = "warm-terracotta"
    return InteriorSpec.default(
        room=room,
        style=resolved_style,
        name=name,
        assumptions=assumptions,
        unsupported=unsupported,
    )


# -- live build ---------------------------------------------------------------

def verify_interior_measured(spec: InteriorSpec, measured: dict) -> dict:
    """Compare live measure output against analytic expectations.

    `measured` maps body name to {"volume_mm3", "bbox", "closed"} as
    parsed from measure(). Returns a report dict with a per-body
    verdict and an overall pass flag (repo gates: 2% volume, 0.1 mm
    bbox).
    """
    expected = spec.expected_bodies()
    assert expected is not None
    mismatches: list[str] = []
    total_expected = spec.expected_total_volume_mm3() or 0.0
    total_measured = 0.0
    for name, exp in expected.items():
        got = measured.get(name)
        if got is None:
            mismatches.append(f"{name}: MISSING")
            continue
        total_measured += got.get("volume_mm3", 0.0)
        vol = got.get("volume_mm3")
        if vol is None:
            mismatches.append(f"{name}: no volume")
            continue
        rel = abs(vol - exp["volume_mm3"]) / exp["volume_mm3"] if exp["volume_mm3"] else 0.0
        if rel > VOLUME_TOLERANCE_REL:
            mismatches.append(f"{name}: volume {vol:.1f} vs {exp['volume_mm3']:.1f} (rel {rel:.4f})")
        bbox = got.get("bbox") or {}
        for key, nested in (("bbox_min", "min"), ("bbox_max", "max")):
            got_box = got.get(key) or bbox.get(nested)
            if got_box is None:
                mismatches.append(f"{name}: no {key}")
                continue
            if any(abs(a - b) > BBOX_TOLERANCE_MM for a, b in zip(got_box, exp[key])):
                mismatches.append(f"{name}: {key} {got_box} vs {exp[key]}")
        if not got.get("closed"):
            mismatches.append(f"{name}: NOT CLOSED")
    extra = [n for n in measured if n not in expected]
    if extra:
        mismatches.append(f"unexpected bodies: {extra}")
    rel_total = abs(total_measured - total_expected) / total_expected if total_expected else 0.0
    return {
        "passed": not mismatches and rel_total <= VOLUME_TOLERANCE_REL,
        "bodies_expected": len(expected),
        "bodies_measured": len(measured),
        "total_volume_mm3": total_measured,
        "total_expected_mm3": total_expected,
        "total_rel_diff": rel_total,
        "mismatches": mismatches,
    }


def _linear_to_srgb_hex(rgba: list[float]) -> str:
    """GLB baseColorFactor is linear light; convert back to sRGB hex."""
    def conv(c: float) -> int:
        s = 1.055 * c ** (1.0 / 2.4) - 0.055 if c > 0.0031308 else 12.92 * c
        return round(max(0.0, min(1.0, s)) * 255)
    return "#%02X%02X%02X" % (conv(rgba[0]), conv(rgba[1]), conv(rgba[2]))


def check_glb(path: str | Path, palette: dict[str, str]) -> dict:
    """Parse a GLB file (stdlib only) and check its colours.

    Returns mesh count, material count, the distinct base colours
    found, which palette hexes are present, and which are missing.
    GLB baseColorFactor values are linear light, so they are
    converted back to sRGB before comparing to the palette hexes.
    """
    data = Path(path).read_bytes()
    if len(data) < 20 or data[:4] != b"glTF":
        raise ValueError(f"{path} is not a GLB file")
    json_len = struct.unpack("<I", data[12:16])[0]
    gltf = json.loads(data[20:20 + json_len])
    meshes = gltf.get("meshes", [])
    materials = gltf.get("materials", [])
    found: set[str] = set()
    for mat in materials:
        rgba = mat.get("pbrMetallicRoughness", {}).get("baseColorFactor")
        if rgba:
            found.add(_linear_to_srgb_hex(rgba))
    wanted = {v.upper() for v in palette.values()}
    return {
        "meshes": len(meshes),
        "materials": len(materials),
        "distinct_colours": sorted(found),
        "palette_hexes_present": sorted(wanted & found),
        "palette_hexes_missing": sorted(wanted - found),
        "passed": not (wanted - found),
    }


def build_interior(spec: InteriorSpec, client=None, export_dir: str | Path | None = None,
                   dry_run: bool = False) -> dict:
    """Build an InteriorSpec live, or return commands in dry_run mode.

    Live flow, one session: shell batch, furniture batch, colour
    batch, measure, appearance.list check, then (when export_dir is
    given and verification passes) STEP/GLB/STL/.sc exports plus iso
    and top screenshots and a report.json. Export is gated: nothing
    is written when any measured check FAILs.
    """
    shell_cmds = room_to_commands(spec.room)
    furn_cmds = spec.furniture_commands()
    colour_cmds = spec.colour_commands()
    all_cmds = shell_cmds + furn_cmds + colour_cmds
    if dry_run:
        return {
            "dry_run": True,
            "commands": all_cmds,
            "shell_steps": len(shell_cmds),
            "furniture_bodies": len(spec.furniture_bodies()),
            "colour_groups": len(colour_cmds),
            "expected": {
                "volume_mm3": spec.expected_total_volume_mm3(),
                "bodies": spec.expected_bodies(),
            },
        }
    if client is None:
        raise ValueError("build_interior needs a SolidCraftClient or dry_run=True")
    from .builder import _command_ids  # noqa: PLC0415
    from .solidcraft_client import parse_tool_json  # noqa: PLC0415

    available = client.list_commands(compact=True)
    ids = _command_ids(available)
    if ids:
        missing = [c["command"] for c in all_cmds if c["command"] not in ids]
        if missing:
            raise ValueError(
                f"Commands not listed by this SolidCraft version: {missing}. "
                "Check describe_command / list_commands output."
            )
    client.new_design(name=spec.name)
    client.batch(shell_cmds)
    client.batch(furn_cmds)
    client.batch(colour_cmds)
    measured_raw = parse_tool_json(client.measure())
    measured = {
        b["name"]: b for b in measured_raw.get("bodies", [])
        if isinstance(b, dict) and "name" in b
    }
    verify = verify_interior_measured(spec, measured)
    apps = parse_tool_json(client.execute("appearance.list", {"active_only": True}))
    app_bodies = apps.get("bodies", {})
    coloured = [n for n in spec.expected_bodies() if n in app_bodies]
    colour_check = {
        "coloured_bodies": len(coloured),
        "bodies_total": spec.body_count(),
        "coloured_pct": 100.0 * len(coloured) / spec.body_count() if spec.body_count() else 0.0,
        "missing_colour": [n for n in spec.expected_bodies() if n not in app_bodies],
        "passed": len(coloured) == spec.body_count(),
    }
    passed = verify["passed"] and colour_check["passed"]
    report: dict = {
        "spec_name": spec.name,
        "style": spec.palette_style,
        "palette": spec.resolved_palette,
        "passed": passed,
        "verify": verify,
        "colour_check": colour_check,
        "measured": {n: {"volume_mm3": b.get("volume_mm3"), "bbox": b.get("bbox"),
                         "closed": b.get("closed")} for n, b in measured.items()},
        "expected_volumes": {n: b["volume_mm3"] for n, b in spec.expected_bodies().items()},
        "exported": [],
    }
    if not passed:
        return report
    if export_dir is not None:
        out = Path(export_dir)
        out.mkdir(parents=True, exist_ok=True)
        exported: list[str] = []
        for fmt, fname in (("step", "room.step"), ("glb", "room.glb"), ("stl", "room.stl")):
            client.export(str(out / fname), format=fmt)
            exported.append(fname)
        client.save(str(out / "room.sc"), overwrite=True)
        exported.append("room.sc")
        for view, fname in (("iso", "room_iso.png"), ("top", "room_top.png")):
            client.call_tool("screenshot", {"path": str(out / fname), "view": view})
            exported.append(fname)
        report["exported"] = exported
        report["glb_check"] = check_glb(out / "room.glb", spec.resolved_palette)
        (out / "report.json").write_text(json.dumps(report, indent=2))
    return report
