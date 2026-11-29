import math

import pytest

from solidcraft_text_to_cad.spec import DesignSpec, Feature


def _bracket():
    return DesignSpec(
        name="bracket",
        dimensions={"length": 40.0, "width": 20.0, "thickness": 6.0},
        holes=[{"diameter": 8.0, "index": 0, "through": True}],
        features=[Feature(kind="box", name="base_plate", dimensions={"length": 40.0, "width": 20.0, "thickness": 6.0})],
    )


def test_valid_spec_and_volume():
    spec = _bracket()
    expected = 40 * 20 * 6 - math.pi * 4**2 * 6
    assert spec.expected_volume_mm3() == pytest.approx(expected)
    assert spec.expected_bbox() == (40.0, 20.0, 6.0)


def test_negative_dimension_rejected():
    with pytest.raises(ValueError):
        DesignSpec(name="x", dimensions={"length": -5.0})


def test_hole_bigger_than_part_rejected():
    with pytest.raises(ValueError):
        DesignSpec(
            name="x",
            dimensions={"length": 10.0, "width": 10.0, "thickness": 2.0},
            holes=[{"diameter": 20.0, "index": 0, "through": True}],
        )


def test_thickness_floor_rejected():
    with pytest.raises(ValueError):
        DesignSpec(name="x", dimensions={"thickness": 0.1})
