"""Real-engine smoke test against an authored, rights-clear synthetic floor plan."""

import json
import os
import shutil
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageFont
from uabi_image_io.preprocessing import PreprocessConfig, prepare_image
from uabi_perception.ocr import OCRUnavailable, TesseractConfig, TesseractOCR


def test_real_tesseract_extracts_synthetic_floor_plan_words() -> None:
    if shutil.which("tesseract") is None:
        pytest.skip("real Tesseract integration requires an installed tesseract executable")

    canvas = Image.new("RGB", (1400, 900), "white")
    drawing = ImageDraw.Draw(canvas)
    ink = "black"
    # Deliberately authored test drawing; this is not a benchmark drawing or accuracy claim.
    drawing.rectangle((100, 100, 1300, 800), outline=ink, width=8)
    drawing.line((700, 100, 700, 800), fill=ink, width=8)
    drawing.line((700, 450, 1300, 450), fill=ink, width=8)
    font = _test_font(72)
    drawing.text((260, 260), "BEDROOM", fill=ink, font=font)
    drawing.text((850, 250), "KITCHEN", fill=ink, font=font)
    drawing.text((900, 550), "12 ft", fill=ink, font=font)
    prepared = prepare_image(
        np.asarray(canvas),
        config=PreprocessConfig(max_side=700, deskew=False, denoise=False, enhance_contrast=False),
        source_reference="synthetic-floor-plan-v1",
    )
    # A floor plan contains separated room labels; PSM 6 handles this layout better
    # than the adapter's generic sparse-text default (PSM 11).
    engine = TesseractOCR(TesseractConfig(page_segmentation_mode=6))
    try:
        runtime = engine.inspect_runtime(refresh=True)
    except OCRUnavailable as error:
        pytest.fail(f"Tesseract is installed but required eng language data is missing: {error}")
    observations = engine.recognize(prepared, source_id="synthetic-floor-plan-v1", page_index=0)
    assert observations, f"Tesseract {runtime.engine_version} returned no word observations"
    text = " ".join(observation.raw_text.upper() for observation in observations)
    assert "BEDROOM" in text
    assert "KITCHEN" in text
    assert any("12" in observation.raw_text for observation in observations)
    assert all(observation.engine_version == runtime.engine_version for observation in observations)
    assert all(observation.source_id == "synthetic-floor-plan-v1" for observation in observations)
    assert all(0 <= observation.confidence <= 1 for observation in observations)
    for observation in observations:
        assert len(observation.geometry.points) == 4
        xs = [point.x for point in observation.geometry.points]
        ys = [point.y for point in observation.geometry.points]
        assert min(xs) >= -1 and max(xs) <= prepared.source_width + 1
        assert min(ys) >= -1 and max(ys) <= prepared.source_height + 1
        processed_points = prepared.map_points_to_processed(
            [(point.x, point.y) for point in observation.geometry.points]
        )
        assert np.max(np.abs(processed_points - np.rint(processed_points))) <= 0.01

    evidence_path = os.environ.get("UABI_OCR_EVIDENCE_PATH")
    if evidence_path:
        evidence = {
            "captured_at_utc": datetime.now(UTC).isoformat(),
            "fixture": "authored synthetic floor plan, 1400x900 RGB",
            "source_id": "synthetic-floor-plan-v1",
            "source_digest": prepared.source_digest,
            "source_dimensions": [prepared.source_width, prepared.source_height],
            "processed_dimensions": [prepared.processed_width, prepared.processed_height],
            "preprocessing_version": prepared.preprocessing_version,
            "page_segmentation_mode": engine.config.page_segmentation_mode,
            "runtime": {
                "executable_path": str(runtime.executable_path),
                "engine_version": runtime.engine_version,
                "engine_version_verified": runtime.engine_version_verified,
                "engine_binary_digest": runtime.engine_binary_digest,
                "language": runtime.language,
                "language_data_version": runtime.language_data_version,
                "language_data_version_verified": runtime.language_data_version_verified,
                "language_data_digest": runtime.language_data_digest,
                "engine_license": runtime.engine_license,
                "engine_license_verified": runtime.engine_license_verified,
                "language_data_license": runtime.language_data_license,
                "language_data_license_verified": runtime.language_data_license_verified,
            },
            "observations": [observation.model_dump(mode="json") for observation in observations],
        }
        destination = Path(evidence_path)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(
            json.dumps(evidence, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )


def _test_font(size: int) -> ImageFont.ImageFont:
    candidates = ("C:/Windows/Fonts/arial.ttf", "arial.ttf", "DejaVuSans.ttf")
    for candidate in candidates:
        try:
            return ImageFont.truetype(candidate, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)
