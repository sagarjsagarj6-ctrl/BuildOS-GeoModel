from training.perception.ocr_evaluation import _error_rate, _iou


def test_character_and_word_error_rate() -> None:
    assert _error_rate("ROOM 12", "ROOM 13", word=False) == 1 / 7
    assert _error_rate("BED ROOM", "BEDROOM", word=True) == 1.0


def test_box_iou() -> None:
    assert _iou((0, 0, 10, 10), (0, 0, 10, 10)) == 1.0
    assert _iou((0, 0, 10, 10), (10, 10, 20, 20)) == 0.0
