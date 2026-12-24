from uuid import uuid4

import pytest
from pydantic import ValidationError
from uabi_canonical_model.envelope import (
    CanonicalEnvelope,
    CoordinateSystem,
    GeometryUnit,
    ReviewStatus,
)


def test_canonical_envelope_retains_unknown_calibration() -> None:
    envelope = CanonicalEnvelope(
        blueprint_id=uuid4(),
        revision_id=uuid4(),
        source_digest="b" * 64,
        coordinate_system=CoordinateSystem(
            frame="source-image",
            units=GeometryUnit.unknown,
            calibrated=False,
        ),
    )

    assert envelope.schema_version == "1.0"
    assert envelope.coordinate_system.units is GeometryUnit.unknown
    assert envelope.elements == []


def test_canonical_element_requires_provenance_and_valid_confidence() -> None:
    from uabi_canonical_model.envelope import CanonicalElement, ElementKind

    with pytest.raises(ValidationError):
        CanonicalElement(
            element_id=uuid4(),
            kind=ElementKind.wall,
            geometry={"type": "LineString", "coordinates": [[0, 0], [1, 0]]},
            source_refs=[],
            confidence=1.5,
            provenance="model",
            review_status=ReviewStatus.detected,
        )
