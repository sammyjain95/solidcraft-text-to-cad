"""RoomSpec: a single room shell as validated data, plus its builder.

A room is five solids (floor slab plus four walls) with rectangular
openings cut through the walls. Geometry follows the pattern proven
live in docs/ROOM_TEST_2026-11-28.md: each body is a sketch rectangle
on XY plus solid.extrude, each opening is a sketch rectangle plus an
extrude cut whose cutter overshoots the wall thickness so the cut goes
clean through.

Coordinates: internal clear length along X, clear width along Y,
slab top at z = slab_thickness, wall tops at z = slab + wall_height.
South wall is y 0..t, north wall is y (W+t)..(W+2t), east and west
walls span the clear width only, so corners are not double counted.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, model_validator

WallName = Literal["south", "north", "east", "west"]
OpeningKind = Literal["door", "window"]

WALL_BODY = {
    "south": "wall_south",
    "north": "wall_north",
    "east": "wall_east",
    "west": "wall_west",
}
# Cutter overshoot past each wall face, in mm, so a cut goes clean through.
CUT_OVERSHOOT_MM = 100.0


class RoomOpening(BaseModel):
    wall: WallName
    kind: OpeningKind = "window"
    width: float = Field(gt=0)
    height: float = Field(gt=0)
    # Sill height above the slab top. Doors must sit on the slab (sill 0).
    sill: float = Field(default=0.0, ge=0)
    # Centre offset from the wall centre along the wall axis, in mm.
    offset: float = 0.0

    @model_validator(mode="after")
    def _door_sill_is_zero(self) -> "RoomOpening":
        if self.kind == "door" and self.sill != 0:
            raise ValueError(f"door sill must be 0, got {self.sill} mm")
        return self


class RoomSpec(BaseModel):
    kind: Literal["room"] = "room"
    name: str = Field(default="room", min_length=1)
    units: Literal["mm"] = "mm"
    # Clear internal dimensions. None means not stated in the prompt.
    length: float | None = None
    width: float | None = None
    wall_thickness: float | None = None
    wall_height: float | None = None
    slab_thickness: float | None = None
    openings: list[RoomOpening] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    missing: list[str] = Field(default_factory=list)
    unsupported: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _check_room(self) -> "RoomSpec":
        dims = {
            "length": self.length,
            "width": self.width,
            "wall_thickness": self.wall_thickness,
            "wall_height": self.wall_height,
            "slab_thickness": self.slab_thickness,
        }
        for key, val in dims.items():
            if val is not None and val <= 0:
                raise ValueError(f"{key} must be positive, got {val}")
        t = self.wall_thickness
        if t is not None:
            for key in ("length", "width"):
                val = dims[key]
                if val is not None and 2 * t >= val:
                    raise ValueError(
                        f"wall_thickness {t} mm leaves no clear {key} "
                        f"in {val} mm"
                    )
        # Opening checks need every dimension present; skip them while
        # the spec is still incomplete (missing dims are reported, not
        # papered over with a validation error).
        if any(v is None for v in dims.values()):
            return self
        assert t is not None
        for op in self.openings:
            if op.sill + op.height > self.wall_height:  # type: ignore[operator]
                raise ValueError(
                    f"{op.kind} on {op.wall} wall: sill {op.sill} + height "
                    f"{op.height} exceeds wall height {self.wall_height} mm"
                )
            start, end = self.opening_interval(op)
            axis_start, axis_end = self.wall_axis_span(op.wall)
            if start < axis_start or end > axis_end:
                raise ValueError(
                    f"{op.kind} on {op.wall} wall spans {start:.1f}..{end:.1f} "
                    f"mm, outside the wall span {axis_start:.1f}..{axis_end:.1f} mm"
                )
        # Openings on the same wall must not overlap.
        by_wall: dict[str, list[tuple[float, float]]] = {}
        for op in self.openings:
            by_wall.setdefault(op.wall, []).append(self.opening_interval(op))
        for wall, spans in by_wall.items():
            spans.sort()
            for (s1, e1), (s2, e2) in zip(spans, spans[1:]):
                if s2 < e1:
                    raise ValueError(
                        f"openings overlap on {wall} wall: "
                        f"{s1:.1f}..{e1:.1f} and {s2:.1f}..{e2:.1f} mm"
                    )
        return self

    # -- derived geometry --------------------------------------------------
    @property
    def external_length(self) -> float | None:
        if self.length is None or self.wall_thickness is None:
            return None
        return self.length + 2 * self.wall_thickness

    @property
    def external_width(self) -> float | None:
        if self.width is None or self.wall_thickness is None:
            return None
        return self.width + 2 * self.wall_thickness

    @property
    def overall_height(self) -> float | None:
        if self.slab_thickness is None or self.wall_height is None:
            return None
        return self.slab_thickness + self.wall_height

    def is_complete(self) -> bool:
        return all(
            v is not None
            for v in (
                self.length,
                self.width,
                self.wall_thickness,
                self.wall_height,
                self.slab_thickness,
            )
        )

    def wall_axis_span(self, wall: WallName) -> tuple[float, float]:
        """Span of a wall along its own axis, in absolute mm."""
        assert self.external_length is not None
        assert self.wall_thickness is not None
        assert self.width is not None
        if wall in ("south", "north"):
            return (0.0, self.external_length)
        t = self.wall_thickness
        return (t, t + self.width)

    def wall_axis_centre(self, wall: WallName) -> float:
        start, end = self.wall_axis_span(wall)
        return (start + end) / 2.0

    def opening_interval(self, op: RoomOpening) -> tuple[float, float]:
        """Absolute span of an opening along its wall axis."""
        centre = self.wall_axis_centre(op.wall) + op.offset
        return (centre - op.width / 2.0, centre + op.width / 2.0)

    def opening_cut_volume_mm3(self, op: RoomOpening) -> float:
        assert self.wall_thickness is not None
        return op.width * self.wall_thickness * op.height

    # -- analytic expectations ---------------------------------------------
    def expected_body_volumes(self) -> dict[str, float] | None:
        """Net volume per body in mm3, or None while dims are missing."""
        if not self.is_complete():
            return None
        assert self.external_length is not None
        assert self.external_width is not None
        assert self.wall_thickness is not None
        assert self.wall_height is not None
        assert self.slab_thickness is not None
        t = self.wall_thickness
        h = self.wall_height
        vols: dict[str, float] = {
            "floor_slab": self.external_length
            * self.external_width
            * self.slab_thickness,
            "wall_south": self.external_length * t * h,
            "wall_north": self.external_length * t * h,
            "wall_east": self.width * t * h,  # type: ignore[operator]
            "wall_west": self.width * t * h,  # type: ignore[operator]
        }
        for op in self.openings:
            vols[WALL_BODY[op.wall]] -= self.opening_cut_volume_mm3(op)
        return vols

    def expected_total_volume_mm3(self) -> float | None:
        vols = self.expected_body_volumes()
        return sum(vols.values()) if vols else None

    def expected_bodies(self) -> dict[str, dict] | None:
        """Per body: volume plus bbox as absolute min/max triples."""
        vols = self.expected_body_volumes()
        if vols is None:
            return None
        assert self.external_length is not None
        assert self.external_width is not None
        assert self.overall_height is not None
        assert self.slab_thickness is not None
        assert self.wall_thickness is not None
        assert self.width is not None
        lex, wex, t, slab, h = (
            self.external_length,
            self.external_width,
            self.wall_thickness,
            self.slab_thickness,
            self.wall_height,
        )
        assert h is not None
        top = slab + h
        return {
            "floor_slab": {
                "volume_mm3": vols["floor_slab"],
                "bbox_min": [0.0, 0.0, 0.0],
                "bbox_max": [lex, wex, slab],
            },
            "wall_south": {
                "volume_mm3": vols["wall_south"],
                "bbox_min": [0.0, 0.0, slab],
                "bbox_max": [lex, t, top],
            },
            "wall_north": {
                "volume_mm3": vols["wall_north"],
                "bbox_min": [0.0, wex - t, slab],
                "bbox_max": [lex, wex, top],
            },
            "wall_east": {
                "volume_mm3": vols["wall_east"],
                "bbox_min": [lex - t, t, slab],
                "bbox_max": [lex, t + self.width, top],
            },
            "wall_west": {
                "volume_mm3": vols["wall_west"],
                "bbox_min": [0.0, t, slab],
                "bbox_max": [t, t + self.width, top],
            },
        }

    def expected_bbox(self) -> dict | None:
        """Overall bbox as absolute min/max triples, or None if incomplete."""
        if self.external_length is None or self.external_width is None:
            return None
        if self.overall_height is None:
            return None
        return {
            "min": [0.0, 0.0, 0.0],
            "max": [self.external_length, self.external_width, self.overall_height],
        }


# -- builder: RoomSpec to SolidCraft batch commands -------------------------

def _box_steps(
    sketch: str, body: str, x0: float, y0: float, x1: float, y1: float,
    z0: float, height: float,
) -> list[dict]:
    return [
        {"command": "sketch.create", "params": {"plane": "XY", "name": sketch, "offset": z0}},
        {
            "command": "sketch.rectangle.two_point",
            "params": {"sketch": sketch, "p0": [x0, y0], "p1": [x1, y1]},
        },
        {
            "command": "solid.extrude",
            "params": {"sketch": sketch, "distance": height, "body_name": body},
        },
    ]


def _cut_steps(room: RoomSpec, op: RoomOpening, index: int) -> list[dict]:
    """One rectangular opening as an extrude cut through its wall."""
    assert room.slab_thickness is not None
    assert room.wall_thickness is not None
    assert room.external_length is not None
    assert room.external_width is not None
    t = room.wall_thickness
    lex, wex = room.external_length, room.external_width
    start, end = room.opening_interval(op)
    z0 = room.slab_thickness + op.sill
    sketch = f"{op.kind}_{op.wall}_{index}_sk"
    if op.wall == "south":
        p0, p1 = [start, -CUT_OVERSHOOT_MM], [end, t + CUT_OVERSHOOT_MM]
    elif op.wall == "north":
        p0, p1 = [start, wex - t - CUT_OVERSHOOT_MM], [end, wex + CUT_OVERSHOOT_MM]
    elif op.wall == "west":
        p0, p1 = [-CUT_OVERSHOOT_MM, start], [t + CUT_OVERSHOOT_MM, end]
    else:  # east
        p0, p1 = [lex - t - CUT_OVERSHOOT_MM, start], [lex + CUT_OVERSHOOT_MM, end]
    return [
        {"command": "sketch.create", "params": {"plane": "XY", "name": sketch, "offset": z0}},
        {
            "command": "sketch.rectangle.two_point",
            "params": {"sketch": sketch, "p0": p0, "p1": p1},
        },
        {
            "command": "solid.extrude",
            "params": {
                "sketch": sketch, "distance": op.height, "direction": "positive",
                "body_name": WALL_BODY[op.wall], "operation": "cut",
            },
        },
    ]


def room_to_commands(room: RoomSpec) -> list[dict]:
    """Pure function: RoomSpec to ordered SolidCraft batch commands."""
    if not room.is_complete():
        missing = [k for k in ("length", "width", "wall_thickness", "wall_height", "slab_thickness") if getattr(room, k) is None]
        raise ValueError(f"RoomSpec is incomplete, missing: {missing}")
    assert room.external_length is not None
    assert room.external_width is not None
    assert room.slab_thickness is not None
    assert room.wall_thickness is not None
    assert room.wall_height is not None
    assert room.width is not None
    lex, wex, t, slab, h = (
        room.external_length,
        room.external_width,
        room.wall_thickness,
        room.slab_thickness,
        room.wall_height,
    )
    commands: list[dict] = []
    commands += _box_steps("slab_sk", "floor_slab", 0, 0, lex, wex, 0, slab)
    commands += _box_steps("wall_s_sk", "wall_south", 0, 0, lex, t, slab, h)
    commands += _box_steps("wall_n_sk", "wall_north", 0, wex - t, lex, wex, slab, h)
    commands += _box_steps("wall_e_sk", "wall_east", lex - t, t, lex, t + room.width, slab, h)
    commands += _box_steps("wall_w_sk", "wall_west", 0, t, t, t + room.width, slab, h)
    for i, op in enumerate(room.openings):
        commands += _cut_steps(room, op, i)
    return commands


def room_expected_after_build(room: RoomSpec) -> dict:
    return {
        "volume_mm3": room.expected_total_volume_mm3(),
        "bbox": room.expected_bbox(),
        "bodies": room.expected_bodies(),
    }


def build_room(room: RoomSpec, client=None, dry_run: bool = False) -> dict:
    """Build a room via a live client, or return commands in dry_run mode."""
    commands = room_to_commands(room)
    if dry_run:
        return {"dry_run": True, "commands": commands, "expected": room_expected_after_build(room)}
    if client is None:
        raise ValueError("build_room needs a SolidCraftClient or dry_run=True")
    from .builder import _command_ids

    available = client.list_commands(compact=True)
    ids = _command_ids(available)
    if ids:
        missing = [c["command"] for c in commands if c["command"] not in ids]
        if missing:
            raise ValueError(
                f"Commands not listed by this SolidCraft version: {missing}. "
                "Check describe_command / list_commands output."
            )
    client.new_design(name=room.name)
    result = client.batch(commands)
    return {"dry_run": False, "commands": commands, "result": result, "expected": room_expected_after_build(room)}
