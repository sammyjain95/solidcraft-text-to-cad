import math

from solidcraft_text_to_cad.spec import DesignSpec, Feature
from solidcraft_text_to_cad.verify import (
    EXIT_FAIL,
    EXIT_NOT_CHECKED,
    EXIT_PASS,
    check_measured,
    gated_export,
    verify_spec_only,
    verify_with_measurements,
)
import pytest


def _spec():
    return DesignSpec(
        name="bracket",
        dimensions={"length": 40.0, "width": 20.0, "thickness": 6.0},
        holes=[{"diameter": 8.0, "index": 0, "through": True}],
        features=[Feature(kind="box", name="base_plate", dimensions={"length": 40.0, "width": 20.0, "thickness": 6.0})],
    )


def test_dfm_passes_for_bracket():
    report = verify_spec_only(_spec())
    assert report.passed
    assert report.exit_code == EXIT_PASS


def test_dfm_fails_thin_wall():
    spec = DesignSpec(
        name="x",
        dimensions={"length": 20.0, "width": 9.0, "thickness": 6.0},
        holes=[{"diameter": 8.0, "index": 0, "through": True}],
        features=[Feature(kind="box", name="base_plate", dimensions={"length": 20.0, "width": 9.0, "thickness": 6.0})],
    )
    report = verify_spec_only(spec)
    assert not report.passed
    assert report.exit_code == EXIT_FAIL


def test_measured_volume_pass_and_fail():
    spec = _spec()
    vol = spec.expected_volume_mm3()
    assert check_measured(spec, {"volume": vol, "bbox": (40.0, 20.0, 6.0)})[0].status == "PASS"
    assert check_measured(spec, {"volume": vol * 2, "bbox": (40.0, 20.0, 6.0)})[0].status == "FAIL"


def test_not_checked_when_no_measurement():
    spec = _spec()
    report = verify_with_measurements(spec, {})
    assert report.exit_code == EXIT_NOT_CHECKED


def test_gated_export_refuses_on_fail():
    spec = DesignSpec(
        name="x",
        dimensions={"length": 20.0, "width": 9.0, "thickness": 6.0},
        holes=[{"diameter": 8.0, "index": 0, "through": True}],
        features=[Feature(kind="box", name="base_plate", dimensions={"length": 20.0, "width": 9.0, "thickness": 6.0})],
    )
    with pytest.raises(ValueError, match="Export refused"):
        gated_export(verify_spec_only(spec))
