
# ==========================================
# EXPENDUR - PDF PROCESSING SERVICE
# Phase 8.5
# ==========================================


# 1. Import required libraries

from pathlib import Path

from pypdf import PdfReader

import pypdfium2 as pdfium

from PIL import Image

from image_preprocessing import (
    resize_receipt,
    convert_to_grayscale,
    assess_image_quality,
    enhance_contrast
)


# ==========================================
# 2. PDF configuration
# ==========================================

MAX_PDF_SIZE = 10 * 1024 * 1024

MAX_PDF_PAGES = 20

MAX_RENDER_SIDE = 2600

MAX_PAGE_TEXT = 30000

MAX_CONTENT_STREAM_SIZE = 20 * 1024 * 1024

MIN_TEXT_CHARACTERS = 40


# ==========================================
# 3. Validate PDF file
# ==========================================

def validate_pdf_file(file_path):

    path = Path(file_path)

    if not path.is_file():

        raise FileNotFoundError(
            "PDF file not found."
        )

    if path.suffix.lower() != ".pdf":

        raise ValueError(
            "Only PDF files are supported."
        )

    file_size = path.stat().st_size

    if file_size == 0:

        raise ValueError(
            "PDF file is empty."
        )

    if file_size > MAX_PDF_SIZE:

        raise ValueError(
            "PDF must not exceed 10 MB."
        )

    return path


# ==========================================
# 4. Extract embedded page text
# ==========================================

def extract_page_text(page):

    content = page.get_contents()

    if content is not None:

        content_size = len(
            content.get_data()
        )

        if content_size > MAX_CONTENT_STREAM_SIZE:

            raise ValueError(
                "PDF page content is too large."
            )

    text = page.extract_text()

    if text is None:

        text = ""

    text = text.replace("\x00", "")

    text = text.strip()

    truncated = False

    if len(text) > MAX_PAGE_TEXT:

        text = text[:MAX_PAGE_TEXT]

        truncated = True

    return text, truncated


# ==========================================
# 5. Count meaningful text characters
# ==========================================

def count_meaningful_characters(text):

    character_count = 0

    for character in text:

        if character.isalnum():

            character_count = character_count + 1

    return character_count


# ==========================================
# 6. Detect embedded images
# ==========================================

def detect_page_images(page):

    try:

        image_count = len(page.images)

        return image_count

    except Exception:

        # Unknown image count must not
        # be treated as zero.

        return None


# ==========================================
# 7. Classify individual PDF pages
# ==========================================

def classify_pdf_page(text, image_count):

    character_count = (
        count_meaningful_characters(text)
    )

    if character_count >= MIN_TEXT_CHARACTERS:

        if image_count is None:

            return "Unknown"

        if image_count > 0:

            return "Hybrid"

        return "Digital"

    if image_count is not None:

        if image_count > 0:

            return "Scanned"

    return "Unknown"


# ==========================================
# 8. Classify complete PDF document
# ==========================================

def classify_pdf_document(pages):

    page_types = set()

    for page in pages:

        page_types.add(
            page["page_type"]
        )

    if page_types == {"Digital"}:

        return "Digital"

    if page_types == {"Scanned"}:

        return "Scanned"

    if "Hybrid" in page_types:

        return "Hybrid"

    if "Digital" in page_types:

        if "Scanned" in page_types:

            return "Hybrid"

    return "Unknown"


# ==========================================
# 9. Analyze complete PDF document
# ==========================================

def analyze_pdf(file_path):

    path = validate_pdf_file(
        file_path
    )

    pages = []

    warnings = []

    with path.open("rb") as pdf_file:

        reader = PdfReader(
            pdf_file,
            strict=True
        )

        if reader.is_encrypted:

            raise ValueError(
                "Encrypted PDFs are not supported."
            )

        page_count = len(reader.pages)

        if page_count < 1:

            raise ValueError(
                "PDF does not contain any pages."
            )

        if page_count > MAX_PDF_PAGES:

            raise ValueError(
                "Maximum 20 PDF pages are supported."
            )

        # Analyze every page independently.

        for index in range(page_count):

            page = reader.pages[index]

            page_number = index + 1

            text = ""

            truncated = False

            try:

                text, truncated = (
                    extract_page_text(page)
                )

            except Exception:

                warnings.append(
                    "Embedded text extraction failed "
                    "on page " + str(page_number)
                )

            image_count = detect_page_images(
                page
            )

            page_type = classify_pdf_page(
                text,
                image_count
            )

            # A page requires visual analysis
            # unless it is classified as digital.

            requires_visual_analysis = True

            if page_type == "Digital":

                requires_visual_analysis = False

            if truncated:

                requires_visual_analysis = True

                warnings.append(
                    "Embedded text was truncated "
                    "on page " + str(page_number)
                )

            page_result = {

                "page_number": page_number,

                "page_type": page_type,

                "embedded_text": text,

                "text_characters": (
                    count_meaningful_characters(text)
                ),

                "image_count": image_count,

                "text_truncated": truncated,

                "requires_visual_analysis": (
                    requires_visual_analysis
                )

            }

            pages.append(page_result)

    document_type = classify_pdf_document(
        pages
    )

    combined_text = []

    for page in pages:

        if page["embedded_text"]:

            page_heading = (
                "--- PAGE "
                + str(page["page_number"])
                + " ---"
            )

            combined_text.append(
                page_heading
            )

            combined_text.append(
                page["embedded_text"]
            )

    return {

        "document_type": document_type,

        "page_count": page_count,

        "file_size": path.stat().st_size,

        "pages": pages,

        "combined_text": "\n".join(
            combined_text
        ),

        "warnings": warnings

    }


# ==========================================
# 10. Render a specific PDF page
# ==========================================

def render_pdf_page(file_path, page_number):

    path = validate_pdf_file(
        file_path
    )

    document = pdfium.PdfDocument(
        str(path)
    )

    try:

        page_count = len(document)

        if not 1 <= page_count <= MAX_PDF_PAGES:

            raise ValueError(
                "Unsupported PDF page count."
            )

        if not isinstance(page_number, int):

            raise ValueError(
                "Page number must be an integer."
            )

        if not 1 <= page_number <= page_count:

            raise ValueError(
                "Invalid PDF page number."
            )

        page = document[page_number - 1]

        try:

            width, height = page.get_size()

            largest_side = max(
                width,
                height
            )

            if largest_side <= 0:

                raise ValueError(
                    "Invalid PDF page dimensions."
                )

            scale = min(
                3.0,
                MAX_RENDER_SIDE / largest_side
            )

            bitmap = page.render(
                scale=scale
            )

            try:

                rendered_image = (
                    bitmap.to_pil()
                    .convert("RGB")
                    .copy()
                )

                return rendered_image

            finally:

                bitmap.close()

        finally:

            page.close()

    finally:

        document.close()


# ==========================================
# 11. Prepare PDF page for OCR
# ==========================================

def prepare_pdf_page_for_ocr(
    file_path,
    page_number
):

    original_image = render_pdf_page(
        file_path,
        page_number
    )

    grayscale_original = (
        convert_to_grayscale(
            original_image
        )
    )

    quality = assess_image_quality(
        grayscale_original
    )

    resized_image = resize_receipt(
        original_image
    )

    grayscale_image = (
        convert_to_grayscale(
            resized_image
        )
    )

    enhanced_image = enhance_contrast(
        grayscale_image
    )

    return {

        "page_number": page_number,

        "quality": quality,

        "original_image": original_image,

        "grayscale_image": grayscale_image,

        "enhanced_image": enhanced_image

    }
