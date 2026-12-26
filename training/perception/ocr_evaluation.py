"""Reproducible evaluation of real OCR on a frozen, rights-cleared test split."""

from __future__ import annotations

import hashlib
import re
import time
from pathlib import Path
from typing import Literal

from pydantic import Field
from uabi_contracts.jobs import ContractModel
from uabi_image_io.preprocessing import prepare_image
from uabi_perception.grouping import group_observations
from uabi_perception.ocr import TesseractOCR

from training.datasets.registry import DatasetRegistry
from training.datasets.schemas import DatasetSplit


class OCRGroundTruthItem(ContractModel):
    item_id: str
    page_index: int = Field(ge=0)
    kind: Literal["room_name", "dimension", "other_text"]
    text: str = Field(min_length=1)
    box: tuple[float, float, float, float]
    manually_verified: Literal[True]


class OCRGroundTruth(ContractModel):
    dataset_id: str
    dataset_version: str
    split_version: str
    ground_truth_version: str
    reviewer_id: str
    items: list[OCRGroundTruthItem]


def evaluate_ocr(
    registry: DatasetRegistry,
    ground_truth_path: Path,
    *,
    engine: TesseractOCR | None = None,
    iou_threshold: float = 0.5,
) -> dict[str, object]:
    """Run OCR on reviewed ground truth tied to the registry's frozen test split."""
    engine = engine or TesseractOCR()
    ground_truth_bytes = ground_truth_path.read_bytes()
    ground_truth = OCRGroundTruth.model_validate_json(ground_truth_bytes)
    dataset = registry.load_manifest(ground_truth.dataset_id, ground_truth.dataset_version)
    registry.verify_files(ground_truth.dataset_id, ground_truth.dataset_version)
    split = registry.load_split_manifest(
        ground_truth.dataset_id, ground_truth.dataset_version, ground_truth.split_version
    )
    items = {item.item_id: item for item in dataset.items}
    if not ground_truth.items:
        raise ValueError("OCR evaluation ground truth must not be empty")
    if any(
        entry.item_id not in items or split.assignments.get(entry.item_id) is not DatasetSplit.test
        for entry in ground_truth.items
    ):
        raise ValueError("every OCR ground-truth item must belong to this frozen test split")
    runtime = engine.inspect_runtime(refresh=True)

    gt_by_page: dict[tuple[str, int], list[OCRGroundTruthItem]] = {}
    for entry in ground_truth.items:
        gt_by_page.setdefault((entry.item_id, entry.page_index), []).append(entry)
    page_records = []
    predicted_texts: list[str] = []
    truth_texts: list[str] = []
    total_cpu_seconds = 0.0
    total_wall_seconds = 0.0
    rss_bytes: int | None = None
    exact_totals = {"room_name": [0, 0], "dimension": [0, 0]}
    for (item_id, page_index), truth in sorted(gt_by_page.items()):
        item = items[item_id]
        if item.media_type == "application/pdf" or item.page_count != 1:
            raise ValueError("OCR evaluation currently requires single-page raster dataset items")
        if page_index >= item.page_count:
            raise ValueError("ground-truth page is outside the registered source")
        source_path = (
            registry.root
            / ground_truth.dataset_id
            / ground_truth.dataset_version
            / item.relative_path
        )
        prepared = prepare_image(source_path, source_reference=f"{item_id}:page:{page_index}")
        if prepared.source_digest != item.source_digest:
            raise ValueError("prepared OCR source digest differs from the frozen registry item")
        cpu_start, wall_start = time.process_time(), time.perf_counter()
        observations = engine.recognize(prepared, source_id=item.source_id, page_index=page_index)
        groups, _ = group_observations(observations)
        elapsed_cpu = time.process_time() - cpu_start
        elapsed_wall = time.perf_counter() - wall_start
        total_cpu_seconds += elapsed_cpu
        total_wall_seconds += elapsed_wall
        predicted = [group for group in groups if group.group_kind == "line"]
        predicted.sort(
            key=lambda group: (_center_y(group.geometry.points), _center_x(group.geometry.points))
        )
        truth_sorted = sorted(
            truth, key=lambda entry: ((entry.box[1] + entry.box[3]) / 2, entry.box[0])
        )
        truth_text = " ".join(entry.text for entry in truth_sorted)
        predicted_text = " ".join(group.raw_text for group in predicted)
        truth_texts.append(truth_text)
        predicted_texts.append(predicted_text)
        matches = _match_boxes(truth_sorted, predicted, iou_threshold)
        for kind in exact_totals:
            typed_truth = [
                (index, entry) for index, entry in enumerate(truth_sorted) if entry.kind == kind
            ]
            exact_totals[kind][1] += len(typed_truth)
            for truth_index, entry in typed_truth:
                candidate_indices = [
                    prediction_index
                    for matched_truth, prediction_index in matches
                    if matched_truth == truth_index
                ]
                if candidate_indices and _normalize(entry.text) == _normalize(
                    predicted[candidate_indices[0]].raw_text
                ):
                    exact_totals[kind][0] += 1
        page_records.append(
            {
                "item_id": item_id,
                "source_id": item.source_id,
                "source_digest": item.source_digest,
                "source_lineage": item.source_lineage,
                "page_index": page_index,
                "preprocessing_version": prepared.preprocessing_version,
                "cpu_seconds": elapsed_cpu,
                "wall_seconds": elapsed_wall,
                "ground_truth_count": len(truth_sorted),
                "prediction_count": len(predicted),
                "bbox_matches": len(matches),
                "bbox_match_pairs": matches,
            }
        )
        rss_bytes = _current_process_rss()
    gt_count = sum(len(entries) for entries in gt_by_page.values())
    bbox_matches = sum(int(page["bbox_matches"]) for page in page_records)
    pred_count = sum(int(page["prediction_count"]) for page in page_records)
    return {
        "dataset_id": dataset.dataset_id,
        "dataset_version": dataset.version,
        "dataset_manifest_digest": dataset.manifest_digest,
        "split_version": split.split_version,
        "split_digest": split.split_digest,
        "ground_truth_version": ground_truth.ground_truth_version,
        "ground_truth_digest": hashlib.sha256(ground_truth_bytes).hexdigest(),
        "reviewer_id": ground_truth.reviewer_id,
        "engine_version": runtime.engine_version,
        "engine_version_verified": runtime.engine_version_verified,
        "engine_binary_digest": runtime.engine_binary_digest,
        "engine_license": runtime.engine_license,
        "engine_license_verified": runtime.engine_license_verified,
        "language": runtime.language,
        "language_data_version": runtime.language_data_version,
        "language_data_version_verified": runtime.language_data_version_verified,
        "language_data_digest": runtime.language_data_digest,
        "language_data_license": runtime.language_data_license,
        "language_data_license_verified": runtime.language_data_license_verified,
        "preprocessing_versions": sorted(
            {str(page["preprocessing_version"]) for page in page_records}
        ),
        "cer": _error_rate(" ".join(truth_texts), " ".join(predicted_texts), word=False),
        "wer": _error_rate(" ".join(truth_texts), " ".join(predicted_texts), word=True),
        "room_label_exact_match_accuracy": _rate(exact_totals["room_name"]),
        "dimension_exact_match_accuracy": _rate(exact_totals["dimension"]),
        "bbox_precision": bbox_matches / pred_count if pred_count else 0.0,
        "bbox_recall": bbox_matches / gt_count if gt_count else 0.0,
        "bbox_iou_threshold": iou_threshold,
        "caller_cpu_seconds": total_cpu_seconds,
        "wall_seconds": total_wall_seconds,
        "process_rss_bytes_after_run": rss_bytes,
        "process_memory_note": (
            "Caller CPU excludes the Tesseract child. RSS is a post-page caller sample; "
            "child CPU/peak RSS need process-tree instrumentation."
        ),
        "pages": page_records,
    }


def _error_rate(reference: str, hypothesis: str, *, word: bool) -> float:
    first = reference.split() if word else list(reference)
    second = hypothesis.split() if word else list(hypothesis)
    if not first:
        return 0.0 if not second else 1.0
    previous = list(range(len(second) + 1))
    for row, value in enumerate(first, 1):
        current = [row]
        for column, other in enumerate(second, 1):
            current.append(
                min(current[-1] + 1, previous[column] + 1, previous[column - 1] + (value != other))
            )
        previous = current
    return previous[-1] / len(first)


def _box(item: OCRGroundTruthItem) -> tuple[float, float, float, float]:
    return item.box


def _group_box(group: object) -> tuple[float, float, float, float]:
    xs = [point.x for point in group.geometry.points]
    ys = [point.y for point in group.geometry.points]
    return min(xs), min(ys), max(xs), max(ys)


def _iou(
    first: tuple[float, float, float, float], second: tuple[float, float, float, float]
) -> float:
    left, top = max(first[0], second[0]), max(first[1], second[1])
    right, bottom = min(first[2], second[2]), min(first[3], second[3])
    intersection = max(0.0, right - left) * max(0.0, bottom - top)
    area_a = max(0.0, first[2] - first[0]) * max(0.0, first[3] - first[1])
    area_b = max(0.0, second[2] - second[0]) * max(0.0, second[3] - second[1])
    union = area_a + area_b - intersection
    return intersection / union if union else 0.0


def _match_boxes(
    truth: list[OCRGroundTruthItem], predicted: list[object], threshold: float
) -> list[tuple[int, int]]:
    candidates = sorted(
        (
            (_iou(_box(gt), _group_box(group)), i, j)
            for i, gt in enumerate(truth)
            for j, group in enumerate(predicted)
        ),
        reverse=True,
    )
    used_truth: set[int] = set()
    used_prediction: set[int] = set()
    pairs = []
    for score, i, j in candidates:
        if score < threshold:
            break
        if i not in used_truth and j not in used_prediction:
            used_truth.add(i)
            used_prediction.add(j)
            pairs.append((i, j))
    return pairs


def _rate(values: list[int]) -> float:
    return values[0] / values[1] if values[1] else 0.0


def _normalize(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip().casefold()


def _center_x(points: list[object]) -> float:
    return sum(point.x for point in points) / len(points)


def _center_y(points: list[object]) -> float:
    return sum(point.y for point in points) / len(points)


def _current_process_rss() -> int | None:
    try:
        import psutil  # type: ignore[import-not-found]
    except ImportError:
        return None
    return int(psutil.Process().memory_info().rss)
