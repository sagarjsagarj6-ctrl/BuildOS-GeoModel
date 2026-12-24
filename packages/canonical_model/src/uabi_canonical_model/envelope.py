from enum import StrEnum
from typing import Any, Literal
from uuid import UUID

from pydantic import Field, model_validator
from uabi_contracts.jobs import ContractModel


class GeometryUnit(StrEnum):
    px = "px"
    mm = "mm"
    cm = "cm"
    m = "m"
    inch = "inch"
    foot = "foot"
    unknown = "unknown"


class ReviewStatus(StrEnum):
    detected = "detected"
    needs_review = "needs_review"
    suggested = "suggested"
    accepted = "accepted"
    rejected = "rejected"
    manually_corrected = "manually_corrected"
    verified = "verified"


class ElementKind(StrEnum):
    wall = "wall"
    door = "door"
    window = "window"
    opening_unknown = "opening_unknown"
    room = "room"
    stair = "stair"
    column = "column"
    dimension = "dimension"


class CoordinateSystem(ContractModel):
    frame: str = Field(min_length=1)
    units: GeometryUnit
    calibrated: bool

    @model_validator(mode="after")
    def calibrated_units_must_be_known(self) -> "CoordinateSystem":
        if self.calibrated and self.units is GeometryUnit.unknown:
            raise ValueError("A calibrated coordinate system requires known units.")
        return self


class CanonicalElement(ContractModel):
    element_id: UUID
    kind: ElementKind
    geometry: dict[str, Any]
    source_refs: list[UUID] = Field(min_length=1)
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    provenance: str = Field(min_length=1)
    review_status: ReviewStatus


class CanonicalEnvelope(ContractModel):
    schema_version: Literal["1.0"] = "1.0"
    blueprint_id: UUID
    revision_id: UUID
    source_digest: str = Field(pattern=r"^[a-f0-9]{64}$")
    coordinate_system: CoordinateSystem
    elements: list[CanonicalElement] = Field(default_factory=list)
