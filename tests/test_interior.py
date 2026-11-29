"""Palette selection and InteriorSpec: validation, dry-run build,
and reproduction of the 52-body showcase room.
"""
import json
from pathlib import Path

import pytest

from solidcraft_text_to_cad.interior import (
    InteriorSpec,
    build_interior,
    check_glb,
    default_furniture,
    plan_interior_from_prompt,
    verify_interior_measured,
)
from solidcraft_text_to_cad.palette import (
    PALETTE_ROLES,
    get_palette,
    list_palettes,
    pick_palette,
    valid_styles,
    validate_palette,
)
from solidcraft_text_to_cad.room import RoomOpening, RoomSpec

SHOWCASE = Path(__file__).resolve().parents[1] / "outputs" / "interior-test"


def _showcase_room() -> RoomSpec:
    return RoomSpec(
        name="living_room",
        length=5000.0, width=4000.0, wall_thickness=200.0,
        wall_height=2700.0, slab_thickness=150.0,
        openings=[
            RoomOpening(wall="south", kind="door", width=1000.0, height=2200.0, offset=-1300.0),
            RoomOpening(wall="north", kind="window", width=2400.0, height=1500.0, sill=800.0),
        ],
    )


def _showcase_interior(style: str = "warm-terracotta") -> InteriorSpec:
    return InteriorSpec.default(room=_showcase_room(), style=style)


# -- palettes ---------------------------------------------------------------

def test_six_styles_all_with_all_roles():
    assert len(valid_styles()) >= 6
    assert "warm-terracotta" in valid_styles()
    for entry in list_palettes():
        assert set(entry["roles"]) == set(PALETTE_ROLES), entry["name"]
        assert validate_palette(entry["roles"]) == []


def test_showcase_palette_hexes_are_exact():
    pal = get_palette("warm-terracotta")
    assert pal["feature_wall"] == "#C96F4A"
    assert pal["walls"] == "#A3B18A"
    assert pal["floor"] == "#C89B6A"
    assert pal["rug"] == "#E2725B"
    assert pal["sofa"] == "#2A7F7F"
    assert (pal["cushion_1"], pal["cushion_2"], pal["cushion_3"]) == (
        "#E9B44C", "#E2725B", "#F5E6C8")
    assert pal["wood"] == "#8B5E3C"
    assert pal["lamp_metal"] == "#D0AC58"
    assert pal["tree_pot"] == "#C96F4A"
    assert pal["trunk"] == "#6B4226"
    assert (pal["foliage_1"], pal["foliage_2"], pal["foliage_3"]) == (
        "#2F7D4F", "#3E9B5F", "#57A773")


def test_mood_words_map_to_styles():
    assert pick_palette(mood="calm")[0] == "forest"
    assert pick_palette(mood="warm")[0] == "warm-terracotta"
    assert pick_palette(mood="bright")[0] == "coastal"
    assert pick_palette(mood="earthy")[0] == "desert"
    assert pick_palette(mood="bold")[0] == "jewel"
    assert pick_palette(mood="minimal")[0] == "monochrome"


def test_default_palette_is_warm_terracotta():
    style, pal = pick_palette()
    assert style == "warm-terracotta"
    assert pal == get_palette("warm-terracotta")


def test_unknown_style_raises_listing_valid_styles():
    with pytest.raises(ValueError) as exc:
        pick_palette(style="neon-pink")
    assert "neon-pink" in str(exc.value)
    for name in valid_styles():
        assert name in str(exc.value)


def test_unknown_mood_raises_listing_valid_moods():
    with pytest.raises(ValueError) as exc:
        pick_palette(mood="spooky")
    assert "spooky" in str(exc.value)
    assert "calm" in str(exc.value)


def test_style_aliases():
    assert pick_palette(style="terracotta")[0] == "warm-terracotta"
    assert pick_palette(style="Warm Terracotta")[0] == "warm-terracotta"


# -- InteriorSpec validation -------------------------------------------------

def test_default_layout_reproduces_showcase_volumes():
    spec = _showcase_interior()
    report = json.loads((SHOWCASE / "report.json").read_text())
    expected = spec.expected_bodies()
    assert expected is not None
    assert len(expected) == 52, sorted(expected)
    for name, exp_vol in report["expected_volumes"].items():
        assert name in expected, name
        assert expected[name]["volume_mm3"] == pytest.approx(exp_vol, rel=1e-9), name
    assert spec.expected_total_volume_mm3() == pytest.approx(
        16_081_932_238.0, rel=1e-9)
    # Bboxes match the live-measured showcase bboxes too.
    for name, meas in report["measured"].items():
        assert expected[name]["bbox_min"] == pytest.approx(meas["bbox"]["min"], abs=0.1), name
        assert expected[name]["bbox_max"] == pytest.approx(meas["bbox"]["max"], abs=0.1), name


def test_furniture_inventory_matches_showcase():
    spec = _showcase_interior()
    bodies = spec.furniture_bodies()
    assert len(bodies) == 47  # 52 total minus 5 shell bodies
    types = {p.name: p.type for p in spec.furniture}
    assert types == {
        "floor_finish": "floor", "rug": "rug", "sofa": "sofa",
        "coffee_table": "table", "chair1": "chair", "chair2": "chair",
        "bookshelf": "shelf", "floor_lamp": "lamp", "tree": "tree",
        "artwork": "art",
    }


def test_every_colour_is_in_the_palette():
    for style in valid_styles():
        spec = _showcase_interior(style)
        palette = spec.resolved_palette
        for part in spec.furniture_bodies().values():
            assert part.colour_role in palette
            assert palette[part.colour_role].startswith("#")


def test_unknown_style_rejected_at_construction():
    with pytest.raises(ValueError, match="Unknown palette style"):
        InteriorSpec.default(room=_showcase_room(), style="neon-pink")


def test_bad_colour_role_rejected():
    spec = _showcase_interior()
    data = spec.model_dump()
    data["furniture"][2]["parts"][0]["colour_role"] = "hot_pink"
    with pytest.raises(ValueError, match="not in the .* palette"):
        InteriorSpec(**data)


def test_overlapping_furniture_rejected():
    spec = _showcase_interior()
    data = spec.model_dump()
    # Move chair1 on top of the coffee table.
    for piece in data["furniture"]:
        if piece["name"] == "chair1":
            for part in piece["parts"]:
                part["corner"][0] = 1900.0
                part["corner"][1] = 1900.0
    with pytest.raises(ValueError, match="overlap in plan"):
        InteriorSpec(**data)


def test_furniture_outside_room_rejected():
    spec = _showcase_interior()
    data = spec.model_dump()
    for piece in data["furniture"]:
        if piece["name"] == "coffee_table":
            for part in piece["parts"]:
                part["corner"][0] = 100.0  # into the west wall
    with pytest.raises(ValueError, match="outside the clear room"):
        InteriorSpec(**data)


def test_wrong_seat_height_rejected():
    spec = _showcase_interior()
    data = spec.model_dump()
    for piece in data["furniture"]:
        if piece["name"] == "sofa":
            for part in piece["parts"]:
                if part["name"] == "sofa_base":
                    part["size"][2] = 400.0
    with pytest.raises(ValueError, match="seat height must be 450"):
        InteriorSpec(**data)


def test_room_too_small_for_default_layout_rejected():
    small = RoomSpec(length=4000.0, width=3000.0, wall_thickness=200.0,
                     wall_height=2700.0, slab_thickness=150.0)
    with pytest.raises(ValueError, match="at least 5000 x 4000"):
        InteriorSpec.default(room=small)


def test_palette_override_must_be_complete():
    bad = get_palette("forest")
    del bad["rug"]
    with pytest.raises(ValueError, match="missing role 'rug'"):
        InteriorSpec.default(room=_showcase_room(), palette_override=bad)


def test_palette_override_works_and_is_custom():
    override = get_palette("forest")
    override["rug"] = "#123456"
    spec = InteriorSpec.default(room=_showcase_room(), palette_override=override)
    assert spec.palette_style == "custom"
    assert spec.resolved_palette["rug"] == "#123456"


# -- dry-run build ------------------------------------------------------------

def test_dry_run_build_command_shape_and_counts():
    spec = _showcase_interior()
    result = build_interior(spec, dry_run=True)
    assert result["dry_run"] is True
    assert result["shell_steps"] == 21  # 5 bodies x 3 + 2 openings x 3
    assert result["furniture_bodies"] == 47
    assert result["colour_groups"] == len(spec.colour_groups())
    cmds = result["commands"]
    assert len(cmds) == 21 + 47 + len(spec.colour_groups())
    for c in cmds:
        assert set(c) == {"command", "params"}
    assert all(c["command"] == "appearance.assign" for c in cmds[21 + 47:])
    # Every body is coloured exactly once.
    coloured = [b for c in cmds[21 + 47:] for b in c["params"]["bodies"]]
    assert sorted(coloured) == sorted(spec.expected_bodies())


def test_verify_passes_on_exact_measurements():
    spec = _showcase_interior()
    report = json.loads((SHOWCASE / "report.json").read_text())
    measured = {
        n: {"volume_mm3": b["volume_mm3"], "bbox": b["bbox"], "closed": b["closed"]}
        for n, b in report["measured"].items()
    }
    result = verify_interior_measured(spec, measured)
    assert result["passed"], result["mismatches"]
    assert result["bodies_expected"] == 52


def test_verify_fails_on_wrong_volume():
    spec = _showcase_interior()
    measured = {
        n: {"volume_mm3": b["volume_mm3"], "bbox": {"min": b["bbox_min"], "max": b["bbox_max"]},
            "closed": True}
        for n, b in spec.expected_bodies().items()
    }
    measured["sofa_base"]["volume_mm3"] = 1.0
    result = verify_interior_measured(spec, measured)
    assert not result["passed"]
    assert any("sofa_base" in m for m in result["mismatches"])


def test_glb_check_on_showcase_glb():
    spec = _showcase_interior()
    result = check_glb(SHOWCASE / "room.glb", spec.resolved_palette)
    assert result["meshes"] == 52
    assert result["passed"], result["palette_hexes_missing"]


# -- plan-interior ------------------------------------------------------------

def test_plan_interior_defaults_to_showcase_room_and_terracotta():
    spec = plan_interior_from_prompt("a colourful living room with a sofa")
    assert spec.room.length == 5000.0
    assert spec.room.width == 4000.0
    assert spec.palette_style == "warm-terracotta"
    assert len(spec.furniture_bodies()) == 47
    assert any("ASSUMPTION" in a for a in spec.assumptions)


def test_plan_interior_picks_style_word_from_prompt():
    spec = plan_interior_from_prompt("a forest style living room, 5 by 4 m, 2.7 m high, walls 200 mm thick, slab 150 mm thick")
    assert spec.palette_style == "forest"
    assert spec.room.length == 5000.0


def test_plan_interior_picks_mood_word_from_prompt():
    spec = plan_interior_from_prompt("a calm living room")
    assert spec.palette_style == "forest"


def test_plan_interior_unknown_style_raises():
    with pytest.raises(ValueError, match="Unknown palette style"):
        plan_interior_from_prompt("a living room", style="neon-pink")


def test_plan_interior_flags_unrepresentable_features():
    spec = plan_interior_from_prompt("a living room with textured wallpaper and curtains")
    assert "textures" in spec.unsupported
    assert "curtains / soft furnishings" in spec.unsupported
    assert len(spec.furniture_bodies()) == 47


def test_bigger_room_moves_east_pieces():
    room = RoomSpec(
        name="big", length=6000.0, width=5000.0, wall_thickness=200.0,
        wall_height=2700.0, slab_thickness=150.0,
        openings=[RoomOpening(wall="south", kind="door", width=1000.0, height=2200.0, offset=-1300.0)],
    )
    spec = InteriorSpec.default(room=room, style="coastal")
    bodies = spec.furniture_bodies()
    # Bookshelf and tree anchor to the east wall; sofa stays west.
    assert bodies["shelf_side_left"].bbox_min[0] == 200 + 6000 - 1200
    assert bodies["tree_pot"].base[0] == 200 + 6000 - 450
    assert bodies["sofa_base"].bbox_min[0] == 450
    assert spec.expected_total_volume_mm3() is not None
