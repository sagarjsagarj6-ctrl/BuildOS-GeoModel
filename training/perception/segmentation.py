"""U-Net baseline and annotation taxonomy adapter.

PyTorch is intentionally a training dependency. Importing this module without that
dependency gives a clear error rather than silently substituting an untrained model.
"""

from __future__ import annotations

from enum import IntEnum

import cv2
import numpy as np
from uabi_contracts.annotations import Annotation, AnnotationKind, AnnotationLabel, AnnotationStatus


class SegmentationClass(IntEnum):
    background = 0
    wall = 1
    door = 2
    window = 3
    room = 4
    column = 5
    stair = 6


ANNOTATION_TO_SEGMENTATION: dict[AnnotationLabel, SegmentationClass] = {
    AnnotationLabel.wall: SegmentationClass.wall,
    AnnotationLabel.door: SegmentationClass.door,
    AnnotationLabel.window: SegmentationClass.window,
    AnnotationLabel.room: SegmentationClass.room,
    AnnotationLabel.column: SegmentationClass.column,
    AnnotationLabel.stair: SegmentationClass.stair,
}


MASK_IGNORE_INDEX = 255


def annotation_to_mask(
    annotation: Annotation, width: int, height: int, *, wall_thickness: int = 5
) -> tuple[np.ndarray, list[str]]:
    """Rasterize supported adjudicated polygon annotations in source pixel space.

    Unsupported kinds/labels remain unrepresented and are returned by element ID so
    callers can audit them. The function never promotes ambiguous labels.
    """
    if width <= 0 or height <= 0:
        raise ValueError("mask dimensions must be positive")
    if wall_thickness <= 0:
        raise ValueError("wall_thickness must be positive")
    mask = np.zeros((height, width), dtype=np.uint8)
    skipped: list[str] = []
    if annotation.status is not AnnotationStatus.adjudicated:
        raise ValueError("only adjudicated annotations may be converted to training masks")
    for element in annotation.elements:
        class_id = ANNOTATION_TO_SEGMENTATION.get(element.label)
        if element.label in {
            AnnotationLabel.unknown,
            AnnotationLabel.ambiguous,
            AnnotationLabel.occluded,
            AnnotationLabel.uncertain_extent,
        }:
            points = np.asarray(
                [[round(p.x), round(p.y)] for p in element.geometry.points], dtype=np.int32
            )
            if np.any(points[:, 0] >= width) or np.any(points[:, 1] >= height):
                raise ValueError(f"annotation {element.element_id!r} exceeds mask dimensions")
            region = np.zeros_like(mask, dtype=np.uint8)
            if element.geometry.kind == "polygon":
                cv2.fillPoly(region, [points], 1)
            elif element.geometry.kind == "polyline":
                cv2.polylines(region, [points], False, 1, thickness=wall_thickness)
            else:
                x, y = points[0]
                cv2.circle(region, (int(x), int(y)), max(1, wall_thickness // 2), 1, -1)
            mask[region > 0] = MASK_IGNORE_INDEX
            skipped.append(element.element_id)
            continue
        if class_id is None:
            skipped.append(element.element_id)
            continue
        if element.geometry.kind == "polyline" and element.kind is AnnotationKind.wall_segment:
            points = np.asarray(
                [[round(p.x), round(p.y)] for p in element.geometry.points], dtype=np.int32
            )
            if np.any(points[:, 0] >= width) or np.any(points[:, 1] >= height):
                raise ValueError(f"annotation {element.element_id!r} exceeds mask dimensions")
            layer = np.zeros_like(mask, dtype=np.uint8)
            cv2.polylines(layer, [points], False, int(class_id), thickness=wall_thickness)
        elif element.geometry.kind == "polygon":
            points = np.asarray(
                [[round(p.x), round(p.y)] for p in element.geometry.points], dtype=np.int32
            )
            if np.any(points[:, 0] >= width) or np.any(points[:, 1] >= height):
                raise ValueError(f"annotation {element.element_id!r} exceeds mask dimensions")
            layer = np.zeros_like(mask, dtype=np.uint8)
            cv2.fillPoly(layer, [points], int(class_id))
        else:
            skipped.append(element.element_id)
            continue
        overlap = (layer != 0) & (mask != 0) & (mask != layer)
        mask[overlap] = MASK_IGNORE_INDEX
        mask[(layer != 0) & (mask == 0)] = layer[(layer != 0) & (mask == 0)]
    return mask, skipped


try:
    import torch
except ImportError:  # pragma: no cover - depends on optional training environment
    torch = None  # type: ignore[assignment]


def seed_everything(seed: int) -> None:
    if seed < 0:
        raise ValueError("seed must be non-negative")
    if torch is None:
        raise RuntimeError("PyTorch is required to seed a perception run")
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
    np.random.seed(seed)
