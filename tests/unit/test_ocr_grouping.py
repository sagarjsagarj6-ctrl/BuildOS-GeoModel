import numpy as np
from uabi_image_io.preprocessing import PreparedImage
from uabi_perception.grouping import group_observations
from uabi_perception.ocr import TesseractOCR, TesseractRuntimeInfo


def test_grouping_preserves_words_and_adds_unverified_candidates() -> None:
    prepared = PreparedImage(
        pixels=np.full((100, 200, 3), 255, np.uint8),
        source_width=200,
        source_height=100,
        source_reference="fixture",
        source_digest="a" * 64,
        source_to_processed=np.eye(3),
        processed_to_source=np.eye(3),
    )
    runtime = TesseractRuntimeInfo(
        executable_path=__import__("pathlib").Path("tesseract"),
        engine_version="5.5.3",
        engine_version_verified=True,
        engine_binary_digest="b" * 64,
        tessdata_dir=__import__("pathlib").Path("tessdata"),
        language="eng",
        language_data_path=__import__("pathlib").Path("eng.traineddata"),
        language_data_version="unverified",
        language_data_version_verified=False,
        language_data_digest="c" * 64,
        engine_license="Apache-2.0",
        language_data_license="Apache-2.0",
        engine_license_verified=False,
        language_data_license_verified=False,
    )
    header = (
        b"level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\t"
        b"height\tconf\ttext\n"
    )
    rows = (
        b"5\t1\t1\t1\t1\t1\t10\t20\t40\t10\t90\tBEDROOM\n"
        b"5\t1\t1\t1\t2\t1\t10\t50\t25\t10\t80\t12\n"
        b"5\t1\t1\t1\t2\t2\t40\t50\t30\t10\t80\tft\n"
    )
    observations = TesseractOCR._parse_tsv(header + rows, prepared, "drawing-1", 0, runtime)
    groups, interpretations = group_observations(observations)
    assert [word.raw_text for word in observations] == ["BEDROOM", "12", "ft"]
    assert len([group for group in groups if group.group_kind == "line"]) == 2
    assert len([group for group in groups if group.group_kind == "region"]) == 1
    assert {entry.interpretation_kind for entry in interpretations} == {"room_name", "dimension"}
    assert all(entry.verification_status == "unverified" for entry in interpretations)
