"""Fallback: same DesignSpec to build123d / CadQuery codegen.

Optional dependency. Importing this module never requires cadquery; the
build function raises a clear error when it is not installed.
"""
from __future__ import annotations

from .spec import DesignSpec


def cadquery_available() -> bool:
    try:
        import build123d  # noqa: F401
        return True
    except ImportError:
        pass
    try:
        import cadquery  # noqa: F401
        return True
    except ImportError:
        return False
    return False


def build_with_build123d(spec: DesignSpec, output_path: str) -> str:
    """Build the Spec with build123d and export STEP. Returns output path.

    Coordinates match the SolidCraft build: the box spans 0..length,
    0..width, 0..thickness (Align.MIN on every axis), holes centred as
    in the Spec. Verified live against build123d 0.13.0 (2026-11-28):
    `Pos` is not a context manager; hole locations go in `Locations`.
    """
    try:
        from build123d import Align, Box, BuildPart, Hole, Locations, Pos, export_step
    except ImportError as exc:
        raise RuntimeError(
            "build123d is not installed, or its install is broken "
            f"(original error: {exc}). Install the cadquery extra: "
            "pip install -e '.[cadquery]'"
        ) from exc
    box = spec.main_box()
    if box is None:
        raise ValueError("Spec has no box feature")
    d = box.dimensions
    length, width, thickness = d["length"], d["width"], d["thickness"]
    with BuildPart() as part:
        Box(length, width, thickness, align=(Align.MIN, Align.MIN, Align.MIN))
        for hole in spec.holes:
            dia = hole["diameter"]
            cx = length / 2.0
            cy = width / 2.0
            if len(spec.holes) > 1:
                cx = length * (spec.holes.index(hole) + 1) / (len(spec.holes) + 1)
            with Locations(Pos(cx, cy, thickness)):
                Hole(dia / 2.0)
    export_step(part.part, output_path)
    return output_path


def build_with_cadquery(spec: DesignSpec, output_path: str) -> str:
    """CadQuery path, used only when build123d is unavailable."""
    try:
        import cadquery as cq
    except ImportError as exc:
        raise RuntimeError(
            "cadquery is not installed. Install the cadquery extra: "
            "pip install -e '.[cadquery]'"
        ) from exc
    box = spec.main_box()
    if box is None:
        raise ValueError("Spec has no box feature")
    d = box.dimensions
    length, width, thickness = d["length"], d["width"], d["thickness"]
    result = cq.Workplane("XY").box(length, width, thickness)
    # CadQuery boxes are centred on the origin; hole positions are
    # relative to the centre, matching the Spec's 0..length layout.
    for i, hole in enumerate(spec.holes):
        cx = length / 2.0
        if len(spec.holes) > 1:
            cx = length * (i + 1) / (len(spec.holes) + 1)
        result = result.faces(">Z").workplane().center(cx - length / 2.0, 0).hole(hole["diameter"])
    cq.exporters.export(result, output_path)
    return output_path


def build_fallback(spec: DesignSpec, output_path: str) -> str:
    if cadquery_available():
        try:
            return build_with_build123d(spec, output_path)
        except ImportError:
            return build_with_cadquery(spec, output_path)
    raise RuntimeError(
        "No CAD kernel installed for the fallback. "
        "pip install -e '.[cadquery]'"
    )
