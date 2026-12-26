import numpy as np
import pytest
from uabi_contracts.annotations import (
    Annotation,
    AnnotationElement,
    AnnotationGeometry,
    AnnotationKind,
    AnnotationLabel,
    AnnotationStatus,
    Point,
    SourceReference,
)

from training.perception.dataset import _letterbox
from training.perception.segmentation import (
    MASK_IGNORE_INDEX,
    SegmentationClass,
    annotation_to_mask,
)


def _annotation(status: AnnotationStatus = AnnotationStatus.adjudicated) -> Annotation:
    digest = "c" * 64
    region = AnnotationGeometry(
        kind="polygon",
        points=[
            Point(x=2, y=2),
            Point(x=12, y=2),
            Point(x=12, y=12),
            Point(x=2, y=12),
        ],
    )
    ref = SourceReference(
        source_id="drawing",
        source_digest=digest,
        page_index=0,
        coordinate_frame="source_pixel_top_left",
        region=region,
    )
    unknown_region = AnnotationGeometry(
        kind="polygon",
        points=[
            Point(x=14, y=14),
            Point(x=18, y=14),
            Point(x=18, y=18),
            Point(x=14, y=18),
        ],
    )
    unknown_ref = SourceReference(
        source_id="drawing",
        source_digest=digest,
        page_index=0,
        coordinate_frame="source_pixel_top_left",
        region=unknown_region,
    )
    return Annotation(
        dataset_id="licensed-set",
        dataset_version="1.0.0",
        source_id="drawing",
        source_digest=digest,
        status=status,
        annotator_id="reviewer",
        elements=[
            AnnotationElement(
                element_id="wall-1",
                kind=AnnotationKind.wall_segment,
                label=AnnotationLabel.wall,
                geometry=region,
                source_refs=[ref],
            ),
            AnnotationElement(
                element_id="unknown-1",
                kind=AnnotationKind.opening,
                label=AnnotationLabel.unknown,
                geometry=unknown_region,
                source_refs=[unknown_ref],
            ),
        ],
    )


def test_annotation_mask_preserves_supported_and_skips_ambiguous() -> None:
    mask, skipped = annotation_to_mask(_annotation(), 20, 20)
    assert mask[5, 5] == SegmentationClass.wall
    assert skipped == ["unknown-1"]


def test_annotation_mask_requires_adjudication() -> None:
    with pytest.raises(ValueError, match="adjudicated"):
        annotation_to_mask(_annotation(AnnotationStatus.in_review), 20, 20)


def test_ambiguous_geometry_is_marked_ignore_not_background() -> None:
    annotation = _annotation()
    ambiguous = annotation.model_copy(
        update={
            "elements": [
                annotation.elements[1].model_copy(
                    update={"label": AnnotationLabel.ambiguous, "ambiguity_note": "symbol unclear"}
                )
            ]
        }
    )
    mask, _ = annotation_to_mask(ambiguous, 20, 20)
    assert mask[15, 15] == MASK_IGNORE_INDEX


def test_letterbox_keeps_image_and_mask_geometry_aligned() -> None:
    image = np.zeros((10, 20, 3), dtype=np.uint8)
    mask = np.zeros((10, 20), dtype=np.uint8)
    mask[2:8, 5:15] = SegmentationClass.door
    resized_image, resized_mask = _letterbox(image, mask, (20, 20))
    assert resized_image.shape == (20, 20, 3)
    assert resized_mask.shape == (20, 20)
    assert np.all(resized_mask[7:13, 5:15] == SegmentationClass.door)
    assert np.all(resized_mask[:5] == 0)


def test_unet_cpu_shape_when_pytorch_is_available() -> None:
    torch = pytest.importorskip("torch")
    from training.perception.segmentation import UNet

    model = UNet(in_channels=3, num_classes=7, channels=(8, 16, 32))
    with torch.inference_mode():
        result = model(torch.zeros((1, 3, 64, 64)))
    assert tuple(result.shape) == (1, 7, 64, 64)
