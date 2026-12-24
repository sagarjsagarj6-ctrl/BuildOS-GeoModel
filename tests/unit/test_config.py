from datetime import datetime

from fastapi.testclient import TestClient
from uabi_api.main import create_app
from uabi_config.logging import JsonFormatter
from uabi_config.settings import Settings

from tests.helpers import make_png, upload


def test_settings_expose_bounded_local_upload_defaults(tmp_path) -> None:
    settings = Settings(data_dir=tmp_path)

    assert settings.max_upload_bytes == 25 * 1024 * 1024
    assert settings.max_pages == 50
    assert settings.max_pixels == 100_000_000
    assert settings.data_dir == tmp_path


def test_json_logging_includes_request_id_without_extras() -> None:
    import json
    import logging

    record = logging.LogRecord(
        name="uabi.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="request.completed",
        args=(),
        exc_info=None,
    )
    record.request_id = "request-123"

    entry = json.loads(JsonFormatter().format(record))

    assert entry["request_id"] == "request-123"
    assert entry["message"] == "request.completed"


def test_production_mode_fails_closed_without_oidc_adapter(tmp_path) -> None:
    app = create_app(
        Settings(
            data_dir=tmp_path,
            environment="production",
            dev_bearer_token="not-a-production-token",
        )
    )

    with TestClient(app) as client:
        response = client.get("/v1/jobs/00000000-0000-0000-0000-000000000001")

    assert response.status_code == 503
    assert response.json()["code"] == "identity_provider_not_configured"


def test_configured_retention_is_recorded_on_uploaded_blueprint(tmp_path) -> None:
    settings = Settings(
        data_dir=tmp_path,
        environment="test",
        dev_bearer_token="test-token",
        retention_days=30,
    )

    with TestClient(create_app(settings)) as client:
        response = upload(
            client,
            {"Authorization": "Bearer test-token"},
            make_png(),
            "floor.png",
        )

    body = response.json()
    created_at = datetime.fromisoformat(body["created_at"].replace("Z", "+00:00"))
    expires_at = datetime.fromisoformat(body["retention_expires_at"].replace("Z", "+00:00"))
    assert response.status_code == 201
    assert body["retention_policy"] == "fixed_days"
    assert (expires_at - created_at).days == 30
