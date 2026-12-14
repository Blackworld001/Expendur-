
# EXPENDUR - Simple Claim Comparison

import re
from decimal import Decimal
from datetime import date, datetime, timezone
from difflib import SequenceMatcher

from receipt_validation import parse_decimal, normalize_currency


# 1. Normalize text

def normalize_text(value):
    if value is None:
        return ""

    value = str(value).casefold()
    value = re.sub(r"[^\w\s]", " ", value)

    return " ".join(value.split())


# 2. Read structured AI information

def get_ai_data(intelligence):
    engine = intelligence.get("ai_engine") or {}
    result = engine.get("result") or {}

    return result.get("data") or {}


# 3. Read extracted receipt values

def get_receipt_value(intelligence, field):
    validation = intelligence.get("validation", {})
    fields = validation.get("reconciled_fields", {})
    result = fields.get(field, {})

    if result.get("comparison_status") in [
        "Disagreement",
        "Currency comparison unavailable"
    ]:
        return None

    data = get_ai_data(intelligence)

    merchant = data.get("merchant") or {}
    transaction = data.get("transaction") or {}
    financial = data.get("financial") or {}

    ai_fields = {
        "merchant": merchant.get("name"),
        "amount": financial.get("grand_total"),
        "date": transaction.get("transaction_date"),
        "currency": transaction.get("currency")
    }

    ai_field = ai_fields.get(field)

    if isinstance(ai_field, dict):
        if ai_field.get("certainty") != "clear":
            return None

        if not ai_field.get("evidence"):
            return None

    if field == "currency":
        total = financial.get("grand_total") or {}

        if total.get("currency"):
            if total.get("certainty") != "clear":
                return None

            if not total.get("evidence"):
                return None

            if isinstance(ai_field, dict):
                transaction_currency = (
                    ai_field.get("normalized_value")
                    or ai_field.get("value")
                )

                if transaction_currency:
                    if normalize_currency(transaction_currency) != (
                        normalize_currency(total["currency"])
                    ):
                        return None

    return result.get("suggested_value")


# 4. Add a comparison result

def add_result(
    results, field, claim, receipt, status, message
):
    results.append({
        "field": field,
        "claim_value": claim,
        "receipt_value": receipt,
        "status": status,
        "message": message,
        "details": None,
        "requires_review": status != "Match"
    })


# 5. Compare currency

def compare_currency(expense, intelligence, results):
    claim = normalize_currency(expense.get("currency"))

    receipt = normalize_currency(
        get_receipt_value(intelligence, "currency")
    )

    if not claim or not receipt:
        status = "Uncertain"
        message = "Currency could not be established."

    elif claim == receipt:
        status = "Match"
        message = "Currencies match."

    else:
        status = "Mismatch"
        message = "Claim and receipt currencies differ."

    add_result(
        results, "currency", claim, receipt, status, message
    )

    return status == "Match"


# 6. Compare amount

def compare_amount(
    expense, intelligence, results, currency_matches
):
    claim = None

    amount_minor = expense.get("amount_minor")

    if type(amount_minor) is int and amount_minor > 0:
        claim = Decimal(amount_minor) / Decimal("100")

    receipt = parse_decimal(
        get_receipt_value(intelligence, "amount")
    )

    if len(expense.get("receipt_ids", [])) != 1:
        status = "Not comparable"
        message = "Claim contains multiple receipts."

    elif not currency_matches:
        status = "Not comparable"
        message = "Currency comparison is unavailable."

    elif claim is None or receipt is None or receipt <= 0:
        status = "Uncertain"
        message = "Reliable receipt amount is unavailable."

    elif abs(claim - receipt) <= Decimal("0.02"):
        status = "Match"
        message = "Claim and receipt amounts match."

    elif claim < receipt:
        status = "Partial match"
        message = "Claim may be a partial reimbursement."

    else:
        status = "Mismatch"
        message = "Claim amount exceeds receipt total."

    if claim is not None:
        claim = str(claim)

    if receipt is not None:
        receipt = str(receipt)

    add_result(
        results, "amount", claim, receipt, status, message
    )


# 7. Compare merchant

def compare_merchant(expense, intelligence, results):
    claim = expense.get("merchant")
    receipt = get_receipt_value(intelligence, "merchant")

    first = normalize_text(claim)
    second = normalize_text(receipt)

    if not first or not second:
        status = "Uncertain"
        message = "Merchant information is uncertain."

    elif first == second:
        status = "Match"
        message = "Merchant names match."

    else:
        similarity = SequenceMatcher(
            None, first, second
        ).ratio()

        if similarity >= 0.60:
            status = "Partial match"
            message = "Merchant names are similar."

        else:
            status = "Mismatch"
            message = "Merchant names differ."

    add_result(
        results, "merchant", claim, receipt, status, message
    )


# 8. Compare transaction date

def compare_date(expense, intelligence, results):
    claim = expense.get("expense_date")
    receipt = get_receipt_value(intelligence, "date")

    try:
        claim_date = date.fromisoformat(str(claim))
        receipt_date = date.fromisoformat(str(receipt))

        if claim_date == receipt_date:
            status = "Match"
            message = "Transaction dates match."

        else:
            status = "Mismatch"
            message = "Transaction dates differ."

    except (ValueError, TypeError):
        status = "Uncertain"
        message = "Reliable transaction date is unavailable."

    add_result(
        results, "date", claim, receipt, status, message
    )


# 9. Normalize payment methods

def normalize_payment(value):
    value = normalize_text(value)

    methods = {
        "cash": "cash",
        "bar": "cash",
        "credit card": "credit card",
        "debit card": "debit card",
        "card": "card",
        "upi": "upi",
        "bank transfer": "bank transfer",
        "net banking": "bank transfer"
    }

    return methods.get(value)


# 10. Compare payment method

def compare_payment(expense, intelligence, results):
    claim = expense.get("payment_method")

    data = get_ai_data(intelligence)
    transaction = data.get("transaction") or {}
    field = transaction.get("payment_method") or {}

    receipt = None

    if field.get("certainty") == "clear":
        if field.get("evidence"):
            receipt = (
                field.get("normalized_value")
                or field.get("value")
            )

    first = normalize_payment(claim)
    second = normalize_payment(receipt)

    if not first or not second:
        status = "Uncertain"
        message = "Payment method could not be confirmed."

    elif first == second:
        status = "Match"
        message = "Payment methods match."

    elif "card" in [first, second] and (
        first in ["card", "credit card", "debit card"]
        and second in ["card", "credit card", "debit card"]
    ):
        status = "Partial match"
        message = "Card type could not be confirmed."

    else:
        status = "Mismatch"
        message = "Payment methods differ."

    add_result(
        results, "payment_method",
        claim, receipt, status, message
    )


# 11. Generate comparison statistics

def build_statistics(results):
    statistics = {
        "matches": 0,
        "partial_matches": 0,
        "mismatches": 0,
        "uncertain": 0,
        "not_comparable": 0,
        "total": len(results)
    }

    status_keys = {
        "Match": "matches",
        "Partial match": "partial_matches",
        "Mismatch": "mismatches",
        "Uncertain": "uncertain",
        "Not comparable": "not_comparable"
    }

    for result in results:
        key = status_keys[result["status"]]
        statistics[key] += 1

    return statistics


# 12. Main comparison function

def compare_claim_with_receipt(
    expense, intelligence, receipt_id
):
    if not expense.get("expense_id"):
        raise ValueError("Expense reference is missing.")

    if receipt_id not in expense.get("receipt_ids", []):
        raise ValueError("Receipt is not linked to claim.")

    if not intelligence.get("success"):
        raise ValueError("Receipt extraction is unavailable.")

    if not intelligence.get("validation"):
        raise ValueError("Receipt validation is unavailable.")

    results = []

    currency_matches = compare_currency(
        expense, intelligence, results
    )

    compare_amount(
        expense, intelligence, results, currency_matches
    )

    compare_merchant(expense, intelligence, results)
    compare_date(expense, intelligence, results)
    compare_payment(expense, intelligence, results)

    statistics = build_statistics(results)

    status = "Compared fields agree"

    if statistics["mismatches"]:
        status = "Differences detected"

    elif statistics["uncertain"]:
        status = "Incomplete comparison"

    elif statistics["not_comparable"]:
        status = "Limited comparison"

    elif statistics["partial_matches"]:
        status = "Review required"

    review_points = []

    for result in results:
        if result["status"] != "Match":
            review_points.append(result["message"])

    return {
        "success": True,
        "comparison_version": "2.0",
        "expense_id": expense["expense_id"],
        "receipt_id": receipt_id,
        "receipt_sha256": intelligence.get("receipt_sha256"),
        "claim_revision": expense.get("resubmission_count", 0),
        "status": status,
        "comparisons": results,
        "statistics": statistics,
        "summary": {
            "matching_fields": statistics["matches"],
            "mismatching_fields": statistics["mismatches"],
            "review_points": review_points,
            "conclusion": "Findings require human review."
        },
        "requires_review": True,
        "compared_at": datetime.now(timezone.utc).isoformat()
    }
