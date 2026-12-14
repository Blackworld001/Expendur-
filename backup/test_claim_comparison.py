
# ==========================================
# EXPENDUR - CLAIM COMPARISON TEST
# Phase 8.11
# ==========================================


# ==========================================
# 1. Import required libraries
# ==========================================

import json
import unittest

from copy import deepcopy

from pathlib import Path

from claim_comparison import (
    compare_claim_with_receipt
)


# ==========================================
# 2. Create synthetic expense document
# ==========================================

def create_test_expense():

    return {

        "expense_id": "EXP-TEST-001",

        "merchant": "Mumbai Metro",

        "title": "Business travel",

        "amount_minor": 550000,

        "currency": "INR",

        "expense_date": "2026-12-01",

        "category_name": "Travel",

        "payment_method": "UPI",

        "receipt_ids": [

            "REC-TEST-001"

        ],

        "resubmission_count": 0

    }


# ==========================================
# 3. Create synthetic reconciled field
# ==========================================

def create_test_field(value):

    return {

        "suggested_value": value,

        "source": "OCR and Gemini",

        "local_value": value,

        "ai_value": value,

        "comparison_status": "Agreement",

        "verified": False,

        "requires_review": True

    }


# ==========================================
# 4. Create synthetic intelligence
# ==========================================

def create_test_intelligence():

    return {

        "success": True,

        "status": "Completed",

        "receipt_sha256": "SYNTHETIC-TEST-HASH",

        "validation": {

            "reconciled_fields": {

                "merchant": create_test_field(
                    "Mumbai Metro"
                ),

                "amount": create_test_field(
                    "5500.00"
                ),

                "date": create_test_field(
                    "2026-12-01"
                ),

                "currency": create_test_field(
                    "INR"
                )

            }

        },

        "ai_engine": {

            "success": True,

            "result": {

                "data": {

                    "document": {

                        "document_type": "Metro ticket"

                    },

                    "transaction": {

                        "payment_method": {

                            "label": "Payment method",

                            "value": "UPI",

                            "normalized_value": "UPI",

                            "certainty": "clear",

                            "evidence": [

                                {

                                    "page_number": 1,

                                    "source_text": "UPI"

                                }

                            ]

                        }

                    }

                }

            }

        }

    }


# ==========================================
# 5. Find individual comparison
# ==========================================

def find_comparison(result, field_name):

    for comparison in result["comparisons"]:

        if comparison["field"] == field_name:

            return comparison

    raise LookupError(
        "Comparison field not found."
    )


# ==========================================
# 6. Automated test cases
# ==========================================

class ClaimComparisonTests(unittest.TestCase):

    def setUp(self):

        self.expense = create_test_expense()

        self.intelligence = (
            create_test_intelligence()
        )

    def run_comparison(self):

        return compare_claim_with_receipt(

            self.expense,

            self.intelligence,

            "REC-TEST-001"

        )

    # Test 1 - Matching amounts

    def test_01_matching_amount(self):

        result = self.run_comparison()

        amount = find_comparison(
            result, "amount"
        )

        self.assertEqual(
            amount["status"], "Match"
        )

    # Test 2 - Claim higher than receipt

    def test_02_claim_higher(self):

        self.expense["amount_minor"] = 650000

        result = self.run_comparison()

        amount = find_comparison(
            result, "amount"
        )

        self.assertEqual(
            amount["status"], "Mismatch"
        )

        self.assertEqual(

            amount["details"]["direction"],

            "Claim higher"

        )

    # Test 3 - Partial reimbursement

    def test_03_claim_lower(self):

        self.expense["amount_minor"] = 450000

        result = self.run_comparison()

        amount = find_comparison(
            result, "amount"
        )

        self.assertEqual(

            amount["status"],

            "Partial match"

        )

    # Test 4 - Different currencies

    def test_04_currency_mismatch(self):

        self.intelligence["validation"][
            "reconciled_fields"
        ]["currency"] = create_test_field(
            "CHF"
        )

        result = self.run_comparison()

        currency = find_comparison(
            result, "currency"
        )

        amount = find_comparison(
            result, "amount"
        )

        self.assertEqual(
            currency["status"], "Mismatch"
        )

        self.assertEqual(
            amount["status"], "Not comparable"
        )

    # Test 5 - Missing currency

    def test_05_missing_currency(self):

        self.intelligence["validation"][
            "reconciled_fields"
        ]["currency"] = create_test_field(
            None
        )

        result = self.run_comparison()

        amount = find_comparison(
            result, "amount"
        )

        self.assertEqual(
            amount["status"], "Not comparable"
        )

    # Test 6 - Multiple receipts

    def test_06_multiple_receipts(self):

        self.expense["receipt_ids"].append(
            "REC-TEST-002"
        )

        result = self.run_comparison()

        amount = find_comparison(
            result, "amount"
        )

        self.assertEqual(
            amount["status"], "Not comparable"
        )

    # Test 7 - Matching merchant

    def test_07_matching_merchant(self):

        result = self.run_comparison()

        merchant = find_comparison(
            result, "merchant"
        )

        self.assertEqual(
            merchant["status"], "Match"
        )

    # Test 8 - Merchant spelling variation

    def test_08_similar_merchant(self):

        self.expense["merchant"] = (
            "Mumbai Met ro"
        )

        result = self.run_comparison()

        merchant = find_comparison(
            result, "merchant"
        )

        self.assertEqual(
            merchant["status"], "Partial match"
        )

    # Test 9 - Different merchant

    def test_09_different_merchant(self):

        self.expense["merchant"] = "XYZ Cafe"

        result = self.run_comparison()

        merchant = find_comparison(
            result, "merchant"
        )

        self.assertEqual(
            merchant["status"], "Mismatch"
        )

    # Test 10 - Missing merchant

    def test_10_missing_merchant(self):

        self.expense["merchant"] = ""

        result = self.run_comparison()

        merchant = find_comparison(
            result, "merchant"
        )

        self.assertEqual(
            merchant["status"], "Uncertain"
        )

    # Test 11 - Matching transaction date

    def test_11_matching_date(self):

        result = self.run_comparison()

        transaction_date = find_comparison(
            result, "date"
        )

        self.assertEqual(
            transaction_date["status"], "Match"
        )

    # Test 12 - Different transaction date

    def test_12_date_mismatch(self):

        self.expense["expense_date"] = (
            "2026-12-02"
        )

        result = self.run_comparison()

        transaction_date = find_comparison(
            result, "date"
        )

        self.assertEqual(
            transaction_date["status"], "Mismatch"
        )

        self.assertEqual(

            transaction_date["details"][
                "difference_days"
            ],

            1

        )

    # Test 13 - Invalid receipt date

    def test_13_invalid_date(self):

        self.intelligence["validation"][
            "reconciled_fields"
        ]["date"] = create_test_field(
            "2026-02-30"
        )

        result = self.run_comparison()

        transaction_date = find_comparison(
            result, "date"
        )

        self.assertEqual(
            transaction_date["status"], "Uncertain"
        )

    # Test 14 - Matching payment method

    def test_14_matching_payment(self):

        result = self.run_comparison()

        payment = find_comparison(
            result, "payment_method"
        )

        self.assertEqual(
            payment["status"], "Match"
        )

    # Test 15 - Different payment method

    def test_15_payment_mismatch(self):

        self.expense["payment_method"] = "Cash"

        result = self.run_comparison()

        payment = find_comparison(
            result, "payment_method"
        )

        self.assertEqual(
            payment["status"], "Mismatch"
        )

    # Test 16 - Uncertain payment method

    def test_16_uncertain_payment(self):

        self.intelligence["ai_engine"][
            "result"
        ]["data"]["transaction"][
            "payment_method"
        ]["certainty"] = "uncertain"

        result = self.run_comparison()

        payment = find_comparison(
            result, "payment_method"
        )

        self.assertEqual(
            payment["status"], "Uncertain"
        )

    # Test 17 - Compatible category

    def test_17_category_compatibility(self):

        result = self.run_comparison()

        category = find_comparison(
            result, "category"
        )

        self.assertEqual(

            category["details"][
                "receipt_category_group"
            ],

            "travel"

        )

    # Test 18 - Generic document type

    def test_18_generic_document(self):

        self.intelligence["ai_engine"][
            "result"
        ]["data"]["document"][
            "document_type"
        ] = "Invoice"

        result = self.run_comparison()

        category = find_comparison(
            result, "category"
        )

        self.assertEqual(
            category["status"], "Not comparable"
        )

    # Test 19 - OCR and Gemini disagreement

    def test_19_engine_disagreement(self):

        field = self.intelligence[
            "validation"
        ]["reconciled_fields"]["amount"]

        field["comparison_status"] = (
            "Disagreement"
        )

        field["suggested_value"] = None

        result = self.run_comparison()

        amount = find_comparison(
            result, "amount"
        )

        self.assertEqual(
            amount["status"], "Uncertain"
        )

    # Test 20 - Unlinked receipt rejected

    def test_20_unlinked_receipt(self):

        with self.assertRaises(ValueError):

            compare_claim_with_receipt(

                self.expense,

                self.intelligence,

                "REC-UNLINKED"

            )

    # Test 21 - Validation required

    def test_21_validation_required(self):

        del self.intelligence["validation"]

        with self.assertRaises(ValueError):

            self.run_comparison()

    # Test 22 - Original claim preserved

    def test_22_claim_unchanged(self):

        original = deepcopy(self.expense)

        self.run_comparison()

        self.assertEqual(
            self.expense, original
        )

    # Test 23 - Original intelligence preserved

    def test_23_intelligence_unchanged(self):

        original = deepcopy(
            self.intelligence
        )

        self.run_comparison()

        self.assertEqual(
            self.intelligence, original
        )

    # Test 24 - Manual review required

    def test_24_manual_review(self):

        result = self.run_comparison()

        self.assertTrue(
            result["requires_review"]
        )

    # Test 25 - JSON compatibility

    def test_25_json_compatibility(self):

        result = self.run_comparison()

        json.dumps(
            result,
            allow_nan=False
        )

    # Test 26 - Revision tracking

    def test_26_revision_tracking(self):

        self.expense["resubmission_count"] = 2

        result = self.run_comparison()

        self.assertEqual(
            result["claim_revision"], 2
        )

    # Test 27 - Failed extraction rejected

    def test_27_failed_extraction(self):

        self.intelligence["success"] = False

        with self.assertRaises(ValueError):

            self.run_comparison()

    # Test 28 - Comparison statistics

    def test_28_statistics(self):

        result = self.run_comparison()

        statistics = result["statistics"]

        total = (

            statistics["matches"]

            + statistics["partial_matches"]

            + statistics["mismatches"]

            + statistics["uncertain"]

            + statistics["not_comparable"]

        )

        self.assertEqual(total, 6)

        self.assertEqual(
            statistics["total"], 6
        )


# ==========================================
# 7. Generate demonstration result
# ==========================================

def save_demonstration_result():

    expense = create_test_expense()

    intelligence = create_test_intelligence()

    # Simulate a higher reimbursement claim.

    expense["amount_minor"] = 650000

    result = compare_claim_with_receipt(

        expense,

        intelligence,

        "REC-TEST-001"

    )

    output_directory = Path(
        "claim_comparison_test"
    )

    output_directory.mkdir(
        exist_ok=True
    )

    output_file = (

        output_directory

        / "claim_comparison.json"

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

    print("\n===================================")

    print("CLAIM COMPARISON DEMONSTRATION")

    print("===================================")

    print("Status:", result["status"])

    for comparison in result["comparisons"]:

        print("\nField:", comparison["field"])

        print("Status:", comparison["status"])

        print("Claim:", comparison["claim_value"])

        print("Receipt:", comparison["receipt_value"])

        print("Finding:", comparison["message"])

    print("\nSaved:", output_file)


# ==========================================
# 8. Execute automated tests
# ==========================================

if __name__ == "__main__":

    suite = unittest.defaultTestLoader.loadTestsFromTestCase(
        ClaimComparisonTests
    )

    runner = unittest.TextTestRunner(
        verbosity=2
    )

    test_result = runner.run(suite)

    if test_result.wasSuccessful():

        save_demonstration_result()

        print("\nALL COMPARISON TESTS PASSED")

    else:

        print("\nCOMPARISON TESTING FAILED")

        raise SystemExit(1)
