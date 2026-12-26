"""Deterministic, reversible raster preparation for blueprint perception."""

from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

PREPROCESSING_VERSION = "0.1.0"


class UnusableImage(ValueError):
    """Input is corrupt, empty, or outside configured resource limits."""


@dataclass(frozen=True)
class PreprocessConfig:
    max_pixels: int = 40_000_000
    max_side: int = 4096
    max_bytes: int = 100_000_000
    deskew: bool = True
    denoise: bool = True
    enhance_contrast: bool = True
    adaptive_threshold: bool = False
    perspective_quad: tuple[tuple[float, float], ...] | None = None

    def __post_init__(self) -> None:
        if self.max_pixels <= 0 or self.max_side <= 0 or self.max_bytes <= 0:
            raise ValueError("image resource limits must be positive")
        if self.perspective_quad is not None:
            if len(self.perspective_quad) != 4 or any(len(p) != 2 for p in self.perspective_quad):
                raise ValueError("perspective_quad must contain four source-frame (x, y) points")


@dataclass
class PreparedImage:
    pixels: np.ndarray
    source_width: int
    source_height: int
    source_reference: str
    source_digest: str
    source_to_processed: np.ndarray
    processed_to_source: np.ndarray
    parameters: dict[str, Any] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    quality: dict[str, float | str] = field(default_factory=dict)
    preprocessing_version: str = PREPROCESSING_VERSION

    @property
    def processed_width(self) -> int:
        return int(self.pixels.shape[1])

    @property
    def processed_height(self) -> int:
        return int(self.pixels.shape[0])

    def map_points_to_source(self, points: np.ndarray | list[tuple[float, float]]) -> np.ndarray:
        return _map_points(points, self.processed_to_source)

    def map_points_to_processed(self, points: np.ndarray | list[tuple[float, float]]) -> np.ndarray:
        return _map_points(points, self.source_to_processed)


def _map_points(points: np.ndarray | list[tuple[float, float]], matrix: np.ndarray) -> np.ndarray:
    values = np.asarray(points, dtype=np.float64)
    if values.ndim != 2 or values.shape[1] != 2 or not np.isfinite(values).all():
        raise ValueError("points must be finite Nx2 coordinates")
    homogeneous = np.column_stack((values, np.ones(len(values))))
    mapped = homogeneous @ matrix.T
    if np.any(np.isclose(mapped[:, 2], 0)):
        raise ValueError("coordinate maps to infinity")
    return mapped[:, :2] / mapped[:, 2, None]


def _compose(step: np.ndarray, current: np.ndarray) -> np.ndarray:
    if (
        step.shape != (3, 3)
        or current.shape != (3, 3)
        or not np.isfinite(step).all()
        or not np.isfinite(current).all()
        or abs(np.linalg.det(step)) < 1e-12
        or abs(np.linalg.det(current)) < 1e-12
    ):
        raise ValueError("transformation matrix must be finite and invertible")
    result = step @ current
    if not np.isfinite(result).all() or abs(np.linalg.det(result)) < 1e-12:
        raise ValueError("composed transformation matrix must be invertible")
    return result


def compose_transform(first: np.ndarray, second: np.ndarray) -> np.ndarray:
    """Compose source→intermediate ``first`` and intermediate→output ``second``."""
    return _compose(np.asarray(second, dtype=np.float64), np.asarray(first, dtype=np.float64))


def crop_prepared(image: PreparedImage, x: int, y: int, width: int, height: int) -> PreparedImage:
    """Return a cropped view with offsets added to the reversible transform chain."""
    if (
        min(x, y) < 0
        or min(width, height) <= 0
        or x + width > image.processed_width
        or y + height > image.processed_height
    ):
        raise ValueError("crop must be positive and fully inside the processed image")
    step = np.asarray([[1, 0, -x], [0, 1, -y], [0, 0, 1]], dtype=np.float64)
    forward = compose_transform(image.source_to_processed, step)
    chain = list(image.parameters.get("transformation_chain", []))
    chain.append({"operation": "crop", "matrix": step.tolist()})
    return PreparedImage(
        image.pixels[y : y + height, x : x + width].copy(),
        image.source_width,
        image.source_height,
        image.source_reference,
        image.source_digest,
        forward,
        np.linalg.inv(forward),
        {**image.parameters, "crop_offset": [x, y], "transformation_chain": chain},
        list(image.warnings),
        dict(image.quality),
        image.preprocessing_version,
    )


def _rotate_bound(image: np.ndarray, angle: float) -> tuple[np.ndarray, np.ndarray]:
    height, width = image.shape[:2]
    center = (width / 2.0, height / 2.0)
    affine = cv2.getRotationMatrix2D(center, angle, 1.0)
    cos_a, sin_a = abs(affine[0, 0]), abs(affine[0, 1])
    out_width = max(1, int(math.ceil(height * sin_a + width * cos_a)))
    out_height = max(1, int(math.ceil(height * cos_a + width * sin_a)))
    affine[0, 2] += out_width / 2.0 - center[0]
    affine[1, 2] += out_height / 2.0 - center[1]
    matrix = np.vstack((affine, (0.0, 0.0, 1.0)))
    result = cv2.warpAffine(
        image,
        affine,
        (out_width, out_height),
        flags=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=(255, 255, 255),
    )
    return result, matrix


def _estimate_skew(gray: np.ndarray) -> float | None:
    edges = cv2.Canny(gray, 50, 150, apertureSize=3)
    lines = cv2.HoughLinesP(
        edges,
        1,
        np.pi / 720,
        threshold=max(30, gray.shape[1] // 12),
        minLineLength=max(30, gray.shape[1] // 10),
        maxLineGap=12,
    )
    if lines is None:
        return None
    angles = []
    for x1, y1, x2, y2 in lines.reshape((-1, 4)):
        angle = math.degrees(math.atan2(y2 - y1, x2 - x1))
        if -15 <= angle <= 15 and math.hypot(x2 - x1, y2 - y1) >= gray.shape[1] * 0.08:
            angles.append(angle)
    return float(np.median(angles)) if len(angles) >= 3 else None


def _orientation_transform(orientation: int, width: int, height: int) -> np.ndarray:
    matrices = {
        1: [[1, 0, 0], [0, 1, 0], [0, 0, 1]],
        2: [[-1, 0, width - 1], [0, 1, 0], [0, 0, 1]],
        3: [[-1, 0, width - 1], [0, -1, height - 1], [0, 0, 1]],
        4: [[1, 0, 0], [0, -1, height - 1], [0, 0, 1]],
        5: [[0, 1, 0], [1, 0, 0], [0, 0, 1]],
        6: [[0, -1, height - 1], [1, 0, 0], [0, 0, 1]],
        7: [[0, -1, height - 1], [-1, 0, width - 1], [0, 0, 1]],
        8: [[0, 1, 0], [-1, 0, width - 1], [0, 0, 1]],
    }
    return np.asarray(matrices.get(orientation, matrices[1]), dtype=np.float64)


def prepare_image(
    source: Path | str | bytes | np.ndarray,
    *,
    config: PreprocessConfig | None = None,
    source_reference: str | None = None,
) -> PreparedImage:
    """Decode and prepare one raster while recording source-to-output transforms.

    Perspective correction is deliberately explicit: callers provide four source pixel
    corners when a page quadrilateral has been established by an upstream detector.
    """
    config = config or PreprocessConfig()
    if isinstance(source, np.ndarray):
        raw = np.asarray(source)
        if raw.ndim not in (2, 3) or raw.size == 0:
            raise UnusableImage("image array is empty or has invalid dimensions")
        if raw.shape[0] * raw.shape[1] > config.max_pixels:
            raise UnusableImage("image exceeds configured pixel limit")
        if raw.nbytes > config.max_bytes:
            raise UnusableImage("image exceeds configured byte limit")
        digest = hashlib.sha256(raw.tobytes()).hexdigest()
        reference = source_reference or "memory:" + digest
        image = raw.copy()
        source_width, source_height = int(image.shape[1]), int(image.shape[0])
        orientation_matrix = np.eye(3)
        orientation = 1
    else:
        try:
            if isinstance(source, bytes):
                data = source
                reference = source_reference or "memory"
            else:
                path = Path(source)
                if path.stat().st_size > config.max_bytes:
                    raise UnusableImage("image exceeds configured byte limit")
                data = path.read_bytes()
                reference = source_reference or str(path)
            if len(data) > config.max_bytes:
                raise UnusableImage("image exceeds configured byte limit")
            digest = hashlib.sha256(data).hexdigest()
            with Image.open(__import__("io").BytesIO(data)) as pil:
                source_width, source_height = pil.size
                if source_width * source_height > config.max_pixels:
                    raise UnusableImage("image exceeds configured pixel limit")
                pil.load()
                orientation = int(pil.getexif().get(274, 1))
                pil = ImageOps.exif_transpose(pil).convert("RGB")
                image = cv2.cvtColor(np.asarray(pil), cv2.COLOR_RGB2BGR)
            orientation_matrix = _orientation_transform(orientation, source_width, source_height)
        except UnusableImage:
            raise
        except (OSError, UnidentifiedImageError, ValueError, Image.DecompressionBombError) as error:
            raise UnusableImage("image is corrupt or cannot be decoded") from error
    if source_width * source_height > config.max_pixels:
        raise UnusableImage("image exceeds configured pixel limit")
    if min(source_width, source_height) < 8:
        raise UnusableImage("image is too small for architectural perception")
    if image.dtype != np.uint8:
        image = np.clip(image, 0, 255).astype(np.uint8)
    if image.ndim == 2:
        image = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
    if image.ndim != 3 or image.shape[2] not in (3, 4):
        raise UnusableImage("image must be grayscale, RGB, or RGBA")
    if image.shape[2] == 4:
        image = cv2.cvtColor(image, cv2.COLOR_BGRA2BGR)
    if not np.isfinite(image).all() or float(np.std(image)) < 1.0:
        raise UnusableImage("image has no usable visual variation")

    matrix = orientation_matrix.copy()
    parameters: dict[str, Any] = {
        "orientation_exif": orientation,
        "deskew_angle_degrees": 0.0,
        "perspective": False,
        "denoise": False,
        "contrast_enhanced": False,
        "thresholded": False,
        "operation_parameters": {},
        "scale": 1.0,
        "crop_offset": [0.0, 0.0],
        "transformation_chain": [
            {"operation": "orientation", "matrix": orientation_matrix.tolist()}
        ],
    }
    warnings: list[str] = []
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    skew = _estimate_skew(gray) if config.deskew else None
    if skew is not None and 0.25 <= abs(skew) <= 12:
        image, step = _rotate_bound(image, -skew)
        matrix = _compose(step, matrix)
        parameters["transformation_chain"].append({"operation": "deskew", "matrix": step.tolist()})
        parameters["deskew_angle_degrees"] = -skew
        parameters["operation_parameters"]["deskew"] = {
            "method": "hough_lines_p",
            "estimated_angle_degrees": skew,
            "applied_angle_degrees": -skew,
        }
    elif config.deskew and skew is None:
        warnings.append("deskew_not_confident")
    if config.perspective_quad is not None:
        source_quad = np.asarray(config.perspective_quad, dtype=np.float32)
        if (
            not np.isfinite(source_quad).all()
            or np.any(source_quad[:, 0] < 0)
            or np.any(source_quad[:, 0] >= source_width)
            or np.any(source_quad[:, 1] < 0)
            or np.any(source_quad[:, 1] >= source_height)
            or not cv2.isContourConvex(source_quad.reshape((-1, 1, 2)))
        ):
            raise ValueError(
                "perspective quadrilateral must be finite, convex, and inside the source"
            )
        src = _map_points(source_quad, matrix).astype(np.float32)
        tl, tr, br, bl = src
        width = max(np.linalg.norm(tr - tl), np.linalg.norm(br - bl))
        height = max(np.linalg.norm(bl - tl), np.linalg.norm(br - tr))
        if width < 2 or height < 2:
            raise ValueError("perspective quadrilateral is degenerate")
        destination = np.asarray(
            [[0, 0], [width - 1, 0], [width - 1, height - 1], [0, height - 1]], dtype=np.float32
        )
        perspective = cv2.getPerspectiveTransform(src, destination)
        image = cv2.warpPerspective(
            image,
            perspective,
            (int(round(width)), int(round(height))),
            borderMode=cv2.BORDER_CONSTANT,
            borderValue=(255, 255, 255),
        )
        matrix = _compose(perspective, matrix)
        parameters["transformation_chain"].append(
            {"operation": "perspective", "matrix": perspective.tolist()}
        )
        parameters["perspective"] = True
        parameters["perspective_quad_source"] = list(config.perspective_quad)
        parameters["operation_parameters"]["perspective"] = {"method": "provided_page_quad"}
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    if config.denoise and float(cv2.Laplacian(gray, cv2.CV_64F).var()) > 120:
        image = cv2.fastNlMeansDenoisingColored(image, None, 5, 5, 7, 21)
        parameters["denoise"] = True
        parameters["operation_parameters"]["denoise"] = {
            "method": "fastNlMeansDenoisingColored",
            "h": 5,
            "h_color": 5,
            "template_window": 7,
            "search_window": 21,
        }
    if config.enhance_contrast and float(np.percentile(gray, 95) - np.percentile(gray, 5)) < 150:
        lab = cv2.cvtColor(image, cv2.COLOR_BGR2LAB)
        lightness, channel_a, channel_b = cv2.split(lab)
        image = cv2.cvtColor(
            cv2.merge(
                (
                    cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(lightness),
                    channel_a,
                    channel_b,
                )
            ),
            cv2.COLOR_LAB2BGR,
        )
        parameters["contrast_enhanced"] = True
        parameters["operation_parameters"]["contrast"] = {
            "method": "CLAHE",
            "clip_limit": 2.0,
            "tile_grid_size": [8, 8],
        }
    if config.adaptive_threshold:
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        binary = cv2.adaptiveThreshold(
            gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 7
        )
        image = cv2.cvtColor(binary, cv2.COLOR_GRAY2BGR)
        parameters["thresholded"] = True
        parameters["operation_parameters"]["threshold"] = {
            "method": "adaptive_gaussian",
            "block_size": 31,
            "constant": 7,
        }
    height, width = image.shape[:2]
    scale = min(1.0, config.max_side / max(width, height))
    if scale < 1:
        out_size = (max(1, round(width * scale)), max(1, round(height * scale)))
        image = cv2.resize(image, out_size, interpolation=cv2.INTER_AREA)
        matrix = _compose(np.diag([out_size[0] / width, out_size[1] / height, 1.0]), matrix)
        parameters["transformation_chain"].append(
            {
                "operation": "scale",
                "matrix": np.diag([out_size[0] / width, out_size[1] / height, 1.0]).tolist(),
            }
        )
        parameters["scale"] = [out_size[0] / width, out_size[1] / height]
    if min(image.shape[:2]) < 8:
        raise UnusableImage("processed image is too small")
    inverse = np.linalg.inv(matrix)
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    spread = float(np.percentile(gray, 95) - np.percentile(gray, 5))
    quality = {
        "contrast_spread": spread,
        "sharpness_laplacian_variance": float(cv2.Laplacian(gray, cv2.CV_64F).var()),
        "status": "low_quality" if spread < 35 else "usable",
    }
    if spread < 35:
        warnings.append("low_contrast")
    if max(source_width, source_height) < 512:
        warnings.append("low_resolution")
    return PreparedImage(
        image,
        source_width,
        source_height,
        reference,
        digest,
        matrix,
        inverse,
        parameters,
        warnings,
        quality,
    )
