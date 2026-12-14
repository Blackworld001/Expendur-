
# ==========================================
# EXPENDUR - PDF PROCESSING TEST
# Phase 8.5
# ==========================================

import json

import cv2

from pathlib import Path

from pdf_processing import (
    analyze_pdf,
    prepare_pdf_page_for_ocr
)


# ==========================================
# 1. Get PDF location
# ==========================================

pdf_path = input(
    "Enter PDF receipt path: "
).strip().strip('"')


try:

    # ======================================
    # 2. Analyze PDF document
    # ======================================

    print("\nAnalyzing PDF document...\n")

    result = analyze_pdf(
        pdf_path
    )

    print("DOCUMENT ANALYSIS")

    print("-----------------------------------")

    print(
        "Document type:",
        result["document_type"]
    )

    print(
        "Total pages:",
        result["page_count"]
    )

    print(
        "File size:",
        result["file_size"],
        "bytes"
    )


    # ======================================
    # 3. Display individual page information
    # ======================================

    for page in result["pages"]:

        print("\n-----------------------------------")

        print(
            "Page:",
            page["page_number"]
        )

        print(
            "Page type:",
            page["page_type"]
        )

        print(
            "Text characters:",
            page["text_characters"]
        )

        print(
            "Embedded images:",
            page["image_count"]
        )

        print(
            "Visual analysis required:",
            page["requires_visual_analysis"]
        )

        print("\nExtracted text:\n")

        if page["embedded_text"]:

            print(
                page["embedded_text"]
            )

        else:

            print(
                "No embedded text available."
            )


    # ======================================
    # 4. Create test output folder
    # ======================================

    output_folder = Path(
        "pdf_processing_test"
    )

    output_folder.mkdir(
        exist_ok=True
    )


    # ======================================
    # 5. Save document analysis
    # ======================================

    report_path = (
        output_folder / "pdf_analysis.json"
    )

    with report_path.open(
        "w",
        encoding="utf-8"
    ) as report_file:

        json.dump(

            result,

            report_file,

            indent=4,

            ensure_ascii=False

        )

    print("\nSaved:", report_path)


    # ======================================
    # 6. Render the first page for testing
    # ======================================

    page_result = prepare_pdf_page_for_ocr(

        pdf_path,

        1

    )

    original_path = (
        output_folder / "page_1_original.png"
    )

    page_result["original_image"].save(
        original_path
    )

    print("Saved:", original_path)

    enhanced_path = (
        output_folder / "page_1_enhanced.png"
    )

    saved = cv2.imwrite(

        str(enhanced_path),

        page_result["enhanced_image"]

    )

    if not saved:

        raise OSError(
            "Unable to save enhanced page."
        )

    print("Saved:", enhanced_path)


    # ======================================
    # 7. Display image quality
    # ======================================

    print("\nPAGE IMAGE QUALITY\n")

    print(

        json.dumps(

            page_result["quality"],

            indent=4

        )

    )


    # ======================================
    # 8. Display document warnings
    # ======================================

    if result["warnings"]:

        print("\nDOCUMENT WARNINGS")

        for warning in result["warnings"]:

            print("-", warning)

    print("\n===================================")

    print("PDF PROCESSING SUCCESSFUL")

    print("===================================")


except Exception as error:

    print("\nPDF PROCESSING FAILED")

    print("Error:", str(error))
