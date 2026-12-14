
# ==========================================
# EXPENDUR - GEMINI RECEIPT TEST
# Phase 8.7
# ==========================================

import json

from pathlib import Path

from gemini_receipt import (
    analyze_receipt_with_gemini
)


# ==========================================
# 1. Main testing function
# ==========================================

def main():

    print("\n===================================")

    print("EXPENDUR - GEMINI RECEIPT ANALYSIS")

    print("===================================")

    print(
        "\nUse only synthetic or non-sensitive "
        "test receipts."
    )

    print(
        "The original file will be sent "
        "to the Gemini API."
    )

    permission = input(

        "\nConfirm external processing "
        "of this test document (YES/NO): "

    ).strip().upper()

    if permission != "YES":

        print(
            "\nExternal processing cancelled."
        )

        return


    # ======================================
    # 2. Get receipt location
    # ======================================

    receipt_path = input(

        "\nEnter receipt file path: "

    ).strip().strip('"')


    try:

        # ==================================
        # 3. Analyze receipt
        # ==================================

        print(
            "\nSending test receipt to Gemini..."
        )

        result = analyze_receipt_with_gemini(

            receipt_path,

            test_mode=True

        )


        # ==================================
        # 4. Handle API failure
        # ==================================

        if not result["success"]:

            print("\nAI ANALYSIS FAILED")

            print(
                "Status:",
                result["status"]
            )

            print(
                "Model:",
                result.get("model")
            )

            print(
                "Error type:",
                result.get("error_type")
            )

            print(
                "Error code:",
                result.get("error_code")
            )

            print(
                "Error status:",
                result.get("error_status")
            )

            print(
                "Finish reason:",
                result.get("finish_reason")
            )

            return


        # ==================================
        # 5. Display analysis summary
        # ==================================

        print("\n===================================")

        print("GEMINI ANALYSIS RESULT")

        print("===================================")

        print(
            "Status:",
            result["status"]
        )

        print(
            "Model:",
            result["model"]
        )

        print(
            "Document format:",
            result["mime_type"]
        )

        print(
            "Pages:",
            result["page_count"]
        )

        print(
            "Processing time:",
            result["processing_seconds"],
            "seconds"
        )

        print(
            "Finish reason:",
            result["finish_reason"]
        )


        # ==================================
        # 6. Display AI understanding
        # ==================================

        print("\nDOCUMENT ANALYSIS")

        print("-----------------------------------")

        print(
            result["analysis_text"]
        )


        # ==================================
        # 7. Display API token usage
        # ==================================

        print("\nAPI TOKEN USAGE")

        print(

            json.dumps(

                result["token_usage"],

                indent=4

            )

        )


        # ==================================
        # 8. Display warnings
        # ==================================

        if result["warnings"]:

            print("\nANALYSIS WARNINGS")

            for warning in result["warnings"]:

                print("-", warning)


        # ==================================
        # 9. Create local output directory
        # ==================================

        output_folder = Path(
            "gemini_receipt_test"
        )

        output_folder.mkdir(
            exist_ok=True
        )


        # ==================================
        # 10. Save complete JSON result
        # ==================================

        json_path = (

            output_folder

            / "gemini_analysis.json"

        )

        with json_path.open(

            "w",

            encoding="utf-8"

        ) as output_file:

            json.dump(

                result,

                output_file,

                indent=4,

                ensure_ascii=False

            )


        # ==================================
        # 11. Save readable analysis report
        # ==================================

        text_path = (

            output_folder

            / "gemini_analysis.txt"

        )

        with text_path.open(

            "w",

            encoding="utf-8"

        ) as output_file:

            output_file.write(

                result["analysis_text"]

            )

        print("\nSaved:", json_path)

        print("Saved:", text_path)

        print("\n===================================")

        print("AI TEST EXECUTION COMPLETED")

        print(
            "Analysis status:",
            result["status"]
        )

        print("===================================")


    except Exception as error:

        print("\nRECEIPT PROCESSING FAILED")

        print(
            "Error type:",
            type(error).__name__
        )

        print(
            "Error:",
            str(error)
        )


# ==========================================
# 12. Execute independent test
# ==========================================

if __name__ == "__main__":

    main()
