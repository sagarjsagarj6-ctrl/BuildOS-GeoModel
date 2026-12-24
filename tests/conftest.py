from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from uabi_api.main import create_app
from uabi_config.settings import Settings


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(
        data_dir=tmp_path / "uabi-data",
        environment="test",
        dev_bearer_token="test-token",
        dev_tenant_id="tenant-a",
        max_upload_bytes=1024 * 1024,
        max_pages=4,
        max_pixels=1_000_000,
        inspection_timeout_seconds=5,
    )


@pytest.fixture
def client(settings: Settings) -> Iterator[TestClient]:
    with TestClient(create_app(settings)) as test_client:
        yield test_client


@pytest.fixture
def auth_headers() -> dict[str, str]:
    return {"Authorization": "Bearer test-token"}
