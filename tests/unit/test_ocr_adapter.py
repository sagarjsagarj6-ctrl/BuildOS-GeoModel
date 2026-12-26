import sys
from types import SimpleNamespace

import numpy as np
import pytest
from uabi_image_io.preprocessing import PreparedImage
from uabi_perception.ocr import (
    OCRFailure,
    OCRUnavailable,
    TesseractConfig,
    TesseractOCR,
    TesseractRuntimeInfo,
)


def _prepared() -> PreparedImage:
    return PreparedImage(
        np.zeros((50, 50, 3), dtype=np.uint8),
        100,
        100,
        "source",
        "d" * 64,
        np.asarray([[0.5, 0, 0], [0, 0.5, 0], [0, 0, 1.0]]),
        np.asarray([[2, 0, 0], [0, 2, 0], [0, 0, 1.0]]),
    )


def test_ocr_missing_executable_is_explicit(monkeypatch) -> None:
    monkeypatch.setattr("uabi_perception.ocr.shutil.which", lambda executable: None)
    with pytest.raises(OCRUnavailable, match="unavailable"):
        TesseractOCR().recognize(_prepared(), source_id="source-1", page_index=0)


def test_ocr_timeout_is_explicit(monkeypatch) -> None:
    monkeypatch.setattr("uabi_perception.ocr.shutil.which", lambda executable: sys.executable)
    monkeypatch.setattr(
        "uabi_perception.ocr.subprocess.run",
        lambda *args, **kwargs: (_ for _ in ()).throw(
            __import__("subprocess").TimeoutExpired("t", 1)
        ),
    )
    with pytest.raises(OCRFailure, match="time limit"):
        TesseractOCR().inspect_runtime()


def test_malformed_tsv_is_explicit() -> None:
    runtime = TesseractRuntimeInfo(
        executable_path=__import__("pathlib").Path(sys.executable),
        engine_version="5.5.3",
        engine_version_verified=True,
        engine_binary_digest="a" * 64,
        tessdata_dir=__import__("pathlib").Path("."),
        language="eng",
        language_data_path=__import__("pathlib").Path("eng.traineddata"),
        language_data_version="unverified",
        language_data_version_verified=False,
        language_data_digest="b" * 64,
        engine_license="unverified",
        language_data_license="unverified",
        engine_license_verified=False,
        language_data_license_verified=False,
    )
    with pytest.raises(OCRFailure, match="malformed TSV"):
        TesseractOCR._parse_tsv(
            b"level\tleft\ttop\twidth\theight\tconf\ttext\n5\tbad\t2\t3\t4\t90\tRoom\n",
            _prepared(),
            "source-1",
            0,
            runtime,
        )


def test_missing_language_data_is_explicit(monkeypatch) -> None:
    monkeypatch.setattr("uabi_perception.ocr.shutil.which", lambda _: sys.executable)
    monkeypatch.setattr(
        "uabi_perception.ocr.subprocess.run",
        lambda *a, **k: SimpleNamespace(returncode=0, stdout=b"tesseract 5.5.3\n", stderr=b""),
    )
    engine = TesseractOCR(TesseractConfig())
    monkeypatch.setattr(engine, "_find_tessdata_dir", lambda executable: None)
    with pytest.raises(OCRUnavailable, match="language-data directory"):
        engine.inspect_runtime()
