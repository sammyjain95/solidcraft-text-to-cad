"""Gated verification: measure, topology, DFM rules, screenshot.

Exit-code semantics (earthtojake style): 0 pass, 1 fail, 3 not checked.
Gated delivery: export is refused when any check FAILs.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .spec import DesignSpec

EXIT_PASS = 0
EXIT_FAIL = 1
EXIT_NOT_CHECKED = 3

# DFM rules as data, not hard-coded prose. Units: mm.
DFM_RULES = {
    "min_wall_mm": 1.0,
    "min_hole_diameter_mm": 1.0,
    "min_thickness_mm": 0.5,
    "volume_tolerance_rel": 0.02,  # 2 percent
    "bbox_tolerance_mm": 0.1,
}


@dataclass
class Check:
    name: str
    status: str  # PASS, FAIL, NOT_CHECKED
    detail: str = ""


@dataclass
class VerificationReport:
    spec_name: str
    checks: list[Check] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return bool(self.checks) and all(c.status == "PASS" for c in self.checks)

    @property
    def exit_code(self) -> int:
        if any(c.status == "NOT_CHECKED" for c in self.checks):
            return EXIT_NOT_CHECKED
        return EXIT_PASS if self.passed else EXIT_FAIL

    def to_dict(self) -> dict:
        return {
            "spec_name": self.spec_name,
            "passed": self.passed,
            "exit_code": self.exit_code,
            "checks": [{"name": c.name, "status": c.status, "detail": c.detail} for c in self.checks],
        }


def check_dfm(spec: DesignSpec) -> list[Check]:
    """DFM rules checked from the Spec alone, no CAD kernel needed."""
    checks: list[Check] = []
    dims = spec.dimensions
    thickness = dims.get("thickness")
    if thickness is not None:
        checks.append(Check(
            "dfm_min_thickness",
            "PASS" if thickness >= DFM_RULES["min_thickness_mm"] else "FAIL",
            f"thickness {thickness} mm vs floor {DFM_RULES['min_thickness_mm']} mm",
        ))
    for hole in spec.holes:
        dia = hole.get("diameter", 0)
        checks.append(Check(
            f"dfm_min_hole_dia_{hole.get('index', 0)}",
            "PASS" if dia >= DFM_RULES["min_hole_diameter_mm"] else "FAIL",
            f"hole dia {dia} mm vs floor {DFM_RULES['min_hole_diameter_mm']} mm",
        ))
        # Min wall: hole edge to nearest plate edge, centred hole assumption.
        width = dims.get("width")
        if width is not None:
            wall = (width - dia) / 2.0
            checks.append(Check(
                f"dfm_min_wall_{hole.get('index', 0)}",
                "PASS" if wall >= DFM_RULES["min_wall_mm"] else "FAIL",
                f"wall {wall:.2f} mm vs floor {DFM_RULES['min_wall_mm']} mm",
            ))
    return checks


def check_measured(spec: DesignSpec, measured: dict) -> list[Check]:
    """Compare live SolidCraft measure output against Spec expectations."""
    checks: list[Check] = []
    expected_vol = spec.expected_volume_mm3()
    vol = measured.get("volume")
    if expected_vol is None or vol is None:
        checks.append(Check("measure_volume", "NOT_CHECKED", "no expected or measured volume"))
    else:
        rel = abs(vol - expected_vol) / expected_vol if expected_vol else 0.0
        checks.append(Check(
            "measure_volume",
            "PASS" if rel <= DFM_RULES["volume_tolerance_rel"] else "FAIL",
            f"measured {vol:.2f} vs expected {expected_vol:.2f} mm3 (rel {rel:.4f})",
        ))
    expected_bbox = spec.expected_bbox()
    bbox = measured.get("bbox")
    if expected_bbox is None or bbox is None:
        checks.append(Check("measure_bbox", "NOT_CHECKED", "no expected or measured bbox"))
    else:
        ok = all(abs(a - b) <= DFM_RULES["bbox_tolerance_mm"] for a, b in zip(bbox, expected_bbox))
        checks.append(Check(
            "measure_bbox", "PASS" if ok else "FAIL",
            f"measured {bbox} vs expected {expected_bbox} mm",
        ))
    return checks


def check_topology(spec: DesignSpec, topology: dict) -> list[Check]:
    """Hole check via body_topology: cylindrical faces should match holes."""
    checks: list[Check] = []
    cylinders = topology.get("cylindrical_faces", topology.get("cylinders"))
    if cylinders is None:
        return [Check("topology_holes", "NOT_CHECKED", "topology gave no cylinder count")]
    expected = len(spec.holes)
    checks.append(Check(
        "topology_holes",
        "PASS" if cylinders == expected else "FAIL",
        f"cylindrical faces {cylinders} vs expected holes {expected}",
    ))
    return checks


def verify_spec_only(spec: DesignSpec) -> VerificationReport:
    """Verification that needs no live CAD: DFM rules only."""
    return VerificationReport(spec_name=spec.name, checks=check_dfm(spec))


def check_room_dfm(room) -> list[Check]:
    """DFM rules for a RoomSpec, checked from the Spec alone."""
    checks: list[Check] = []
    t = room.wall_thickness
    if t is not None:
        checks.append(Check(
            "dfm_wall_thickness",
            "PASS" if t >= 50.0 else "FAIL",
            f"wall thickness {t} mm vs floor 50 mm",
        ))
    slab = room.slab_thickness
    if slab is not None:
        checks.append(Check(
            "dfm_slab_thickness",
            "PASS" if slab >= 50.0 else "FAIL",
            f"slab thickness {slab} mm vs floor 50 mm",
        ))
    for i, op in enumerate(room.openings):
        checks.append(Check(
            f"dfm_opening_{i}_size",
            "PASS" if op.width >= 100.0 and op.height >= 100.0 else "FAIL",
            f"{op.kind} on {op.wall} wall {op.width} x {op.height} mm "
            "vs 100 mm floor",
        ))
        # Remaining wall segment beside the opening must be >= 50 mm.
        start, end = room.opening_interval(op)
        axis_start, axis_end = room.wall_axis_span(op.wall)
        edge = min(start - axis_start, axis_end - end)
        checks.append(Check(
            f"dfm_opening_{i}_edge",
            "PASS" if edge >= 50.0 else "FAIL",
            f"{op.kind} edge to wall end {edge:.1f} mm vs floor 50 mm",
        ))
    return checks


def verify_room_spec_only(room) -> VerificationReport:
    """Verification of a RoomSpec that needs no live CAD."""
    if not room.is_complete():
        return VerificationReport(
            spec_name=room.name,
            checks=[Check("room_complete", "NOT_CHECKED",
                          f"missing dims: {room.missing}")],
        )
    return VerificationReport(spec_name=room.name, checks=check_room_dfm(room))


def check_room_measured(room, measured: dict) -> list[Check]:
    """Compare live SolidCraft measure output against RoomSpec expectations.

    `measured` maps body name to {"volume_mm3", "bbox_min", "bbox_max",
    "closed"} as parsed from measure(summary=True).
    """
    checks: list[Check] = []
    expected = room.expected_bodies()
    if expected is None:
        return [Check("measure_room", "NOT_CHECKED", "room spec incomplete")]
    total_expected = room.expected_total_volume_mm3()
    total_measured = 0.0
    for name, exp in expected.items():
        got = measured.get(name)
        if got is None:
            checks.append(Check(f"measure_{name}", "NOT_CHECKED", "body not measured"))
            continue
        vol = got.get("volume_mm3")
        if vol is None:
            checks.append(Check(f"measure_{name}", "NOT_CHECKED", "no volume"))
            continue
        total_measured += vol
        rel = abs(vol - exp["volume_mm3"]) / exp["volume_mm3"] if exp["volume_mm3"] else 0.0
        checks.append(Check(
            f"measure_{name}",
            "PASS" if rel <= DFM_RULES["volume_tolerance_rel"] else "FAIL",
            f"measured {vol:.1f} vs expected {exp['volume_mm3']:.1f} mm3 "
            f"(rel {rel:.4f})",
        ))
        for key, nested in (("bbox_min", "min"), ("bbox_max", "max")):
            # SolidCraft 0.51.2 nests the bbox: {"bbox": {"min": [...],
            # "max": [...]}}. Flat keys are accepted too, defensively.
            bbox = got.get("bbox") or {}
            got_box = got.get(key) or bbox.get(nested)
            if got_box is None:
                checks.append(Check(f"bbox_{name}_{key}", "NOT_CHECKED", "no bbox"))
                continue
            ok = all(
                abs(a - b) <= DFM_RULES["bbox_tolerance_mm"]
                for a, b in zip(got_box, exp[key])
            )
            checks.append(Check(
                f"bbox_{name}_{key}",
                "PASS" if ok else "FAIL",
                f"measured {got_box} vs expected {exp[key]} mm",
            ))
        checks.append(Check(
            f"closed_{name}",
            "PASS" if got.get("closed") else "FAIL",
            f"closed={got.get('closed')}",
        ))
    if total_expected is not None:
        rel = abs(total_measured - total_expected) / total_expected if total_expected else 0.0
        checks.append(Check(
            "measure_total",
            "PASS" if rel <= DFM_RULES["volume_tolerance_rel"] else "FAIL",
            f"measured total {total_measured:.1f} vs expected "
            f"{total_expected:.1f} mm3 (rel {rel:.4f})",
        ))
    return checks


def verify_room_with_measurements(room, measured: dict) -> VerificationReport:
    checks = check_room_dfm(room) + check_room_measured(room, measured)
    return VerificationReport(spec_name=room.name, checks=checks)


def verify_with_measurements(spec: DesignSpec, measured: dict, topology: dict | None = None) -> VerificationReport:
    checks = check_dfm(spec) + check_measured(spec, measured)
    if topology is not None:
        checks += check_topology(spec, topology)
    return VerificationReport(spec_name=spec.name, checks=checks)


def gated_export(report: VerificationReport) -> None:
    """Refuse export when any check FAILs. Raises ValueError, never exports."""
    if not report.passed:
        failed = [c.name for c in report.checks if c.status == "FAIL"]
        raise ValueError(f"Export refused: verification failed ({failed}). Fix and re-verify.")
