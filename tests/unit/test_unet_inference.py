import hashlib

import numpy as np
import pytest


def test_unet_checkpoint_serialization_and_cpu_inference(tmp_path) -> None:
    torch = pytest.importorskip("torch")
    from uabi_perception.inference import load_unet_checkpoint
    from uabi_perception.unet import UNet

    model = UNet(num_classes=7, channels=(8, 16))
    payload = {
        "state_dict": model.state_dict(),
        "model_version": "test",
        "lineage": {
            "dataset_id": "rights-cleared-fixture",
            "dataset_version": "1.0.0",
            "dataset_manifest_digest": "a" * 64,
            "taxonomy_version": "0.1.0",
            "split_version": "1.0.0",
            "split_digest": "b" * 64,
            "config": {"num_classes": 7, "channels": (8, 16)},
            "architecture": "uabi_unet_v1",
            "dependencies": {"torch": torch.__version__},
            "runtime": {"python": "test"},
            "random_seed": 1,
            "training_metrics": {"loss": 1.0},
            "validation_metrics": {"loss": 1.0},
            "limitations": ["software-only serialization fixture"],
        },
    }
    path = tmp_path / "fixture-checkpoint.pt"
    torch.save(payload, path)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    inference = load_unet_checkpoint(path, expected_digest=digest, device="cpu")
    labels, confidence = inference.predict_with_confidence(np.full((64, 64, 3), 255, np.uint8))
    assert labels.shape == (64, 64)
    assert confidence.shape == (64, 64)
    assert inference.checkpoint_digest == digest


def test_unet_rejects_checkpoint_digest_mismatch(tmp_path) -> None:
    pytest.importorskip("torch")
    from uabi_perception.inference import InvalidCheckpoint, load_unet_checkpoint

    path = tmp_path / "bad.pt"
    path.write_bytes(b"not-a-checkpoint")
    with pytest.raises(InvalidCheckpoint, match="digest"):
        load_unet_checkpoint(path, expected_digest="a" * 64)
