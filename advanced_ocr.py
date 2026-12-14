
# EXPENDUR - Simplified Advanced OCR

from pathlib import Path
from time import perf_counter

from pypdf import PdfReader
from ocr_service import (
    process_receipt,
    extract_fields,
    PROFILES
)


def process_advanced_receipt(
    file_path,
    profile="indian",
    exhaustive=False
):
    start_time = perf_counter()
    path = Path(file_path)

    # 1. Validate receipt

    if not path.is_file():
        raise FileNotFoundError("Receipt not found.")

    if not 0 < path.stat().st_size <= 10 * 1024 * 1024:
        raise ValueError("Invalid receipt file size.")

    if profile not in PROFILES:
        raise ValueError("Invalid language profile.")

    if path.suffix.lower() not in {
        ".jpg", ".jpeg", ".png", ".pdf"
    }:
        raise ValueError("Unsupported receipt format.")

    pages = []
    confidence = None
    warnings = []

    # 2. Read embedded PDF text

    if path.suffix.lower() == ".pdf":

        reader = PdfReader(path)

        if reader.is_encrypted:
            raise ValueError("Encrypted PDF not supported.")

        if not 1 <= len(reader.pages) <= 20:
            raise ValueError("Maximum 20 PDF pages allowed.")

        for number, page in enumerate(reader.pages, 1):

            text = (page.extract_text() or "").strip()

            pages.append({
                "page_number": number,
                "text": text,
                "source": "Embedded PDF text"
            })

    # 3. Use EasyOCR for images and scanned PDFs

    needs_ocr = not pages

    for page in pages:
        if not page["text"]:
            needs_ocr = True

    if needs_ocr:

        result = process_receipt(path, profile)

        raw_text = result["ocr_text"]
        confidence = result["recognition_confidence"]
        page_count = result["pages_processed"]

        readable_pages = 1 if raw_text.strip() else 0

        if page_count > 1:
            warnings.append(
                "OCR text is combined across PDF pages."
            )

        pages = [{
            "page_number": 1,
            "text": raw_text,
            "source": "EasyOCR"
        }]

    else:

        page_count = len(pages)
        readable_pages = len(pages)

        text_parts = []

        for page in pages:
            text_parts.append(page["text"])

        raw_text = "\n".join(text_parts)

    # 4. Extract basic receipt fields

    fields = None

    if page_count == 1 and raw_text.strip():
        fields = extract_fields(raw_text.splitlines())

    if page_count > 1:
        warnings.append(
            "Multi-page financial fields require AI review."
        )

    # 5. Return OCR result

    status = "Completed"

    if not raw_text.strip():
        status = "No readable text"
    elif readable_pages < page_count:
        status = "Partial"

    document_type = "Image"

    if path.suffix.lower() == ".pdf":
        document_type = "PDF"

    return {
        "engine": "EXPENDUR OCR",
        "engine_version": "4.0",
        "status": status,
        "document_type": document_type,
        "language_profile": profile,
        "languages": PROFILES[profile],
        "pages_processed": page_count,
        "readable_pages": readable_pages,
        "ocr_text": raw_text[:30000],
        "recognition_confidence": confidence,
        "extracted_fields": fields,
        "pages": pages,
        "warnings": warnings,
        "requires_review": True,
        "processing_seconds": round(
            perf_counter() - start_time, 2
        )
    }
