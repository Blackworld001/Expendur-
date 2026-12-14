
# ==========================================
# EXPENDUR - EXISTING RECEIPT COMPARISON TEST
# Phase 8.11
# ==========================================

import json

from pathlib import Path

from decimal import Decimal, InvalidOperation

from claim_comparison import (
    compare_claim_with_receipt
)


def main():

    print("===================================")

    print("EXPENDUR - RECEIPT CLAIM COMPARISON")

    print("===================================")

    file_path = (

        Path("receipt_intelligence_test")

        / "hybrid_intelligence.json"

    )

    if not file_path.is_file():

        print("Hybrid intelligence file not found.")

        return

    with open(

        file_path,

        "r",

        encoding="utf-8"

    ) as file:

        intelligence = json.load(file)

    print("\nExisting intelligence loaded.")

    if not intelligence.get("validation"):

        print("Complete Phase 8.10 validation first.")

        return

    print("\nEnter synthetic claim information.")

    merchant = input(
        "Merchant: "
    ).strip()

    amount = input(
        "Claim amount in INR: "
    ).strip()

    expense_date = input(
        "Expense date (YYYY-MM-DD): "
    ).strip()

    category = input(
        "Expense category: "
    ).strip()

    payment_method = input(
        "Payment method: "
    ).strip()

    try:

        amount_decimal = Decimal(amount)

        if not amount_decimal.is_finite():

            raise ValueError("Invalid amount.")

        if amount_decimal <= 0:

            raise ValueError(
                "Amount must be positive."
            )

        if amount_decimal > Decimal("10000000"):

            raise ValueError(
                "Amount exceeds the claim limit."
            )

        amount_minor = amount_decimal * 100

        if amount_minor != amount_minor.to_integral_value():

            raise ValueError(
                "Only two decimal places are allowed."
            )

    except (InvalidOperation, ValueError) as error:

        print("Invalid claim amount:", error)

        return

    expense = {

        "expense_id": "EXP-MANUAL-TEST",

        "merchant": merchant,

        "amount_minor": int(amount_minor),

        "currency": "INR",

        "expense_date": expense_date,

        "category_name": category,

        "payment_method": payment_method,

        "receipt_ids": [

            "REC-MANUAL-TEST"

        ],

        "resubmission_count": 0

    }

    try:

        result = compare_claim_with_receipt(

            expense,

            intelligence,

            "REC-MANUAL-TEST"

        )

    except ValueError as error:

        print("Comparison failed:", error)

        return

    print("\n===================================")

    print("COMPARISON RESULT")

    print("===================================")

    print("Status:", result["status"])

    for comparison in result["comparisons"]:

        print("\nField:", comparison["field"])

        print("Claim:", comparison["claim_value"])

        print("Receipt:", comparison["receipt_value"])

        print("Status:", comparison["status"])

        print("Finding:", comparison["message"])

        print("-----------------------------------")

    print("\nStatistics:")

    for name, value in result["statistics"].items():

        print(name, ":", value)

    output_directory = Path(
        "claim_comparison_test"
    )

    output_directory.mkdir(
        exist_ok=True
    )

    output_file = (

        output_directory

        / "manual_comparison.json"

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

    print("\nCOMPARISON TEST FINISHED")


if __name__ == "__main__":

    main()
