"""Reproducible U-Net training and validation with immutable run lineage."""

from __future__ import annotations

import hashlib
import json
import os
import platform
import random
import tempfile
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np

from training.perception.segmentation import SegmentationClass, UNet, seed_everything

try:
    import torch
    from torch.utils.data import DataLoader
except ImportError:  # pragma: no cover - depends on optional training environment
    torch = None  # type: ignore[assignment]
    DataLoader = None  # type: ignore[assignment,misc]


@dataclass(frozen=True)
class TrainingConfig:
    epochs: int = 30
    batch_size: int = 4
    learning_rate: float = 0.0003
    weight_decay: float = 0.0001
    seed: int = 1234
    device: str = "cpu"
    workers: int = 0
    dice_weight: float = 0.5
    num_classes: int = len(SegmentationClass)
    channels: tuple[int, ...] = (32, 64, 128, 256)

    def __post_init__(self) -> None:
        if min(self.epochs, self.batch_size, self.num_classes) <= 0:
            raise ValueError("epochs, batch size, and class count must be positive")
        if self.num_classes != len(SegmentationClass):
            raise ValueError("UABI baseline uses the fixed seven-class taxonomy")
        if self.learning_rate <= 0 or self.weight_decay < 0 or self.workers < 0:
            raise ValueError("training optimizer and worker settings are invalid")
        if not 0 <= self.dice_weight <= 1 or self.seed < 0:
            raise ValueError("dice weight or random seed is invalid")


def _dice_loss(logits: Any, target: Any, classes: int) -> Any:
    valid = target != 255
    safe_target = target.masked_fill(~valid, 0)
    probabilities = torch.softmax(logits, dim=1)
    one_hot = torch.nn.functional.one_hot(safe_target, num_classes=classes).permute(0, 3, 1, 2)
    valid_channels = valid.unsqueeze(1)
    probabilities = probabilities * valid_channels
    one_hot = one_hot * valid_channels
    dimensions = (0, 2, 3)
    intersection = (probabilities * one_hot).sum(dim=dimensions)
    denominator = probabilities.sum(dim=dimensions) + one_hot.sum(dim=dimensions)
    present = one_hot.sum(dim=dimensions) > 0
    dice = (2 * intersection + 1e-6) / (denominator + 1e-6)
    return (1 - dice[present]).mean() if present.any() else logits.sum() * 0


def _metrics(confusion: Any) -> dict[str, Any]:
    matrix = confusion.to(torch.float64)
    true_positive = matrix.diag()
    support = matrix.sum(dim=1)
    predicted = matrix.sum(dim=0)
    union = support + predicted - true_positive
    iou = true_positive / union.clamp_min(1)
    precision = true_positive / predicted.clamp_min(1)
    recall = true_positive / support.clamp_min(1)
    f1 = 2 * precision * recall / (precision + recall).clamp_min(1e-12)
    return {
        "per_class": {
            SegmentationClass(index).name: {
                "iou": float(iou[index]),
                "precision": float(precision[index]),
                "recall": float(recall[index]),
                "f1": float(f1[index]),
                "support_pixels": int(support[index]),
            }
            for index in range(len(iou))
        },
        "mean_iou": float(iou.mean()),
    }


def _run_epoch(
    model: Any, loader: Any, *, device: str, optimizer: Any | None, dice_weight: float, classes: int
) -> tuple[float, dict[str, Any]]:
    training = optimizer is not None
    model.train(training)
    confusion = torch.zeros((classes, classes), dtype=torch.int64, device=device)
    loss_total = 0.0
    sample_count = 0
    for images, masks in loader:
        images, masks = images.to(device), masks.to(device)
        with torch.set_grad_enabled(training):
            logits = model(images)
            cross_entropy = torch.nn.functional.cross_entropy(logits, masks, ignore_index=255)
            loss = cross_entropy + dice_weight * _dice_loss(logits, masks, classes)
            if training:
                optimizer.zero_grad(set_to_none=True)
                loss.backward()
                optimizer.step()
        loss_total += float(loss.detach()) * images.shape[0]
        sample_count += images.shape[0]
        prediction = logits.argmax(dim=1)
        valid = masks != 255
        indices = masks[valid] * classes + prediction[valid]
        confusion += torch.bincount(indices, minlength=classes * classes).reshape(classes, classes)
    if sample_count == 0:
        raise ValueError("training or validation data loader is empty")
    return loss_total / sample_count, _metrics(confusion)


def _file_digest(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while chunk := stream.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def build_data_loaders(
    *,
    train_dataset: Any,
    validation_dataset: Any,
    test_dataset: Any,
    batch_size: int,
    seed: int,
    workers: int = 0,
) -> dict[str, Any]:
    """Build deterministic loaders; test batches remain separate from model selection."""
    if torch is None:
        raise RuntimeError("PyTorch is required for segmentation data loaders")
    if min(batch_size, seed + 1) <= 0 or workers < 0:
        raise ValueError("loader batch size, seed, and worker count are invalid")
    for dataset, expected in (
        (train_dataset, "train"),
        (validation_dataset, "validation"),
        (test_dataset, "test"),
    ):
        if getattr(getattr(dataset, "split", None), "value", None) != expected:
            raise ValueError(f"{expected} loader requires the matching frozen dataset split")
    generator = torch.Generator().manual_seed(seed)
    return {
        "train": DataLoader(
            train_dataset,
            batch_size=batch_size,
            shuffle=True,
            num_workers=workers,
            generator=generator,
        ),
        "validation": DataLoader(
            validation_dataset, batch_size=batch_size, shuffle=False, num_workers=workers
        ),
        "test": DataLoader(test_dataset, batch_size=batch_size, shuffle=False, num_workers=workers),
    }


def evaluate_frozen_test(
    model: Any, test_loader: Any, *, device: str, num_classes: int = len(SegmentationClass)
) -> dict[str, Any]:
    """Evaluate a final selected model once on a test loader, without optimizer updates."""
    if torch is None:
        raise RuntimeError("PyTorch is required for held-out evaluation")
    dataset = getattr(test_loader, "dataset", None)
    if getattr(getattr(dataset, "split", None), "value", None) != "test":
        raise ValueError("held-out evaluation requires the frozen test split")
    _, metrics = _run_epoch(
        model, test_loader, device=device, optimizer=None, dice_weight=0, classes=num_classes
    )
    return metrics


def train_unet(
    *,
    train_dataset: Any,
    validation_dataset: Any,
    output_dir: Path,
    dataset_id: str,
    dataset_version: str,
    dataset_manifest_digest: str,
    taxonomy_version: str,
    split_version: str,
    split_digest: str,
    known_limitations: list[str],
    config: TrainingConfig | None = None,
) -> dict[str, Any]:
    """Train on train/validation only and emit checkpoint plus a digest-bound run record."""
    if torch is None:
        raise RuntimeError("PyTorch is required for U-Net training")
    config = config or TrainingConfig()
    if config.device.startswith("cuda") and not torch.cuda.is_available():
        raise RuntimeError("requested CUDA device is unavailable")
    output_dir = output_dir.expanduser().resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    started_at = datetime.now(UTC)
    seed_everything(config.seed)
    random.seed(config.seed)
    torch.use_deterministic_algorithms(True, warn_only=True)
    if hasattr(torch.backends, "cudnn"):
        torch.backends.cudnn.benchmark = False
        torch.backends.cudnn.deterministic = True
    generator = torch.Generator().manual_seed(config.seed)
    train_loader = DataLoader(
        train_dataset,
        batch_size=config.batch_size,
        shuffle=True,
        num_workers=config.workers,
        generator=generator,
    )
    validation_loader = DataLoader(
        validation_dataset, batch_size=config.batch_size, shuffle=False, num_workers=config.workers
    )
    model = UNet(num_classes=config.num_classes, channels=config.channels).to(config.device)
    optimizer = torch.optim.AdamW(
        model.parameters(), lr=config.learning_rate, weight_decay=config.weight_decay
    )
    history: list[dict[str, Any]] = []
    for epoch in range(config.epochs):
        if hasattr(train_dataset, "set_epoch"):
            train_dataset.set_epoch(epoch)
        train_loss, train_metrics = _run_epoch(
            model,
            train_loader,
            device=config.device,
            optimizer=optimizer,
            dice_weight=config.dice_weight,
            classes=config.num_classes,
        )
        validation_loss, validation_metrics = _run_epoch(
            model,
            validation_loader,
            device=config.device,
            optimizer=None,
            dice_weight=config.dice_weight,
            classes=config.num_classes,
        )
        history.append(
            {
                "epoch": epoch + 1,
                "training_loss": train_loss,
                "training_metrics": train_metrics,
                "validation_loss": validation_loss,
                "validation_metrics": validation_metrics,
            }
        )
    lineage = {
        "dataset_id": dataset_id,
        "dataset_version": dataset_version,
        "dataset_manifest_digest": dataset_manifest_digest,
        "taxonomy_version": taxonomy_version,
        "split_version": split_version,
        "split_digest": split_digest,
        "config": asdict(config),
        "architecture": "uabi_unet_v1",
        "dependencies": {"torch": torch.__version__, "numpy": np.__version__},
        "runtime": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "device": config.device,
        },
        "random_seed": config.seed,
        "training_metrics": history[-1]["training_metrics"],
        "validation_metrics": history[-1]["validation_metrics"],
        "limitations": known_limitations,
    }
    payload = {"state_dict": model.cpu().state_dict(), "lineage": lineage, "model_version": "0.1.0"}
    checkpoint_path = output_dir / "unet-checkpoint.pt"
    with tempfile.NamedTemporaryFile(
        dir=output_dir, prefix=".checkpoint-", suffix=".tmp", delete=False
    ) as stream:
        temporary_path = Path(stream.name)
    try:
        torch.save(payload, temporary_path)
        os.replace(temporary_path, checkpoint_path)
    finally:
        temporary_path.unlink(missing_ok=True)
    record = {
        "schema_version": 1,
        "run_id": f"unet-{datetime.now(UTC).strftime('%Y%m%dT%H%M%S%fZ')}",
        "started_at": started_at.isoformat(),
        "completed_at": datetime.now(UTC).isoformat(),
        **lineage,
        "checkpoint_path": checkpoint_path.name,
        "checkpoint_digest": _file_digest(checkpoint_path),
        "history": history,
    }
    record_path = output_dir / f"{record['run_id']}.json"
    record_path.write_text(
        json.dumps(record, sort_keys=True, indent=2, default=str) + "\n", encoding="utf-8"
    )
    log_path = output_dir / "training.jsonl"
    with log_path.open("a", encoding="utf-8") as log:
        log.write(json.dumps({"run_id": record["run_id"], "history": history}, default=str) + "\n")
    return record
