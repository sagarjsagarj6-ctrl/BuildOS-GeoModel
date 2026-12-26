"""Dataset loader bound to the Phase 2 registry, frozen splits, and annotation store."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import cv2
import numpy as np
from PIL import Image, UnidentifiedImageError
from uabi_contracts.annotations import Annotation, AnnotationStatus

from training.datasets.annotations import AnnotationStore
from training.datasets.registry import DatasetRegistry
from training.datasets.schemas import DatasetManifestItem, DatasetSplit
from training.perception.segmentation import MASK_IGNORE_INDEX, annotation_to_mask

try:
    import torch
    from torch.utils.data import Dataset as TorchDataset
except ImportError:  # pragma: no cover - depends on optional training environment
    torch = None  # type: ignore[assignment]
    TorchDataset = object  # type: ignore[assignment,misc]


@dataclass(frozen=True)
class PageSample:
    item: DatasetManifestItem
    page_index: int
    annotations: tuple[Annotation, ...]


class BlueprintSegmentationDataset(TorchDataset):
    """Raster page samples with adjudicated masks and deterministic safe flips."""

    def __init__(
        self,
        registry: DatasetRegistry,
        annotation_store: AnnotationStore,
        *,
        dataset_id: str,
        dataset_version: str,
        split_version: str,
        split: DatasetSplit | str,
        target_size: tuple[int, int] | None = None,
        augment: bool = False,
        seed: int = 0,
    ) -> None:
        if torch is None:
            raise RuntimeError("PyTorch is required for the segmentation dataset")
        self.split = DatasetSplit(split)
        if self.split not in {DatasetSplit.train, DatasetSplit.validation, DatasetSplit.test}:
            raise ValueError("model datasets require train, validation, or test split")
        if augment and self.split is not DatasetSplit.train:
            raise ValueError("augmentation is allowed only for the training split")
        if seed < 0:
            raise ValueError("dataset seed must be non-negative")
        if target_size is not None and min(target_size) <= 0:
            raise ValueError("target_size must be positive (height, width)")
        self.target_size = target_size
        self.augment = augment
        self.seed = seed
        self.epoch = 0
        manifest = registry.load_manifest(dataset_id, dataset_version)
        registry.verify_files(dataset_id, dataset_version)
        frozen = registry.load_split_manifest(dataset_id, dataset_version, split_version)
        annotations = annotation_store.list_dataset(dataset_id, dataset_version)
        by_source: dict[tuple[str, str], list[Annotation]] = {}
        for annotation in annotations:
            annotation_store.validate_source(annotation, manifest)
            if annotation.status is AnnotationStatus.adjudicated:
                by_source.setdefault((annotation.source_id, annotation.source_digest), []).append(
                    annotation
                )
        self.samples: list[PageSample] = []
        for item in manifest.items:
            if frozen.assignments[item.item_id] != self.split:
                continue
            if item.media_type == "application/pdf":
                continue  # PDF rendering must preserve the established PDF page frame.
            matched = by_source.get((item.source_id, item.source_digest), [])
            for page_index in range(item.page_count):
                page_annotations = tuple(
                    a
                    for a in matched
                    if any(
                        ref.page_index == page_index
                        for element in a.elements
                        for ref in element.source_refs
                    )
                )
                if page_annotations:
                    self.samples.append(PageSample(item, page_index, page_annotations))
        self.root = registry.root / dataset_id / dataset_version
        if not self.samples:
            raise ValueError(
                f"no adjudicated raster page samples are available for {self.split.value}"
            )

    def set_epoch(self, epoch: int) -> None:
        if epoch < 0:
            raise ValueError("epoch must be non-negative")
        self.epoch = epoch

    def __len__(self) -> int:
        return len(self.samples)

    def __getitem__(self, index: int) -> tuple[Any, Any]:
        sample = self.samples[index]
        path = (self.root / sample.item.relative_path).resolve()
        if not path.is_relative_to(self.root.resolve()) or path.is_symlink():
            raise ValueError("dataset item path escapes the registered version")
        try:
            with Image.open(path) as source:
                source.seek(sample.page_index)
                image = np.asarray(source.convert("RGB"), dtype=np.uint8)
        except (OSError, UnidentifiedImageError, EOFError) as error:
            raise ValueError(
                f"registered item {sample.item.item_id!r} cannot be decoded"
            ) from error
        height, width = image.shape[:2]
        mask = np.zeros((height, width), dtype=np.uint8)
        for annotation in sample.annotations:
            current, _ = annotation_to_mask(annotation, width, height)
            overlap = (current != 0) & (mask != 0) & (current != mask)
            mask[overlap] = MASK_IGNORE_INDEX
            use = (current != 0) & (mask == 0)
            mask[use] = current[use]
        if self.target_size is not None:
            image, mask = _letterbox(image, mask, self.target_size)
        if self.augment:
            random = np.random.default_rng(self.seed + self.epoch * 1_000_003 + index)
            if random.random() < 0.5:
                image = np.flip(image, axis=1).copy()
                mask = np.flip(mask, axis=1).copy()
            if random.random() < 0.5:
                image = np.flip(image, axis=0).copy()
                mask = np.flip(mask, axis=0).copy()
        image_tensor = (
            torch.from_numpy(np.ascontiguousarray(image.transpose(2, 0, 1))).float().div_(255)
        )
        mask_tensor = torch.from_numpy(np.ascontiguousarray(mask)).long()
        return image_tensor, mask_tensor


def _letterbox(
    image: np.ndarray, mask: np.ndarray, target_size: tuple[int, int]
) -> tuple[np.ndarray, np.ndarray]:
    target_height, target_width = target_size
    source_height, source_width = image.shape[:2]
    scale = min(target_width / source_width, target_height / source_height)
    resized_width = max(1, round(source_width * scale))
    resized_height = max(1, round(source_height * scale))
    resized_image = cv2.resize(image, (resized_width, resized_height), interpolation=cv2.INTER_AREA)
    resized_mask = cv2.resize(
        mask, (resized_width, resized_height), interpolation=cv2.INTER_NEAREST
    )
    output_image = np.full((target_height, target_width, 3), 255, dtype=np.uint8)
    output_mask = np.zeros((target_height, target_width), dtype=np.uint8)
    left = (target_width - resized_width) // 2
    top = (target_height - resized_height) // 2
    output_image[top : top + resized_height, left : left + resized_width] = resized_image
    output_mask[top : top + resized_height, left : left + resized_width] = resized_mask
    return output_image, output_mask
