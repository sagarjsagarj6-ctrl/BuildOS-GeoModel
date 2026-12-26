"""Versioned, provenance-rich perception observations (never approved geometry)."""

from datetime import UTC, datetime
from typing import Literal
from uuid import UUID, uuid4

from pydantic import ConfigDict, Field, model_validator

from uabi_contracts.jobs import ContractModel


class PerceptionPoint(ContractModel):
    x: float
    y: float


class PerceptionGeometry(ContractModel):
    kind: Literal["polygon", "polyline", "box"]
    points: list[PerceptionPoint] = Field(min_length=2)
    coordinate_frame: Literal["source_pixel_top_left"] = "source_pixel_top_left"


class Uncertainty(ContractModel):
    score: float | None = Field(default=None, ge=0, le=1)
    reasons: list[str] = Field(default_factory=list)


class OCRObservation(ContractModel):
    observation_id: UUID = Field(default_factory=uuid4)
    raw_text: str = Field(min_length=1, max_length=4000)
    geometry: PerceptionGeometry
    source_id: str = Field(min_length=1, max_length=200)
    source_digest: str = Field(pattern=r"^[a-f0-9]{64}$")
    source_page_index: int = Field(ge=0)
    confidence: float | None = Field(default=None, ge=0, le=1)
    engine_name: str
    engine_version: str
    engine_version_verified: bool
    engine_binary_digest: str = Field(pattern=r"^[a-f0-9]{64}$")
    language: str
    language_data_version: str
    language_data_version_verified: bool
    language_data_digest: str = Field(pattern=r"^[a-f0-9]{64}$")
    engine_license: str
    language_data_license: str
    license_verified: bool
    preprocessing_version: str
    block_id: int | None = Field(default=None, ge=0)
    paragraph_id: int | None = Field(default=None, ge=0)
    line_id: int | None = Field(default=None, ge=0)
    word_index: int | None = Field(default=None, ge=0)


class OCRRuntimeMetadata(ContractModel):
    executable_path: str
    engine_version: str
    engine_version_verified: bool
    engine_binary_digest: str = Field(pattern=r"^[a-f0-9]{64}$")
    tessdata_path: str
    language: str
    language_data_version: str
    language_data_version_verified: bool
    language_data_digest: str = Field(pattern=r"^[a-f0-9]{64}$")
    engine_license: str
    language_data_license: str
    engine_license_verified: bool
    language_data_license_verified: bool


class OCRTextGroup(ContractModel):
    group_id: UUID = Field(default_factory=uuid4)
    group_kind: Literal["line", "region"]
    raw_text: str = Field(min_length=1, max_length=4000)
    observation_ids: list[UUID] = Field(min_length=1)
    child_group_ids: list[UUID] = Field(default_factory=list)
    geometry: PerceptionGeometry
    source_id: str = Field(min_length=1, max_length=200)
    source_digest: str = Field(pattern=r"^[a-f0-9]{64}$")
    source_page_index: int = Field(ge=0)
    confidence: float | None = Field(default=None, ge=0, le=1)
    engine_name: str
    engine_version: str
    language_data_digest: str = Field(pattern=r"^[a-f0-9]{64}$")
    preprocessing_version: str


class TextInterpretation(ContractModel):
    text_group_id: UUID
    interpretation_kind: Literal["room_name", "dimension", "measurement", "annotation", "unknown"]
    parsed_value: str
    unit: Literal["mm", "cm", "m", "in", "ft", "unknown"] | None = None
    verification_status: Literal["unverified", "verified", "rejected"] = "unverified"
    confidence: float | None = Field(default=None, ge=0, le=1)


class PerceptionElement(ContractModel):
    model_config = ConfigDict(extra="forbid", frozen=True, protected_namespaces=())
    element_id: UUID = Field(default_factory=uuid4)
    element_type: Literal["segmentation", "ocr", "detection", "unknown"]
    predicted_class: str = Field(min_length=1, max_length=100)
    geometry: PerceptionGeometry | None = None
    raw_text: str | None = Field(default=None, max_length=4000)
    source_id: str = Field(min_length=1, max_length=200)
    source_digest: str = Field(pattern=r"^[a-f0-9]{64}$")
    source_page_index: int = Field(ge=0)
    confidence: float | None = Field(default=None, ge=0, le=1)
    uncertainty: Uncertainty = Field(default_factory=Uncertainty)
    model_name: str
    model_version: str
    checkpoint_digest: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")
    preprocessing_version: str
    review_required: bool = True

    @model_validator(mode="after")
    def text_requires_observation(self) -> "PerceptionElement":
        if self.element_type == "ocr" and self.raw_text is None:
            raise ValueError("OCR elements must preserve the extracted raw text")
        return self


class PerceptionResult(ContractModel):
    model_config = ConfigDict(extra="forbid", frozen=True, protected_namespaces=())
    schema_version: Literal["1.0"] = "1.0"
    source_id: str = Field(min_length=1, max_length=200)
    source_digest: str = Field(pattern=r"^[a-f0-9]{64}$")
    source_page_index: int = Field(ge=0)
    source_width: int = Field(gt=0)
    source_height: int = Field(gt=0)
    preprocessing_version: str
    model_name: str
    model_version: str
    checkpoint_digest: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")
    inference_timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    elements: list[PerceptionElement] = Field(default_factory=list)
    ocr_observations: list[OCRObservation] = Field(default_factory=list)
    ocr_runtime: OCRRuntimeMetadata | None = None
    text_groups: list[OCRTextGroup] = Field(default_factory=list)
    text_interpretations: list[TextInterpretation] = Field(default_factory=list)
    raw_output_ref: str | None = None
    warnings: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def elements_match_source(self) -> "PerceptionResult":
        for element in self.elements:
            if (element.source_id, element.source_digest, element.source_page_index) != (
                self.source_id,
                self.source_digest,
                self.source_page_index,
            ):
                raise ValueError("element source provenance must match its result")
        for observation in self.ocr_observations:
            if (
                observation.source_id,
                observation.source_digest,
                observation.source_page_index,
            ) != (self.source_id, self.source_digest, self.source_page_index):
                raise ValueError("OCR source provenance must match its result")
        if self.ocr_observations and self.ocr_runtime is None:
            raise ValueError("OCR observations require runtime version and artifact provenance")
        observation_ids = {observation.observation_id for observation in self.ocr_observations}
        group_ids = {group.group_id for group in self.text_groups}
        if any(
            not set(group.observation_ids).issubset(observation_ids) for group in self.text_groups
        ):
            raise ValueError("OCR text groups must refer to observations in this result")
        if any(
            (group.source_id, group.source_digest, group.source_page_index)
            != (self.source_id, self.source_digest, self.source_page_index)
            for group in self.text_groups
        ):
            raise ValueError("OCR group provenance must match its result")
        if any(not set(group.child_group_ids).issubset(group_ids) for group in self.text_groups):
            raise ValueError("OCR regions must refer to line groups in this result")
        if any(entry.text_group_id not in group_ids for entry in self.text_interpretations):
            raise ValueError("text interpretations must refer to groups in this result")
        return self
