"""DesignSpec to SolidCraft batch commands.

Command shapes verified live against SolidCraft 0.51.2 (2026-11-28):
batch steps are {command, params}; sketch.rectangle.two_point takes
p0/p1; sketch.circle.center takes center/radius; solid.fillet and
solid.chamfer require `edges` (points on the edges); solid.extrude
takes sketch/distance/direction/operation/body_name. Verify names per
release with list_commands / describe_command before a live build;
builder.build() does that check when a live client is supplied, and
dry_run mode skips it.
"""
from __future__ import annotations

from .spec import DesignSpec

BODY = "main"


def _top_edge_points(length: float, width: float, thickness: float) -> list[list[float]]:
    """Midpoints of the four top perimeter edges of the base plate."""
    return [
        [length / 2.0, 0.0, thickness],
        [length / 2.0, width, thickness],
        [0.0, width / 2.0, thickness],
        [length, width / 2.0, thickness],
    ]


def spec_to_commands(spec: DesignSpec) -> list[dict]:
    """Pure function: Spec -> ordered SolidCraft batch command list."""
    commands: list[dict] = []
    box = spec.main_box()
    if box is None:
        raise ValueError("Spec has no box feature; builder needs a base solid")
    d = box.dimensions
    length, width, thickness = d["length"], d["width"], d["thickness"]
    commands.append({"command": "sketch.create", "params": {"plane": "XY", "name": "base_sketch"}})
    commands.append(
        {
            "command": "sketch.rectangle.two_point",
            "params": {
                "sketch": "base_sketch",
                "p0": [0.0, 0.0],
                "p1": [length, width],
            },
        }
    )
    commands.append(
        {
            "command": "solid.extrude",
            "params": {
                "sketch": "base_sketch", "distance": thickness, "body_name": BODY,
            },
        }
    )
    # Holes: sketch a circle on the top face, extrude-cut back down through.
    for i, hole in enumerate(spec.holes):
        dia = hole["diameter"]
        # Centre holes on the plate centre line, spaced along length.
        cx = length / 2.0
        cy = width / 2.0
        if len(spec.holes) > 1:
            cx = length * (i + 1) / (len(spec.holes) + 1)
        sketch = f"hole_sketch_{i}"
        commands.append({"command": "sketch.create", "params": {"plane": "XY", "name": sketch, "offset": thickness}})
        commands.append(
            {
                "command": "sketch.circle.center",
                "params": {"sketch": sketch, "center": [cx, cy], "radius": dia / 2.0},
            }
        )
        commands.append(
            {
                "command": "solid.extrude",
                "params": {
                    "sketch": sketch, "distance": thickness, "direction": "negative",
                    "body_name": BODY, "operation": "cut",
                },
            }
        )
    for feat in spec.features:
        if feat.kind == "fillet":
            commands.append(
                {
                    "command": "solid.fillet",
                    "params": {
                        "body": BODY,
                        "edges": _top_edge_points(length, width, thickness),
                        "radius": feat.dimensions.get("radius", 1.0),
                    },
                }
            )
        elif feat.kind == "chamfer":
            commands.append(
                {
                    "command": "solid.chamfer",
                    "params": {
                        "body": BODY,
                        "edges": _top_edge_points(length, width, thickness),
                        "distance": feat.dimensions.get("distance", 1.0),
                    },
                }
            )
    return commands


def expected_after_build(spec: DesignSpec) -> dict:
    """Assertions the verify step checks after a build."""
    return {
        "volume_mm3": spec.expected_volume_mm3(),
        "bbox_mm": spec.expected_bbox(),
        "hole_count": len(spec.holes),
    }


def _command_ids(available) -> set[str]:
    """Extract command ids from a list_commands reply (list or {commands: [...]})."""
    if isinstance(available, dict):
        available = available.get("commands", [])
    ids: set[str] = set()
    for entry in available or []:
        if isinstance(entry, str):
            ids.add(entry)
        elif isinstance(entry, dict) and entry.get("id"):
            ids.add(entry["id"])
    return ids


def build(spec: DesignSpec, client=None, dry_run: bool = False) -> dict:
    """Build via a live client, or return the command list in dry_run mode.

    Dispatches on spec kind: RoomSpec builds go through room.build_room,
    InteriorSpec builds go through interior.build_interior.
    """
    if getattr(spec, "kind", "part") == "interior":
        from .interior import build_interior

        return build_interior(spec, client=client, dry_run=dry_run)
    if getattr(spec, "kind", "part") == "room":
        from .room import build_room

        return build_room(spec, client=client, dry_run=dry_run)
    commands = spec_to_commands(spec)
    if dry_run:
        return {"dry_run": True, "commands": commands, "expected": expected_after_build(spec)}
    if client is None:
        raise ValueError("build needs a SolidCraftClient or dry_run=True")
    # Verify command names exist in this SolidCraft release before building.
    available = client.list_commands(compact=True)
    ids = _command_ids(available)
    if ids:
        missing = [c["command"] for c in commands if c["command"] not in ids]
        if missing:
            raise ValueError(
                f"Commands not listed by this SolidCraft version: {missing}. "
                "Check describe_command / list_commands output."
            )
    client.new_design()
    result = client.batch(commands)
    return {"dry_run": False, "commands": commands, "result": result, "expected": expected_after_build(spec)}
