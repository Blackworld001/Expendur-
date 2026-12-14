
# ==========================================
# EXPENDUR - STRUCTURED EXTRACTION TEST
# Phase 8.8
# ==========================================

import json

from pathlib import Path

from structured_extraction import (
    extract_structured_receipt
)


# ==========================================
# 1. Display an extracted field
# ==========================================

def display_field(label, field):

    if field is None:

        print(label + ": Not available")

        return

    value = field.get("value")

    if value is None:

        value = "Not available"

    print(label + ":", value)

    print(
        "  Certainty:",
        field.get("certainty")
    )


# ==========================================
# 2. Display financial amount
# ==========================================

def display_amount(label, field):

    if field is None:

        print(label + ": Not available")

        return

    amount = field.get("amount")

    currency = field.get("currency")

    if amount is None:

        amount = "Not available"

    if currency is None:

        currency = ""

    print(

        label + ":",

        amount,

        currency

    )


# ==========================================
# 3. Main testing function
# ==========================================

def main():

    print("\n===================================")

    print("EXPENDUR - STRUCTURED EXTRACTION")

    print("===================================")

    print(

        "\nUse only synthetic or non-sensitive "
        "test receipts."

    )

    print(

        "The original receipt will be sent "
        "to the Gemini API."

    )

    permission = input(

        "\nConfirm external processing (YES/NO): "

    ).strip().upper()

    if permission != "YES":

        print("External processing cancelled.")

        return

    receipt_path = input(

        "\nEnter receipt file path: "

    ).strip().strip('"')

    try:

        print("\nExtracting structured data...")

        result = extract_structured_receipt(

            receipt_path,

            test_mode=True

        )

        # Handle unsuccessful extraction

        if not result["success"]:

            print("\nEXTRACTION FAILED")

            print(
                "Status:",
                result["status"]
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

        data = result["data"]

        # ==================================
        # 4. Display extraction summary
        # ==================================

        print("\n===================================")

        print("STRUCTURED EXTRACTION RESULT")

        print("===================================")

        print("Status:", result["status"])

        print("Model:", result["model"])

        print(

            "Schema version:",

            result["schema_version"]

        )

        print(

            "Processing time:",

            result["processing_seconds"],

            "seconds"

        )

        print(

            "Document type:",

            data["document"]["document_type"]

        )

        print(

            "Pages:",

            result["page_count"]

        )

        # ==================================
        # 5. Merchant information
        # ==================================

        print("\nMERCHANT INFORMATION")

        merchant = data["merchant"]

        display_field(

            "Merchant name",

            merchant["name"]

        )

        display_field(

            "Address",

            merchant["address"]

        )

        display_field(

            "Tax registration",

            merchant["tax_registration"]

        )

        # ==================================
        # 6. Transaction information
        # ==================================

        print("\nTRANSACTION INFORMATION")

        transaction = data["transaction"]

        display_field(

            "Invoice number",

            transaction["invoice_number"]

        )

        display_field(

            "Receipt number",

            transaction["receipt_number"]

        )

        display_field(

            "Transaction date",

            transaction["transaction_date"]

        )

        display_field(

            "Transaction time",

            transaction["transaction_time"]

        )

        display_field(

            "Payment method",

            transaction["payment_method"]

        )

        display_field(

            "Currency",

            transaction["currency"]

        )

        # ==================================
        # 7. Financial information
        # ==================================

        print("\nFINANCIAL INFORMATION")

        financial = data["financial"]

        display_amount(

            "Subtotal",

            financial["subtotal"]

        )

        display_amount(

            "Discount",

            financial["discount"]

        )

        display_amount(

            "Total tax",

            financial["total_tax"]

        )

        display_amount(

            "Grand total",

            financial["grand_total"]

        )

        display_amount(

            "Amount paid",

            financial["amount_paid"]

        )

        display_amount(

            "Balance due",

            financial["balance_due"]

        )

        # ==================================
        # 8. Tax components
        # ==================================

        print("\nTAX COMPONENTS")

        for tax in financial["taxes"]:

            print(

                tax["tax_name"],

                "| Rate:", tax["rate_percent"],

                "| Amount:", tax["tax_amount"],

                "| Included:",

                tax["included_in_total"]

            )

        # ==================================
        # 9. Individual line items
        # ==================================

        print("\nLINE ITEMS")

        for item in data["line_items"]:

            print(

                item["description"],

                "| Quantity:", item["quantity"],

                "| Rate:", item["unit_price"],

                "| Amount:", item["amount"],

                item["currency"]

            )

        # ==================================
        # 10. Dynamic fields
        # ==================================

        print("\nDYNAMIC FIELDS")

        for field in data["dynamic_fields"]:

            display_field(

                field["label"],

                field

            )

            for evidence in field["evidence"]:

                print(

                    "  Evidence, page",

                    evidence["page_number"],

                    ":",

                    evidence["source_text"]

                )

        # ==================================
        # 11. Observations and uncertainties
        # ==================================

        print("\nAI OBSERVATIONS")

        for observation in data["observations"]:

            print(

                observation["category"],

                ":",

                observation["description"]

            )

        print("\nMISSING FIELDS")

        for field in data["missing_fields"]:

            print("-", field)

        print("\nUNCERTAINTIES")

        for uncertainty in data["uncertainties"]:

            print("-", uncertainty)

        print("\nDOCUMENT SUMMARY")

        print(data["summary"])

        # ==================================
        # 12. Display API usage
        # ==================================

        print("\nTOKEN USAGE")

        print(

            json.dumps(

                result["token_usage"],

                indent=4

            )

        )

        # ==================================
        # 13. Display warnings
        # ==================================

        if result["warnings"]:

            print("\nPROCESSING WARNINGS")

            for warning in result["warnings"]:

                print("-", warning)

        # ==================================
        # 14. Save structured result
        # ==================================

        output_folder = Path(

            "structured_extraction_test"

        )

        output_folder.mkdir(

            exist_ok=True

        )

        output_path = (

            output_folder

            / "structured_receipt.json"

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

        print("\nSaved:", output_path)

        print("\n===================================")

        print("STRUCTURED EXTRACTION TEST COMPLETED")

        print("Status:", result["status"])

        print("===================================")

    except Exception as error:

        print("\nTEST FAILED")

        print(

            "Error type:",

            type(error).__name__

        )

        print(

            "Error:",

            str(error)

        )


# ==========================================
# 15. Execute test
# ==========================================

if __name__ == "__main__":

    main()
