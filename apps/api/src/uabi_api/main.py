import hashlib
import hmac
import logging
import re
from dataclasses import dataclass
from pathlib import Path, PureWindowsPath
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import BackgroundTasks, Depends, FastAPI, File, Header, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from starlette.types import ASGIApp, Message, Receive, Scope, Send
from uabi_config.logging import configure_logging
from uabi_config.settings import Settings
from uabi_contracts.api import BlueprintResponse, JobResponse, Problem
from uabi_contracts.jobs import JobStatus
from uabi_image_io.inspection import UploadInspectionError, inspect_file

from uabi_api.repository import (
    BlueprintNotFound,
    BlueprintRepository,
    IdempotencyConflict,
    JobCancelled,
    JobFailed,
    JobNotComplete,
    JobNotFound,
)
from uabi_api.worker import PerceptionWorker

logger = logging.getLogger("uabi.api")


@dataclass(frozen=True)
class Principal:
    tenant_id: str
    roles: frozenset[str]


class ApiProblemError(Exception):
    def __init__(self, status: int, code: str, title: str, detail: str) -> None:
        super().__init__(detail)
        self.status = status
        self.code = code
        self.title = title
        self.detail = detail


def _request_problem(request_id: str, error: ApiProblemError) -> Problem:
    return Problem(
        type=f"https://uabi.invalid/problems/{error.code}",
        title=error.title,
        status=error.status,
        code=error.code,
        detail=error.detail,
        request_id=request_id,
    )


def _problem_response(request_id: str, error: ApiProblemError) -> JSONResponse:
    problem = _request_problem(request_id, error)
    return JSONResponse(
        status_code=error.status,
        content=problem.model_dump(mode="json"),
        headers={"X-Request-ID": request_id},
    )


class RequestContextMiddleware:
    def __init__(self, app: ASGIApp, settings: Settings) -> None:
        self.app = app
        self.settings = settings

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = str(uuid4())
        scope.setdefault("state", {})["request_id"] = request_id

        async def send_with_request_id(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                headers.append((b"x-request-id", request_id.encode("ascii")))
                message["headers"] = headers
                logger.info(
                    "request.completed",
                    extra={
                        "request_id": request_id,
                        "method": scope["method"],
                        "path": scope["path"],
                        "status_code": message["status"],
                    },
                )
            await send(message)

        if scope["method"] == "POST" and scope["path"] == "/v1/blueprints":
            headers = dict(scope.get("headers", []))
            raw_content_length = headers.get(b"content-length")
            if raw_content_length is None:
                response = _problem_response(
                    request_id,
                    ApiProblemError(
                        411,
                        "content_length_required",
                        "Content length required",
                        "Blueprint uploads must include a Content-Length header.",
                    ),
                )
                await response(scope, receive, send_with_request_id)
                return
            if not raw_content_length.isdigit():
                response = _problem_response(
                    request_id,
                    ApiProblemError(
                        400,
                        "invalid_content_length",
                        "Invalid request",
                        "Content-Length is invalid.",
                    ),
                )
                await response(scope, receive, send_with_request_id)
                return
            max_request_bytes = (
                self.settings.max_upload_bytes + self.settings.max_request_overhead_bytes
            )
            if int(raw_content_length) > max_request_bytes:
                response = _problem_response(
                    request_id,
                    ApiProblemError(
                        413,
                        "upload_too_large",
                        "Upload too large",
                        "The request exceeds the configured upload limit.",
                    ),
                )
                await response(scope, receive, send_with_request_id)
                return

        await self.app(scope, receive, send_with_request_id)


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_repository(request: Request) -> BlueprintRepository:
    return request.app.state.repository


def get_principal(
    settings: Annotated[Settings, Depends(get_settings)],
    authorization: Annotated[str | None, Header()] = None,
) -> Principal:
    if settings.environment == "production":
        raise ApiProblemError(
            503,
            "identity_provider_not_configured",
            "Authentication unavailable",
            "A production OIDC identity adapter has not been configured.",
        )
    if settings.dev_bearer_token is None:
        raise ApiProblemError(
            503,
            "development_auth_not_configured",
            "Authentication unavailable",
            "Configure UABI_DEV_BEARER_TOKEN before using protected endpoints.",
        )
    if authorization is None:
        raise ApiProblemError(401, "unauthorized", "Unauthorized", "A bearer token is required.")
    scheme, separator, token = authorization.partition(" ")
    if (
        not separator
        or scheme.lower() != "bearer"
        or not hmac.compare_digest(token, settings.dev_bearer_token.get_secret_value())
    ):
        raise ApiProblemError(401, "unauthorized", "Unauthorized", "The bearer token is invalid.")
    return Principal(tenant_id=settings.dev_tenant_id, roles=frozenset({"tenant_admin"}))


def _safe_filename(filename: str | None) -> str:
    if filename is None:
        raise ApiProblemError(422, "filename_required", "Invalid upload", "A filename is required.")
    name = PureWindowsPath(filename.replace("/", "\\")).name
    name = "".join(
        character for character in name if ord(character) >= 32 and ord(character) != 127
    )
    name = name[:255].strip()
    if not name or name in {".", ".."}:
        raise ApiProblemError(422, "filename_required", "Invalid upload", "A filename is required.")
    return name


async def _stage_upload(
    upload: UploadFile,
    repository: BlueprintRepository,
    settings: Settings,
) -> tuple[Path, int, str]:
    staged_path = repository.new_staging_path()
    digest = hashlib.sha256()
    size_bytes = 0
    completed = False
    try:
        with staged_path.open("xb") as target:
            while chunk := await upload.read(64 * 1024):
                size_bytes += len(chunk)
                if size_bytes > settings.max_upload_bytes:
                    raise ApiProblemError(
                        413,
                        "upload_too_large",
                        "Upload too large",
                        "The file exceeds the configured upload limit.",
                    )
                digest.update(chunk)
                target.write(chunk)
        completed = True
    finally:
        if not completed:
            staged_path.unlink(missing_ok=True)
    if size_bytes == 0:
        staged_path.unlink(missing_ok=True)
        raise ApiProblemError(422, "empty_upload", "Invalid upload", "The uploaded file is empty.")
    return staged_path, size_bytes, digest.hexdigest()


def create_app(settings: Settings | None = None) -> FastAPI:
    app_settings = settings or Settings()
    configure_logging(app_settings.log_level)
    app = FastAPI(title="UABI API", version="1.0.0")
    app.state.settings = app_settings
    app.state.repository = BlueprintRepository(app_settings)
    app.state.perception_worker = PerceptionWorker(app_settings, app.state.repository)
    app.add_middleware(RequestContextMiddleware, settings=app_settings)

    @app.exception_handler(ApiProblemError)
    async def handle_api_problem(request: Request, error: ApiProblemError) -> JSONResponse:
        request_id = getattr(request.state, "request_id", str(uuid4()))
        return _problem_response(request_id, error)

    @app.exception_handler(RequestValidationError)
    async def handle_request_validation(
        request: Request, error: RequestValidationError
    ) -> JSONResponse:
        request_id = getattr(request.state, "request_id", str(uuid4()))
        return _problem_response(
            request_id,
            ApiProblemError(
                422,
                "invalid_request",
                "Invalid request",
                "The request does not match the endpoint contract.",
            ),
        )

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/v1/blueprints", response_model=BlueprintResponse, status_code=201)
    async def upload_blueprint(
        file: Annotated[UploadFile, File()],
        principal: Annotated[Principal, Depends(get_principal)],
        repository: Annotated[BlueprintRepository, Depends(get_repository)],
        config: Annotated[Settings, Depends(get_settings)],
    ) -> BlueprintResponse:
        staged_path: Path | None = None
        try:
            original_filename = _safe_filename(file.filename)
            staged_path, size_bytes, digest = await _stage_upload(file, repository, config)
            try:
                inspection = await run_in_threadpool(
                    inspect_file,
                    staged_path,
                    max_pages=config.max_pages,
                    max_pixels=config.max_pixels,
                    timeout_seconds=config.inspection_timeout_seconds,
                )
            except UploadInspectionError as error:
                raise ApiProblemError(
                    error.status_code,
                    error.code,
                    "Invalid upload",
                    error.detail,
                ) from error
            if file.content_type != inspection.media_type:
                raise ApiProblemError(
                    415,
                    "media_type_mismatch",
                    "Unsupported media type",
                    "The declared media type does not match the file contents.",
                )
            return repository.register_blueprint(
                tenant_id=principal.tenant_id,
                staged_path=staged_path,
                original_filename=original_filename,
                source_digest=digest,
                size_bytes=size_bytes,
                inspection=inspection,
            )
        finally:
            if staged_path is not None:
                staged_path.unlink(missing_ok=True)
            await file.close()

    @app.post(
        "/v1/blueprints/{blueprint_id}/analyze",
        response_model=JobResponse,
        status_code=202,
    )
    async def analyze_blueprint(
        blueprint_id: UUID,
        background_tasks: BackgroundTasks,
        principal: Annotated[Principal, Depends(get_principal)],
        repository: Annotated[BlueprintRepository, Depends(get_repository)],
        idempotency_key: Annotated[str, Header(alias="Idempotency-Key")],
    ) -> JobResponse:
        if (
            not idempotency_key
            or len(idempotency_key) > 128
            or re.fullmatch(r"[A-Za-z0-9._:-]+", idempotency_key) is None
        ):
            raise ApiProblemError(
                422,
                "invalid_idempotency_key",
                "Invalid request",
                "Idempotency-Key must be 1-128 safe ASCII characters.",
            )
        try:
            job = repository.create_job(
                tenant_id=principal.tenant_id,
                blueprint_id=blueprint_id,
                idempotency_key=idempotency_key,
            )
            if job.status is JobStatus.queued:
                background_tasks.add_task(
                    app.state.perception_worker.run, job.job_id, blueprint_id, principal.tenant_id
                )
            return job
        except BlueprintNotFound as error:
            raise ApiProblemError(
                404, "not_found", "Not found", "The blueprint was not found."
            ) from error
        except IdempotencyConflict as error:
            raise ApiProblemError(
                409,
                "idempotency_conflict",
                "Idempotency conflict",
                "This idempotency key was already used for a different request.",
            ) from error

    @app.get("/v1/jobs/{job_id}", response_model=JobResponse)
    async def get_job(
        job_id: UUID,
        principal: Annotated[Principal, Depends(get_principal)],
        repository: Annotated[BlueprintRepository, Depends(get_repository)],
    ) -> JobResponse:
        try:
            return repository.get_job(tenant_id=principal.tenant_id, job_id=job_id)
        except JobNotFound as error:
            raise ApiProblemError(
                404, "not_found", "Not found", "The job was not found."
            ) from error

    @app.get("/v1/jobs/{job_id}/results")
    async def get_job_results(
        job_id: UUID,
        principal: Annotated[Principal, Depends(get_principal)],
        repository: Annotated[BlueprintRepository, Depends(get_repository)],
    ) -> dict[str, object]:
        try:
            result = repository.get_job_result(tenant_id=principal.tenant_id, job_id=job_id)
        except JobNotFound as error:
            raise ApiProblemError(
                404, "not_found", "Not found", "The job was not found."
            ) from error
        except JobNotComplete as error:
            raise ApiProblemError(
                409,
                "job_not_complete",
                "Job not complete",
                "Results are available only after successful analysis.",
            ) from error
        except JobCancelled as error:
            raise ApiProblemError(
                410, "job_cancelled", "Job cancelled", "The analysis job was cancelled."
            ) from error
        except JobFailed as error:
            raise ApiProblemError(
                error.problem.status,
                error.problem.code,
                error.problem.title,
                error.problem.detail,
            ) from error
        return {"job_id": str(job_id), "status": JobStatus.succeeded.value, "result": result}

    return app


app = create_app()
