from uuid import uuid4

import pytest
from pydantic import ValidationError
from uabi_contracts.api import BlueprintResponse, JobResponse, Problem
from uabi_contracts.jobs import JobStatus


def test_job_status_contract_exposes_only_defined_states() -> None:
    assert {status.value for status in JobStatus} == {
        "queued",
        "running",
        "succeeded",
        "failed",
        "cancelled",
    }


def test_problem_contract_requires_http_and_machine_readable_error() -> None:
    problem = Problem(
        type="https://uabi.invalid/problems/invalid-upload",
        title="Invalid upload",
        status=415,
        code="unsupported_media_type",
        detail="The file format is not supported.",
        request_id="request-1",
    )

    assert problem.status == 415
    assert problem.code == "unsupported_media_type"
    with pytest.raises(ValidationError):
        Problem(
            type="about:blank",
            title="Bad",
            status=500,
            code="internal",
            detail="Internal error",
        )


def test_blueprint_response_keeps_source_identity_and_retention() -> None:
    response = BlueprintResponse(
        blueprint_id=uuid4(),
        source_digest="a" * 64,
        media_type="image/png",
        size_bytes=123,
        page_count=1,
        retention_policy="project_lifetime",
        created_at="2026-12-24T00:00:00Z",
    )

    assert response.source_digest == "a" * 64
    assert response.retention_policy == "project_lifetime"
    with pytest.raises(ValidationError):
        BlueprintResponse(
            blueprint_id=uuid4(),
            source_digest="not-a-digest",
            media_type="image/png",
            size_bytes=123,
            page_count=1,
            retention_policy="project_lifetime",
            created_at="2026-12-24T00:00:00Z",
        )


def test_job_response_does_not_hide_terminal_error() -> None:
    response = JobResponse(
        job_id=uuid4(),
        blueprint_id=uuid4(),
        status=JobStatus.failed,
        attempt_count=1,
        created_at="2026-12-24T00:00:00Z",
        updated_at="2026-12-24T00:00:01Z",
        error=Problem(
            type="https://uabi.invalid/problems/analysis-failed",
            title="Analysis failed",
            status=500,
            code="analysis_failed",
            detail="The analysis could not be completed.",
            request_id="request-1",
        ),
    )

    assert response.error is not None
    assert response.error.code == "analysis_failed"
