import io

from PIL import Image
from pypdf import PdfWriter


def make_png(width: int = 12, height: int = 8) -> bytes:
    output = io.BytesIO()
    Image.new("RGB", (width, height), color="white").save(output, format="PNG")
    return output.getvalue()


def make_pdf(page_count: int = 1) -> bytes:
    writer = PdfWriter()
    for _ in range(page_count):
        writer.add_blank_page(width=100, height=100)
    output = io.BytesIO()
    writer.write(output)
    return output.getvalue()


def upload(client, headers, content: bytes, filename: str, media_type: str = "image/png"):
    return client.post(
        "/v1/blueprints",
        headers=headers,
        files={"file": (filename, content, media_type)},
    )
