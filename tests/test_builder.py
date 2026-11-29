"""Builder command shapes, verified live against SolidCraft 0.51.2."""
from solidcraft_text_to_cad.builder import spec_to_commands
from solidcraft_text_to_cad.planner import plan_from_prompt


def _bracket():
    return plan_from_prompt("40 by 20 mm mounting bracket, 6 mm thick, with an 8 mm hole")


def test_batch_steps_use_params_key():
    cmds = spec_to_commands(_bracket())
    assert cmds, "no commands generated"
    for c in cmds:
        assert set(c) == {"command", "params"}, c
        assert "arguments" not in c


def test_rectangle_uses_p0_p1():
    cmds = spec_to_commands(_bracket())
    rect = [c for c in cmds if c["command"] == "sketch.rectangle.two_point"][0]
    assert rect["params"]["p0"] == [0.0, 0.0]
    assert rect["params"]["p1"] == [40.0, 20.0]


def test_hole_circle_uses_center_and_negative_cut():
    cmds = spec_to_commands(_bracket())
    circle = [c for c in cmds if c["command"] == "sketch.circle.center"][0]
    assert circle["params"]["center"] == [20.0, 10.0]
    assert circle["params"]["radius"] == 4.0
    cut = [c for c in cmds if c["command"] == "solid.extrude" and c["params"].get("operation") == "cut"][0]
    assert cut["params"]["direction"] == "negative"
    assert cut["params"]["distance"] == 6.0


def test_fillet_needs_edge_points():
    spec = _bracket()
    spec.features.append(
        type(spec.features[0])(
            kind="fillet", name="f1",
            dimensions={"radius": 1.0}, expressions={}, body="main", extra={},
        )
    )
    cmds = spec_to_commands(spec)
    fillet = [c for c in cmds if c["command"] == "solid.fillet"][0]
    assert fillet["params"]["edges"], "fillet must name edges"
    assert fillet["params"]["radius"] == 1.0
