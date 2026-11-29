"""Deterministic NL to DesignSpec extraction plus the LLM planner prompt.

Rule: never invent a missing dimension silently. Either ask the user, or
record an explicit ASSUMPTION with a default value and flag it in the spec.
"""
from __future__ import annotations

import re

from .spec import DesignSpec, Feature

_MM = r"(\d+(?:\.\d+)?)\s*(?:mm|millimetres?|millimeters?)"
_CM = r"(\d+(?:\.\d+)?)\s*(?:cm|centimetres?|centimeters?)"

# Dimension phrasing: "40 by 20 mm", "40 x 20", "40mm long", "6 mm thick".
# The "by" form may carry the unit only after the second number.
_BY_RE = re.compile(
    r"(\d+(?:\.\d+)?)\s*(mm|cm|m)?\s*(?:by|x|\u00d7)\s*(\d+(?:\.\d+)?)\s*(mm|cm|m)",
    re.IGNORECASE,
)
_THICK_RE = re.compile(
    rf"(?:{_MM}|{_CM})\s*(?:thick|thickness)", re.IGNORECASE
)
_HOLE_RE = re.compile(
    rf"(?:an?\s+)?(?:{_MM}|{_CM})\s*(?:diameter\s+)?hole", re.IGNORECASE
)
_HOLE_DIA_RE = re.compile(
    rf"hole\s+(?:of\s+)?(?:diameter\s+)?(?:{_MM}|{_CM})", re.IGNORECASE
)
_HOLE_DIA_WORD_RE = re.compile(
    rf"(?:{_MM}|{_CM})\s*diameter", re.IGNORECASE
)
_COUNT_RE = re.compile(r"(\d+)\s*(?:teeth|holes|instances)", re.IGNORECASE)
_HOLE_COUNT_RE = re.compile(r"(\d+)\s+holes?", re.IGNORECASE)


def _to_mm(value: str, unit_is_cm: bool) -> float:
    num = float(value)
    return num * 10.0 if unit_is_cm else num


def _first_number(match: re.Match, groups: tuple[int, ...]) -> float | None:
    for g in groups:
        if match.group(g):
            # cm groups are the odd ones in our alternations; handled by caller.
            return float(match.group(g))
    return None


def _unit_factor(unit: str | None) -> float:
    return {"mm": 1.0, "cm": 10.0, "m": 1000.0}.get((unit or "mm").lower(), 1.0)


def extract_dimensions(prompt: str) -> dict[str, float]:
    """Extract length/width/thickness in mm from free text. Empty if absent."""
    dims: dict[str, float] = {}
    text = prompt.strip()
    m = _BY_RE.search(text)
    if m:
        # Groups: (num1, unit1-or-None, num2, unit2). Unit2 decides the pair
        # when unit1 is absent; unit1 wins for the first number when present.
        unit1 = (m.group(2) or m.group(4)).lower()
        unit2 = m.group(4).lower()
        dims["length"] = float(m.group(1)) * _unit_factor(unit1)
        dims["width"] = float(m.group(3)) * _unit_factor(unit2)
    t = _THICK_RE.search(text)
    if t:
        if t.group(1):
            dims["thickness"] = float(t.group(1))
        elif t.group(2):
            dims["thickness"] = float(t.group(2)) * 10.0
    return dims


def extract_holes(prompt: str) -> list[dict]:
    """Extract hole diameter(s) and count. Returns [] when no hole is named."""
    holes: list[dict] = []
    text = prompt
    dia = None
    m = _HOLE_RE.search(text) or _HOLE_DIA_RE.search(text) or _HOLE_DIA_WORD_RE.search(text)
    if m:
        for g in (1, 2, 3, 4):
            try:
                val = m.group(g)
            except IndexError:
                break
            if val:
                # cm groups are 2 and 4 in _HOLE_RE, 2 and 4 in _HOLE_DIA_RE.
                dia = float(val) * 10.0 if g % 2 == 0 else float(val)
                break
    if dia is None:
        return holes
    count = 1
    cm = _HOLE_COUNT_RE.search(text)
    if cm:
        count = int(cm.group(1))
    for i in range(count):
        holes.append({"diameter": dia, "index": i, "through": True})
    return holes


def extract_counts(prompt: str) -> dict[str, int]:
    out: dict[str, int] = {}
    m = _COUNT_RE.search(prompt)
    if m:
        out["count"] = int(m.group(1))
    return out


def plan_from_prompt(prompt: str, name: str = "part") -> DesignSpec:
    """Deterministic first pass. Missing dims go to `missing`, never invented.

    Dispatch: architectural prompts (a room, walls with a door/window)
    are planned as a RoomSpec, not collapsed into a plate. Features no
    schema can represent are listed in `unsupported`, never dropped.
    """
    if is_room_prompt(prompt):
        return plan_room_from_prompt(prompt, name=name or "room")
    dims = extract_dimensions(prompt)
    holes = extract_holes(prompt)
    missing: list[str] = []
    for key in ("length", "width", "thickness"):
        if key not in dims:
            missing.append(key)
    features: list[Feature] = []
    if "length" in dims and "width" in dims and "thickness" in dims:
        features.append(
            Feature(
                kind="box",
                name="base_plate",
                dimensions={
                    "length": dims["length"],
                    "width": dims["width"],
                    "thickness": dims["thickness"],
                },
                expressions={
                    "length": "length",
                    "width": "width",
                    "thickness": "thickness",
                },
            )
        )
    for hole in holes:
        features.append(
            Feature(
                kind="hole",
                name=f"hole_{hole['index']}",
                dimensions={"diameter": hole["diameter"]},
                extra={"through": True},
            )
        )
    return DesignSpec(
        name=name,
        dimensions=dims,
        holes=holes,
        features=features,
        missing=missing,
        unsupported=detect_unsupported(prompt, room=False),
    )


# -- room planning ---------------------------------------------------------
# Features no schema in this repo can represent yet. The planner lists
# them in `unsupported` instead of silently dropping them.
_ARCH_UNSUPPORTED: list[tuple[str, str]] = [
    (r"\broof\b", "roof"),
    (r"\bceiling\b", "ceiling"),
    (r"\bstairs?\b|\bstaircase\b", "stairs"),
    (r"\bmulti[- ]?room\b|\btwo rooms\b|\bsecond floor\b|\bstorey\b|\bstory\b",
     "multi-room / multi-storey layout"),
    (r"\bdoor leaf\b", "door leaf"),
    (r"\bwindow frame\b|\bglazing\b|\bglass\b", "window frame / glass"),
    (r"\bplumbing\b", "plumbing"),
    (r"\belectrical\b|\bwiring\b", "electrical"),
    (r"\bIFC\b|\bBIM\b", "IFC / BIM export"),
    (r"\bbalcony\b", "balcony"),
    (r"\bskylight\b", "skylight"),
    (r"\bfireplace\b|\bchimney\b", "fireplace / chimney"),
]
_PART_UNSUPPORTED: list[tuple[str, str]] = [
    (r"\bgear\b", "gears"),
    (r"\bthread", "threads"),
    (r"\bknurl", "knurling"),
    (r"\bhinge\b", "hinges"),
    (r"\bassembly\b", "multi-part assembly"),
    (r"\bsheet metal\b", "sheet metal"),
    (r"\brevolve\b|\bloft\b|\bsweep\b", "revolve / loft / sweep"),
    (r"\bspring\b", "springs"),
]

_ROOM_WORD_RE = re.compile(
    r"\b(room|bedroom|kitchen|bathroom|living\s+room)\b", re.IGNORECASE
)


def is_room_prompt(prompt: str) -> bool:
    """True when the prompt asks for a room, not a mechanical part."""
    if _ROOM_WORD_RE.search(prompt):
        return True
    return bool(
        re.search(r"\bwall", prompt, re.IGNORECASE)
        and re.search(r"\b(door|window)\b", prompt, re.IGNORECASE)
    )


def detect_unsupported(prompt: str, room: bool) -> list[str]:
    """Requested features no schema can represent. Empty means none found."""
    table = _ARCH_UNSUPPORTED + ([] if room else _PART_UNSUPPORTED)
    found: list[str] = []
    for pattern, label in table:
        if re.search(pattern, prompt, re.IGNORECASE) and label not in found:
            found.append(label)
    return found


def _extract_height_mm(prompt: str) -> float | None:
    """Wall/room height: '2700 mm high', '2.7 m high', 'height 2700 mm'."""
    m = re.search(
        r"(\d+(?:\.\d+)?)\s*(mm|cm|m)\s*(?:high|height|tall)", prompt, re.IGNORECASE
    ) or re.search(
        r"(?:wall\s+)?height\s+(?:of\s+)?(\d+(?:\.\d+)?)\s*(mm|cm|m)",
        prompt, re.IGNORECASE,
    )
    if not m:
        return None
    return float(m.group(1)) * _unit_factor(m.group(2))


def _extract_wall_thickness_mm(prompt: str) -> float | None:
    m = re.search(
        r"walls?\s+(\d+(?:\.\d+)?)\s*(mm|cm|m)\s*thick", prompt, re.IGNORECASE
    ) or re.search(
        r"wall thickness\s+(?:of\s+)?(\d+(?:\.\d+)?)\s*(mm|cm|m)",
        prompt, re.IGNORECASE,
    )
    if not m:
        return None
    return float(m.group(1)) * _unit_factor(m.group(2))


def _extract_slab_thickness_mm(prompt: str) -> float | None:
    m = re.search(
        r"slab\s+(\d+(?:\.\d+)?)\s*(mm|cm|m)(?:\s*thick)?", prompt, re.IGNORECASE
    )
    if not m:
        return None
    return float(m.group(1)) * _unit_factor(m.group(2))


def _extract_openings(prompt: str) -> tuple[list, list[str], list[str]]:
    """Door/window openings: width and height from the text after each
    keyword, sill from 'sill <n> mm', wall from a nearby wall name.

    Returns (openings, assumptions, problems). An opening whose width or
    height cannot be read is not invented: it lands in `problems` and
    the caller records it in `missing`.
    """
    from .room import RoomOpening

    openings: list = []
    assumptions: list[str] = []
    problems: list[str] = []
    default_wall = {"door": "south", "window": "north"}
    matches = list(re.finditer(r"\b(door|window)\b", prompt, re.IGNORECASE))
    for idx, m in enumerate(matches):
        kind = m.group(1).lower()
        # Segment for this opening only: up to the next opening keyword,
        # so a door never inherits the window's sill (and vice versa).
        seg_end = matches[idx + 1].start() if idx + 1 < len(matches) else m.end() + 90
        tail = prompt[m.end(): min(seg_end, m.end() + 90)]
        nums = re.findall(r"(\d+(?:\.\d+)?)\s*(mm|cm|m)?\b", tail)
        if len(nums) < 2:
            problems.append(f"{kind} width/height")
            continue
        width = float(nums[0][0]) * _unit_factor(nums[0][1])
        height = float(nums[1][0]) * _unit_factor(nums[1][1])
        sill = 0.0
        sm = re.search(r"sill\s+(\d+(?:\.\d+)?)\s*(mm|cm|m)", tail, re.IGNORECASE) or re.search(
            r"(\d+(?:\.\d+)?)\s*(mm|cm|m)\s*sill", tail, re.IGNORECASE
        )
        if sm:
            sill = float(sm.group(1)) * _unit_factor(sm.group(2))
        wall_m = re.search(r"\b(south|north|east|west)\b", tail, re.IGNORECASE)
        if wall_m is None:
            # Wall named before the opening, e.g. "door in the south wall".
            before = prompt[max(0, m.start() - 60): m.start()]
            wall_m = re.search(r"\b(south|north|east|west)\b", before, re.IGNORECASE)
        if wall_m:
            wall = wall_m.group(1).lower()
        else:
            wall = default_wall[kind]
            assumptions.append(
                f"ASSUMPTION: {kind} placed in {wall} wall (default, "
                "not stated in prompt)"
            )
        offset = 0.0
        om = re.search(r"offset\s+(\d+(?:\.\d+)?)\s*(mm|cm|m)", tail, re.IGNORECASE)
        if om:
            offset = float(om.group(1)) * _unit_factor(om.group(2))
        openings.append(
            RoomOpening(
                wall=wall, kind=kind, width=width, height=height,
                sill=sill, offset=offset,
            )
        )
    return openings, assumptions, problems


def plan_room_from_prompt(prompt: str, name: str = "room"):
    """Deterministic NL to RoomSpec. Missing dims go to `missing`."""
    from .room import RoomSpec

    dims = extract_dimensions(prompt)
    openings, assumptions, problems = _extract_openings(prompt)
    missing: list[str] = []
    for key, val in (
        ("length", dims.get("length")),
        ("width", dims.get("width")),
        ("wall_height", _extract_height_mm(prompt)),
        ("wall_thickness", _extract_wall_thickness_mm(prompt)),
        ("slab_thickness", _extract_slab_thickness_mm(prompt)),
    ):
        if val is None:
            missing.append(key)
    missing += [f"{p} not stated" for p in problems]
    return RoomSpec(
        name=name,
        length=dims.get("length"),
        width=dims.get("width"),
        wall_height=_extract_height_mm(prompt),
        wall_thickness=_extract_wall_thickness_mm(prompt),
        slab_thickness=_extract_slab_thickness_mm(prompt),
        openings=openings,
        assumptions=assumptions,
        missing=missing,
        unsupported=detect_unsupported(prompt, room=True),
    )


def apply_assumption(spec: DesignSpec, dimension: str, value: float, reason: str) -> DesignSpec:
    """Record an explicit ASSUMPTION with a default instead of asking the user.

    The assumption is visible in spec.assumptions and in the run folder, so a
    reviewer can spot and correct it. Never call this silently inside plan.
    """
    data = spec.model_dump()
    data["dimensions"][dimension] = value
    data["assumptions"].append(
        f"ASSUMPTION: {dimension} = {value} mm (default). Reason: {reason}"
    )
    if dimension in data["missing"]:
        data["missing"].remove(dimension)
    return DesignSpec(**data)


LLM_PLANNER_PROMPT = """You are the planner for a text-to-CAD pipeline. Convert the user's
natural-language request into a DesignSpec or RoomSpec JSON object. Rules:
1. Units are millimetres. Convert cm to mm (x10), m to mm (x1000). Z is up.
2. Output ONLY valid JSON matching the DesignSpec or RoomSpec schema. No prose.
3. NEVER invent a missing dimension. If a dimension is absent, list it in
   "missing" and omit it from the spec. Do not guess.
4. Record any default you were explicitly told to use in "assumptions".
5. Holes: diameter in mm, through=true unless stated blind.
6. Keep feature names stable and deterministic: base_plate, hole_0, etc.
7. A room, walls with a door or window, is a RoomSpec (slab, walls,
   openings with sill heights), never a single plate. Any feature no
   schema can represent (roof, stairs, threads, gears, assemblies) goes
   in "unsupported", never silently dropped.
"""
