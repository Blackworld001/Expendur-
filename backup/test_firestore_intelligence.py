# ==========================================
# EXPENDUR - LIVE FIRESTORE INTELLIGENCE TEST
# Phase 8.12
# ==========================================

import json

from pathlib import Path

from config import Config
from firebase_config import db

from intelligence_storage import (
    store_receipt_intelligence,
    retrieve_receipt_intelligence,
    store_claim_comparison,
    verify_original_receipt
)

from receipt_intelligence import (
    process_receipt_intelligence
)

from claim_comparison import (
    compare_claim_with_receipt
)


# ==========================================
# 1. Test expense reference
# ==========================================

EXPENSE_ID = "EXP-B7F8485C4FD14968A557E389C6E811B0"


# ==========================================
# 2. Retrieve expense information
# ==========================================

def get_test_expense():

    snapshot = db.collection(
        "expenses"
    ).document(EXPENSE_ID).get(timeout=10)

    if not snapshot.exists:

        raise ValueError("Expense not found.")

    expense = snapshot.to_dict()

    if expense.get("status") != "Pending manager review":

        raise ValueError(
            "Expense must be pending manager review."
        )

    if len(expense.get("receipt_ids", [])) != 1:

        raise ValueError(
            "This test requires exactly one receipt."
        )

    return expense


# ==========================================
# 3. Retrieve receipt information
# ==========================================

def get_test_receipt(receipt_id):

    snapshot = db.collection(
        "receipts"
    ).document(receipt_id).get(timeout=10)

    if not snapshot.exists:

        raise ValueError("Receipt not found.")

    receipt = snapshot.to_dict()

    if receipt.get("expense_id") != EXPENSE_ID:

        raise ValueError(
            "Receipt belongs to another expense."
        )

    return receipt


# ==========================================
# 4. Locate original receipt
# ==========================================

def get_receipt_path(receipt):

    directory = Path(
        Config.UPLOAD_FOLDER
    ).resolve()

    file_path = (

        directory / receipt["stored_filename"]

    ).resolve()

    if file_path.parent != directory:

        raise ValueError(
            "Invalid receipt location."
        )

    if not file_path.is_file():

        raise FileNotFoundError(
            "Original receipt not found."
        )

    return file_path


# ==========================================
# 5. Load or generate intelligence
# ==========================================

def get_test_intelligence(receipt, file_path):

    existing_file = (

        Path("receipt_intelligence_test")

        / "hybrid_intelligence.json"

    )

    if existing_file.is_file():

        with existing_file.open(
            "r",
            encoding="utf-8"
        ) as file:

            intelligence = json.load(file)

        if (
            intelligence.get("success")
            and intelligence.get("validation")
            and intelligence.get("receipt_sha256")
            == receipt.get("sha256")
        ):

            verify_original_receipt(
                receipt,
                intelligence
            )

            print(
                "Existing intelligence result reused."
            )

            return intelligence

    print("\nNo matching saved extraction found.")

    print("Processing original receipt locally.")

    intelligence = process_receipt_intelligence(

        str(file_path),

        profile="latin",

        exhaustive=False,

        use_external_ai=False,

        test_mode=False

    )

    if not intelligence.get("success"):

        raise ValueError(
            "Receipt extraction failed."
        )

    if not intelligence.get("validation"):

        raise ValueError(
            "Receipt validation is missing."
        )

    verify_original_receipt(
        receipt,
        intelligence
    )

    return intelligence


# ==========================================
# 6. Execute live storage test
# ==========================================

def main():

    print("===================================")
    print("EXPENDUR - LIVE INTELLIGENCE TEST")
    print("===================================")

    # Retrieve the original claim.

    expense = get_test_expense()

    receipt_id = expense["receipt_ids"][0]

    manager_uid = expense["manager_id"]

    revision = expense.get(
        "resubmission_count", 0
    )

    receipt = get_test_receipt(receipt_id)

    file_path = get_receipt_path(receipt)

    print("\nExpense ID:", EXPENSE_ID)

    print("Receipt ID:", receipt_id)

    print("Claim status:", expense["status"])

    print("Claim revision:", revision)

    print("Receipt filename:", receipt["stored_filename"])

    # Check whether intelligence already exists.

    current = retrieve_receipt_intelligence(

        EXPENSE_ID,

        receipt_id,

        manager_uid

    )

    if current.get("intelligence") is not None:

        print("\nExisting stored intelligence found.")

        print("Version:", current["version_id"])

        print("Test stopped to prevent redundant writes.")

        return

    print("\nThis test will create Firestore records")
    print("and a private intelligence JSON file.")

    print("It will not change the claim approval status.")

    confirmation = input(
        "\nContinue with test claim? (YES/NO): "
    ).strip().upper()

    if confirmation != "YES":

        print("Test cancelled.")

        return

    # Generate or reuse receipt extraction.

    intelligence = get_test_intelligence(
        receipt,
        file_path
    )

    print("\n[PASS] Receipt intelligence available")

    # Store the complete intelligence result.

    storage_result = store_receipt_intelligence(

        EXPENSE_ID,

        receipt_id,

        manager_uid,

        intelligence,

        expected_revision=revision,

        expected_current_version=None

    )

    version_id = storage_result["version_id"]

    print("[PASS] Intelligence stored successfully")

    print("Version ID:", version_id)

    # Retrieve the stored intelligence.

    retrieved = retrieve_receipt_intelligence(

        EXPENSE_ID,

        receipt_id,

        manager_uid

    )

    if retrieved["intelligence"] != intelligence:

        raise ValueError(
            "Retrieved intelligence does not match."
        )

    print("[PASS] Intelligence retrieved successfully")

    print("[PASS] Complete extraction preserved")

    # Compare the claim against the receipt.

    comparison = compare_claim_with_receipt(

        expense,

        retrieved["intelligence"],

        receipt_id

    )

    print("[PASS] Claim comparison generated")

    # Save the comparison in Firestore.

    comparison_result = store_claim_comparison(

        EXPENSE_ID,

        receipt_id,

        manager_uid,

        version_id,

        comparison

    )

    comparison_id = comparison_result[
        "comparison_id"
    ]

    print("[PASS] Claim comparison stored")

    print("Comparison ID:", comparison_id)

    # Verify all three Firestore records.

    current_snapshot = db.collection(
        "receipt_intelligence"
    ).document(receipt_id).get(timeout=10)

    version_snapshot = db.collection(
        "intelligence_versions"
    ).document(version_id).get(timeout=10)

    comparison_snapshot = db.collection(
        "claim_comparisons"
    ).document(comparison_id).get(timeout=10)

    if not current_snapshot.exists:

        raise ValueError(
            "Current intelligence record missing."
        )

    if not version_snapshot.exists:

        raise ValueError(
            "Version record missing."
        )

    if not comparison_snapshot.exists:

        raise ValueError(
            "Comparison record missing."
        )

    print("[PASS] All three Firestore records exist")

    current_data = current_snapshot.to_dict()

    if current_data.get("current_version_id") != version_id:

        raise ValueError(
            "Current version reference mismatch."
        )

    if current_data.get("latest_comparison_id") != comparison_id:

        raise ValueError(
            "Comparison reference mismatch."
        )

    print("[PASS] Firestore references verified")

    # Verify that the original claim is unchanged.

    updated_expense = get_test_expense()

    if updated_expense != expense:

        raise ValueError(
            "Original expense document changed."
        )

    print("[PASS] Original expense preserved")

    # Display comparison findings.

    print("\n===================================")
    print("COMPARISON FINDINGS")
    print("===================================")

    for finding in comparison["comparisons"]:

        print("\nField:", finding["field"])

        print("Claim:", finding["claim_value"])

        print("Receipt:", finding["receipt_value"])

        print("Status:", finding["status"])

        print("Finding:", finding["message"])

    print("\n===================================")
    print("LIVE FIRESTORE STORAGE TEST PASSED")
    print("===================================")


# ==========================================
# 7. Start test
# ==========================================

if __name__ == "__main__":

    try:

        main()

    except Exception as error:

        print("\nTEST FAILED")

        print("Error type:", type(error).__name__)

        print("Error:", error)

        raise