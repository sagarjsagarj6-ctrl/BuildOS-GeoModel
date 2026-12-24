from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field

from uabi_contracts.jobs import ContractModel, JobStatus


class Problem(ContractModel):
    type: str
    title: str
    status: int = Field(ge=400, le=599)
    code: str
    detail: str
    request_id: str


class BlueprintResponse(ContractModel):
    blueprint_id: UUID
    source_digest: str = Field(pattern=r"^[a-f0-9]{64}$")
    media_type: Literal["image/png", "image/jpeg", "image/tiff", "application/pdf"]
    size_bytes: int = Field(gt=0)
    page_count: int = Field(gt=0)
    retention_policy: Literal["project_lifetime", "fixed_days"]
    retention_expires_at: datetime | None = None
    created_at: datetime


class JobResponse(ContractModel):
    job_id: UUID
    blueprint_id: UUID
    status: JobStatus
    attempt_count: int = Field(ge=0)
    created_at: datetime
    updated_at: datetime
    error: Problem | None = None
