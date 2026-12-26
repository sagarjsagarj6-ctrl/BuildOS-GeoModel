"""Deterministic word grouping and explicitly unverified text candidates."""

from __future__ import annotations

import re
from collections import defaultdict
from uuid import UUID, uuid5

from uabi_contracts.perception import (
    OCRObservation,
    OCRTextGroup,
    PerceptionGeometry,
    PerceptionPoint,
    TextInterpretation,
)

_NAMESPACE = UUID("7388d2ce-090f-47bb-a6dd-49527ecc9a6b")
_DIMENSION = re.compile(
    r"(?i)^\s*(?:\d+(?:\.\d+)?\s*(?:mm|cm|m|in|ft|')|"
    r"\d+\s*['′]\s*(?:\d+(?:\.\d+)?\s*(?:\"|″)?)?|"
    r"\d+(?:\.\d+)?\s*[x×]\s*\d+(?:\.\d+)?(?:\s*(?:mm|cm|m|in|ft))?)\s*$"
)
_ROOM = re.compile(
    r"(?i)\b(?:BED(?:ROOM)?|BEDROOM|KITCHEN|LIVING|DINING|BATH(?:ROOM)?|"
    r"WC|TOILET|STUDY|OFFICE|STORE|LOBBY|ROOM)\b"
)


def group_observations(
    observations: list[OCRObservation],
) -> tuple[list[OCRTextGroup], list[TextInterpretation]]:
    """Group Tesseract words using TSV hierarchy while retaining every word observation."""
    words_by_line: dict[tuple[object, ...], list[OCRObservation]] = defaultdict(list)
    for observation in observations:
        key = (
            observation.source_id,
            observation.source_page_index,
            observation.block_id,
            observation.paragraph_id,
            observation.line_id,
        )
        words_by_line[key].append(observation)

    lines: list[OCRTextGroup] = []
    line_keys: dict[tuple[object, ...], OCRTextGroup] = {}
    for key, words in sorted(words_by_line.items(), key=lambda item: str(item[0])):
        words.sort(key=lambda word: (word.word_index is None, word.word_index or 0))
        line = _make_group("line", words, " ".join(word.raw_text.strip() for word in words))
        lines.append(line)
        line_keys[key] = line

    by_region: dict[tuple[object, ...], list[OCRTextGroup]] = defaultdict(list)
    for key, line in line_keys.items():
        by_region[key[:4]].append(line)
    regions = [
        _make_group(
            "region",
            [word for line in region_lines for word in _observations_for(line, observations)],
            "\n".join(line.raw_text for line in region_lines),
            child_group_ids=[line.group_id for line in region_lines],
        )
        for _, region_lines in sorted(by_region.items(), key=lambda item: str(item[0]))
    ]

    interpretations: list[TextInterpretation] = []
    for line in lines:
        text = line.raw_text.strip()
        dimension = _DIMENSION.fullmatch(text)
        if dimension:
            unit = _unit_for(text)
            interpretations.append(
                TextInterpretation(
                    text_group_id=line.group_id,
                    interpretation_kind="dimension",
                    parsed_value=text,
                    unit=unit,
                    verification_status="unverified",
                    confidence=line.confidence,
                )
            )
        elif _ROOM.search(text):
            interpretations.append(
                TextInterpretation(
                    text_group_id=line.group_id,
                    interpretation_kind="room_name",
                    parsed_value=text,
                    verification_status="unverified",
                    confidence=line.confidence,
                )
            )
    return lines + regions, interpretations


def _observations_for(
    group: OCRTextGroup, observations: list[OCRObservation]
) -> list[OCRObservation]:
    ids = set(group.observation_ids)
    return [observation for observation in observations if observation.observation_id in ids]


def _make_group(
    kind: str,
    words: list[OCRObservation],
    text: str,
    *,
    child_group_ids: list[UUID] | None = None,
) -> OCRTextGroup:
    points = [point for word in words for point in word.geometry.points]
    left = min(point.x for point in points)
    top = min(point.y for point in points)
    right = max(point.x for point in points)
    bottom = max(point.y for point in points)
    first = words[0]
    identity = f"{kind}:{':'.join(sorted(str(word.observation_id) for word in words))}"
    scores = [word.confidence for word in words if word.confidence is not None]
    return OCRTextGroup(
        group_id=uuid5(_NAMESPACE, identity),
        group_kind=kind,
        raw_text=text,
        observation_ids=[word.observation_id for word in words],
        child_group_ids=child_group_ids or [],
        geometry=PerceptionGeometry(
            kind="polygon",
            points=[
                PerceptionPoint(x=left, y=top),
                PerceptionPoint(x=right, y=top),
                PerceptionPoint(x=right, y=bottom),
                PerceptionPoint(x=left, y=bottom),
            ],
        ),
        source_id=first.source_id,
        source_digest=first.source_digest,
        source_page_index=first.source_page_index,
        confidence=(sum(scores) / len(scores)) if scores else None,
        engine_name=first.engine_name,
        engine_version=first.engine_version,
        language_data_digest=first.language_data_digest,
        preprocessing_version=first.preprocessing_version,
    )


def _unit_for(text: str) -> str:
    lowered = text.lower()
    for unit in ("mm", "cm", "in", "ft", "m"):
        if re.search(rf"\b{unit}\b", lowered):
            return unit
    if "'" in text or "′" in text:
        return "ft"
    if '"' in text or "″" in text:
        return "in"
    return "unknown"
