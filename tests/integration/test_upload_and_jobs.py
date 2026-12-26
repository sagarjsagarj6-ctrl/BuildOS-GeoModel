from __future__ import annotations

import hashlib
from uuid import UUID

from uabi_image_io.inspection import inspect_file

from tests.helpers import make_pdf, make_png, upload


def test_upload_preserves_original_and_returns_provenance(client, auth_headers) -> None:
    source = make_png()

    response = upload(client, auth_headers, source, "floor.png")

    assert response.status_code == 201
    body = response.json()
    assert body["media_type"] == "image/png"
    assert body["source_digest"] == hashlib.sha256(source).hexdigest()
    assert body["page_count"] == 1
    assert body["retention_policy"] == "project_lifetime"
    assert body["retention_expires_at"] is None
    source_path = client.app.state.repository.source_path(UUID(body["blueprint_id"]))
    assert source_path.read_bytes() == source


def test_upload_rejects_bad_signature_with_problem_response(client, auth_headers) -> None:
    response = upload(client, auth_headers, b"not a png", "floor.png")

    assert response.status_code == 422
    assert response.json()["code"] == "invalid_file"
    assert response.json()["request_id"]


def test_upload_rejects_mime_mismatch(client, auth_headers) -> None:
    response = upload(client, auth_headers, make_png(), "floor.png", "application/pdf")

    assert response.status_code == 415
    assert response.json()["code"] == "media_type_mismatch"


def test_upload_rejects_multipage_pdf_over_configured_page_limit(
    client, auth_headers, settings
) -> None:
    settings.max_pages = 1

    response = upload(client, auth_headers, make_pdf(page_count=2), "plans.pdf", "application/pdf")

    assert response.status_code == 413
    assert response.json()["code"] == "page_limit_exceeded"


def test_upload_requires_authorization(client) -> None:
    response = upload(client, {}, make_png(), "floor.png")

    assert response.status_code == 401
    assert response.json()["code"] == "unauthorized"


def test_upload_filename_cannot_escape_source_storage(client, auth_headers) -> None:
    source = make_png()

    response = upload(client, auth_headers, source, r"..\..\outside.png")

    assert response.status_code == 201
    source_path = client.app.state.repository.source_path(UUID(response.json()["blueprint_id"]))
    assert source_path.parent == client.app.state.repository.source_dir
    assert source_path.read_bytes() == source


def test_analysis_job_fails_explicitly_when_model_is_unavailable(client, auth_headers) -> None:
    source = make_png()
    uploaded = upload(client, auth_headers, source, "floor.png").json()
    blueprint_id = uploaded["blueprint_id"]
    headers = {**auth_headers, "Idempotency-Key": "analysis-floor-1"}

    first = client.post(f"/v1/blueprints/{blueprint_id}/analyze", headers=headers)
    second = client.post(f"/v1/blueprints/{blueprint_id}/analyze", headers=headers)

    assert first.status_code == 202
    assert second.status_code == 202
    assert first.json()["job_id"] == second.json()["job_id"]
    assert first.json()["status"] == "queued"
    source_path = client.app.state.repository.source_path(UUID(blueprint_id))
    assert source_path.read_bytes() == source
    status = client.get(f"/v1/jobs/{first.json()['job_id']}", headers=auth_headers)
    assert status.json()["status"] == "failed"
    assert status.json()["error"]["code"] == "model_unavailable"
    results = client.get(f"/v1/jobs/{first.json()['job_id']}/results", headers=auth_headers)
    assert results.status_code == 503
    assert results.json()["code"] == "model_unavailable"


def test_idempotency_key_cannot_be_reused_for_another_blueprint(client, auth_headers) -> None:
    first_blueprint = upload(client, auth_headers, make_png(), "one.png").json()
    second_blueprint = upload(client, auth_headers, make_png(), "two.png").json()
    headers = {**auth_headers, "Idempotency-Key": "same-key"}

    first = client.post(
        f"/v1/blueprints/{first_blueprint['blueprint_id']}/analyze", headers=headers
    )
    second = client.post(
        f"/v1/blueprints/{second_blueprint['blueprint_id']}/analyze", headers=headers
    )

    assert first.status_code == 202
    assert second.status_code == 409
    assert second.json()["code"] == "idempotency_conflict"


def test_wrong_tenant_cannot_read_blueprint(client, auth_headers, settings) -> None:
    repository = client.app.state.repository
    staged_path = repository.new_staging_path()
    source = make_png()
    staged_path.write_bytes(source)
    inspection = inspect_file(
        staged_path,
        max_pages=settings.max_pages,
        max_pixels=settings.max_pixels,
        timeout_seconds=settings.inspection_timeout_seconds,
    )
    other_blueprint = repository.register_blueprint(
        tenant_id="tenant-b",
        staged_path=staged_path,
        original_filename="other-tenant.png",
        source_digest=hashlib.sha256(source).hexdigest(),
        size_bytes=len(source),
        inspection=inspection,
    )

    response = client.post(
        f"/v1/blueprints/{other_blueprint.blueprint_id}/analyze",
        headers={**auth_headers, "Idempotency-Key": "cross-tenant"},
    )

    assert response.status_code == 404
    assert response.json()["code"] == "not_found"


def test_upload_rejects_oversized_content_before_storing(client, auth_headers, settings) -> None:
    settings.max_upload_bytes = 16

    response = upload(client, auth_headers, make_png(), "floor.png")

    assert response.status_code == 413
    assert response.json()["code"] == "upload_too_large"
    assert not any(client.app.state.repository.source_dir.iterdir())


def test_upload_rejects_image_over_pixel_limit(client, auth_headers, settings) -> None:
    settings.max_pixels = 50

    response = upload(client, auth_headers, make_png(width=12, height=8), "floor.png")

    assert response.status_code == 413
    assert response.json()["code"] == "pixel_limit_exceeded"


def test_invalid_pdf_is_rejected_and_not_persisted(client, auth_headers) -> None:
    response = upload(
        client, auth_headers, b"%PDF-1.7\nnot a document", "broken.pdf", "application/pdf"
    )

    assert response.status_code == 422
    assert response.json()["code"] == "invalid_file"
    assert not any(client.app.state.repository.source_dir.iterdir())


def test_upload_accepts_valid_multipage_pdf_and_records_page_count(client, auth_headers) -> None:
    response = upload(client, auth_headers, make_pdf(page_count=2), "plans.pdf", "application/pdf")

    assert response.status_code == 201
    assert response.json()["page_count"] == 2
