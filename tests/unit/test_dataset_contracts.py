from pathlib import Path

import pytest
from pydantic import ValidationError
from uabi_contracts.annotations import (
    AnnotationElement,
    AnnotationGeometry,
    AnnotationKind,
    AnnotationLabel,
    DimensionInterpretation,
    Point,
)

from training.datasets.schemas import (
    CustomerConsent,
    DatasetItemInput,
    DatasetUse,
    RightsEvidence,
    SourceKind,
    SourceProvenance,
)


def _rights(**overrides) -> RightsEvidence:
    values = {
        "license_name": "Commercial dataset license",
        "license_version": "2026-01",
        "terms_evidence": "https://example.test/license",
        "commercial_use": True,
        "modification": True,
        "model_training": True,
        "evaluation": True,
        "redistribution": False,
        "attribution_required": False,
        "share_alike": False,
        "derivative_work_restrictions": [],
        "privacy_restrictions": [],
        "other_restrictions": [],
    }
    return RightsEvidence(**{**values, **overrides})


def _provenance() -> SourceProvenance:
    return SourceProvenance(
        source_url="https://example.test/dataset",
        acquisition_date="2026-12-01",
        reviewer_id="reviewer-1",
    )


def test_training_intake_requires_each_permission_and_customer_opt_in(tmp_path: Path) -> None:
    base = {
        "item_id": "plan-1",
        "source_id": "source-1",
        "source_file": tmp_path / "plan.png",
        "source_kind": SourceKind.licensed,
        "provenance": _provenance(),
        "rights": _rights(model_training=False),
        "intended_uses": [DatasetUse.training],
        "building_id": "building-1",
        "source_lineage": "lineage-1",
    }
    with pytest.raises(ValidationError, match="model-training rights"):
        DatasetItemInput(**base)

    customer = {
        **base,
        "rights": _rights(),
        "source_kind": SourceKind.customer,
        "intended_uses": [DatasetUse.evaluation],
    }
    with pytest.raises(ValidationError, match="explicit opt-in"):
        DatasetItemInput(**customer)
    with pytest.raises(ValidationError, match="does not cover"):
        DatasetItemInput(
            **{
                **customer,
                "rights": _rights(
                    customer_consent=CustomerConsent(
                        opted_in=True,
                        record_id="consent-1",
                        permitted_uses=[DatasetUse.parser_test],
                        retention_policy="Delete after project completion",
                    )
                ),
            }
        )
    with pytest.raises(ValidationError, match="attribution text"):
        _rights(attribution_required=True)
    with pytest.raises(ValidationError, match="derivative-work restrictions"):
        _rights(share_alike=True)

    with pytest.raises(ValidationError, match="synthetic data"):
        DatasetItemInput(
            **{
                **base,
                "source_kind": SourceKind.synthetic,
                "rights": _rights(),
                "intended_uses": [DatasetUse.training],
            }
        )


def test_annotation_schema_requires_valid_labels_geometry_and_source_links() -> None:
    with pytest.raises(ValidationError, match="ambiguity_note"):
        AnnotationElement(
            element_id="wall-1",
            kind=AnnotationKind.wall_segment,
            label=AnnotationLabel.ambiguous,
            geometry=AnnotationGeometry(
                kind="polyline",
                points=[Point(x=0, y=0), Point(x=4, y=4)],
            ),
            source_refs=[
                {
                    "source_id": "source-1",
                    "source_digest": "a" * 64,
                    "page_index": 0,
                    "coordinate_frame": "source_pixel_top_left",
                    "region": {
                        "kind": "point",
                        "points": [{"x": 1, "y": 1}],
                    },
                }
            ],
        )

    dimension = DimensionInterpretation(
        value=12,
        unit="in",
        source="ocr",
        verification_status="unverified",
    )
    with pytest.raises(ValidationError, match="raw_text"):
        AnnotationElement(
            element_id="dimension-1",
            kind=AnnotationKind.dimension,
            label=AnnotationLabel.dimension,
            geometry=AnnotationGeometry(
                kind="point",
                points=[Point(x=2, y=2)],
            ),
            source_refs=[
                {
                    "source_id": "source-1",
                    "source_digest": "a" * 64,
                    "page_index": 0,
                    "coordinate_frame": "source_pixel_top_left",
                    "region": {
                        "kind": "point",
                        "points": [{"x": 2, "y": 2}],
                    },
                }
            ],
            dimension_interpretation=dimension,
        )

    annotated_dimension = AnnotationElement(
        element_id="dimension-2",
        kind=AnnotationKind.dimension,
        label=AnnotationLabel.dimension,
        geometry=AnnotationGeometry(kind="point", points=[Point(x=2, y=2)]),
        source_refs=[
            {
                "source_id": "source-1",
                "source_digest": "a" * 64,
                "page_index": 0,
                "coordinate_frame": "source_pixel_top_left",
                "region": {
                    "kind": "point",
                    "points": [{"x": 2, "y": 2}],
                },
            }
        ],
        raw_text="12 in",
        dimension_interpretation=dimension,
    )
    assert annotated_dimension.raw_text == "12 in"
    assert annotated_dimension.dimension_interpretation is not None
    assert annotated_dimension.dimension_interpretation.verification_status == "unverified"

    with pytest.raises(ValidationError, match="self-intersect"):
        AnnotationGeometry(
            kind="polygon",
            points=[
                Point(x=0, y=0),
                Point(x=4, y=4),
                Point(x=0, y=4),
                Point(x=4, y=0),
            ],
        )

    with pytest.raises(ValidationError, match="not valid"):
        AnnotationElement(
            element_id="door-1",
            kind=AnnotationKind.opening,
            label=AnnotationLabel.wall,
            geometry=AnnotationGeometry(
                kind="polyline",
                points=[Point(x=0, y=0), Point(x=4, y=4)],
            ),
            source_refs=[
                {
                    "source_id": "source-1",
                    "source_digest": "a" * 64,
                    "page_index": 0,
                    "coordinate_frame": "source_pixel_top_left",
                    "region": {
                        "kind": "point",
                        "points": [{"x": 1, "y": 1}],
                    },
                }
            ],
        )
