import hashlib
import json
import os
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID, uuid4

from uabi_config.settings import Settings
from uabi_contracts.api import BlueprintResponse, JobResponse, Problem
from uabi_contracts.jobs import JobStatus
from uabi_image_io.inspection import InspectionResult


class BlueprintNotFound(Exception):
    pass


class JobNotFound(Exception):
    pass


class IdempotencyConflict(Exception):
    pass


class InvalidJobTransition(Exception):
    pass


class JobNotComplete(Exception):
    pass


class JobCancelled(Exception):
    pass


class JobFailed(Exception):
    def __init__(self, problem: Problem) -> None:
        super().__init__(problem.code)
        self.problem = problem


@dataclass(frozen=True)
class BlueprintSource:
    blueprint_id: UUID
    source_digest: str
    media_type: str
    page_count: int
    path: Path


class BlueprintRepository:
    def __init__(self, settings: Settings) -> None:
        self.retention_days = settings.retention_days
        self.data_dir = settings.data_dir.expanduser().resolve()
        self.source_dir = self.data_dir / "sources"
        self.staging_dir = self.data_dir / "staging"
        self.database_path = self.data_dir / "uabi.sqlite3"
        self.source_dir.mkdir(parents=True, exist_ok=True)
        self.staging_dir.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def _initialize(self) -> None:
        with closing(self._connect()) as connection:
            connection.execute("PRAGMA journal_mode = WAL")
            with connection:
                connection.executescript(
                    """
                    CREATE TABLE IF NOT EXISTS blueprints (
                        blueprint_id TEXT PRIMARY KEY,
                        tenant_id TEXT NOT NULL,
                        original_filename TEXT NOT NULL,
                        source_digest TEXT NOT NULL,
                        media_type TEXT NOT NULL,
                        size_bytes INTEGER NOT NULL CHECK (size_bytes > 0),
                        page_count INTEGER NOT NULL CHECK (page_count > 0),
                        retention_policy TEXT NOT NULL,
                        retention_expires_at TEXT,
                        created_at TEXT NOT NULL
                    );
                    CREATE INDEX IF NOT EXISTS ix_blueprints_tenant
                        ON blueprints (tenant_id, blueprint_id);
                    CREATE TABLE IF NOT EXISTS jobs (
                        job_id TEXT PRIMARY KEY,
                        blueprint_id TEXT NOT NULL REFERENCES blueprints(blueprint_id),
                        tenant_id TEXT NOT NULL,
                        idempotency_key TEXT NOT NULL,
                        request_fingerprint TEXT NOT NULL,
                        status TEXT NOT NULL,
                        attempt_count INTEGER NOT NULL DEFAULT 0 CHECK (attempt_count >= 0),
                        error_json TEXT,
                        result_json TEXT,
                        created_at TEXT NOT NULL,
                        updated_at TEXT NOT NULL,
                        UNIQUE (tenant_id, idempotency_key)
                    );
                    CREATE INDEX IF NOT EXISTS ix_jobs_tenant
                        ON jobs (tenant_id, job_id);
                    """
                )
                blueprint_columns = {
                    row["name"]
                    for row in connection.execute("PRAGMA table_info(blueprints)").fetchall()
                }
                if "retention_expires_at" not in blueprint_columns:
                    connection.execute(
                        "ALTER TABLE blueprints ADD COLUMN retention_expires_at TEXT"
                    )

    def new_staging_path(self) -> Path:
        return self.staging_dir / f"{uuid4().hex}.part"

    def register_blueprint(
        self,
        *,
        tenant_id: str,
        staged_path: Path,
        original_filename: str,
        source_digest: str,
        size_bytes: int,
        inspection: InspectionResult,
    ) -> BlueprintResponse:
        blueprint_id = uuid4()
        target_path = self.source_path(blueprint_id)
        created_at = datetime.now(UTC)
        target_path.parent.mkdir(parents=True, exist_ok=True)
        os.replace(staged_path, target_path)
        retention_expires_at = (
            created_at + timedelta(days=self.retention_days)
            if self.retention_days is not None
            else None
        )
        retention_policy = "fixed_days" if retention_expires_at is not None else "project_lifetime"

        try:
            with closing(self._connect()) as connection:
                with connection:
                    connection.execute(
                        """
                        INSERT INTO blueprints (
                            blueprint_id, tenant_id, original_filename, source_digest,
                            media_type, size_bytes, page_count, retention_policy,
                            retention_expires_at, created_at
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            str(blueprint_id),
                            tenant_id,
                            original_filename,
                            source_digest,
                            inspection.media_type,
                            size_bytes,
                            inspection.page_count,
                            retention_policy,
                            retention_expires_at.isoformat() if retention_expires_at else None,
                            created_at.isoformat(),
                        ),
                    )
        except sqlite3.Error:
            target_path.unlink(missing_ok=True)
            raise

        return BlueprintResponse(
            blueprint_id=blueprint_id,
            source_digest=source_digest,
            media_type=inspection.media_type,
            size_bytes=size_bytes,
            page_count=inspection.page_count,
            retention_policy=retention_policy,
            retention_expires_at=retention_expires_at,
            created_at=created_at,
        )

    def source_path(self, blueprint_id: UUID) -> Path:
        return self.source_dir / f"{blueprint_id.hex}.source"

    def get_blueprint_source(self, *, tenant_id: str, blueprint_id: UUID) -> BlueprintSource:
        with closing(self._connect()) as connection:
            row = connection.execute(
                "SELECT source_digest, media_type, page_count FROM blueprints "
                "WHERE blueprint_id = ? AND tenant_id = ?",
                (str(blueprint_id), tenant_id),
            ).fetchone()
        if row is None:
            raise BlueprintNotFound
        path = self.source_path(blueprint_id)
        if path.is_symlink() or not path.is_file():
            raise FileNotFoundError("immutable source blob is unavailable")
        return BlueprintSource(
            blueprint_id, row["source_digest"], row["media_type"], row["page_count"], path
        )

    def create_job(
        self,
        *,
        tenant_id: str,
        blueprint_id: UUID,
        idempotency_key: str,
    ) -> JobResponse:
        now = datetime.now(UTC)
        fingerprint = hashlib.sha256(f"analysis-v1:{blueprint_id}".encode("ascii")).hexdigest()

        with closing(self._connect()) as connection:
            with connection:
                connection.execute("BEGIN IMMEDIATE")
                blueprint = connection.execute(
                    "SELECT 1 FROM blueprints WHERE blueprint_id = ? AND tenant_id = ?",
                    (str(blueprint_id), tenant_id),
                ).fetchone()
                if blueprint is None:
                    raise BlueprintNotFound

                existing = connection.execute(
                    """
                    SELECT * FROM jobs
                    WHERE tenant_id = ? AND idempotency_key = ?
                    """,
                    (tenant_id, idempotency_key),
                ).fetchone()
                if existing is not None:
                    if existing["request_fingerprint"] != fingerprint:
                        raise IdempotencyConflict
                    return self._job_response(existing)

                job_id = uuid4()
                connection.execute(
                    """
                    INSERT INTO jobs (
                        job_id, blueprint_id, tenant_id, idempotency_key,
                        request_fingerprint, status, attempt_count, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, 0, ?, ?)
                    """,
                    (
                        str(job_id),
                        str(blueprint_id),
                        tenant_id,
                        idempotency_key,
                        fingerprint,
                        JobStatus.queued.value,
                        now.isoformat(),
                        now.isoformat(),
                    ),
                )
                row = connection.execute(
                    "SELECT * FROM jobs WHERE job_id = ?", (str(job_id),)
                ).fetchone()
                if row is None:
                    raise RuntimeError("The newly created job could not be loaded.")
                return self._job_response(row)

    def get_job(self, *, tenant_id: str, job_id: UUID) -> JobResponse:
        with closing(self._connect()) as connection:
            row = connection.execute(
                "SELECT * FROM jobs WHERE job_id = ? AND tenant_id = ?",
                (str(job_id), tenant_id),
            ).fetchone()
        if row is None:
            raise JobNotFound
        return self._job_response(row)

    def claim_job(self, job_id: UUID) -> bool:
        """Atomically transition one queued job to running for one worker only."""
        now = datetime.now(UTC).isoformat()
        with closing(self._connect()) as connection:
            with connection:
                connection.execute("BEGIN IMMEDIATE")
                changed = connection.execute(
                    "UPDATE jobs SET status = ?, attempt_count = attempt_count + 1, "
                    "updated_at = ? WHERE job_id = ? AND status = ?",
                    (JobStatus.running.value, now, str(job_id), JobStatus.queued.value),
                ).rowcount
        return changed == 1

    def get_job_result(self, *, tenant_id: str, job_id: UUID) -> dict[str, Any]:
        with closing(self._connect()) as connection:
            row = connection.execute(
                "SELECT * FROM jobs WHERE job_id = ? AND tenant_id = ?",
                (str(job_id), tenant_id),
            ).fetchone()
        if row is None:
            raise JobNotFound

        status = JobStatus(row["status"])
        if status in {JobStatus.queued, JobStatus.running}:
            raise JobNotComplete
        if status is JobStatus.cancelled:
            raise JobCancelled
        if status is JobStatus.failed:
            if row["error_json"] is None:
                raise RuntimeError("A failed job has no recorded error.")
            error = Problem.model_validate_json(row["error_json"])
            raise JobFailed(error)
        if row["result_json"] is None:
            raise RuntimeError("A successful job has no recorded result.")
        return json.loads(row["result_json"])

    def transition_job(
        self,
        *,
        job_id: UUID,
        status: JobStatus,
        error: Problem | None = None,
        result: dict[str, Any] | None = None,
    ) -> JobResponse:
        with closing(self._connect()) as connection:
            with connection:
                connection.execute("BEGIN IMMEDIATE")
                row = connection.execute(
                    "SELECT * FROM jobs WHERE job_id = ?", (str(job_id),)
                ).fetchone()
                if row is None:
                    raise JobNotFound

                current = JobStatus(row["status"])
                allowed = {
                    JobStatus.queued: {JobStatus.running, JobStatus.cancelled},
                    JobStatus.running: {
                        JobStatus.succeeded,
                        JobStatus.failed,
                        JobStatus.cancelled,
                    },
                    JobStatus.succeeded: set(),
                    JobStatus.failed: set(),
                    JobStatus.cancelled: set(),
                }
                if status not in allowed[current]:
                    raise InvalidJobTransition(f"{current.value}->{status.value}")
                if status is JobStatus.failed and error is None:
                    raise InvalidJobTransition("failed job requires an error")
                if status is JobStatus.succeeded and result is None:
                    raise InvalidJobTransition("successful job requires a result")
                if status is not JobStatus.failed and error is not None:
                    raise InvalidJobTransition("only failed jobs may carry an error")
                if status is not JobStatus.succeeded and result is not None:
                    raise InvalidJobTransition("only successful jobs may carry a result")

                now = datetime.now(UTC)
                attempt_count = row["attempt_count"] + int(status is JobStatus.running)
                connection.execute(
                    """
                    UPDATE jobs
                    SET status = ?, attempt_count = ?, error_json = ?,
                        result_json = ?, updated_at = ?
                    WHERE job_id = ?
                    """,
                    (
                        status.value,
                        attempt_count,
                        error.model_dump_json() if error is not None else None,
                        json.dumps(result, separators=(",", ":")) if result is not None else None,
                        now.isoformat(),
                        str(job_id),
                    ),
                )
                updated = connection.execute(
                    "SELECT * FROM jobs WHERE job_id = ?", (str(job_id),)
                ).fetchone()
                if updated is None:
                    raise RuntimeError("The transitioned job could not be loaded.")
                return self._job_response(updated)

    def _job_response(self, row: sqlite3.Row) -> JobResponse:
        error = Problem.model_validate_json(row["error_json"]) if row["error_json"] else None
        return JobResponse(
            job_id=UUID(row["job_id"]),
            blueprint_id=UUID(row["blueprint_id"]),
            status=JobStatus(row["status"]),
            attempt_count=row["attempt_count"],
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
            error=error,
        )
