"""Lineage-checked, CPU-capable U-Net checkpoint loading."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import numpy as np
from pydantic import BaseModel, Field

from uabi_perception.unet import UNet

try:
    import torch
except ImportError:  # pragma: no cover - optional runtime dependency
    torch = None  # type: ignore[assignment]


class ModelUnavailable(RuntimeError):
    """No verified trained segmentation checkpoint is available."""


class InvalidCheckpoint(RuntimeError):
    """Checkpoint bytes or required data lineage failed validation."""


class CheckpointLineage(BaseModel):
    dataset_id: str = Field(min_length=1)
    dataset_version: str = Field(pattern=r"^\d+\.\d+\.\d+$")
    dataset_manifest_digest: str = Field(pattern=r"^[a-f0-9]{64}$")
    taxonomy_version: str = Field(min_length=1)
    split_version: str = Field(pattern=r"^\d+\.\d+\.\d+$")
    split_digest: str = Field(pattern=r"^[a-f0-9]{64}$")
    config: dict[str, Any]
    architecture: str
    dependencies: dict[str, str]
    runtime: dict[str, str]
    random_seed: int = Field(ge=0)
    training_metrics: dict[str, float]
    validation_metrics: dict[str, float]
    limitations: list[str]


class SegmentationInference:
    def __init__(
        self, model: Any, *, checkpoint_digest: str, model_version: str, device: str
    ) -> None:
        self.model = model
        self.checkpoint_digest = checkpoint_digest
        self.model_version = model_version
        self.device = device

    def predict_with_confidence(self, image: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        if torch is None:
            raise ModelUnavailable("PyTorch is not installed in this inference environment")
        if image.ndim != 3 or image.shape[2] != 3 or image.dtype != np.uint8:
            raise ValueError("inference image must be uint8 BGR")
        tensor = torch.from_numpy(np.ascontiguousarray(image[:, :, ::-1].transpose(2, 0, 1)))
        tensor = tensor.to(device=self.device, dtype=torch.float32).div_(255).unsqueeze(0)
        self.model.eval()
        with torch.inference_mode():
            probabilities = torch.softmax(self.model(tensor), dim=1)[0]
            confidence, labels = probabilities.max(dim=0)
        return labels.cpu().numpy().astype(np.uint8), confidence.cpu().numpy().astype(np.float32)


def load_unet_checkpoint(
    checkpoint_path: Path, *, expected_digest: str, device: str = "cpu"
) -> SegmentationInference:
    if torch is None:
        raise ModelUnavailable("PyTorch is not installed in this inference environment")
    if not checkpoint_path.is_file():
        raise ModelUnavailable("no trained segmentation checkpoint is configured")
    digest = hashlib.sha256(checkpoint_path.read_bytes()).hexdigest()
    if digest != expected_digest:
        raise InvalidCheckpoint("checkpoint digest does not match configured digest")
    if device.startswith("cuda") and not torch.cuda.is_available():
        raise ModelUnavailable("requested CUDA device is unavailable")
    try:
        payload = torch.load(checkpoint_path, map_location="cpu", weights_only=True)
    except Exception as error:
        raise InvalidCheckpoint("checkpoint could not be safely loaded") from error
    if not isinstance(payload, dict) or not isinstance(payload.get("state_dict"), dict):
        raise InvalidCheckpoint("checkpoint lacks its model state")
    try:
        lineage = CheckpointLineage.model_validate(payload.get("lineage"))
        if lineage.architecture != "uabi_unet_v1":
            raise ValueError("unsupported model architecture")
        model_config = lineage.config
        model = UNet(
            in_channels=int(model_config.get("in_channels", 3)),
            num_classes=int(model_config.get("num_classes", 7)),
            channels=tuple(model_config.get("channels", (32, 64, 128, 256))),
        )
        model.load_state_dict(payload["state_dict"], strict=True)
        model.to(device)
    except (ValueError, TypeError, RuntimeError) as error:
        raise InvalidCheckpoint("checkpoint lineage or model weights are invalid") from error
    return SegmentationInference(
        model,
        checkpoint_digest=digest,
        model_version=str(payload.get("model_version", "unknown")),
        device=device,
    )
