
# ==========================================
# EXPENDUR - RECEIPT VALIDATION TEST
# Phase 8.10
# ==========================================


# ==========================================
# 1. Import required libraries
# ==========================================

import json

from pathlib import Path

from receipt_validation import (
    validate_receipt_intelligence
)


# ==========================================
# 2. Load existing intelligence result
# ==========================================

def load_intelligence_result():

    file_path = Path(

        "receipt_intelligence_test"

        / Path("hybrid_intelligence.json")

    )

    if not file_path.is_file():

        raise FileNotFoundError(

            "Hybrid intelligence JSON not found. "

            "Complete the Phase 8.9 test first."

        )

    with open(

        file_path,

        "r",

        encoding="utf-8"

    ) as file:

        result = json.load(file)

    return result


# ==========================================
# 3. Display validation summary
# ==========================================

def display_summary(result):

    print("\n===================================")

    print("RECEIPT VALIDATION RESULT")

    print("===================================")

    print("Status:", result["status"])

    print(

        "Validation version:",

        result["validation_version"]

    )

    print(

        "Requires review:",

        result["requires_review"]

    )

    statistics = result["statistics"]

    print("\nVALIDATION STATISTICS")

    print("Passed:", statistics["passed"])

    print("Errors:", statistics["errors"])

    print("Warnings:", statistics["warnings"])

    print(

        "Information:",

        statistics["information"]

    )

    print("Total:", statistics["total"])


# ==========================================
# 4. Display reconciled fields
# ==========================================

def display_reconciled_fields(result):

    print("\n===================================")

    print("RECONCILED RECEIPT FIELDS")

    print("===================================")

    for field_name, field in result[
        "reconciled_fields"
    ].items():

        print("\nField:", field_name)

        print(

            "OCR value:",

            field["local_value"]

        )

        print(

            "Gemini value:",

            field["ai_value"]

        )

        print(

            "Suggested value:",

            field["suggested_value"]

        )

        print(

            "Source:",

            field["source"]

        )

        print(

            "Comparison:",

            field["comparison_status"]

        )

        print(

            "Verified:",

            field["verified"]

        )

        print("-----------------------------------")


# ==========================================
# 5. Display validation findings
# ==========================================

def display_findings(result):

    print("\n===================================")

    print("VALIDATION FINDINGS")

    print("===================================")

    for index, finding in enumerate(

        result["findings"],

        start=1

    ):

        print("\nFinding:", index)

        print("Category:", finding["category"])

        print("Code:", finding["code"])

        print("Severity:", finding["severity"])

        print("Field:", finding["field"])

        print("Message:", finding["message"])

        if finding["expected"] is not None:

            print(

                "Expected:",

                finding["expected"]

            )

        if finding["actual"] is not None:

            print(

                "Actual:",

                finding["actual"]

            )

        print("-----------------------------------")


# ==========================================
# 6. Save validation result
# ==========================================

def save_validation_result(result):

    output_directory = Path(
        "receipt_validation_test"
    )

    output_directory.mkdir(
        exist_ok=True
    )

    output_file = (

        output_directory

        / "validation_result.json"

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
# 7. Main testing function
# ==========================================

def main():

    print("===================================")

    print("EXPENDUR - RECEIPT VALIDATION")

    print("===================================")

    print(

        "\nLoading existing hybrid "

        "intelligence result..."

    )

    try:

        intelligence_result = (
            load_intelligence_result()
        )

        print("Intelligence result loaded.")

        print(

            "Processing mode:",

            intelligence_result["processing_mode"]

        )

        print("\nValidating receipt information...")

        result = validate_receipt_intelligence(

            intelligence_result

        )

        display_summary(result)

        display_reconciled_fields(result)

        display_findings(result)

        save_validation_result(result)

        print("\n===================================")

        print("RECEIPT VALIDATION TEST FINISHED")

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
# 8. Execute independent test
# ==========================================

if __name__ == "__main__":

    main()
