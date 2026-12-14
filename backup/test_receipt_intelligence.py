
# ==========================================
# EXPENDUR - HYBRID INTELLIGENCE TEST
# Phase 8.9
# ==========================================


# ==========================================
# 1. Import required libraries
# ==========================================

import json

from pathlib import Path

from receipt_intelligence import (
    process_receipt_intelligence
)


# ==========================================
# 2. Display processing summary
# ==========================================

def display_summary(result):

    print("\n===================================")
    print("HYBRID INTELLIGENCE RESULT")
    print("===================================")

    print("Success:", result["success"])

    print("Status:", result["status"])

    print("Engine:", result["engine"])

    print("Mode:", result["processing_mode"])

    print("Pages:", result["page_count"])

    print(
        "Language profile:",
        result["language_profile"]
    )

    print(
        "Processing time:",
        result["processing_seconds"],
        "seconds"
    )

    print(
        "Original unchanged:",
        result["original_file_unchanged"]
    )

    print(
        "Requires review:",
        result["requires_review"]
    )


# ==========================================
# 3. Display local OCR information
# ==========================================

def display_local_engine(result):

    local_engine = result["local_engine"]

    print("\n===================================")
    print("LOCAL OCR ENGINE")
    print("===================================")

    print("Success:", local_engine["success"])

    print("Status:", local_engine["status"])

    if local_engine["error_type"]:

        print(
            "Error:",
            local_engine["error_type"]
        )

    local_result = local_engine["result"]

    if local_result:

        print(
            "Recognition confidence:",
            local_result["recognition_confidence"]
        )

        print(
            "Readable pages:",
            local_result["readable_pages"]
        )

        print(
            "Processing time:",
            local_result["processing_seconds"]
        )

    print("\nExtracted fields:")

    for field, value in result["local_fields"].items():

        print(field, ":", value)


# ==========================================
# 4. Display Gemini information
# ==========================================

def display_ai_engine(result):

    ai_engine = result["ai_engine"]

    print("\n===================================")
    print("GEMINI AI ENGINE")
    print("===================================")

    print("Success:", ai_engine["success"])

    print("Status:", ai_engine["status"])

    print(
        "Attempts:",
        ai_engine["attempt_count"]
    )

    for attempt in ai_engine["attempts"]:

        print("\nAttempt:", attempt["attempt"])

        print("Status:", attempt["status"])

        if attempt["error_code"]:

            print(
                "Error code:",
                attempt["error_code"]
            )

        if attempt["error_type"]:

            print(
                "Error type:",
                attempt["error_type"]
            )

    print("\nExtracted fields:")

    for field, value in result["ai_fields"].items():

        print(field, ":", value)

    ai_result = ai_engine["result"]

    if ai_engine["success"]:

        data = ai_result["data"]

        print("\nDocument type:")

        print(data["document"]["document_type"])

        print("\nDynamic fields:")

        for field in data["dynamic_fields"]:

            print(
                field["label"],
                ":",
                field["value"]
            )

        print("\nAI summary:")

        print(data["summary"])

        print("\nToken usage:")

        print(ai_result["token_usage"])


# ==========================================
# 5. Display extraction comparisons
# ==========================================

def display_comparisons(result):

    print("\n===================================")
    print("ENGINE COMPARISON")
    print("===================================")

    for comparison in result["comparisons"]:

        print("\nField:", comparison["field"])

        print(
            "EasyOCR:",
            comparison["local_value"]
        )

        print(
            "Gemini:",
            comparison["ai_value"]
        )

        print(
            "Comparison:",
            comparison["status"]
        )

        print("-----------------------------------")

    print("\nComparison statistics:")

    statistics = result["comparison_statistics"]

    for name, count in statistics.items():

        print(name, ":", count)


# ==========================================
# 6. Display intelligence warnings
# ==========================================

def display_warnings(result):

    print("\n===================================")
    print("INTELLIGENCE WARNINGS")
    print("===================================")

    if not result["warnings"]:

        print("No processing warnings.")

    else:

        for warning in result["warnings"]:

            print("-", warning)


# ==========================================
# 7. Save complete intelligence result
# ==========================================

def save_result(result):

    output_directory = Path(
        "receipt_intelligence_test"
    )

    output_directory.mkdir(
        exist_ok=True
    )

    output_file = (

        output_directory

        / "hybrid_intelligence.json"

    )

    with open(
        output_file,
        "w",
        encoding="utf-8"
    ) as file:

        json.dump(

            result,

            file,

            ensure_ascii=False,

            indent=2,

            allow_nan=False

        )

    print("\nSaved:", output_file)


# ==========================================
# 8. Main testing function
# ==========================================

def main():

    print("===================================")
    print("EXPENDUR - HYBRID INTELLIGENCE")
    print("===================================")

    print("\nSelect processing mode:")

    print("1. Hybrid OCR + Gemini")

    print("2. Local OCR only")

    mode = input(
        "\nEnter choice: "
    ).strip()

    if mode not in ["1", "2"]:

        print("Invalid processing mode.")

        return

    use_external_ai = False

    test_mode = False

    if mode == "1":

        print(
            "\nUse only synthetic or "
            "non-sensitive receipts."
        )

        print(
            "The original receipt will "
            "be sent to Gemini."
        )

        permission = input(

            "Confirm external processing "
            "(YES/NO): "

        ).strip().upper()

        if permission != "YES":

            print("External processing cancelled.")

            return

        use_external_ai = True

        test_mode = True

    file_path = input(

        "\nEnter receipt file path: "

    ).strip().strip('"')

    print("\nSelect language profile:")

    print("1. Indian - English, Hindi, Marathi")

    print("2. Latin - English, German")

    profile_choice = input(

        "Enter choice: "

    ).strip()

    if profile_choice == "1":

        profile = "indian"

    elif profile_choice == "2":

        profile = "latin"

    else:

        print("Invalid language profile.")

        return

    exhaustive_choice = input(

        "\nTest all OCR variants? (YES/NO): "

    ).strip().upper()

    if exhaustive_choice not in ["YES", "NO"]:

        print("Invalid OCR variant choice.")

        return

    exhaustive = False

    if exhaustive_choice == "YES":

        exhaustive = True

    print("\nProcessing receipt...")

    print(
        "OCR and AI processing may "
        "take some time."
    )

    try:

        result = process_receipt_intelligence(

            file_path=file_path,

            profile=profile,

            exhaustive=exhaustive,

            use_external_ai=use_external_ai,

            test_mode=test_mode

        )

        display_summary(result)

        display_local_engine(result)

        display_ai_engine(result)

        display_comparisons(result)

        display_warnings(result)

        save_result(result)

        print("\n===================================")
        print("HYBRID INTELLIGENCE TEST FINISHED")
        print("===================================")

        print("Status:", result["status"])

    except Exception as error:

        print("\nTEST FAILED")

        print(
            "Error type:",
            type(error).__name__
        )

        print("Error:", str(error))


# ==========================================
# 9. Execute independent test
# ==========================================

if __name__ == "__main__":

    main()
