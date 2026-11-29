from solidcraft_text_to_cad.planner import (
    apply_assumption,
    extract_dimensions,
    extract_holes,
    plan_from_prompt,
)


def test_bracket_prompt_end_to_end():
    spec = plan_from_prompt(
        "40 by 20 mm mounting bracket, 6 mm thick, with an 8 mm hole",
        name="mounting-bracket",
    )
    assert spec.dimensions == {"length": 40.0, "width": 20.0, "thickness": 6.0}
    assert spec.holes == [{"diameter": 8.0, "index": 0, "through": True}]
    assert spec.missing == []
    assert spec.main_box() is not None


def test_cm_converted_to_mm():
    dims = extract_dimensions("4 cm by 2 cm plate, 6 mm thick")
    assert dims == {"length": 40.0, "width": 20.0, "thickness": 6.0}


def test_missing_dimensions_listed_not_invented():
    spec = plan_from_prompt("a bracket with an 8 mm hole")
    assert spec.dimensions == {}
    assert set(spec.missing) == {"length", "width", "thickness"}
    assert spec.assumptions == []


def test_apply_assumption_is_explicit():
    spec = plan_from_prompt("a bracket")
    spec2 = apply_assumption(spec, "thickness", 6.0, "common plate thickness, user to confirm")
    assert spec2.dimensions["thickness"] == 6.0
    assert "thickness" not in spec2.missing
    assert any("ASSUMPTION" in a for a in spec2.assumptions)


def test_two_holes_counted():
    holes = extract_holes("plate with 2 holes of 5 mm diameter")
    assert len(holes) == 2
    assert all(h["diameter"] == 5.0 for h in holes)
