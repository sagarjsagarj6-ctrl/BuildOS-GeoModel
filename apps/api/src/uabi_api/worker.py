"""Bounded in-process async-job worker for available Phase 3 perception components."""

from __future__ import annotations

from uuid import UUID

import cv2
import numpy as np
from uabi_config.settings import Settings
from uabi_contracts.api import Problem
from uabi_contracts.jobs import JobStatus
from uabi_contracts.perception import (
    OCRRuntimeMetadata,
    PerceptionElement,
    PerceptionGeometry,
    PerceptionPoint,
    PerceptionResult,
    Uncertainty,
)
from uabi_image_io.preprocessing import PreprocessConfig, UnusableImage, prepare_image
from uabi_perception.grouping import group_observations
from uabi_perception.inference import InvalidCheckpoint, ModelUnavailable, load_unet_checkpoint
from uabi_perception.ocr import OCRFailure, OCRUnavailable, TesseractConfig, TesseractOCR

from uabi_api.repository import BlueprintRepository, JobNotFound


class PerceptionWorker:
    def __init__(self, settings: Settings, repository: BlueprintRepository) -> None:
        self.settings = settings
        self.repository = repository

    def run(self, job_id: UUID, blueprint_id: UUID, tenant_id: str) -> None:
        try:
            job = self.repository.get_job(tenant_id=tenant_id, job_id=job_id)
            if job.blueprint_id != blueprint_id or job.status is not JobStatus.queued:
                return
            if not self.repository.claim_job(job_id):
                return
            source = self.repository.get_blueprint_source(
                tenant_id=tenant_id, blueprint_id=blueprint_id
            )
            if source.media_type == "application/pdf" or source.page_count != 1:
                self._fail(
                    job_id,
                    "unsupported_source_pages",
                    422,
                    "This worker currently supports one-page raster sources only.",
                )
                return
            if (
                self.settings.perception_checkpoint is None
                or not self.settings.perception_checkpoint_digest
            ):
                self._fail(
                    job_id,
                    "model_unavailable",
                    503,
                    "A lineage-checked segmentation checkpoint is not configured.",
                )
                return
            try:
                model = load_unet_checkpoint(
                    self.settings.perception_checkpoint,
                    expected_digest=self.settings.perception_checkpoint_digest,
                    device=self.settings.perception_device,
                )
            except ModelUnavailable as error:
                self._fail(job_id, "model_unavailable", 503, str(error))
                return
            except InvalidCheckpoint:
                self._fail(
                    job_id,
                    "invalid_checkpoint",
                    503,
                    "Configured model checkpoint failed digest or lineage validation.",
                )
                return
            try:
                prepared = prepare_image(
                    source.path,
                    config=PreprocessConfig(
                        max_pixels=self.settings.max_pixels,
                        max_bytes=self.settings.max_upload_bytes,
                    ),
                    source_reference=f"{blueprint_id}:page:0",
                )
            except UnusableImage:
                self._fail(
                    job_id,
                    "unusable_image",
                    422,
                    "The source raster could not be prepared for perception.",
                )
                return
            if prepared.source_digest != source.source_digest:
                self._fail(
                    job_id,
                    "source_integrity_failure",
                    500,
                    "The immutable source digest did not match the registered source.",
                )
                return
            segmentation, confidence = model.predict_with_confidence(prepared.pixels)
            ocr_engine = TesseractOCR(
                TesseractConfig(
                    executable=self.settings.ocr_executable,
                    language=self.settings.ocr_language,
                    timeout_seconds=self.settings.ocr_timeout_seconds,
                    tessdata_dir=self.settings.ocr_tessdata_dir,
                    expected_engine_digest=self.settings.ocr_expected_engine_digest,
                    expected_language_data_digest=self.settings.ocr_expected_language_data_digest,
                    language_data_version=self.settings.ocr_language_data_version,
                    engine_license=self.settings.ocr_engine_license,
                    language_data_license=self.settings.ocr_language_data_license,
                    engine_license_verified=self.settings.ocr_engine_license_verified,
                    language_data_license_verified=self.settings.ocr_language_data_license_verified,
                )
            )
            observations = ocr_engine.recognize(prepared, source_id=str(blueprint_id), page_index=0)
            text_groups, text_interpretations = group_observations(observations)
            ocr_runtime = ocr_engine.inspect_runtime()
            elements = self._elements(
                segmentation,
                confidence,
                prepared,
                source_id=str(blueprint_id),
                model_name="uabi-unet",
                model_version=model.model_version,
                checkpoint_digest=model.checkpoint_digest,
            )
            result = PerceptionResult(
                source_id=str(blueprint_id),
                source_digest=source.source_digest,
                source_page_index=0,
                source_width=prepared.source_width,
                source_height=prepared.source_height,
                preprocessing_version=prepared.preprocessing_version,
                model_name="uabi-unet",
                model_version=model.model_version,
                checkpoint_digest=model.checkpoint_digest,
                elements=elements,
                ocr_observations=observations,
                text_groups=text_groups,
                text_interpretations=text_interpretations,
                ocr_runtime=OCRRuntimeMetadata(
                    executable_path=str(ocr_runtime.executable_path),
                    engine_version=ocr_runtime.engine_version,
                    engine_version_verified=ocr_runtime.engine_version_verified,
                    engine_binary_digest=ocr_runtime.engine_binary_digest,
                    tessdata_path=str(ocr_runtime.tessdata_dir),
                    language=ocr_runtime.language,
                    language_data_version=ocr_runtime.language_data_version,
                    language_data_version_verified=ocr_runtime.language_data_version_verified,
                    language_data_digest=ocr_runtime.language_data_digest,
                    engine_license=ocr_runtime.engine_license,
                    language_data_license=ocr_runtime.language_data_license,
                    engine_license_verified=ocr_runtime.engine_license_verified,
                    language_data_license_verified=ocr_runtime.language_data_license_verified,
                ),
                warnings=prepared.warnings,
            )
            self.repository.transition_job(
                job_id=job_id, status=JobStatus.succeeded, result=result.model_dump(mode="json")
            )
        except (OCRUnavailable, OCRFailure) as error:
            self._fail(
                job_id,
                "ocr_unavailable" if isinstance(error, OCRUnavailable) else "ocr_failed",
                503,
                str(error),
            )
        except FileNotFoundError:
            self._fail(
                job_id,
                "source_unavailable",
                500,
                "The immutable source blob is unavailable to the analysis worker.",
            )
        except JobNotFound:
            return
        except Exception:
            self._fail(
                job_id,
                "analysis_failed",
                500,
                "The perception worker failed without producing a result.",
            )

    def _fail(self, job_id: UUID, code: str, status: int, detail: str) -> None:
        try:
            self.repository.transition_job(
                job_id=job_id,
                status=JobStatus.failed,
                error=Problem(
                    type=f"https://uabi.invalid/problems/{code}",
                    title="Analysis failed",
                    status=status,
                    code=code,
                    detail=detail,
                    request_id=str(job_id),
                ),
            )
        except (JobNotFound, ValueError):
            return

    @staticmethod
    def _elements(
        segmentation: np.ndarray,
        confidence: np.ndarray,
        prepared: object,
        *,
        source_id: str,
        model_name: str,
        model_version: str,
        checkpoint_digest: str,
    ) -> list[PerceptionElement]:
        from uabi_image_io.preprocessing import PreparedImage

        if not isinstance(prepared, PreparedImage):
            raise TypeError("prepared image is invalid")
        class_names = {1: "wall", 2: "door", 3: "window", 4: "room", 5: "column", 6: "stair"}
        elements: list[PerceptionElement] = []
        for class_id, class_name in class_names.items():
            binary = np.asarray(segmentation == class_id, dtype=np.uint8)
            contours, _ = cv2.findContours(binary, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            for contour in contours:
                if len(contour) < 3:
                    continue
                simplified = cv2.approxPolyDP(contour, 1.5, True).reshape((-1, 2))
                if len(simplified) < 3:
                    x, y, width, height = cv2.boundingRect(contour)
                    simplified = np.asarray(
                        [
                            [x, y],
                            [x + max(1, width - 1), y],
                            [x + max(1, width - 1), y + max(1, height - 1)],
                            [x, y + max(1, height - 1)],
                        ]
                    )
                source_points = prepared.map_points_to_source(simplified)
                region = np.zeros(segmentation.shape, dtype=np.uint8)
                cv2.drawContours(region, [contour], -1, 1, thickness=cv2.FILLED)
                score = float(np.mean(confidence[region != 0])) if np.any(region) else 0.0
                elements.append(
                    PerceptionElement(
                        element_type="segmentation",
                        predicted_class=class_name,
                        geometry=PerceptionGeometry(
                            kind="polygon",
                            points=[
                                PerceptionPoint(x=float(x), y=float(y)) for x, y in source_points
                            ],
                        ),
                        source_id=source_id,
                        source_digest=prepared.source_digest,
                        source_page_index=0,
                        confidence=score,
                        uncertainty=Uncertainty(
                            score=1.0 - score, reasons=["unreviewed_model_prediction"]
                        ),
                        model_name=model_name,
                        model_version=model_version,
                        checkpoint_digest=checkpoint_digest,
                        preprocessing_version=prepared.preprocessing_version,
                        review_required=True,
                    )
                )
        return elements
