# ==========================================
# EXPENDUR - INTELLIGENCE VERSIONING TEST
# Phase 8.12
# ==========================================

import json

from pathlib import Path
from copy import deepcopy

from firebase_config import db

from intelligence_storage import (
    store_receipt_intelligence,
    retrieve_receipt_intelligence,
    store_claim_comparison,
    read_intelligence_file,
    verify_original_receipt,
    validate_manager_access
)

from claim_comparison import (
    compare_claim_with_receipt
)


# ==========================================
# 1. Test references
# ==========================================

EXPENSE_ID = "EXP-B7F8485C4FD14968A557E389C6E811B0"

RECEIPT_ID = "REC-FA39A4E2DEF1409AB60EE54FECF42B5F"

OLD_VERSION_ID = "INT-588394B30FB441CC848345A4CDE18B70"

OLD_COMPARISON_ID = "CMP-EF6110F1F20441B8AE5FE1B87E95E05C"


# ==========================================
# 2. Retrieve Firestore document
# ==========================================

def get_document(collection_name, document_id):

    snapshot = db.collection(
        collection_name
    ).document(document_id).get(timeout=10)

    if not snapshot.exists:

        raise LookupError(
            collection_name + " document not found."
        )

    return snapshot.to_dict()


# ==========================================
# 3. Verify test condition
# ==========================================

def check(condition, message):

    if not condition:

        raise AssertionError(message)

    print("[PASS]", message)


# ==========================================
# 4. Load fresh hybrid intelligence
# ==========================================

def load_hybrid_intelligence():

    file_path = (
        Path("receipt_intelligence_test")
        / "hybrid_intelligence.json"
    )

    with file_path.open(
        "r",
        encoding="utf-8"
    ) as file:

        intelligence = json.load(file)

    if not intelligence.get("success"):

        raise ValueError(
            "Intelligence extraction failed."
        )

    if intelligence.get("processing_mode") != "Hybrid":

        raise ValueError(
            "Hybrid intelligence is required."
        )

    if not intelligence.get(
        "ai_engine", {}
    ).get("success"):

        raise ValueError(
            "Gemini extraction was unsuccessful."
        )

    if not intelligence.get("validation"):

        raise ValueError(
            "Extraction validation is missing."
        )

    return intelligence


# ==========================================
# 5. Unauthorized manager retrieval test
# ==========================================

def test_unauthorized_manager():

    try:

        retrieve_receipt_intelligence(
            EXPENSE_ID,
            RECEIPT_ID,
            "UNAUTHORIZED-TEST-MANAGER"
        )

    except PermissionError:

        print(
            "[PASS] Unauthorized manager access blocked"
        )

        return

    raise AssertionError(
        "Unauthorized manager access was allowed."
    )


# ==========================================
# 6. Manager role and assignment test
# ==========================================

def test_manager_assignment(expense):

    manager = {
        "role": "manager",
        "active": True
    }

    try:

        validate_manager_access(
            manager,
            "OTHER-TEST-MANAGER",
            expense
        )

    except PermissionError:

        print(
            "[PASS] Incorrect manager assignment blocked"
        )

        return

    raise AssertionError(
        "Incorrect manager assignment was allowed."
    )


# ==========================================
# 7. Outdated claim revision test
# ==========================================

def test_outdated_revision(
    manager_uid,
    version_id,
    comparison
):

    outdated_comparison = deepcopy(comparison)

    outdated_comparison["claim_revision"] = (
        comparison["claim_revision"] + 1
    )

    try:

        store_claim_comparison(
            EXPENSE_ID,
            RECEIPT_ID,
            manager_uid,
            version_id,
            outdated_comparison
        )

    except ValueError as error:

        if "older claim revision" not in str(error):

            raise

        print(
            "[PASS] Incorrect claim revision rejected"
        )

        return

    raise AssertionError(
        "Incorrect claim revision was accepted."
    )


# ==========================================
# 8. Stale intelligence version test
# ==========================================

def test_stale_version(
    manager_uid,
    comparison
):

    try:

        store_claim_comparison(
            EXPENSE_ID,
            RECEIPT_ID,
            manager_uid,
            OLD_VERSION_ID,
            comparison
        )

    except ValueError as error:

        if "version has changed" not in str(error):

            raise

        print(
            "[PASS] Stale intelligence version rejected"
        )

        return

    raise AssertionError(
        "Stale intelligence version was accepted."
    )


# ==========================================
# 9. Main versioning test
# ==========================================

def main():

    print("===================================")
    print("EXPENDUR - INTELLIGENCE VERSIONING")
    print("===================================")

    # --------------------------------------
    # 9.1 Load original expense and receipt
    # --------------------------------------

    expense = get_document(
        "expenses",
        EXPENSE_ID
    )

    receipt = get_document(
        "receipts",
        RECEIPT_ID
    )

    if expense.get("status") != "Pending manager review":

        raise ValueError(
            "Claim must be pending manager review."
        )

    manager_uid = expense["manager_id"]

    revision = expense.get(
        "resubmission_count", 0
    )

    # --------------------------------------
    # 9.2 Load historical records
    # --------------------------------------

    old_version = get_document(
        "intelligence_versions",
        OLD_VERSION_ID
    )

    old_comparison = get_document(
        "claim_comparisons",
        OLD_COMPARISON_ID
    )

    old_intelligence = read_intelligence_file(
        old_version["storage_filename"],
        old_version["file_sha256"]
    )

    current = retrieve_receipt_intelligence(
        EXPENSE_ID,
        RECEIPT_ID,
        manager_uid
    )

    if current.get("version_id") != OLD_VERSION_ID:

        raise ValueError(
            "Current version has already changed. "
            "Stop to prevent duplicate processing."
        )

    check(
        current["intelligence"] == old_intelligence,
        "Historical intelligence available"
    )

    # --------------------------------------
    # 9.3 Load new hybrid result
    # --------------------------------------

    intelligence = load_hybrid_intelligence()

    check(
        intelligence["ai_engine"]["success"],
        "Fresh Gemini intelligence available"
    )

    fingerprint = verify_original_receipt(
        receipt,
        intelligence
    )

    check(
        fingerprint == receipt["sha256"],
        "Original receipt fingerprint verified"
    )

    # --------------------------------------
    # 9.4 Confirm database writes
    # --------------------------------------

    print("\nThis test will create a new")
    print("intelligence version and comparison.")

    print("Previous versions will be preserved.")

    confirmation = input(
        "Continue? (YES/NO): "
    ).strip().upper()

    if confirmation != "YES":

        print("Test cancelled.")

        return

    # --------------------------------------
    # 9.5 Store new intelligence version
    # --------------------------------------

    stored = store_receipt_intelligence(
        EXPENSE_ID,
        RECEIPT_ID,
        manager_uid,
        intelligence,
        expected_revision=revision,
        expected_current_version=OLD_VERSION_ID
    )

    new_version_id = stored["version_id"]

    check(
        new_version_id != OLD_VERSION_ID,
        "New intelligence version created"
    )

    print("New version:", new_version_id)

    # --------------------------------------
    # 9.6 Retrieve new version
    # --------------------------------------

    retrieved = retrieve_receipt_intelligence(
        EXPENSE_ID,
        RECEIPT_ID,
        manager_uid
    )

    check(
        retrieved["version_id"] == new_version_id,
        "Current version reference updated"
    )

    check(
        retrieved["intelligence"] == intelligence,
        "New intelligence retrieved correctly"
    )

    # --------------------------------------
    # 9.7 Generate fresh comparison
    # --------------------------------------

    comparison = compare_claim_with_receipt(
        expense,
        retrieved["intelligence"],
        RECEIPT_ID
    )

    comparison_storage = store_claim_comparison(
        EXPENSE_ID,
        RECEIPT_ID,
        manager_uid,
        new_version_id,
        comparison
    )

    new_comparison_id = comparison_storage[
        "comparison_id"
    ]

    saved_comparison = get_document(
        "claim_comparisons",
        new_comparison_id
    )

    check(
        saved_comparison["comparison_result"] == comparison,
        "New claim comparison stored"
    )

    print("New comparison:", new_comparison_id)

    # --------------------------------------
    # 9.8 Verify historical records
    # --------------------------------------

    check(
        get_document(
            "intelligence_versions",
            OLD_VERSION_ID
        ) == old_version,
        "Previous intelligence document preserved"
    )

    check(
        get_document(
            "claim_comparisons",
            OLD_COMPARISON_ID
        ) == old_comparison,
        "Previous comparison preserved"
    )

    check(
        read_intelligence_file(
            old_version["storage_filename"],
            old_version["file_sha256"]
        ) == old_intelligence,
        "Previous private JSON preserved"
    )

    # --------------------------------------
    # 9.9 Execute security tests
    # --------------------------------------

    test_unauthorized_manager()

    test_manager_assignment(expense)

    test_outdated_revision(
        manager_uid,
        new_version_id,
        comparison
    )

    test_stale_version(
        manager_uid,
        comparison
    )

    # --------------------------------------
    # 9.10 Verify final references
    # --------------------------------------

    current_record = get_document(
        "receipt_intelligence",
        RECEIPT_ID
    )

    check(
        current_record["current_version_id"]
        == new_version_id,
        "Final intelligence reference verified"
    )

    check(
        current_record["latest_comparison_id"]
        == new_comparison_id,
        "Final comparison reference verified"
    )

    check(
        get_document(
            "expenses",
            EXPENSE_ID
        ) == expense,
        "Original expense document unchanged"
    )

    updated_receipt = get_document(
        "receipts",
        RECEIPT_ID
    )

    check(
        verify_original_receipt(
            updated_receipt,
            intelligence
        ) == fingerprint,
        "Original receipt unchanged"
    )

    # --------------------------------------
    # 9.11 Display new comparison
    # --------------------------------------

    print("\n===================================")
    print("UPDATED COMPARISON FINDINGS")
    print("===================================")

    for finding in comparison["comparisons"]:

        print("\nField:", finding["field"])

        print("Claim:", finding["claim_value"])

        print("Receipt:", finding["receipt_value"])

        print("Status:", finding["status"])

        print("Finding:", finding["message"])

    print("\nStatistics:", comparison["statistics"])

    print("\n===================================")
    print("ALL VERSIONING TESTS PASSED")
    print("===================================")


# ==========================================
# 10. Execute test
# ==========================================

if __name__ == "__main__":

    try:

        main()

    except Exception as error:

        print("\nTEST FAILED")

        print("Error type:", type(error).__name__)

        print("Error:", error)

        raise