import hashlib
import json
import os
import re
import shutil
import uuid
from collections.abc import Iterable, Mapping
from datetime import UTC, datetime
from pathlib import Path

from pydantic import ValidationError
from uabi_image_io.inspection import UploadInspectionError, inspect_file

from training.datasets.schemas import (
    DatasetItemInput,
    DatasetManifest,
    DatasetManifestItem,
    DatasetRemoval,
    DatasetSplit,
    DatasetUse,
    PageDimensions,
    SourceKind,
)
from training.datasets.splits import DatasetSplitManifest, create_split_manifest

_MEDIA_TYPES = {
    b"\x89PNG\r\n\x1a\n": ("image/png", ".png"),
    b"\xff\xd8\xff": ("image/jpeg", ".jpg"),
    b"II*\x00": ("image/tiff", ".tif"),
    b"MM\x00*": ("image/tiff", ".tif"),
    b"%PDF-": ("application/pdf", ".pdf"),
}
_CHUNK_SIZE = 1024 * 1024


class InvalidDataset(ValueError):
    """Raised when dataset input cannot safely enter the registry."""


class RightsRejected(InvalidDataset):
    """Raised when an item's documented rights do not authorize its intended use."""


class UnsupportedDatasetFile(InvalidDataset):
    """Raised when file content is not a supported image or PDF."""


class DatasetVersionExists(InvalidDataset):
    """Raised when an immutable dataset version already exists."""


class DatasetManifestError(InvalidDataset):
    """Raised when a stored manifest is malformed or fails integrity checks."""


def _canonical_json(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode(
        "utf-8"
    )


def _media_type_and_suffix(header: bytes) -> tuple[str, str]:
    for signature, result in _MEDIA_TYPES.items():
        if header.startswith(signature):
            return result
    raise UnsupportedDatasetFile("file content is not a supported PNG, JPEG, TIFF, or PDF")


def _manifest_digest(
    dataset_id: str,
    version: str,
    parent_version: str | None,
    created_by: str,
    items: list[DatasetManifestItem],
    removals: list[DatasetRemoval],
) -> str:
    payload = {
        "schema_version": 1,
        "dataset_id": dataset_id,
        "version": version,
        "parent_version": parent_version,
        "created_by": created_by,
        "items": [
            item.model_dump(mode="json") for item in sorted(items, key=lambda entry: entry.item_id)
        ],
        "removals": [
            removal.model_dump(mode="json")
            for removal in sorted(removals, key=lambda entry: (entry.item_id, entry.source_digest))
        ],
    }
    return hashlib.sha256(_canonical_json(payload)).hexdigest()


class DatasetRegistry:
    """Filesystem registry for immutable, rights-checked dataset versions."""

    def __init__(
        self,
        root: Path,
        *,
        max_item_bytes: int,
        max_pages: int,
        max_pixels: int,
        inspection_timeout_seconds: float,
    ) -> None:
        if min(max_item_bytes, max_pages, max_pixels) <= 0 or inspection_timeout_seconds <= 0:
            raise ValueError("dataset inspection limits must be positive")
        self.root = root.expanduser().resolve()
        self.max_item_bytes = max_item_bytes
        self.max_pages = max_pages
        self.max_pixels = max_pixels
        self.inspection_timeout_seconds = inspection_timeout_seconds
        self.root.mkdir(parents=True, exist_ok=True)

    def create_version(
        self,
        *,
        dataset_id: str,
        version: str,
        created_by: str,
        items: Iterable[DatasetItemInput],
        parent_version: str | None = None,
        removals: Iterable[DatasetRemoval] = (),
    ) -> DatasetManifest:
        if not re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,99}", dataset_id):
            raise InvalidDataset("dataset_id must be a lowercase safe identifier")
        if not re.fullmatch(r"\d+\.\d+\.\d+", version):
            raise InvalidDataset("version must use semantic version format")
        if not created_by or len(created_by) > 200:
            raise InvalidDataset("created_by must be a non-empty actor identifier")
        inputs = list(items)
        removal_entries = list(removals)
        if not inputs:
            raise InvalidDataset("a dataset version must contain at least one item")
        if len({item.item_id for item in inputs}) != len(inputs):
            raise InvalidDataset("item_id values must be unique within a dataset version")
        if parent_version is not None:
            self._validate_identity(dataset_id, parent_version)
            if parent_version == version:
                raise InvalidDataset("a dataset version cannot be its own parent")
            parent_manifest = self.load_manifest(dataset_id, parent_version)
        else:
            parent_manifest = None
        if parent_manifest is None and removal_entries:
            raise InvalidDataset("removal history requires a parent dataset version")

        dataset_dir = self.root / dataset_id
        version_dir = dataset_dir / version
        if dataset_dir.is_symlink() or version_dir.is_symlink():
            raise InvalidDataset("dataset registry paths must not be symbolic links")
        if version_dir.exists():
            raise DatasetVersionExists(f"dataset version {dataset_id}@{version} already exists")
        dataset_dir.mkdir(parents=True, exist_ok=True)
        if not dataset_dir.resolve().is_relative_to(self.root):
            raise InvalidDataset("dataset path resolves outside the registry")
        existing_versions = [
            path
            for path in dataset_dir.iterdir()
            if path.is_dir() and (path / "manifest.json").is_file()
        ]
        if existing_versions and parent_manifest is None:
            raise InvalidDataset("subsequent dataset versions must identify their parent")
        stage_dir = dataset_dir / f".{version}.staging-{uuid.uuid4().hex}"
        stage_dir.mkdir()
        items_dir = stage_dir / "items"

        manifest_items: list[DatasetManifestItem] = []
        try:
            items_dir.mkdir()
            for item in sorted(inputs, key=lambda entry: entry.item_id):
                self._validate_rights(item)
                source = item.source_file.expanduser()
                if source.is_symlink() or not source.is_file():
                    raise InvalidDataset(f"source for item {item.item_id!r} must be a regular file")

                try:
                    source_size = source.stat().st_size
                except OSError as error:
                    raise InvalidDataset(
                        f"source for item {item.item_id!r} is unavailable"
                    ) from error
                if source_size <= 0 or source_size > self.max_item_bytes:
                    raise InvalidDataset(
                        f"source for item {item.item_id!r} must be between 1 and "
                        f"{self.max_item_bytes} bytes"
                    )

                with source.open("rb") as source_stream:
                    media_type, suffix = _media_type_and_suffix(source_stream.read(8))
                    source_stream.seek(0)
                    relative_path = f"items/{item.item_id}{suffix}"
                    destination = stage_dir / relative_path
                    digest = hashlib.sha256()
                    size_bytes = 0
                    with destination.open("xb") as destination_stream:
                        while chunk := source_stream.read(_CHUNK_SIZE):
                            digest.update(chunk)
                            size_bytes += len(chunk)
                            if size_bytes > self.max_item_bytes:
                                raise InvalidDataset(
                                    f"source for item {item.item_id!r} exceeds the configured "
                                    "size limit"
                                )
                            destination_stream.write(chunk)

                try:
                    inspection = inspect_file(
                        destination,
                        max_pages=self.max_pages,
                        max_pixels=self.max_pixels,
                        timeout_seconds=self.inspection_timeout_seconds,
                    )
                except UploadInspectionError as error:
                    raise UnsupportedDatasetFile(
                        f"item {item.item_id!r} failed file validation: {error.code}"
                    ) from error
                if inspection.media_type != media_type:
                    raise UnsupportedDatasetFile(
                        f"item {item.item_id!r} signature and decoded file type differ"
                    )
                manifest_items.append(
                    DatasetManifestItem(
                        item_id=item.item_id,
                        source_id=item.source_id,
                        source_digest=digest.hexdigest(),
                        media_type=media_type,
                        relative_path=relative_path,
                        size_bytes=size_bytes,
                        source_kind=item.source_kind,
                        provenance=item.provenance,
                        rights=item.rights,
                        intended_uses=item.intended_uses,
                        building_id=item.building_id,
                        source_lineage=item.source_lineage,
                        page_count=inspection.page_count,
                        page_dimensions=[
                            PageDimensions(width=frame.width, height=frame.height)
                            for frame in inspection.frames
                        ],
                    )
                )

            created_at = datetime.now(UTC)
            self._validate_removals(
                parent_manifest=parent_manifest,
                manifest_items=manifest_items,
                removals=removal_entries,
            )
            manifest = DatasetManifest(
                dataset_id=dataset_id,
                version=version,
                parent_version=parent_version,
                created_by=created_by,
                created_at=created_at,
                items=manifest_items,
                removals=removal_entries,
                manifest_digest=_manifest_digest(
                    dataset_id,
                    version,
                    parent_version,
                    created_by,
                    manifest_items,
                    removal_entries,
                ),
            )
            manifest_path = stage_dir / "manifest.json"
            manifest_path.write_text(
                json.dumps(manifest.model_dump(mode="json"), indent=2, sort_keys=True) + "\n",
                encoding="utf-8",
            )
            os.rename(stage_dir, version_dir)
            return manifest
        except Exception:
            if stage_dir.exists():
                shutil.rmtree(stage_dir)
            raise

    def load_manifest(self, dataset_id: str, version: str) -> DatasetManifest:
        self._validate_identity(dataset_id, version)
        dataset_dir = self.root / dataset_id
        version_dir = dataset_dir / version
        if dataset_dir.is_symlink() or version_dir.is_symlink():
            raise DatasetManifestError("dataset registry paths must not be symbolic links")
        if dataset_dir.exists() and not dataset_dir.resolve().is_relative_to(self.root):
            raise DatasetManifestError("dataset path resolves outside the registry")
        manifest_path = version_dir / "manifest.json"
        try:
            payload = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest = DatasetManifest.model_validate(payload)
        except (OSError, json.JSONDecodeError, ValidationError) as error:
            raise DatasetManifestError("dataset manifest is missing or invalid") from error
        if manifest.dataset_id != dataset_id or manifest.version != version:
            raise DatasetManifestError("manifest identity does not match its registry path")
        if manifest.manifest_digest != _manifest_digest(
            manifest.dataset_id,
            manifest.version,
            manifest.parent_version,
            manifest.created_by,
            manifest.items,
            manifest.removals,
        ):
            raise DatasetManifestError("dataset manifest digest does not match its contents")
        return manifest

    def verify_files(self, dataset_id: str, version: str) -> None:
        manifest = self.load_manifest(dataset_id, version)
        version_dir = (self.root / dataset_id / version).resolve()
        for item in manifest.items:
            expected_suffix = next(
                suffix
                for media_type, suffix in _MEDIA_TYPES.values()
                if media_type == item.media_type
            )
            if item.relative_path != f"items/{item.item_id}{expected_suffix}":
                raise DatasetManifestError(f"invalid data path for item {item.item_id!r}")
            path = version_dir / item.relative_path
            if path.is_symlink() or not path.resolve().is_relative_to(version_dir):
                raise DatasetManifestError(f"unsafe data path for item {item.item_id!r}")
            try:
                digest = hashlib.sha256()
                size_bytes = 0
                with path.open("rb") as stream:
                    while chunk := stream.read(_CHUNK_SIZE):
                        digest.update(chunk)
                        size_bytes += len(chunk)
            except OSError as error:
                raise DatasetManifestError(
                    f"data file for item {item.item_id!r} is unavailable"
                ) from error
            if digest.hexdigest() != item.source_digest or size_bytes != item.size_bytes:
                raise DatasetManifestError(f"data file integrity check failed for {item.item_id!r}")

    def freeze_splits(
        self,
        dataset_id: str,
        version: str,
        assignments: Mapping[str, DatasetSplit | str],
        *,
        split_version: str,
    ) -> DatasetSplitManifest:
        manifest = self.load_manifest(dataset_id, version)
        self.verify_files(dataset_id, version)
        split_manifest = create_split_manifest(manifest, assignments, split_version=split_version)
        split_path = self.root / dataset_id / version / f"split-{split_version}.json"
        if split_path.exists() or split_path.is_symlink():
            raise DatasetVersionExists(
                f"split manifest {dataset_id}@{version}/{split_version} already exists"
            )
        payload = (
            json.dumps(split_manifest.model_dump(mode="json"), indent=2, sort_keys=True) + "\n"
        )
        temporary_path = split_path.with_name(f".{split_path.name}.staging-{uuid.uuid4().hex}")
        try:
            with temporary_path.open("x", encoding="utf-8") as stream:
                stream.write(payload)
            os.rename(temporary_path, split_path)
        except FileExistsError as error:
            if split_path.exists():
                raise DatasetVersionExists(
                    f"split manifest {dataset_id}@{version}/{split_version} already exists"
                ) from error
            raise
        finally:
            if temporary_path.exists():
                temporary_path.unlink()
        return split_manifest

    def load_split_manifest(
        self, dataset_id: str, version: str, split_version: str
    ) -> DatasetSplitManifest:
        dataset = self.load_manifest(dataset_id, version)
        if not re.fullmatch(r"\d+\.\d+\.\d+", split_version):
            raise InvalidDataset("split_version must use semantic version format")
        version_dir = self.root / dataset_id / version
        split_path = version_dir / f"split-{split_version}.json"
        if split_path.is_symlink() or not split_path.resolve().is_relative_to(
            version_dir.resolve()
        ):
            raise DatasetManifestError("split manifest path is unsafe")
        try:
            split_manifest = DatasetSplitManifest.model_validate_json(
                split_path.read_text(encoding="utf-8")
            )
        except (OSError, ValidationError) as error:
            raise DatasetManifestError("split manifest is missing or invalid") from error
        if (
            split_manifest.dataset_id != dataset_id
            or split_manifest.dataset_version != version
            or split_manifest.split_version != split_version
            or split_manifest.dataset_manifest_digest != dataset.manifest_digest
        ):
            raise DatasetManifestError("split manifest identity does not match its dataset")
        expected = create_split_manifest(
            dataset,
            split_manifest.assignments,
            split_version=split_version,
        )
        if expected != split_manifest:
            raise DatasetManifestError("split manifest does not match its dataset assignments")
        return split_manifest

    @staticmethod
    def _validate_rights(item: DatasetItemInput) -> None:
        if item.source_kind is SourceKind.synthetic:
            if set(item.intended_uses) & {DatasetUse.training, DatasetUse.evaluation}:
                raise RightsRejected("synthetic items cannot enter training or evaluation sets")
            return
        if not item.rights.commercial_use or not item.rights.modification:
            raise RightsRejected("commercial-use and modification permissions are required")
        if DatasetUse.training in item.intended_uses and not item.rights.model_training:
            raise RightsRejected("model-training permission is required for training data")
        if DatasetUse.evaluation in item.intended_uses and not item.rights.evaluation:
            raise RightsRejected("evaluation permission is required for evaluation data")
        if item.source_kind is SourceKind.customer:
            consent = item.rights.customer_consent
            if consent is None or not consent.opted_in:
                raise RightsRejected("customer data requires recorded explicit opt-in")
            if set(item.intended_uses) - set(consent.permitted_uses):
                raise RightsRejected("customer consent does not authorize every intended use")

    @staticmethod
    def _validate_removals(
        *,
        parent_manifest: DatasetManifest | None,
        manifest_items: list[DatasetManifestItem],
        removals: list[DatasetRemoval],
    ) -> None:
        if parent_manifest is None:
            if removals:
                raise InvalidDataset("removal history requires a parent dataset version")
            return
        previous = {(item.item_id, item.source_digest): item for item in parent_manifest.items}
        current = {(item.item_id, item.source_digest) for item in manifest_items}
        required = set(previous) - current
        provided = {(entry.item_id, entry.source_digest) for entry in removals}
        if provided != required:
            raise InvalidDataset(
                "removal history must exactly record items removed from the parent version"
            )
        for entry in removals:
            if entry.removed_from_version != parent_manifest.version:
                raise InvalidDataset("removal record must identify the selected parent version")

    @staticmethod
    def _validate_identity(dataset_id: str, version: str) -> None:
        if not re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,99}", dataset_id):
            raise InvalidDataset("dataset_id must be a lowercase safe identifier")
        if not re.fullmatch(r"\d+\.\d+\.\d+", version):
            raise InvalidDataset("version must use semantic version format")
