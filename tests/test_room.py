"""RoomSpec: validation, analytic volumes, builder shape, planner routing.

Expected volumes are the hand-computed values from
docs/ROOM_TEST_2026-11-28.md (canonical room) and the same arithmetic
for a second, different room.
"""
import pytest

from solidcraft_text_to_cad.planner import (
    detect_unsupported,
    is_room_prompt,
    plan_from_prompt,
    plan_room_from_prompt,
)
from solidcraft_text_to_cad.room import RoomOpening, RoomSpec, room_to_commands
from solidcraft_text_to_cad.verify import (
    verify_room_spec_only,
    verify_room_with_measurements,
)

ROOM_PROMPT = (
    "a room 4000 by 3000 mm, 2700 mm high, walls 150 mm thick, "
    "slab 150 mm thick, door 900 wide by 2100 high in the south wall, "
    "window 1200 wide by 1200 high with a 900 mm sill in the north wall"
)


def _canonical_room() -> RoomSpec:
    return RoomSpec(
        name="room",
        length=4000.0,
        width=3000.0,
        wall_thickness=150.0,
        wall_height=2700.0,
        slab_thickness=150.0,
        openings=[
            RoomOpening(wall="south", kind="door", width=900.0, height=2100.0, sill=0.0),
            RoomOpening(wall="north", kind="window", width=1200.0, height=1200.0, sill=900.0),
        ],
    )


def test_canonical_room_volumes_match_room_test():
    room = _canonical_room()
    vols = room.expected_body_volumes()
    assert vols == {
        "floor_slab": 2_128_500_000.0,
        "wall_south": 1_458_000_000.0,
        "wall_north": 1_525_500_000.0,
        "wall_east": 1_215_000_000.0,
        "wall_west": 1_215_000_000.0,
    }
    assert room.expected_total_volume_mm3() == 7_542_000_000.0
    assert room.expected_bbox() == {
        "min": [0.0, 0.0, 0.0],
        "max": [4300.0, 3300.0, 2850.0],
    }


def test_second_room_volumes_are_not_hard_coded():
    room = RoomSpec(
        name="room2",
        length=5000.0,
        width=4000.0,
        wall_thickness=240.0,
        wall_height=3000.0,
        slab_thickness=200.0,
        openings=[
            RoomOpening(wall="south", kind="door", width=1000.0, height=2200.0, sill=0.0),
            RoomOpening(wall="north", kind="window", width=1500.0, height=1400.0, sill=800.0),
            RoomOpening(wall="east", kind="window", width=1500.0, height=1400.0, sill=800.0),
        ],
    )
    vols = room.expected_body_volumes()
    assert vols == {
        "floor_slab": 4_910_080_000.0,
        "wall_south": 3_417_600_000.0,
        "wall_north": 3_441_600_000.0,
        "wall_east": 2_376_000_000.0,
        "wall_west": 2_880_000_000.0,
    }
    assert room.expected_total_volume_mm3() == 17_025_280_000.0
    assert room.expected_bbox()["max"] == [5480.0, 4480.0, 3200.0]


def test_opening_too_wide_rejected():
    with pytest.raises(ValueError, match="outside the wall span"):
        RoomSpec(
            length=4000.0, width=3000.0, wall_thickness=150.0,
            wall_height=2700.0, slab_thickness=150.0,
            openings=[RoomOpening(wall="east", kind="window", width=4000.0, height=1200.0, sill=900.0)],
        )


def test_opening_above_wall_top_rejected():
    with pytest.raises(ValueError, match="exceeds wall height"):
        RoomSpec(
            length=4000.0, width=3000.0, wall_thickness=150.0,
            wall_height=2700.0, slab_thickness=150.0,
            openings=[RoomOpening(wall="north", kind="window", width=1200.0, height=1200.0, sill=2000.0)],
        )


def test_door_sill_must_be_zero():
    with pytest.raises(ValueError, match="door sill must be 0"):
        RoomOpening(wall="south", kind="door", width=900.0, height=2100.0, sill=100.0)


def test_overlapping_openings_on_same_wall_rejected():
    with pytest.raises(ValueError, match="overlap"):
        RoomSpec(
            length=4000.0, width=3000.0, wall_thickness=150.0,
            wall_height=2700.0, slab_thickness=150.0,
            openings=[
                RoomOpening(wall="south", kind="window", width=1200.0, height=1200.0, sill=900.0, offset=-500.0),
                RoomOpening(wall="south", kind="window", width=1200.0, height=1200.0, sill=900.0, offset=0.0),
            ],
        )


def test_wall_thickness_leaving_no_clear_space_rejected():
    with pytest.raises(ValueError, match="leaves no clear"):
        RoomSpec(
            length=4000.0, width=3000.0, wall_thickness=2000.0,
            wall_height=2700.0, slab_thickness=150.0,
        )


def test_room_builder_command_shape():
    cmds = room_to_commands(_canonical_room())
    # 5 bodies x 3 steps + 2 openings x 3 steps = 21 steps.
    assert len(cmds) == 21
    for c in cmds:
        assert set(c) == {"command", "params"}, c
        assert "arguments" not in c
    rect = [c for c in cmds if c["command"] == "sketch.rectangle.two_point"][0]
    assert rect["params"]["p0"] == [0, 0]
    assert rect["params"]["p1"] == [4300, 3300]
    cuts = [c for c in cmds if c["command"] == "solid.extrude" and c["params"].get("operation") == "cut"]
    assert len(cuts) == 2
    assert all(c["params"]["direction"] == "positive" for c in cuts)
    # Door cutter overshoots the south wall in Y (-100..250).
    door_rect = [c for c in cmds if c["command"] == "sketch.rectangle.two_point"
                 and c["params"]["p0"][1] == -100.0][0]
    assert door_rect["params"]["p1"] == [2600.0, 250.0]
    # Window cutter overshoots the north wall in Y (3050..3400).
    win_rect = [c for c in cmds if c["command"] == "sketch.rectangle.two_point"
                and c["params"]["p0"][1] == 3050.0][0]
    assert win_rect["params"]["p1"] == [2750.0, 3400.0]
    assert cuts[0]["params"]["body_name"] == "wall_south"
    assert cuts[1]["params"]["body_name"] == "wall_north"


def test_room_builder_refuses_incomplete_spec():
    room = RoomSpec(length=4000.0, width=3000.0)
    with pytest.raises(ValueError, match="incomplete"):
        room_to_commands(room)


def test_planner_routes_room_prompt_to_roomspec():
    spec = plan_from_prompt(ROOM_PROMPT, name="room")
    assert isinstance(spec, RoomSpec)
    assert spec.length == 4000.0
    assert spec.width == 3000.0
    assert spec.wall_height == 2700.0
    assert spec.wall_thickness == 150.0
    assert spec.slab_thickness == 150.0
    assert spec.missing == []
    assert len(spec.openings) == 2
    door, window = spec.openings
    assert (door.kind, door.wall, door.width, door.height, door.sill) == ("door", "south", 900.0, 2100.0, 0.0)
    assert (window.kind, window.wall, window.width, window.height, window.sill) == ("window", "north", 1200.0, 1200.0, 900.0)
    assert spec.expected_total_volume_mm3() == 7_542_000_000.0


def test_planner_room_prompt_missing_slab_is_listed_not_invented():
    spec = plan_room_from_prompt(
        "a room 4000 by 3000 mm, 2700 mm high, walls 150 mm thick, "
        "door 900 wide by 2100 high in the south wall"
    )
    assert isinstance(spec, RoomSpec)
    assert spec.slab_thickness is None
    assert "slab_thickness" in spec.missing
    assert spec.expected_total_volume_mm3() is None


def test_planner_flags_stairs_instead_of_dropping_them():
    spec = plan_from_prompt(ROOM_PROMPT + ", with stairs to a roof terrace", name="room")
    assert isinstance(spec, RoomSpec)
    assert "stairs" in spec.unsupported
    assert "roof" in spec.unsupported
    # The room itself is still planned; the extras are flagged, not built.
    assert spec.expected_total_volume_mm3() == 7_542_000_000.0


def test_planner_flags_unrepresentable_part_features():
    spec = plan_from_prompt("a gear with 40 teeth, 6 mm thick", name="gear")
    assert spec.unsupported == ["gears"]
    spec2 = plan_from_prompt("a bracket with a threaded hole", name="bracket")
    assert "threads" in spec2.unsupported


def test_bracket_prompt_still_a_part_with_no_unsupported():
    spec = plan_from_prompt("40 by 20 mm mounting bracket, 6 mm thick, with an 8 mm hole")
    assert spec.kind == "part"
    assert spec.unsupported == []
    assert spec.missing == []


def test_is_room_prompt():
    assert is_room_prompt("a room 4000 by 3000 mm")
    assert is_room_prompt("walls 150 mm thick with a door and window")
    assert not is_room_prompt("40 by 20 mm mounting bracket, 6 mm thick")
    assert not is_room_prompt("a plate with an 8 mm hole")


def test_detect_unsupported():
    assert detect_unsupported("room with a roof and stairs", room=True) == ["roof", "stairs"]
    assert detect_unsupported("a bracket", room=False) == []


def test_room_verify_passes_on_exact_measurements():
    room = _canonical_room()
    measured = {
        name: {
            "volume_mm3": body["volume_mm3"],
            "bbox_min": body["bbox_min"],
            "bbox_max": body["bbox_max"],
            "closed": True,
        }
        for name, body in room.expected_bodies().items()
    }
    report = verify_room_with_measurements(room, measured)
    assert report.passed, report.to_dict()
    assert report.exit_code == 0


def test_room_verify_fails_on_wrong_volume():
    room = _canonical_room()
    measured = {
        name: {
            "volume_mm3": body["volume_mm3"],
            "bbox_min": body["bbox_min"],
            "bbox_max": body["bbox_max"],
            "closed": True,
        }
        for name, body in room.expected_bodies().items()
    }
    measured["wall_south"]["volume_mm3"] = 1_000_000_000.0
    report = verify_room_with_measurements(room, measured)
    assert not report.passed
    assert report.exit_code == 1


def test_room_verify_spec_only():
    report = verify_room_spec_only(_canonical_room())
    assert report.passed
    incomplete = RoomSpec(length=4000.0)
    report2 = verify_room_spec_only(incomplete)
    assert report2.exit_code == 3
