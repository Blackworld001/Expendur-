
# ==========================================
# EXPENDUR - ADVANCED OCR TEST
# Phase 8.6
# ==========================================

import json

from pathlib import Path

from advanced_ocr import (
    process_advanced_receipt
)


# ==========================================
# 1. Get receipt location
# ==========================================

receipt_path = input(
    "Enter receipt file path: "
).strip().strip('"')


# ==========================================
# 2. Select language profile
# ==========================================

print("\nLANGUAGE PROFILES")

print("1. Indian - English, Hindi, Marathi")

print("2. Latin - English, German")

language_choice = input(
    "Select language profile (1/2): "
).strip()

if language_choice == "2":

    profile = "latin"

else:

    profile = "indian"


# ==========================================
# 3. Select processing mode
# ==========================================

print("\nPROCESSING MODES")

print("1. Normal processing")

print("2. Exhaustive processing")

mode_choice = input(
    "Select processing mode (1/2): "
).strip()

exhaustive = False

if mode_choice == "2":

    exhaustive = True


try:

    # ======================================
    # 4. Execute advanced OCR
    # ======================================

    print("\nProcessing receipt...")

    result = process_advanced_receipt(

        receipt_path,

        profile,

        exhaustive

    )


    # ======================================
    # 5. Display document summary
    # ======================================

    print("\n===================================")

    print("ADVANCED OCR RESULT")

    print("===================================")

    print(
        "Status:",
        result["status"]
    )

    print(
        "Document type:",
        result["document_type"]
    )

    print(
        "Language profile:",
        result["language_profile"]
    )

    print(
        "Pages processed:",
        result["pages_processed"]
    )

    print(
        "Readable pages:",
        result["readable_pages"]
    )

    print(
        "Processing time:",
        result["processing_seconds"],
        "seconds"
    )

    confidence = result[
        "recognition_confidence"
    ]

    if confidence is not None:

        print(

            "OCR confidence:",

            round(confidence * 100, 2),

            "%"

        )

    else:

        print(
            "OCR confidence: Not applicable "
            "or unavailable"
        )


    # ======================================
    # 6. Display recognized text
    # ======================================

    print("\nRECOGNIZED TEXT")

    print("-----------------------------------")

    print(
        result["ocr_text"]
    )


    # ======================================
    # 7. Display page recognition details
    # ======================================

    for page in result["pages"]:

        print("\nPAGE:", page["page_number"])

        print(
            "Source:",
            page["source"]
        )

        recognition = page["recognition"]

        if recognition is None:

            continue

        print(

            "Selected variant:",

            recognition["variant"]

        )

        print(

            "Text blocks:",

            len(recognition["text_blocks"])

        )

        print(

            "Uncertain text blocks:",

            recognition["low_confidence_blocks"]

        )

        print("\nVARIANT COMPARISON")

        for attempt in recognition["attempts"]:

            print(

                attempt["variant"],

                "| Confidence:",

                attempt["confidence"],

                "| Characters:",

                attempt["character_count"],

                "| Score:",

                attempt["selection_score"]

            )


    # ======================================
    # 8. Display financial field candidates
    # ======================================

    print("\nFINANCIAL FIELD CANDIDATES")

    print(

        json.dumps(

            result["extracted_fields"],

            indent=4,

            ensure_ascii=False

        )

    )


    # ======================================
    # 9. Display warnings
    # ======================================

    if result["warnings"]:

        print("\nREVIEW WARNINGS")

        for warning in result["warnings"]:

            print("-", warning)


    # ======================================
    # 10. Save structured result locally
    # ======================================

    output_folder = Path(
        "advanced_ocr_test"
    )

    output_folder.mkdir(
        exist_ok=True
    )

    output_path = (

        output_folder

        / "advanced_ocr_result.json"

    )

    with output_path.open(

        "w",

        encoding="utf-8"

    ) as output_file:

        json.dump(

            result,

            output_file,

            indent=4,

            ensure_ascii=False,

            allow_nan=False

        )

    print("\nResult saved:", output_path)

    print("\n===================================")

    print("OCR TEST EXECUTION COMPLETED")

    print("Recognition status:", result["status"])

    print("===================================")


except Exception as error:

    print("\nADVANCED OCR TEST FAILED")

    print(
        "Error type:",
        type(error).__name__
    )

    print(
        "Error:",
        str(error)
    )
