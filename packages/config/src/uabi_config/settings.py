from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="UABI_",
        env_file=".env",
        extra="ignore",
        validate_assignment=True,
    )

    environment: Literal["development", "test", "production"] = "development"
    data_dir: Path = Path(".uabi/data")
    dev_bearer_token: SecretStr | None = None
    dev_tenant_id: str = "local"
    log_level: str = "INFO"
    max_upload_bytes: int = Field(default=25 * 1024 * 1024, gt=0)
    max_request_overhead_bytes: int = Field(default=1024 * 1024, gt=0)
    max_pages: int = Field(default=50, gt=0)
    max_pixels: int = Field(default=100_000_000, gt=0)
    inspection_timeout_seconds: float = Field(default=5.0, gt=0)
    retention_days: int | None = Field(default=None, gt=0)
    perception_checkpoint: Path | None = None
    perception_checkpoint_digest: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")
    perception_device: str = "cpu"
    ocr_executable: str = "tesseract"
    ocr_language: str = "eng"
    ocr_tessdata_dir: Path | None = None
    ocr_expected_engine_digest: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")
    ocr_expected_language_data_digest: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")
    ocr_language_data_version: str = "unverified"
    ocr_engine_license: str = "unverified"
    ocr_language_data_license: str = "unverified"
    ocr_engine_license_verified: bool = False
    ocr_language_data_license_verified: bool = False
    ocr_timeout_seconds: float = Field(default=30.0, gt=0)
