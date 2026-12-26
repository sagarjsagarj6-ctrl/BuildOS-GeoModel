"""Tesseract CLI adapter with observed runtime and language-data provenance."""

from __future__ import annotations

import csv
import hashlib
import io
import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

import cv2
from uabi_contracts.perception import OCRObservation, PerceptionGeometry, PerceptionPoint
from uabi_image_io.preprocessing import PreparedImage


class OCRUnavailable(RuntimeError):
    """No executable or requested language data is available."""


class OCRFailure(RuntimeError):
    """The OCR engine failed or returned malformed output."""


@dataclass(frozen=True)
class TesseractConfig:
    executable: str = "tesseract"
    language: str = "eng"
    page_segmentation_mode: int = 11
    timeout_seconds: float = 30.0
    tessdata_dir: Path | None = None
    expected_engine_digest: str | None = None
    expected_language_data_digest: str | None = None
    language_data_version: str = "unverified"
    engine_license: str = "unverified"
    language_data_license: str = "unverified"
    engine_license_verified: bool = False
    language_data_license_verified: bool = False

    def __post_init__(self) -> None:
        if not self.executable or not self.language or self.timeout_seconds <= 0:
            raise ValueError("OCR executable, language, and timeout must be configured")
        if not 0 <= self.page_segmentation_mode <= 13:
            raise ValueError("Tesseract page segmentation mode must be between 0 and 13")
        for digest in (self.expected_engine_digest, self.expected_language_data_digest):
            if digest is not None and re.fullmatch(r"[a-f0-9]{64}", digest) is None:
                raise ValueError("configured OCR artifact digests must be lowercase SHA-256")


@dataclass(frozen=True)
class TesseractRuntimeInfo:
    executable_path: Path
    engine_version: str
    engine_version_verified: bool
    engine_binary_digest: str
    tessdata_dir: Path
    language: str
    language_data_path: Path
    language_data_version: str
    language_data_version_verified: bool
    language_data_digest: str
    engine_license: str
    language_data_license: str
    engine_license_verified: bool
    language_data_license_verified: bool


class TesseractOCR:
    """OCR invocation without temporary source-image files or text interpretation."""

    def __init__(self, config: TesseractConfig | None = None) -> None:
        self.config = config or TesseractConfig()
        self._runtime: TesseractRuntimeInfo | None = None

    def available(self) -> bool:
        return shutil.which(self.config.executable) is not None

    def inspect_runtime(self, *, refresh: bool = False) -> TesseractRuntimeInfo:
        """Execute version/language probes and hash the exact executable/data files."""
        if self._runtime is not None and not refresh:
            return self._runtime
        executable_text = shutil.which(self.config.executable)
        if executable_text is None:
            raise OCRUnavailable("configured Tesseract executable is unavailable")
        executable = Path(executable_text).resolve()
        if not executable.is_file():
            raise OCRUnavailable("resolved Tesseract executable is not a regular file")
        version_result = self._run([str(executable), "--version"])
        version_text = (version_result.stdout + version_result.stderr).decode(
            "utf-8", errors="replace"
        )
        match = re.search(r"(?im)^\s*tesseract\s+v?(\d+(?:\.\d+){1,3})", version_text)
        if version_result.returncode != 0 or match is None:
            raise OCRFailure("Tesseract did not report a parseable engine version")
        engine_version = match.group(1)
        engine_digest = _sha256_file(executable)
        if (
            self.config.expected_engine_digest is not None
            and engine_digest != self.config.expected_engine_digest
        ):
            raise OCRFailure("Tesseract executable digest differs from the installation manifest")

        tessdata_dir = self._find_tessdata_dir(executable)
        if tessdata_dir is None:
            raise OCRUnavailable("Tesseract language-data directory could not be located")
        language_data = tessdata_dir / f"{self.config.language}.traineddata"
        if language_data.is_symlink() or not language_data.is_file():
            raise OCRUnavailable(
                f"requested Tesseract language data {self.config.language!r} is unavailable"
            )
        langs_result = self._run(
            [str(executable), "--list-langs", "--tessdata-dir", str(tessdata_dir)]
        )
        langs_text = (langs_result.stdout + langs_result.stderr).decode("utf-8", errors="replace")
        available_languages = {line.strip() for line in langs_text.splitlines()[1:] if line.strip()}
        if langs_result.returncode != 0 or self.config.language not in available_languages:
            raise OCRUnavailable(
                f"Tesseract does not list requested language {self.config.language!r}"
            )
        language_digest = _sha256_file(language_data)
        if (
            self.config.expected_language_data_digest is not None
            and language_digest != self.config.expected_language_data_digest
        ):
            raise OCRFailure("language-data digest differs from the installation manifest")
        language_data_version_verified = (
            self.config.language_data_version != "unverified"
            and self.config.expected_language_data_digest is not None
        )
        info = TesseractRuntimeInfo(
            executable_path=executable,
            engine_version=engine_version,
            engine_version_verified=True,
            engine_binary_digest=engine_digest,
            tessdata_dir=tessdata_dir,
            language=self.config.language,
            language_data_path=language_data.resolve(),
            language_data_version=self.config.language_data_version,
            language_data_version_verified=language_data_version_verified,
            language_data_digest=language_digest,
            engine_license=self.config.engine_license,
            language_data_license=self.config.language_data_license,
            engine_license_verified=(
                self.config.engine_license_verified
                and self.config.expected_engine_digest is not None
            ),
            language_data_license_verified=(
                self.config.language_data_license_verified
                and self.config.expected_language_data_digest is not None
            ),
        )
        self._runtime = info
        return info

    def recognize(
        self, prepared: PreparedImage, *, source_id: str, page_index: int
    ) -> list[OCRObservation]:
        runtime = self.inspect_runtime()
        ok, encoded = cv2.imencode(".png", prepared.pixels)
        if not ok:
            raise OCRFailure("prepared image could not be encoded for OCR")
        command = [
            str(runtime.executable_path),
            "stdin",
            "stdout",
            "--tessdata-dir",
            str(runtime.tessdata_dir),
            "-l",
            runtime.language,
            "--psm",
            str(self.config.page_segmentation_mode),
            "tsv",
        ]
        completed = self._run(command, input_bytes=encoded.tobytes())
        if completed.returncode != 0:
            raise OCRFailure("Tesseract returned a failure status")
        return self._parse_tsv(completed.stdout, prepared, source_id, page_index, runtime)

    def _find_tessdata_dir(self, executable: Path) -> Path | None:
        candidates: list[Path] = []
        if self.config.tessdata_dir is not None:
            candidates.append(self.config.tessdata_dir.expanduser())
        env_prefix = os.environ.get("TESSDATA_PREFIX")
        if env_prefix:
            candidates.extend([Path(env_prefix), Path(env_prefix) / "tessdata"])
        candidates.extend(
            [
                executable.parent / "tessdata",
                executable.parent.parent / "tessdata",
                executable.parent.parent / "share" / "tessdata",
                executable.parent.parent / "share" / "tesseract-ocr" / "5" / "tessdata",
                Path("C:/Program Files/Tesseract-OCR/tessdata"),
                Path("/usr/share/tesseract-ocr/5/tessdata"),
                Path("/usr/share/tesseract-ocr/4.00/tessdata"),
                Path("/usr/share/tessdata"),
            ]
        )
        for candidate in candidates:
            if candidate.is_symlink():
                continue
            resolved = candidate.resolve()
            if resolved.is_dir() and (resolved / f"{self.config.language}.traineddata").is_file():
                return resolved
        return None

    def _run(
        self, command: list[str], *, input_bytes: bytes | None = None
    ) -> subprocess.CompletedProcess:
        try:
            return subprocess.run(
                command,
                input=input_bytes,
                capture_output=True,
                timeout=self.config.timeout_seconds,
                check=False,
                shell=False,
                env={
                    key: os.environ[key]
                    for key in ("PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "TESSDATA_PREFIX")
                    if key in os.environ
                },
            )
        except subprocess.TimeoutExpired as error:
            raise OCRFailure("Tesseract exceeded its configured time limit") from error
        except OSError as error:
            raise OCRUnavailable("configured Tesseract executable could not be started") from error

    @staticmethod
    def _parse_tsv(
        output: bytes,
        prepared: PreparedImage,
        source_id: str,
        page_index: int,
        runtime: TesseractRuntimeInfo,
    ) -> list[OCRObservation]:
        try:
            rows = csv.DictReader(io.StringIO(output.decode("utf-8")), delimiter="\t")
            observations: list[OCRObservation] = []
            for row in rows:
                text = row.get("text", "")
                if not text.strip():
                    continue
                left, top = int(row["left"]), int(row["top"])
                width, height = int(row["width"]), int(row["height"])
                if width <= 0 or height <= 0:
                    continue
                source_points = prepared.map_points_to_source(
                    [
                        (left, top),
                        (left + width, top),
                        (left + width, top + height),
                        (left, top + height),
                    ]
                )
                confidence = float(row["conf"])
                observations.append(
                    OCRObservation(
                        raw_text=text,
                        geometry=PerceptionGeometry(
                            kind="polygon",
                            points=[
                                PerceptionPoint(x=float(x), y=float(y)) for x, y in source_points
                            ],
                        ),
                        source_id=source_id,
                        source_digest=prepared.source_digest,
                        source_page_index=page_index,
                        confidence=max(0.0, min(1.0, confidence / 100.0)),
                        engine_name="tesseract",
                        engine_version=runtime.engine_version,
                        engine_version_verified=runtime.engine_version_verified,
                        engine_binary_digest=runtime.engine_binary_digest,
                        language=runtime.language,
                        language_data_version=runtime.language_data_version,
                        language_data_version_verified=runtime.language_data_version_verified,
                        language_data_digest=runtime.language_data_digest,
                        engine_license=runtime.engine_license,
                        language_data_license=runtime.language_data_license,
                        license_verified=(
                            runtime.engine_license_verified
                            and runtime.language_data_license_verified
                        ),
                        preprocessing_version=prepared.preprocessing_version,
                        block_id=_optional_int(row.get("block_num")),
                        paragraph_id=_optional_int(row.get("par_num")),
                        line_id=_optional_int(row.get("line_num")),
                        word_index=_optional_int(row.get("word_num")),
                    )
                )
        except (UnicodeDecodeError, KeyError, TypeError, ValueError) as error:
            raise OCRFailure("Tesseract returned malformed TSV output") from error
        return observations


def _optional_int(value: str | None) -> int | None:
    return int(value) if value not in (None, "") else None


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    try:
        with path.open("rb") as stream:
            while chunk := stream.read(1024 * 1024):
                digest.update(chunk)
    except OSError as error:
        raise OCRFailure("Tesseract runtime artifact could not be hashed") from error
    return digest.hexdigest()
