import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

from pydantic import ValidationError
from uabi_contracts.annotations import (
    Annotation,
    AnnotationElement,
    AnnotationRelation,
    AnnotationReviewDecision,
    AnnotationReviewEvent,
    AnnotationStatus,
)

from training.datasets.schemas import DatasetManifest


class AnnotationConflict(ValueError):
    """Raised when an annotation revision is stale or already exists."""


class AnnotationNotFound(LookupError):
    """Raised when an annotation identifier is not present."""


class InvalidAnnotationTransition(ValueError):
    """Raised when a review action is not valid for the current annotation state."""


class AnnotationStore:
    """SQLite-backed revision and adjudication log for dataset annotations."""

    def __init__(self, path: Path) -> None:
        self.path = path.expanduser().resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS annotations (
                    annotation_id TEXT PRIMARY KEY,
                    revision INTEGER NOT NULL,
                    status TEXT NOT NULL,
                    payload_json TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS annotation_events (
                    event_id TEXT PRIMARY KEY,
                    annotation_id TEXT NOT NULL REFERENCES annotations(annotation_id),
                    revision INTEGER NOT NULL,
                    actor_id TEXT NOT NULL,
                    action TEXT NOT NULL,
                    rationale TEXT,
                    occurred_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS annotation_revisions (
                    annotation_id TEXT NOT NULL REFERENCES annotations(annotation_id),
                    revision INTEGER NOT NULL,
                    payload_json TEXT NOT NULL,
                    PRIMARY KEY (annotation_id, revision)
                );
                CREATE INDEX IF NOT EXISTS annotation_events_by_annotation
                    ON annotation_events(annotation_id, revision);
                """
            )

    def create(self, annotation: Annotation, dataset: DatasetManifest) -> Annotation:
        self._validate_source(annotation, dataset)
        if annotation.revision != 1 or annotation.status is not AnnotationStatus.draft:
            raise InvalidAnnotationTransition("new annotations must start at draft revision 1")
        event = AnnotationReviewEvent(
            annotation_id=annotation.annotation_id,
            revision=annotation.revision,
            actor_id=annotation.annotator_id,
            action="created",
        )
        try:
            with self._connect() as connection:
                connection.execute(
                    "INSERT INTO annotations(annotation_id, revision, status, payload_json) "
                    "VALUES (?, ?, ?, ?)",
                    (
                        str(annotation.annotation_id),
                        annotation.revision,
                        annotation.status.value,
                        annotation.model_dump_json(),
                    ),
                )
                self._insert_revision(connection, annotation)
                self._insert_event(connection, event)
        except sqlite3.IntegrityError as error:
            raise AnnotationConflict("annotation already exists") from error
        return annotation

    def submit_for_review(
        self, annotation_id: UUID, *, expected_revision: int, actor_id: str
    ) -> Annotation:
        return self._transition(
            annotation_id,
            expected_revision=expected_revision,
            actor_id=actor_id,
            action="submitted",
            next_status=AnnotationStatus.in_review,
            allowed_statuses={AnnotationStatus.draft},
        )

    def adjudicate(
        self,
        annotation_id: UUID,
        *,
        expected_revision: int,
        actor_id: str,
        decision: AnnotationReviewDecision,
        rationale: str,
    ) -> Annotation:
        if not rationale.strip():
            raise ValueError("adjudication rationale is required")
        status_by_decision = {
            AnnotationReviewDecision.accept: AnnotationStatus.adjudicated,
            AnnotationReviewDecision.request_changes: AnnotationStatus.draft,
            AnnotationReviewDecision.dispute: AnnotationStatus.disputed,
        }
        return self._transition(
            annotation_id,
            expected_revision=expected_revision,
            actor_id=actor_id,
            action=decision.value,
            next_status=status_by_decision[decision],
            allowed_statuses={AnnotationStatus.in_review},
            rationale=rationale,
        )

    def replace_draft(
        self,
        annotation_id: UUID,
        *,
        expected_revision: int,
        actor_id: str,
        dataset: DatasetManifest,
        elements: list[AnnotationElement],
        relationships: list[AnnotationRelation],
    ) -> Annotation:
        if not actor_id.strip() or len(actor_id) > 200:
            raise ValueError("actor_id must be a non-empty identifier")
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT revision, status, payload_json FROM annotations WHERE annotation_id = ?",
                (str(annotation_id),),
            ).fetchone()
            if row is None:
                raise AnnotationNotFound(f"annotation {annotation_id} was not found")
            if row["revision"] != expected_revision:
                raise AnnotationConflict(
                    f"expected revision {expected_revision}, found {row['revision']}"
                )
            if AnnotationStatus(row["status"]) is not AnnotationStatus.draft:
                raise InvalidAnnotationTransition("only draft annotations can be edited")

            current = Annotation.model_validate_json(row["payload_json"])
            updated = Annotation.model_validate(
                {
                    **current.model_dump(),
                    "revision": current.revision + 1,
                    "updated_at": datetime.now(UTC),
                    "elements": elements,
                    "relationships": relationships,
                }
            )
            self._validate_source(updated, dataset)
            changed = connection.execute(
                "UPDATE annotations SET revision = ?, payload_json = ? "
                "WHERE annotation_id = ? AND revision = ? AND status = ?",
                (
                    updated.revision,
                    updated.model_dump_json(),
                    str(annotation_id),
                    expected_revision,
                    AnnotationStatus.draft.value,
                ),
            ).rowcount
            if changed != 1:
                raise AnnotationConflict("annotation revision changed during editing")
            self._insert_revision(connection, updated)
            self._insert_event(
                connection,
                AnnotationReviewEvent(
                    annotation_id=annotation_id,
                    revision=updated.revision,
                    actor_id=actor_id,
                    action="revised",
                ),
            )
            return updated

    def get(self, annotation_id: UUID) -> Annotation:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT payload_json FROM annotations WHERE annotation_id = ?",
                (str(annotation_id),),
            ).fetchone()
        if row is None:
            raise AnnotationNotFound(f"annotation {annotation_id} was not found")
        try:
            return Annotation.model_validate_json(row["payload_json"])
        except ValidationError as error:
            raise RuntimeError("stored annotation failed contract validation") from error

    def list_dataset(self, dataset_id: str, dataset_version: str) -> list[Annotation]:
        """Return immutable annotation snapshots for one exact dataset version."""
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT payload_json FROM annotations ORDER BY annotation_id"
            ).fetchall()
        try:
            annotations = [Annotation.model_validate_json(row["payload_json"]) for row in rows]
        except ValidationError as error:
            raise RuntimeError("stored annotation failed contract validation") from error
        return [
            entry
            for entry in annotations
            if entry.dataset_id == dataset_id and entry.dataset_version == dataset_version
        ]

    @staticmethod
    def validate_source(annotation: Annotation, dataset: DatasetManifest) -> None:
        """Recheck source digest, page, frame, and geometry against a loaded manifest."""
        AnnotationStore._validate_source(annotation, dataset)

    def history(self, annotation_id: UUID) -> list[AnnotationReviewEvent]:
        with self._connect() as connection:
            exists = connection.execute(
                "SELECT 1 FROM annotations WHERE annotation_id = ?", (str(annotation_id),)
            ).fetchone()
            if exists is None:
                raise AnnotationNotFound(f"annotation {annotation_id} was not found")
            rows = connection.execute(
                "SELECT event_id, annotation_id, revision, actor_id, action, rationale, "
                "occurred_at "
                "FROM annotation_events WHERE annotation_id = ? ORDER BY revision",
                (str(annotation_id),),
            ).fetchall()
        return [
            AnnotationReviewEvent(
                event_id=row["event_id"],
                annotation_id=row["annotation_id"],
                revision=row["revision"],
                actor_id=row["actor_id"],
                action=row["action"],
                rationale=row["rationale"],
                occurred_at=row["occurred_at"],
            )
            for row in rows
        ]

    def revisions(self, annotation_id: UUID) -> list[Annotation]:
        with self._connect() as connection:
            exists = connection.execute(
                "SELECT 1 FROM annotations WHERE annotation_id = ?", (str(annotation_id),)
            ).fetchone()
            if exists is None:
                raise AnnotationNotFound(f"annotation {annotation_id} was not found")
            rows = connection.execute(
                "SELECT payload_json FROM annotation_revisions "
                "WHERE annotation_id = ? ORDER BY revision",
                (str(annotation_id),),
            ).fetchall()
        try:
            return [Annotation.model_validate_json(row["payload_json"]) for row in rows]
        except ValidationError as error:
            raise RuntimeError("stored annotation revision failed contract validation") from error

    def _transition(
        self,
        annotation_id: UUID,
        *,
        expected_revision: int,
        actor_id: str,
        action: str,
        next_status: AnnotationStatus,
        allowed_statuses: set[AnnotationStatus],
        rationale: str | None = None,
    ) -> Annotation:
        if not actor_id.strip() or len(actor_id) > 200:
            raise ValueError("actor_id must be a non-empty identifier")
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT revision, status, payload_json FROM annotations WHERE annotation_id = ?",
                (str(annotation_id),),
            ).fetchone()
            if row is None:
                raise AnnotationNotFound(f"annotation {annotation_id} was not found")
            if row["revision"] != expected_revision:
                raise AnnotationConflict(
                    f"expected revision {expected_revision}, found {row['revision']}"
                )
            current_status = AnnotationStatus(row["status"])
            if current_status not in allowed_statuses:
                raise InvalidAnnotationTransition(
                    f"cannot {action} an annotation in {current_status.value!r} state"
                )

            current = Annotation.model_validate_json(row["payload_json"])
            updated = Annotation.model_validate(
                {
                    **current.model_dump(),
                    "revision": current.revision + 1,
                    "status": next_status,
                    "updated_at": datetime.now(UTC),
                }
            )
            changed = connection.execute(
                "UPDATE annotations SET revision = ?, status = ?, payload_json = ? "
                "WHERE annotation_id = ? AND revision = ?",
                (
                    updated.revision,
                    updated.status.value,
                    updated.model_dump_json(),
                    str(annotation_id),
                    expected_revision,
                ),
            ).rowcount
            if changed != 1:
                raise AnnotationConflict("annotation revision changed during review")
            self._insert_revision(connection, updated)
            event = AnnotationReviewEvent(
                annotation_id=annotation_id,
                revision=updated.revision,
                actor_id=actor_id,
                action=action,
                rationale=rationale,
            )
            self._insert_event(connection, event)
            return updated

    @staticmethod
    def _validate_source(annotation: Annotation, dataset: DatasetManifest) -> None:
        if (
            annotation.dataset_id != dataset.dataset_id
            or annotation.dataset_version != dataset.version
        ):
            raise ValueError("annotation must identify the exact registered dataset version")
        matches = [
            item
            for item in dataset.items
            if item.source_id == annotation.source_id
            and item.source_digest == annotation.source_digest
        ]
        if len(matches) != 1:
            raise ValueError("annotation source does not uniquely match a registered dataset item")
        item = matches[0]
        expected_frame = (
            "pdf_page_point_top_left"
            if item.media_type == "application/pdf"
            else "source_pixel_top_left"
        )
        for element in annotation.elements:
            for reference in element.source_refs:
                if (
                    reference.source_id != item.source_id
                    or reference.source_digest != item.source_digest
                    or reference.page_index >= item.page_count
                    or reference.coordinate_frame != expected_frame
                ):
                    raise ValueError(
                        "annotation element source reference does not match its dataset item"
                    )
                if item.page_dimensions:
                    dimensions = item.page_dimensions[reference.page_index]
                    geometries = (element.geometry, reference.region)
                    if any(
                        point.x > dimensions.width or point.y > dimensions.height
                        for geometry in geometries
                        for point in geometry.points
                    ):
                        raise ValueError("annotation geometry exceeds source page bounds")
        for relation in annotation.relationships:
            for reference in relation.source_refs:
                if (
                    reference.source_id != item.source_id
                    or reference.source_digest != item.source_digest
                    or reference.page_index >= item.page_count
                    or reference.coordinate_frame != expected_frame
                ):
                    raise ValueError(
                        "annotation relationship source reference does not match its dataset item"
                    )
                if item.page_dimensions and any(
                    point.x > item.page_dimensions[reference.page_index].width
                    or point.y > item.page_dimensions[reference.page_index].height
                    for point in reference.region.points
                ):
                    raise ValueError("annotation relationship geometry exceeds source page bounds")

    @staticmethod
    def _insert_revision(connection: sqlite3.Connection, annotation: Annotation) -> None:
        connection.execute(
            "INSERT INTO annotation_revisions(annotation_id, revision, payload_json) "
            "VALUES (?, ?, ?)",
            (
                str(annotation.annotation_id),
                annotation.revision,
                annotation.model_dump_json(),
            ),
        )

    @staticmethod
    def _insert_event(connection: sqlite3.Connection, event: AnnotationReviewEvent) -> None:
        connection.execute(
            "INSERT INTO annotation_events"
            "(event_id, annotation_id, revision, actor_id, action, rationale, occurred_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                str(event.event_id),
                str(event.annotation_id),
                event.revision,
                event.actor_id,
                event.action,
                event.rationale,
                event.occurred_at.isoformat(),
            ),
        )

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection
