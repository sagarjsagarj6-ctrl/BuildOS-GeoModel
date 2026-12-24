from uuid import UUID

import pytest
from uabi_api.repository import InvalidJobTransition
from uabi_contracts.api import Problem
from uabi_contracts.jobs import JobStatus

from tests.helpers import make_png, upload


def create_queued_job(client, auth_headers) -> UUID:
    uploaded = upload(client, auth_headers, make_png(), "floor.png").json()
    response = client.post(
        f"/v1/blueprints/{uploaded['blueprint_id']}/analyze",
        headers={**auth_headers, "Idempotency-Key": "job-transition"},
    )
    return UUID(response.json()["job_id"])


def test_job_transition_requires_result_and_terminal_states_are_immutable(
    client, auth_headers
) -> None:
    repository = client.app.state.repository
    job_id = create_queued_job(client, auth_headers)
    running = repository.transition_job(job_id=job_id, status=JobStatus.running)
    assert running.status is JobStatus.running
    assert running.attempt_count == 1

    with pytest.raises(InvalidJobTransition, match="successful job requires a result"):
        repository.transition_job(job_id=job_id, status=JobStatus.succeeded)

    succeeded = repository.transition_job(
        job_id=job_id,
        status=JobStatus.succeeded,
        result={"observations": []},
    )
    assert succeeded.status is JobStatus.succeeded
    assert repository.get_job_result(tenant_id="tenant-a", job_id=job_id) == {"observations": []}

    with pytest.raises(InvalidJobTransition, match="succeeded->running"):
        repository.transition_job(job_id=job_id, status=JobStatus.running)


def test_failed_job_records_and_exposes_a_structured_error(client, auth_headers) -> None:
    repository = client.app.state.repository
    job_id = create_queued_job(client, auth_headers)
    repository.transition_job(job_id=job_id, status=JobStatus.running)
    failure = Problem(
        type="https://uabi.invalid/problems/analysis-failed",
        title="Analysis failed",
        status=502,
        code="analysis_failed",
        detail="The analysis worker failed.",
        request_id="request-test",
    )

    failed = repository.transition_job(
        job_id=job_id,
        status=JobStatus.failed,
        error=failure,
    )
    response = client.get(f"/v1/jobs/{job_id}", headers=auth_headers)
    results = client.get(f"/v1/jobs/{job_id}/results", headers=auth_headers)

    assert failed.error == failure
    assert response.json()["error"]["code"] == "analysis_failed"
    assert results.status_code == 502
    assert results.json()["code"] == "analysis_failed"
