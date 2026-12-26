import pytest
from uabi_contracts.perception import PerceptionElement, PerceptionResult


def test_result_rejects_element_from_another_source() -> None:
    with pytest.raises(ValueError, match="source provenance"):
        PerceptionResult(
            source_id="source-a",
            source_digest="a" * 64,
            source_page_index=0,
            source_width=100,
            source_height=100,
            preprocessing_version="0.1.0",
            model_name="unet",
            model_version="0.1.0",
            elements=[
                PerceptionElement(
                    element_type="detection",
                    predicted_class="wall",
                    source_id="source-b",
                    source_digest="a" * 64,
                    source_page_index=0,
                    model_name="unet",
                    model_version="0.1.0",
                    preprocessing_version="0.1.0",
                )
            ],
        )


def test_ocr_requires_raw_text_and_contract_round_trips() -> None:
    with pytest.raises(ValueError, match="raw text"):
        PerceptionElement(
            element_type="ocr",
            predicted_class="text",
            source_id="s",
            source_digest="b" * 64,
            source_page_index=0,
            model_name="ocr",
            model_version="0.1",
            preprocessing_version="0.1.0",
        )
    result = PerceptionResult(
        source_id="s",
        source_digest="b" * 64,
        source_page_index=0,
        source_width=100,
        source_height=80,
        preprocessing_version="0.1.0",
        model_name="unavailable",
        model_version="0",
        warnings=["checkpoint_unavailable"],
    )
    assert PerceptionResult.model_validate_json(result.model_dump_json()) == result
