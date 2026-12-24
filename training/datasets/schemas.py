from datetime import date, datetime
from enum import StrEnum
from pathlib import Path
from typing import Literal

from pydantic import Field, HttpUrl, model_validator
from uabi_contracts.jobs import ContractModel


class SourceKind(StrEnum):
    public = "public"
    licensed = "licensed"
    customer = "customer"
    synthetic = "synthetic"


class DatasetUse(StrEnum):
    training = "training"
    evaluation = "evaluation"
    parser_test = "parser_test"
    geometry_test = "geometry_test"


class DatasetSplit(StrEnum):
    train = "train"
    validation = "validation"
    test = "test"
    excluded = "excluded"


class SourceProvenance(ContractModel):
    source_url: HttpUrl | None = None
    acquisition_record: str | None = Field(default=None, min_length=1, max_length=4000)
    acquisition_date: date
    reviewer_id: str = Field(min_length=1, max_length=200)

    @model_validator(mode="after")
    def require_acquisition_reference(self) -> "SourceProvenance":
        if self.source_url is None and not self.acquisition_record:
            raise ValueError("source_url or acquisition_record is required")
        return self


class CustomerConsent(ContractModel):
    opted_in: bool
    record_id: str = Field(min_length=1, max_length=200)
    permitted_uses: list[DatasetUse] = Field(min_length=1)
    retention_policy: str = Field(min_length=1, max_length=500)


class RightsEvidence(ContractModel):
    license_name: str = Field(min_length=1, max_length=200)
    license_version: str = Field(min_length=1, max_length=100)
    terms_evidence: str = Field(min_length=1, max_length=2000)
    commercial_use: bool
    modification: bool
    model_training: bool
    evaluation: bool
    redistribution: bool
    attribution_required: bool
    attribution: str | None = Field(default=None, max_length=2000)
    share_alike: bool
    derivative_work_restrictions: list[str]
    privacy_restrictions: list[str]
    other_restrictions: list[str]
    customer_consent: CustomerConsent | None = None

    @model_validator(mode="after")
    def validate_attribution_and_restrictions(self) -> "RightsEvidence":
        if self.attribution_required and not self.attribution:
            raise ValueError("attribution text is required when the license requires attribution")
        if self.share_alike and not self.derivative_work_restrictions:
            raise ValueError("share-alike terms must record their derivative-work restrictions")
        return self


class DatasetItemInput(ContractModel):
    item_id: str = Field(pattern=r"^[a-z0-9][a-z0-9._-]{0,99}$")
    source_id: str = Field(min_length=1, max_length=200)
    source_file: Path
    source_kind: SourceKind
    provenance: SourceProvenance
    rights: RightsEvidence
    intended_uses: list[DatasetUse] = Field(min_length=1)
    building_id: str = Field(min_length=1, max_length=200)
    source_lineage: str = Field(min_length=1, max_length=200)

    @model_validator(mode="after")
    def verify_rights_and_intended_use(self) -> "DatasetItemInput":
        if len(self.intended_uses) != len(set(self.intended_uses)):
            raise ValueError("intended_uses must not contain duplicates")
        if self.source_kind is SourceKind.customer:
            consent = self.rights.customer_consent
            if consent is None or not consent.opted_in:
                raise ValueError("customer datasets require recorded explicit opt-in")
            missing_consent = set(self.intended_uses) - set(consent.permitted_uses)
            if missing_consent:
                raise ValueError("customer consent does not cover every intended use")
        elif self.rights.customer_consent is not None:
            raise ValueError("customer_consent is only valid for customer data")

        if self.source_kind is SourceKind.synthetic:
            prohibited = {DatasetUse.training, DatasetUse.evaluation}
            if set(self.intended_uses) & prohibited:
                raise ValueError("synthetic data cannot be registered for training/evaluation")
        else:
            if not self.rights.commercial_use or not self.rights.modification:
                raise ValueError("commercial-use and modification rights are required")
            if DatasetUse.training in self.intended_uses and not self.rights.model_training:
                raise ValueError("model-training rights are required for training use")
            if DatasetUse.evaluation in self.intended_uses and not self.rights.evaluation:
                raise ValueError("evaluation rights are required for evaluation use")
        return self


class PageDimensions(ContractModel):
    width: float = Field(gt=0)
    height: float = Field(gt=0)


class DatasetManifestItem(ContractModel):
    item_id: str = Field(pattern=r"^[a-z0-9][a-z0-9._-]{0,99}$")
    source_id: str = Field(min_length=1, max_length=200)
    source_digest: str = Field(pattern=r"^[a-f0-9]{64}$")
    media_type: Literal["image/png", "image/jpeg", "image/tiff", "application/pdf"]
    relative_path: str
    size_bytes: int = Field(gt=0)
    source_kind: SourceKind
    provenance: SourceProvenance
    rights: RightsEvidence
    intended_uses: list[DatasetUse] = Field(min_length=1)
    building_id: str = Field(min_length=1, max_length=200)
    source_lineage: str = Field(min_length=1, max_length=200)
    page_count: int = Field(gt=0)
    page_dimensions: list[PageDimensions] = Field(default_factory=list)

    @model_validator(mode="after")
    def verify_rights_and_intended_use(self) -> "DatasetManifestItem":
        if len(self.intended_uses) != len(set(self.intended_uses)):
            raise ValueError("intended_uses must not contain duplicates")
        if len(self.page_dimensions) != self.page_count:
            raise ValueError("page_dimensions must describe every page")
        if self.source_kind is SourceKind.customer:
            consent = self.rights.customer_consent
            if consent is None or not consent.opted_in:
                raise ValueError("customer datasets require recorded explicit opt-in")
            if set(self.intended_uses) - set(consent.permitted_uses):
                raise ValueError("customer consent does not cover every intended use")
        elif self.rights.customer_consent is not None:
            raise ValueError("customer_consent is only valid for customer data")

        if self.source_kind is SourceKind.synthetic:
            if set(self.intended_uses) & {DatasetUse.training, DatasetUse.evaluation}:
                raise ValueError("synthetic data cannot be registered for training/evaluation")
        else:
            if not self.rights.commercial_use or not self.rights.modification:
                raise ValueError("commercial-use and modification rights are required")
            if DatasetUse.training in self.intended_uses and not self.rights.model_training:
                raise ValueError("model-training rights are required for training use")
            if DatasetUse.evaluation in self.intended_uses and not self.rights.evaluation:
                raise ValueError("evaluation rights are required for evaluation use")
        return self


class DatasetRemoval(ContractModel):
    item_id: str = Field(pattern=r"^[a-z0-9][a-z0-9._-]{0,99}$")
    source_digest: str = Field(pattern=r"^[a-f0-9]{64}$")
    removed_from_version: str = Field(pattern=r"^\d+\.\d+\.\d+$")
    recorded_at: datetime
    reason: str = Field(min_length=1, max_length=2000)
    reviewer_id: str = Field(min_length=1, max_length=200)


class DatasetManifest(ContractModel):
    schema_version: Literal[1] = 1
    dataset_id: str = Field(pattern=r"^[a-z0-9][a-z0-9._-]{0,99}$")
    version: str = Field(pattern=r"^\d+\.\d+\.\d+$")
    parent_version: str | None = Field(default=None, pattern=r"^\d+\.\d+\.\d+$")
    created_by: str = Field(min_length=1, max_length=200)
    created_at: datetime
    items: list[DatasetManifestItem] = Field(min_length=1)
    removals: list[DatasetRemoval] = Field(default_factory=list)
    manifest_digest: str = Field(pattern=r"^[a-f0-9]{64}$")

    @model_validator(mode="after")
    def validate_manifest_items(self) -> "DatasetManifest":
        item_ids = [item.item_id for item in self.items]
        if len(item_ids) != len(set(item_ids)):
            raise ValueError("item_id values must be unique within a dataset version")
        if self.parent_version == self.version:
            raise ValueError("a dataset version cannot be its own parent")
        removal_keys = [(entry.item_id, entry.source_digest) for entry in self.removals]
        if len(removal_keys) != len(set(removal_keys)):
            raise ValueError("removal entries must be unique by item and source digest")
        if self.parent_version is None and self.removals:
            raise ValueError("removal history requires a parent dataset version")
        return self
