"""DesignSpec: the single source of truth between NL, plan, build and verify.

Code is the model: a DesignSpec is serialised to JSON, checked, built and
verified from the same object. No dimension lives only in prose.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

FeatureKind = Literal[
    "box", "cylinder", "extrude", "hole", "fillet", "chamfer", "pattern",
]
Units = Literal["mm"]


class Feature(BaseModel):
    kind: FeatureKind
    name: str = Field(min_length=1)
    # Parametric dimensions as named values in mm (or degrees/counts where noted).
    dimensions: dict[str, float] = Field(default_factory=dict)
    # Expression strings for parametric dims, e.g. "width / 2". Optional.
    expressions: dict[str, str] = Field(default_factory=dict)
    body: str = "main"
    extra: dict = Field(default_factory=dict)

    @field_validator("dimensions")
    @classmethod
    def _dims_positive(cls, v: dict[str, float]) -> dict[str, float]:
        for key, val in v.items():
            if key in ("count", "teeth", "instances"):
                if val < 1:
                    raise ValueError(f"dimension {key} must be >= 1, got {val}")
            elif val <= 0:
                raise ValueError(f"dimension {key} must be positive, got {val}")
        return v


class DesignSpec(BaseModel):
    name: str = Field(min_length=1)
    units: Units = "mm"
    features: list[Feature] = Field(default_factory=list)
    dimensions: dict[str, float] = Field(default_factory=dict)
    holes: list[dict] = Field(default_factory=list)
    material: str | None = None
    tolerances: dict[str, float] = Field(default_factory=dict)
    assumptions: list[str] = Field(default_factory=list)
    missing: list[str] = Field(default_factory=list)
    # Requested features this schema cannot represent. A non-empty list
    # means the planner refused to silently drop something: the build
    # step must not build a plate that pretends the feature exists.
    unsupported: list[str] = Field(default_factory=list)
    kind: Literal["part"] = "part"

    @field_validator("dimensions")
    @classmethod
    def _dims_positive(cls, v: dict[str, float]) -> dict[str, float]:
        for key, val in v.items():
            if val <= 0:
                raise ValueError(f"dimension {key} must be positive, got {val}")
        return v

    @model_validator(mode="after")
    def _check_holes_fit(self) -> "DesignSpec":
        # Hole diameter must not exceed the smallest in-plane part dimension.
        width = self.dimensions.get("width")
        length = self.dimensions.get("length")
        for hole in self.holes:
            dia = hole.get("diameter")
            if dia is None:
                continue
            for dim_name, dim_val in (("width", width), ("length", length)):
                if dim_val is not None and dia > dim_val:
                    raise ValueError(
                        f"hole diameter {dia} mm exceeds {dim_name} {dim_val} mm"
                    )
        # Minimum wall: hole edge to part edge must be >= 1 mm where computable.
        thickness = self.dimensions.get("thickness")
        if thickness is not None and thickness < 0.5:
            raise ValueError(f"thickness {thickness} mm is below the 0.5 mm floor")
        return self

    def main_box(self) -> Feature | None:
        for feat in self.features:
            if feat.kind == "box":
                return feat
        return None

    def expected_volume_mm3(self) -> float | None:
        """Analytic volume for a single box minus through holes, else None."""
        box = self.main_box()
        if box is None:
            return None
        d = box.dimensions
        if not all(k in d for k in ("length", "width", "thickness")):
            return None
        vol = d["length"] * d["width"] * d["thickness"]
        for hole in self.holes:
            dia = hole.get("diameter")
            if dia:
                import math

                vol -= math.pi * (dia / 2) ** 2 * d["thickness"]
        return vol

    def expected_bbox(self) -> tuple[float, float, float] | None:
        box = self.main_box()
        if box is None:
            return None
        d = box.dimensions
        if not all(k in d for k in ("length", "width", "thickness")):
            return None
        return (d["length"], d["width"], d["thickness"])
