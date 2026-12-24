from datetime import UTC, datetime
from enum import StrEnum
from typing import Literal
from uuid import UUID, uuid4

from pydantic import Field, model_validator

from uabi_contracts.jobs import ContractModel


def _orientation(first: "Point", second: "Point", third: "Point") -> float:
    return (second.x - first.x) * (third.y - first.y) - (second.y - first.y) * (third.x - first.x)


def _on_segment(first: "Point", middle: "Point", last: "Point") -> bool:
    return min(first.x, last.x) <= middle.x <= max(first.x, last.x) and min(
        first.y, last.y
    ) <= middle.y <= max(first.y, last.y)


def _segments_intersect(first: "Point", second: "Point", third: "Point", fourth: "Point") -> bool:
    first_orientation = _orientation(first, second, third)
    second_orientation = _orientation(first, second, fourth)
    third_orientation = _orientation(third, fourth, first)
    fourth_orientation = _orientation(third, fourth, second)
    if first_orientation * second_orientation < 0 and third_orientation * fourth_orientation < 0:
        return True
    return (
        (first_orientation == 0 and _on_segment(first, third, second))
        or (second_orientation == 0 and _on_segment(first, fourth, second))
        or (third_orientation == 0 and _on_segment(third, first, fourth))
        or (fourth_orientation == 0 and _on_segment(third, second, fourth))
    )


class AnnotationStatus(StrEnum):
    draft = "draft"
    in_review = "in_review"
    adjudicated = "adjudicated"
    disputed = "disputed"


class AnnotationKind(StrEnum):
    wall_segment = "wall_segment"
    opening = "opening"
    space = "space"
    column = "column"
    stair = "stair"
    line = "line"
    endpoint = "endpoint"
    corner = "corner"
    intersection = "intersection"
    dimension = "dimension"
    text = "text"
    quality = "quality"


class AnnotationLabel(StrEnum):
    wall = "wall"
    uncertain_extent = "uncertain_extent"
    door = "door"
    window = "window"
    other_opening = "other_opening"
    room = "room"
    column = "column"
    stair = "stair"
    line = "line"
    endpoint = "endpoint"
    corner = "corner"
    intersection = "intersection"
    dimension = "dimension"
    text = "text"
    broken = "broken"
    overlapping = "overlapping"
    skewed = "skewed"
    faded = "faded"
    unknown = "unknown"
    ambiguous = "ambiguous"
    occluded = "occluded"
    not_applicable = "not_applicable"


class Point(ContractModel):
    x: float = Field(ge=0)
    y: float = Field(ge=0)


class AnnotationGeometry(ContractModel):
    kind: Literal["point", "polyline", "polygon"]
    points: list[Point] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_point_count(self) -> "AnnotationGeometry":
        minimum = {"point": 1, "polyline": 2, "polygon": 3}[self.kind]
        if len(self.points) < minimum or (self.kind == "point" and len(self.points) != 1):
            raise ValueError(f"{self.kind} geometry requires {minimum} point(s)")
        if self.kind == "polygon":
            if len(set(self.points)) != len(self.points):
                raise ValueError("polygon geometry must not repeat vertices")
            area = sum(
                point.x * self.points[(index + 1) % len(self.points)].y
                - self.points[(index + 1) % len(self.points)].x * point.y
                for index, point in enumerate(self.points)
            )
            for index in range(len(self.points)):
                first = self.points[index]
                second = self.points[(index + 1) % len(self.points)]
                for other_index in range(index + 1, len(self.points)):
                    if other_index in {index, (index + 1) % len(self.points)}:
                        continue
                    if (other_index + 1) % len(self.points) in {
                        index,
                        (index + 1) % len(self.points),
                    }:
                        continue
                    third = self.points[other_index]
                    fourth = self.points[(other_index + 1) % len(self.points)]
                    if _segments_intersect(first, second, third, fourth):
                        raise ValueError("polygon geometry must not self-intersect")
            if area == 0:
                raise ValueError("polygon geometry must enclose a non-zero area")
        return self


class SourceReference(ContractModel):
    source_id: str = Field(min_length=1, max_length=200)
    source_digest: str = Field(pattern=r"^[a-f0-9]{64}$")
    page_index: int = Field(ge=0)
    coordinate_frame: Literal["source_pixel_top_left", "pdf_page_point_top_left"]
    region: AnnotationGeometry


class DimensionInterpretation(ContractModel):
    value: float = Field(gt=0)
    unit: Literal["mm", "cm", "m", "in", "ft", "unknown"]
    source: Literal["ocr", "annotator", "user", "inferred"]
    verification_status: Literal["unverified", "verified", "rejected"] = "unverified"


class AnnotationElement(ContractModel):
    element_id: str = Field(min_length=1, max_length=100)
    kind: AnnotationKind
    label: AnnotationLabel
    geometry: AnnotationGeometry
    source_refs: list[SourceReference] = Field(min_length=1)
    confidence: float | None = Field(default=None, ge=0, le=1)
    ambiguity_note: str | None = Field(default=None, max_length=2000)
    raw_text: str | None = Field(default=None, max_length=4000)
    dimension_interpretation: DimensionInterpretation | None = None

    @model_validator(mode="after")
    def validate_label_for_kind(self) -> "AnnotationElement":
        common = {
            AnnotationLabel.unknown,
            AnnotationLabel.ambiguous,
            AnnotationLabel.occluded,
            AnnotationLabel.not_applicable,
        }
        allowed = {
            AnnotationKind.wall_segment: {AnnotationLabel.wall, AnnotationLabel.uncertain_extent},
            AnnotationKind.opening: {
                AnnotationLabel.door,
                AnnotationLabel.window,
                AnnotationLabel.other_opening,
            },
            AnnotationKind.space: {AnnotationLabel.room},
            AnnotationKind.column: {AnnotationLabel.column},
            AnnotationKind.stair: {AnnotationLabel.stair},
            AnnotationKind.line: {AnnotationLabel.line},
            AnnotationKind.endpoint: {AnnotationLabel.endpoint},
            AnnotationKind.corner: {AnnotationLabel.corner},
            AnnotationKind.intersection: {AnnotationLabel.intersection},
            AnnotationKind.dimension: {AnnotationLabel.dimension},
            AnnotationKind.text: {AnnotationLabel.text},
            AnnotationKind.quality: {
                AnnotationLabel.broken,
                AnnotationLabel.overlapping,
                AnnotationLabel.skewed,
                AnnotationLabel.faded,
            },
        }
        if self.label not in allowed[self.kind] | common:
            raise ValueError(f"label {self.label.value!r} is not valid for {self.kind.value!r}")
        if self.label is AnnotationLabel.ambiguous and not self.ambiguity_note:
            raise ValueError("ambiguous annotations require an ambiguity_note")
        if self.label in {AnnotationLabel.text, AnnotationLabel.dimension} and not self.raw_text:
            raise ValueError("text and dimension annotations require raw_text")
        if self.dimension_interpretation is not None and self.kind is not AnnotationKind.dimension:
            raise ValueError("dimension_interpretation is only valid for dimension annotations")
        return self


class AnnotationRelation(ContractModel):
    relation_id: str = Field(min_length=1, max_length=100)
    source_element_id: str = Field(min_length=1, max_length=100)
    target_element_id: str = Field(min_length=1, max_length=100)
    kind: Literal["connectivity", "adjacency", "containment", "access"]
    source_refs: list[SourceReference] = Field(min_length=1)
    confidence: float | None = Field(default=None, ge=0, le=1)


class Annotation(ContractModel):
    annotation_id: UUID = Field(default_factory=uuid4)
    dataset_id: str = Field(pattern=r"^[a-z0-9][a-z0-9._-]{0,99}$")
    dataset_version: str = Field(pattern=r"^\d+\.\d+\.\d+$")
    source_id: str = Field(min_length=1, max_length=200)
    source_digest: str = Field(pattern=r"^[a-f0-9]{64}$")
    taxonomy_version: Literal["0.1.0"] = "0.1.0"
    revision: int = Field(default=1, ge=1)
    status: AnnotationStatus = AnnotationStatus.draft
    annotator_id: str = Field(min_length=1, max_length=200)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    elements: list[AnnotationElement] = Field(min_length=1)
    relationships: list[AnnotationRelation] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_references(self) -> "Annotation":
        element_ids = [element.element_id for element in self.elements]
        if len(element_ids) != len(set(element_ids)):
            raise ValueError("element_id values must be unique within an annotation")
        relation_ids = [relation.relation_id for relation in self.relationships]
        if len(relation_ids) != len(set(relation_ids)):
            raise ValueError("relation_id values must be unique within an annotation")
        known_ids = set(element_ids)
        for relation in self.relationships:
            if (
                relation.source_element_id not in known_ids
                or relation.target_element_id not in known_ids
            ):
                raise ValueError("relationship references must identify annotated elements")
            if relation.source_element_id == relation.target_element_id:
                raise ValueError("relationship cannot refer to the same element twice")
        return self


class AnnotationReviewDecision(StrEnum):
    accept = "accept"
    request_changes = "request_changes"
    dispute = "dispute"


class AnnotationReviewEvent(ContractModel):
    event_id: UUID = Field(default_factory=uuid4)
    annotation_id: UUID
    revision: int = Field(ge=1)
    actor_id: str = Field(min_length=1, max_length=200)
    action: Literal["created", "revised", "submitted", "accept", "request_changes", "dispute"]
    rationale: str | None = Field(default=None, max_length=4000)
    occurred_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
