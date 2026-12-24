import json
from pathlib import Path
from uuid import uuid4

import pytest
from uabi_contracts.annotations import (
    Annotation,
    AnnotationElement,
    AnnotationGeometry,
    AnnotationKind,
    AnnotationLabel,
    AnnotationReviewDecision,
    AnnotationStatus,
    Point,
    SourceReference,
)

from tests.helpers import make_pdf, make_png
from training.datasets import (
    AnnotationConflict,
    AnnotationStore,
    DatasetItemInput,
    DatasetRegistry,
    DatasetRemoval,
    DatasetSplit,
    DatasetUse,
    InvalidDataset,
    InvalidSplit,
    RightsEvidence,
    SourceKind,
    SourceProvenance,
    UnsupportedDatasetFile,
)


def _registry(root: Path) -> DatasetRegistry:
    return DatasetRegistry(
        root,
        max_item_bytes=1024 * 1024,
        max_pages=4,
        max_pixels=1_000_000,
        inspection_timeout_seconds=5,
    )


def _rights() -> RightsEvidence:
    return RightsEvidence(
        license_name="Commercial dataset license",
        license_version="2026-01",
        terms_evidence="https://example.test/license",
        commercial_use=True,
        modification=True,
        model_training=True,
        evaluation=True,
        redistribution=False,
        attribution_required=False,
        share_alike=False,
        derivative_work_restrictions=[],
        privacy_restrictions=[],
        other_restrictions=[],
    )


def _input(
    tmp_path: Path,
    item_id: str,
    *,
    building_id: str,
    source_lineage: str,
    content: bytes | None = None,
) -> DatasetItemInput:
    source_path = tmp_path / f"{item_id}.source"
    source_path.write_bytes(content if content is not None else make_png())
    return DatasetItemInput(
        item_id=item_id,
        source_id=f"source-{item_id}",
        source_file=source_path,
        source_kind=SourceKind.licensed,
        provenance=SourceProvenance(
            source_url="https://example.test/dataset",
            acquisition_date="2026-12-01",
            reviewer_id="rights-reviewer",
        ),
        rights=_rights(),
        intended_uses=[DatasetUse.training, DatasetUse.evaluation],
        building_id=building_id,
        source_lineage=source_lineage,
    )


@pytest.fixture
def registered_dataset(tmp_path: Path):
    registry = _registry(tmp_path / "registry")
    manifest = registry.create_version(
        dataset_id="floorplans",
        version="1.0.0",
        created_by="data-curator",
        items=[
            _input(
                tmp_path, "item-a", building_id="building-shared", source_lineage="source-shared"
            ),
            _input(tmp_path, "item-b", building_id="building-shared", source_lineage="source-b"),
            _input(tmp_path, "item-c", building_id="building-c", source_lineage="source-shared"),
            _input(tmp_path, "item-d", building_id="building-d", source_lineage="source-d"),
        ],
    )
    return registry, manifest


def test_registry_copies_verified_files_and_freezes_reproducible_manifests(
    registered_dataset, tmp_path: Path
) -> None:
    registry, manifest = registered_dataset
    registry.verify_files("floorplans", "1.0.0")
    loaded = registry.load_manifest("floorplans", "1.0.0")

    assert loaded.manifest_digest == manifest.manifest_digest
    assert {item.media_type for item in loaded.items} == {"image/png"}
    assert loaded.items[0].page_dimensions[0].width == 12
    split = registry.freeze_splits(
        "floorplans",
        "1.0.0",
        {
            "item-a": DatasetSplit.train,
            "item-b": DatasetSplit.train,
            "item-c": DatasetSplit.train,
            "item-d": DatasetSplit.test,
        },
        split_version="1.0.0",
    )
    saved_split = json.loads(
        (tmp_path / "registry" / "floorplans" / "1.0.0" / "split-1.0.0.json").read_text()
    )
    assert saved_split["split_digest"] == split.split_digest
    assert split.assignments["item-d"] is DatasetSplit.test
    assert registry.load_split_manifest("floorplans", "1.0.0", "1.0.0") == split

    removals = [
        DatasetRemoval(
            item_id=item.item_id,
            source_digest=item.source_digest,
            removed_from_version="1.0.0",
            recorded_at="2026-12-24T00:00:00Z",
            reason="Rights review removed this item from future dataset versions.",
            reviewer_id="rights-reviewer",
        )
        for item in manifest.items
        if item.item_id != "item-a"
    ]
    next_version = registry.create_version(
        dataset_id="floorplans",
        version="1.1.0",
        parent_version="1.0.0",
        removals=removals,
        created_by="data-curator",
        items=[
            _input(
                tmp_path,
                "item-a",
                building_id="building-shared",
                source_lineage="source-shared",
            )
        ],
    )
    assert next_version.parent_version == "1.0.0"
    assert {removal.item_id for removal in next_version.removals} == {
        "item-b",
        "item-c",
        "item-d",
    }
    with pytest.raises(InvalidDataset, match="exactly record"):
        registry.create_version(
            dataset_id="floorplans",
            version="1.2.0",
            parent_version="1.0.0",
            created_by="data-curator",
            items=[
                _input(
                    tmp_path,
                    "item-a",
                    building_id="building-shared",
                    source_lineage="source-shared",
                )
            ],
        )

    with pytest.raises(InvalidSplit, match="linked"):
        registry.freeze_splits(
            "floorplans",
            "1.0.0",
            {
                "item-a": "train",
                "item-b": "train",
                "item-c": "validation",
                "item-d": "test",
            },
            split_version="2.0.0",
        )
    with pytest.raises(InvalidSplit, match="cover the dataset exactly"):
        registry.freeze_splits(
            "floorplans",
            "1.0.0",
            {"item-a": "train"},
            split_version="3.0.0",
        )

    item_path = tmp_path / "registry" / "floorplans" / "1.0.0" / "items" / "item-a.png"
    item_path.write_bytes(b"tampered")
    with pytest.raises(InvalidDataset, match="integrity check"):
        registry.verify_files("floorplans", "1.0.0")

    split_path = tmp_path / "registry" / "floorplans" / "1.0.0" / "split-1.0.0.json"
    split_path.write_text("{}")
    with pytest.raises(InvalidDataset, match="split manifest"):
        registry.load_split_manifest("floorplans", "1.0.0", "1.0.0")

    manifest_path = tmp_path / "registry" / "floorplans" / "1.0.0" / "manifest.json"
    manifest_payload = json.loads(manifest_path.read_text())
    manifest_payload["items"][0]["rights"]["model_training"] = False
    manifest_path.write_text(json.dumps(manifest_payload))
    with pytest.raises(InvalidDataset, match="manifest"):
        registry.load_manifest("floorplans", "1.0.0")


def test_registry_rejects_bad_files_and_path_identifiers_without_persisting(
    tmp_path: Path,
) -> None:
    registry = _registry(tmp_path / "registry")
    bad_file = _input(
        tmp_path,
        "bad-png",
        building_id="building-bad",
        source_lineage="source-bad",
        content=b"\x89PNG\r\n\x1a\nnot-an-image",
    )
    with pytest.raises(UnsupportedDatasetFile, match="failed file validation"):
        registry.create_version(
            dataset_id="invalid-files",
            version="1.0.0",
            created_by="curator",
            items=[bad_file],
        )
    assert not (tmp_path / "registry" / "invalid-files" / "1.0.0").exists()
    assert not list((tmp_path / "registry" / "invalid-files").glob("*.staging-*"))

    with pytest.raises(InvalidDataset, match="safe identifier"):
        registry.create_version(
            dataset_id="../outside",
            version="1.0.0",
            created_by="curator",
            items=[_input(tmp_path, "good", building_id="b", source_lineage="s")],
        )


def test_splits_cannot_exceed_declared_data_permissions(tmp_path: Path) -> None:
    registry = _registry(tmp_path / "registry")
    training_only = _input(
        tmp_path, "train-only", building_id="building-1", source_lineage="source-1"
    ).model_copy(
        update={
            "intended_uses": [DatasetUse.training],
            "rights": _rights().model_copy(update={"evaluation": False}),
        }
    )
    manifest = registry.create_version(
        dataset_id="training-only",
        version="1.0.0",
        created_by="data-curator",
        items=[training_only],
    )
    with pytest.raises(InvalidSplit, match="approved evaluation use"):
        registry.freeze_splits(
            "training-only",
            "1.0.0",
            {"train-only": "test"},
            split_version="1.0.0",
        )
    split = registry.freeze_splits(
        "training-only",
        "1.0.0",
        {"train-only": "train"},
        split_version="2.0.0",
    )
    assert split.dataset_manifest_digest == manifest.manifest_digest


def test_pdf_annotations_use_page_local_points_and_validate_page_bounds(
    tmp_path: Path,
) -> None:
    registry = _registry(tmp_path / "registry")
    manifest = registry.create_version(
        dataset_id="pdf-plans",
        version="1.0.0",
        created_by="data-curator",
        items=[
            _input(
                tmp_path,
                "pdf-item",
                building_id="building-pdf",
                source_lineage="pdf-source",
                content=make_pdf(page_count=2),
            )
        ],
    )
    source = manifest.items[0]
    assert source.page_count == 2
    assert [(page.width, page.height) for page in source.page_dimensions] == [
        (100, 100),
        (100, 100),
    ]

    reference = SourceReference(
        source_id=source.source_id,
        source_digest=source.source_digest,
        page_index=1,
        coordinate_frame="pdf_page_point_top_left",
        region=AnnotationGeometry(kind="point", points=[Point(x=20, y=20)]),
    )
    annotation = Annotation(
        dataset_id=manifest.dataset_id,
        dataset_version=manifest.version,
        source_id=source.source_id,
        source_digest=source.source_digest,
        annotator_id="annotator-1",
        elements=[
            AnnotationElement(
                element_id="wall-1",
                kind=AnnotationKind.wall_segment,
                label=AnnotationLabel.wall,
                geometry=AnnotationGeometry(
                    kind="polyline", points=[Point(x=10, y=10), Point(x=30, y=30)]
                ),
                source_refs=[reference],
            )
        ],
    )
    store = AnnotationStore(tmp_path / "annotations.sqlite3")
    assert store.create(annotation, manifest).status is AnnotationStatus.draft

    out_of_bounds = annotation.model_copy(
        update={
            "annotation_id": uuid4(),
            "elements": [
                annotation.elements[0].model_copy(
                    update={
                        "geometry": AnnotationGeometry(
                            kind="polyline",
                            points=[Point(x=10, y=10), Point(x=101, y=30)],
                        )
                    }
                )
            ],
        }
    )
    with pytest.raises(ValueError, match="page bounds"):
        store.create(out_of_bounds, manifest)


def test_annotation_review_is_revision_checked_and_source_anchored(
    registered_dataset, tmp_path: Path
) -> None:
    _, manifest = registered_dataset
    source = manifest.items[0]
    reference = SourceReference(
        source_id=source.source_id,
        source_digest=source.source_digest,
        page_index=0,
        coordinate_frame="source_pixel_top_left",
        region=AnnotationGeometry(
            kind="polygon",
            points=[
                Point(x=1, y=1),
                Point(x=5, y=1),
                Point(x=5, y=5),
                Point(x=1, y=5),
            ],
        ),
    )
    element = AnnotationElement(
        element_id="wall-1",
        kind=AnnotationKind.wall_segment,
        label=AnnotationLabel.wall,
        geometry=AnnotationGeometry(kind="polyline", points=[Point(x=1, y=1), Point(x=5, y=5)]),
        source_refs=[reference],
        confidence=0.85,
    )
    annotation = Annotation(
        dataset_id=manifest.dataset_id,
        dataset_version=manifest.version,
        source_id=source.source_id,
        source_digest=source.source_digest,
        annotator_id="annotator-1",
        elements=[element],
    )
    store = AnnotationStore(tmp_path / "annotations.sqlite3")
    store.create(annotation, manifest)
    submitted = store.submit_for_review(
        annotation.annotation_id, expected_revision=1, actor_id="reviewer-1"
    )
    with pytest.raises(AnnotationConflict, match="expected revision"):
        store.adjudicate(
            annotation.annotation_id,
            expected_revision=1,
            actor_id="reviewer-1",
            decision=AnnotationReviewDecision.accept,
            rationale="Verified against source.",
        )
    returned = store.adjudicate(
        annotation.annotation_id,
        expected_revision=submitted.revision,
        actor_id="reviewer-1",
        decision=AnnotationReviewDecision.request_changes,
        rationale="Clarify the endpoint.",
    )
    assert returned.status is AnnotationStatus.draft
    wrong_reference = reference.model_copy(update={"source_digest": "f" * 64})
    with pytest.raises(ValueError, match="source reference"):
        store.replace_draft(
            annotation.annotation_id,
            expected_revision=returned.revision,
            actor_id="annotator-1",
            dataset=manifest,
            elements=[element.model_copy(update={"source_refs": [wrong_reference]})],
            relationships=[],
        )
    revised = store.replace_draft(
        annotation.annotation_id,
        expected_revision=returned.revision,
        actor_id="annotator-1",
        dataset=manifest,
        elements=[element.model_copy(update={"confidence": 0.9})],
        relationships=[],
    )
    submitted_again = store.submit_for_review(
        annotation.annotation_id, expected_revision=revised.revision, actor_id="reviewer-1"
    )
    accepted = store.adjudicate(
        annotation.annotation_id,
        expected_revision=submitted_again.revision,
        actor_id="reviewer-1",
        decision=AnnotationReviewDecision.accept,
        rationale="Updated source evidence verified.",
    )

    assert accepted.status is AnnotationStatus.adjudicated
    assert accepted.revision == 6
    assert [event.action for event in store.history(annotation.annotation_id)] == [
        "created",
        "submitted",
        "request_changes",
        "revised",
        "submitted",
        "accept",
    ]
    snapshots = store.revisions(annotation.annotation_id)
    assert [snapshot.revision for snapshot in snapshots] == [1, 2, 3, 4, 5, 6]
    assert snapshots[2].status is AnnotationStatus.draft
    assert snapshots[3].elements[0].confidence == 0.9
    assert snapshots[-1].status is AnnotationStatus.adjudicated

    outside = element.model_copy(
        update={
            "geometry": AnnotationGeometry(
                kind="polyline", points=[Point(x=1, y=1), Point(x=13, y=5)]
            )
        }
    )
    invalid_annotation = Annotation(
        dataset_id=manifest.dataset_id,
        dataset_version=manifest.version,
        source_id=source.source_id,
        source_digest=source.source_digest,
        annotator_id="annotator-2",
        elements=[outside],
    )
    with pytest.raises(ValueError, match="page bounds"):
        store.create(invalid_annotation, manifest)

    wrong_source = invalid_annotation.model_copy(
        update={"source_digest": "f" * 64, "annotation_id": uuid4()}
    )
    with pytest.raises(ValueError, match="does not uniquely match"):
        store.create(wrong_source, manifest)
