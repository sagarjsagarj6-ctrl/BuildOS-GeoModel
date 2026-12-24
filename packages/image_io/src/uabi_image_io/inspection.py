import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

MediaType = Literal["image/png", "image/jpeg", "image/tiff", "application/pdf"]


class FrameSize(BaseModel):
    model_config = ConfigDict(extra="forbid")

    width: float = Field(gt=0)
    height: float = Field(gt=0)


class InspectionResult(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    media_type: MediaType
    page_count: int = Field(gt=0)
    frames: list[FrameSize]

    @model_validator(mode="after")
    def validate_frame_count(self) -> "InspectionResult":
        if len(self.frames) != self.page_count:
            raise ValueError("inspection must report dimensions for every page")
        return self


class ProbeResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ok: bool
    inspection: InspectionResult | None = None
    status_code: int | None = None
    code: str | None = None
    detail: str | None = None


class UploadInspectionError(Exception):
    def __init__(self, status_code: int, code: str, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.code = code
        self.detail = detail


def _inspector_environment() -> dict[str, str]:
    inherited_keys = ("PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "LANG", "LC_ALL")
    environment = {key: os.environ[key] for key in inherited_keys if key in os.environ}
    environment["PYTHONNOUSERSITE"] = "1"
    return environment


def inspect_file(
    file_path: Path,
    *,
    max_pages: int,
    max_pixels: int,
    timeout_seconds: float,
) -> InspectionResult:
    command = [
        sys.executable,
        "-m",
        "uabi_image_io.probe",
        str(file_path),
        str(max_pages),
        str(max_pixels),
    ]
    try:
        completed = subprocess.run(
            command,
            check=False,
            capture_output=True,
            text=True,
            encoding="utf-8",
            env=_inspector_environment(),
            timeout=timeout_seconds,
        )
    except subprocess.TimeoutExpired as exc:
        raise UploadInspectionError(
            422, "inspection_timeout", "The file could not be inspected within the time limit."
        ) from exc
    except OSError as exc:
        raise RuntimeError("The isolated file inspector could not be started.") from exc

    if completed.returncode != 0:
        raise RuntimeError("The isolated file inspector exited unexpectedly.")

    try:
        response = ProbeResponse.model_validate_json(completed.stdout)
    except ValidationError as exc:
        raise RuntimeError("The isolated file inspector returned an invalid response.") from exc

    if not response.ok:
        raise UploadInspectionError(
            response.status_code or 422,
            response.code or "invalid_file",
            response.detail or "The uploaded file could not be validated.",
        )
    if response.inspection is None:
        raise RuntimeError("The isolated file inspector omitted its inspection result.")
    return response.inspection


def probe_file(file_path: Path, max_pages: int, max_pixels: int) -> ProbeResponse:
    from uabi_image_io.probe import inspect_in_child

    try:
        return ProbeResponse(ok=True, inspection=inspect_in_child(file_path, max_pages, max_pixels))
    except UploadInspectionError as exc:
        return ProbeResponse(
            ok=False,
            status_code=exc.status_code,
            code=exc.code,
            detail=exc.detail,
        )


def probe_response_json(response: ProbeResponse) -> str:
    return json.dumps(response.model_dump(mode="json"), separators=(",", ":"))
