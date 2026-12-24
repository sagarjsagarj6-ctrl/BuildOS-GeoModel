import sys
import warnings
from pathlib import Path

from PIL import Image, UnidentifiedImageError
from pydantic import ValidationError
from pypdf import PdfReader
from pypdf.errors import (
    EmptyFileError,
    FileNotDecryptedError,
    PdfReadError,
    PdfStreamError,
    WrongPasswordError,
)

from uabi_image_io.inspection import (
    FrameSize,
    InspectionResult,
    MediaType,
    ProbeResponse,
    UploadInspectionError,
    probe_file,
    probe_response_json,
)


def inspect_in_child(
    file_path: Path,
    max_pages: int,
    max_pixels: int,
) -> InspectionResult:
    with file_path.open("rb") as source:
        signature = source.read(8)

    if signature.startswith(b"%PDF-"):
        return inspect_pdf(file_path, max_pages)
    if signature.startswith(b"\x89PNG\r\n\x1a\n"):
        return inspect_image(file_path, "image/png", max_pages, max_pixels)
    if signature.startswith(b"\xff\xd8\xff"):
        return inspect_image(file_path, "image/jpeg", max_pages, max_pixels)
    if signature[:4] in (b"II*\x00", b"MM\x00*"):
        return inspect_image(file_path, "image/tiff", max_pages, max_pixels)
    raise UploadInspectionError(
        422, "invalid_file", "The file signature is not a supported format."
    )


def inspect_pdf(file_path: Path, max_pages: int) -> InspectionResult:
    try:
        reader = PdfReader(str(file_path), strict=True)
        if reader.is_encrypted:
            raise UploadInspectionError(422, "encrypted_pdf", "Encrypted PDFs are not supported.")
        page_count = len(reader.pages)
        frames: list[FrameSize] = []
        for page in reader.pages:
            width = float(page.cropbox.width)
            height = float(page.cropbox.height)
            rotation = page.rotation % 360
            if width <= 0 or height <= 0 or rotation not in {0, 90, 180, 270}:
                raise UploadInspectionError(
                    422, "invalid_file", "The PDF page dimensions or rotation are invalid."
                )
            if rotation in {90, 270}:
                width, height = height, width
            frames.append(FrameSize(width=width, height=height))
    except (
        EmptyFileError,
        FileNotDecryptedError,
        PdfReadError,
        PdfStreamError,
        WrongPasswordError,
    ) as exc:
        raise UploadInspectionError(422, "invalid_file", "The PDF structure is invalid.") from exc
    except OSError as exc:
        raise UploadInspectionError(422, "invalid_file", "The PDF could not be read.") from exc

    if page_count < 1:
        raise UploadInspectionError(422, "invalid_file", "The PDF contains no pages.")
    if page_count > max_pages:
        raise UploadInspectionError(
            413, "page_limit_exceeded", "The PDF exceeds the configured page limit."
        )
    return InspectionResult(media_type="application/pdf", page_count=page_count, frames=frames)


def inspect_image(
    file_path: Path,
    media_type: MediaType,
    max_pages: int,
    max_pixels: int,
) -> InspectionResult:
    Image.MAX_IMAGE_PIXELS = max_pixels
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", Image.DecompressionBombWarning)
            with Image.open(file_path) as image:
                if image.format not in {"PNG", "JPEG", "TIFF"}:
                    raise UploadInspectionError(
                        422, "invalid_file", "The image decoder reports an unsupported format."
                    )
                actual_media_type = {
                    "PNG": "image/png",
                    "JPEG": "image/jpeg",
                    "TIFF": "image/tiff",
                }[image.format]
                if actual_media_type != media_type:
                    raise UploadInspectionError(
                        422, "invalid_file", "The file signature and decoded format do not match."
                    )
                page_count = getattr(image, "n_frames", 1)
                if not isinstance(page_count, int):
                    raise UploadInspectionError(
                        422, "invalid_file", "The image frame count is invalid."
                    )
                if page_count > max_pages:
                    raise UploadInspectionError(
                        413, "page_limit_exceeded", "The image exceeds the configured page limit."
                    )
                frames: list[FrameSize] = []
                pixel_total = 0
                for frame_index in range(page_count):
                    image.seek(frame_index)
                    width, height = image.size
                    pixel_total += width * height
                    if pixel_total > max_pixels:
                        raise UploadInspectionError(
                            413,
                            "pixel_limit_exceeded",
                            "The image exceeds the configured pixel limit.",
                        )
                    frames.append(FrameSize(width=width, height=height))
            with Image.open(file_path) as image:
                image.verify()
    except UploadInspectionError:
        raise
    except (Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        raise UploadInspectionError(
            413, "pixel_limit_exceeded", "The image exceeds the configured pixel limit."
        ) from exc
    except (UnidentifiedImageError, OSError, ValueError, ValidationError) as exc:
        raise UploadInspectionError(422, "invalid_file", "The image structure is invalid.") from exc

    return InspectionResult(media_type=media_type, page_count=page_count, frames=frames)


def main(argv: list[str] | None = None) -> int:
    arguments = sys.argv[1:] if argv is None else argv
    if len(arguments) != 3:
        print(
            probe_response_json(
                ProbeResponse(
                    ok=False,
                    status_code=500,
                    code="inspector_arguments",
                    detail="The file inspector received invalid arguments.",
                )
            )
        )
        return 2
    file_path = Path(arguments[0])
    max_pages = int(arguments[1])
    max_pixels = int(arguments[2])
    print(probe_response_json(probe_file(file_path, max_pages, max_pixels)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
