import io

import numpy as np
import pytest
from PIL import Image
from uabi_image_io.preprocessing import (
    PreprocessConfig,
    UnusableImage,
    compose_transform,
    crop_prepared,
    prepare_image,
)


def fixture_image() -> np.ndarray:
    image = np.full((160, 240, 3), 245, dtype=np.uint8)
    image[35:39, 30:210] = 20
    image[35:130, 30:34] = 20
    image[126:130, 30:210] = 20
    image[35:130, 206:210] = 20
    return image


def test_rotation_correction_round_trip() -> None:
    image = fixture_image()
    rotated = prepare_image(image, config=PreprocessConfig(deskew=False))
    assert rotated.processed_width == 240
    points = [(30, 35), (210, 130)]
    np.testing.assert_allclose(
        rotated.map_points_to_source(rotated.map_points_to_processed(points)), points
    )


def test_exif_orientation_correction() -> None:
    image = Image.fromarray(fixture_image()[:, :, ::-1])
    exif = Image.Exif()
    exif[274] = 6
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", exif=exif)
    result = prepare_image(buffer.getvalue(), config=PreprocessConfig(deskew=False))
    assert result.parameters["orientation_exif"] == 6
    assert (result.processed_width, result.processed_height) == (160, 240)
    point = (25.0, 35.0)
    np.testing.assert_allclose(
        result.map_points_to_source(result.map_points_to_processed([point])), [point], atol=1e-6
    )


def test_deskew_records_invertible_transform() -> None:
    cv2 = __import__("cv2")
    image = np.full((700, 1000, 3), 255, dtype=np.uint8)
    for y in (100, 200, 300, 400, 500, 600):
        cv2.line(image, (80, y), (920, y), (0, 0, 0), 3)
    rotation = cv2.getRotationMatrix2D((500, 350), 4, 1)
    skewed = cv2.warpAffine(image, rotation, (1050, 760), borderValue=(255, 255, 255))
    result = prepare_image(skewed, config=PreprocessConfig(denoise=False, enhance_contrast=False))
    assert abs(result.parameters["deskew_angle_degrees"]) >= 3.0
    assert np.isfinite(result.source_to_processed).all()
    assert np.allclose(
        result.source_to_processed @ result.processed_to_source, np.eye(3), atol=1e-6
    )
    points = [(200, 200), (700, 500)]
    np.testing.assert_allclose(
        result.map_points_to_source(result.map_points_to_processed(points)), points, atol=1e-5
    )


def test_perspective_scaling_crop_and_source_mapping() -> None:
    image = fixture_image()
    result = prepare_image(
        image,
        config=PreprocessConfig(
            deskew=False,
            denoise=False,
            enhance_contrast=False,
            max_side=120,
            perspective_quad=((25, 25), (215, 25), (215, 135), (25, 135)),
        ),
    )
    cropped = crop_prepared(result, 4, 5, result.processed_width - 8, result.processed_height - 10)
    points = [(30, 30), (100, 80)]
    mapped = cropped.map_points_to_processed(points)
    returned = cropped.map_points_to_source(mapped)
    np.testing.assert_allclose(returned, points, atol=1e-4)
    assert cropped.parameters["crop_offset"] == [4, 5]
    assert cropped.parameters["scale"] != 1.0


def test_transform_composition_and_invalid_matrices() -> None:
    first = np.asarray([[2, 0, 0], [0, 2, 0], [0, 0, 1]], dtype=float)
    second = np.asarray([[1, 0, 4], [0, 1, 5], [0, 0, 1]], dtype=float)
    composed = compose_transform(first, second)
    np.testing.assert_allclose(composed @ [3, 4, 1], [10, 13, 1])
    with pytest.raises(ValueError):
        compose_transform(np.zeros((3, 3)), second)


def test_unusable_and_invalid_crop() -> None:
    with pytest.raises(UnusableImage):
        prepare_image(np.full((32, 32, 3), 255, dtype=np.uint8))
    result = prepare_image(fixture_image(), config=PreprocessConfig(deskew=False))
    with pytest.raises(ValueError):
        crop_prepared(result, 200, 0, 100, 10)
    with pytest.raises(UnusableImage, match="pixel limit"):
        prepare_image(fixture_image(), config=PreprocessConfig(max_pixels=100))


def test_resize_is_reflected_in_transform() -> None:
    result = prepare_image(
        fixture_image(),
        config=PreprocessConfig(
            deskew=False,
            denoise=False,
            enhance_contrast=False,
            max_side=80,
        ),
    )
    mapped = result.map_points_to_processed([(120, 80)])[0]
    returned = result.map_points_to_source([tuple(mapped)])[0]
    np.testing.assert_allclose(returned, (120, 80), atol=1e-6)
    assert max(result.processed_width, result.processed_height) <= 80
