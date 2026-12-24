import hashlib
import json
import re
from collections import defaultdict
from collections.abc import Mapping

from pydantic import Field, model_validator
from uabi_contracts.jobs import ContractModel

from training.datasets.schemas import DatasetManifest, DatasetSplit, DatasetUse, SourceKind


class InvalidSplit(ValueError):
    """Raised when a split is incomplete or leaks linked drawing sources."""


class DatasetSplitManifest(ContractModel):
    schema_version: int = 1
    dataset_id: str = Field(pattern=r"^[a-z0-9][a-z0-9._-]{0,99}$")
    dataset_version: str = Field(pattern=r"^\d+\.\d+\.\d+$")
    split_version: str = Field(pattern=r"^\d+\.\d+\.\d+$")
    dataset_manifest_digest: str = Field(pattern=r"^[a-f0-9]{64}$")
    assignments: dict[str, DatasetSplit] = Field(min_length=1)
    split_digest: str = Field(pattern=r"^[a-f0-9]{64}$")

    @model_validator(mode="after")
    def verify_digest(self) -> "DatasetSplitManifest":
        payload = self.model_dump(mode="json", exclude={"split_digest"})
        expected = hashlib.sha256(
            json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        if self.split_digest != expected:
            raise ValueError("split_digest does not match the split manifest")
        return self


def create_split_manifest(
    dataset: DatasetManifest,
    assignments: Mapping[str, DatasetSplit | str],
    *,
    split_version: str,
) -> DatasetSplitManifest:
    if not re.fullmatch(r"\d+\.\d+\.\d+", split_version):
        raise InvalidSplit("split_version must use semantic version format")
    item_by_id = {item.item_id: item for item in dataset.items}
    if set(assignments) != set(item_by_id):
        missing = sorted(set(item_by_id) - set(assignments))
        unknown = sorted(set(assignments) - set(item_by_id))
        raise InvalidSplit(
            f"assignments must cover the dataset exactly (missing={missing}, unknown={unknown})"
        )

    normalized: dict[str, DatasetSplit] = {}
    try:
        normalized = {item_id: DatasetSplit(value) for item_id, value in assignments.items()}
    except ValueError as error:
        raise InvalidSplit("split must be train, validation, test, or excluded") from error

    for item_id, item in item_by_id.items():
        assigned_split = normalized[item_id]
        if item.source_kind is SourceKind.synthetic and assigned_split is not DatasetSplit.excluded:
            raise InvalidSplit("synthetic data must be excluded from model splits")
        if assigned_split is DatasetSplit.train and DatasetUse.training not in item.intended_uses:
            raise InvalidSplit(f"item {item_id!r} lacks an approved training use")
        if (
            assigned_split in {DatasetSplit.validation, DatasetSplit.test}
            and DatasetUse.evaluation not in item.intended_uses
        ):
            raise InvalidSplit(f"item {item_id!r} lacks an approved evaluation use")

    parent = {item_id: item_id for item_id in item_by_id}

    def find(item_id: str) -> str:
        while parent[item_id] != item_id:
            parent[item_id] = parent[parent[item_id]]
            item_id = parent[item_id]
        return item_id

    def union(first: str, second: str) -> None:
        first_root = find(first)
        second_root = find(second)
        if first_root != second_root:
            parent[second_root] = first_root

    for attribute in ("building_id", "source_lineage"):
        first_by_value: dict[str, str] = {}
        for item in dataset.items:
            value = getattr(item, attribute)
            if value in first_by_value:
                union(item.item_id, first_by_value[value])
            else:
                first_by_value[value] = item.item_id

    groups: dict[str, list[str]] = defaultdict(list)
    for item_id in item_by_id:
        groups[find(item_id)].append(item_id)
    for linked_items in groups.values():
        group_splits = {normalized[item_id] for item_id in linked_items}
        if len(group_splits) > 1:
            raise InvalidSplit(
                "linked pages/revisions must remain in one split: "
                + ", ".join(sorted(linked_items))
            )

    payload = {
        "schema_version": 1,
        "dataset_id": dataset.dataset_id,
        "dataset_version": dataset.version,
        "split_version": split_version,
        "dataset_manifest_digest": dataset.manifest_digest,
        "assignments": {key: normalized[key].value for key in sorted(normalized)},
    }
    split_digest = hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return DatasetSplitManifest(**payload, split_digest=split_digest)
