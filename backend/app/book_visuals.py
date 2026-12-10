"""Read-only access to original artwork and structured tables in the active corpus."""

import hashlib
import math
from typing import Literal

import pymupdf
from fastapi import HTTPException, Query, Request, Response
from fastapi.responses import FileResponse

from app.config import EXTRACTED_DIR, REFERENCE_PDF
from app.main import log, resolve_generator
from app.pdf_processor import SOURCE_SHA256

_VERIFIED_PDF_SIG: tuple[int, int] | None = None

VisualKind = Literal["figure", "table"]

# Top edges in PDF points, measured against the existing artwork renders.
# Bottom edges are the verified caption coordinates.
FIGURE_TOPS = {
    "Figure 1.5.1": 84, "Figure 2.2.1": 132, "Figure 2.3.1": 206,
    "Figure 3.2.1": 52, "Figure 3.3.1": 101, "Figure 3.4.1": 49,
    "Figure 4.1.1": 47, "Figure 5.2.1": 48, "Figure 5.3.1": 51,
    "Figure 5.5.1": 460, "Figure 6.1.1": 491, "Figure 7.1.1": 408,
    "Figure 7.1.2": 183, "Figure 7.3.1": 48, "Figure 8.1.1": 48,
    "Figure 8.2.1": 434, "Figure 9.1.1": 436, "Figure 9.3.1": 237,
}


def matching_visual(parents, kind, page, label, section):
    matches = [
        parent["source"] for parent in parents.values()
        if (parent["content_type"], parent["pdf_page"], parent["label"], parent["section"])
        == (kind, page, label, section)
    ]
    if len(matches) != 1:
        raise HTTPException(404, "Original visual unavailable.")
    return matches[0]


def structured_table(source):
    headers, rows = source.get("headers"), source.get("rows")
    if (
        not isinstance(headers, list) or not headers or not all(isinstance(cell, str) for cell in headers)
        or not isinstance(rows, list) or not rows
        or any(not isinstance(row, list) or len(row) != len(headers)
               or not all(isinstance(cell, str) for cell in row) for row in rows)
    ):
        return None
    result = {"headers": headers, "rows": rows}
    if source.get("axis_labels"):
        result["axis_labels"] = source["axis_labels"]
    return result


def figure_png(source):
    page = source["pdf_page"]
    render = f"figures/renders/page-{page:02}.png"
    if source["render"] != render:
        raise ValueError("Unexpected source render.")
    original = pymupdf.Pixmap((EXTRACTED_DIR / render).read_bytes())
    scale = 1.5  # The existing extraction renders the original PDF at this scale.
    top = FIGURE_TOPS[source["label"]]
    bottom = source["caption_bbox"][1]
    bounds = pymupdf.IRect(60, math.floor(top * scale), 705, math.floor(bottom * scale))
    if not pymupdf.IRect(original.irect).contains(bounds) or bounds.is_empty:
        raise ValueError("Invalid artwork bounds.")
    crop = pymupdf.Pixmap(original.colorspace, bounds, original.alpha)
    crop.copy(original, bounds)
    return crop.tobytes("png")


def table_png(source):
    original = REFERENCE_PDF.read_bytes()
    if hashlib.sha256(original).hexdigest() != SOURCE_SHA256:
        raise ValueError("Unexpected reference PDF.")
    with pymupdf.open(stream=original) as pdf:
        page = pdf[source["pdf_page"] - 1]
        bounds = pymupdf.Rect(source["bbox"])
        if bounds.is_empty or not page.rect.contains(bounds):
            raise ValueError("Invalid table bounds.")
        return page.get_pixmap(matrix=pymupdf.Matrix(2, 2), clip=bounds).tobytes("png")


def verified_reference_pdf():
    global _VERIFIED_PDF_SIG
    stat = REFERENCE_PDF.stat()
    signature = (stat.st_mtime_ns, stat.st_size)
    if _VERIFIED_PDF_SIG != signature:
        digest = hashlib.sha256(REFERENCE_PDF.read_bytes()).hexdigest()
        if digest != SOURCE_SHA256:
            raise ValueError("Unexpected reference PDF.")
        _VERIFIED_PDF_SIG = signature
    return REFERENCE_PDF, stat.st_size


def attach_book_visuals(application):
    @application.api_route("/reference/Machine_Learning_Essentials.pdf", methods=["GET", "HEAD"])
    def reference_book(request: Request):
        try:
            pdf_path, size = verified_reference_pdf()
        except (OSError, ValueError) as exc:
            log.warning("Reference PDF unavailable (%s)", type(exc).__name__)
            raise HTTPException(404, "Reference book unavailable.") from None
        headers = {
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "public, max-age=86400",
            "Content-Length": str(size),
        }
        if request.method == "HEAD":
            return Response(status_code=200, media_type="application/pdf", headers=headers)
        return FileResponse(pdf_path, media_type="application/pdf", headers=headers)

    @application.get("/ui/book-visual")
    def book_visual(
        request: Request, kind: VisualKind, page: int = Query(ge=1, le=48),
        label: str = Query(min_length=1, max_length=64),
        section: str = Query(min_length=1, max_length=255),
        image: bool = False,
    ):
        source = matching_visual(resolve_generator(request.app).retriever.parents, kind, page, label, section)
        table = structured_table(source) if kind == "table" else None
        if not image:
            return {"caption": source["caption"], "table": table}
        try:
            content = figure_png(source) if kind == "figure" else table_png(source)
        except (OSError, RuntimeError, ValueError, KeyError, pymupdf.mupdf.FzErrorBase) as exc:
            log.warning("Original %s asset unavailable (%s)", kind, type(exc).__name__)
            raise HTTPException(404, "Original visual unavailable.") from None
        return Response(content, media_type="image/png", headers={"X-Content-Type-Options": "nosniff"})
