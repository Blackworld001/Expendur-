# EXPENDUR - Receipt Intelligence

import hashlib
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

from advanced_ocr import process_advanced_receipt

from gemini_service import (
    extract_structured_receipt,
    external_processing_enabled,
    validate_ai_receipt
)

from receipt_validation import validate_receipt_intelligence


# 1. Standard receipt fields

STANDARD_FIELDS = [
    "merchant",
    "amount",
    "date",
    "invoice_number",
    "currency",
    "tax_amount",
    "receipt_number",
    "transaction_reference",
    "transaction_time",
    "tax_registration"
]


# 2. Monetary value conversion

def normalize_amount(value):
    try:
        amount = Decimal(str(value))

        if amount.is_finite():
            return amount

    except (InvalidOperation, ValueError, TypeError):
        pass

    return None


def convert_minor_amount(value):
    amount = normalize_amount(value)

    if amount is None:
        return None

    return str(amount / Decimal("100"))


# 3. EasyOCR extraction

def run_local_ocr(file_path, profile, exhaustive=False):
    try:
        result = process_advanced_receipt(
            file_path, profile, exhaustive
        )

        return {
            "success": result["readable_pages"] > 0,
            "status": result["status"],
            "result": result
        }

    except Exception as error:
        return {
            "success": False,
            "status": "Failed",
            "error_type": type(error).__name__,
            "result": None
        }


# 4. Gemini extraction

def run_gemini_extraction(file_path):
    if not external_processing_enabled():
        return {
            "success": False,
            "status": "Disabled",
            "result": None
        }

    try:
        result = extract_structured_receipt(file_path)

        return {
            "success": result["success"],
            "status": result["status"],
            "result": result
        }

    except Exception as error:
        return {
            "success": False,
            "status": "Failed",
            "error_type": type(error).__name__,
            "result": None
        }


# 5. Read reliable AI fields

def read_ai_field(field):
    if not isinstance(field, dict):
        return None

    if field.get("certainty") != "clear":
        return None

    return field.get("normalized_value") or field.get("value")


# 6. Extract local OCR fields

def get_local_fields(engine):
    if not engine.get("success"):
        return {}

    result = engine.get("result") or {}
    fields = result.get("extracted_fields") or {}

    return {
        "merchant": fields.get("merchant"),
        "amount": convert_minor_amount(fields.get("amount_minor")),
        "date": fields.get("date"),
        "invoice_number": fields.get("invoice_number"),
        "currency": fields.get("currency"),
        "tax_amount": convert_minor_amount(fields.get("tax_amount_minor")),
        "receipt_number": fields.get("receipt_number"),
        "transaction_reference": fields.get("transaction_reference"),
        "transaction_time": fields.get("transaction_time"),
        "tax_registration": fields.get("tax_registration")
    }


# 7. Extract structured Gemini fields

def get_ai_fields(engine):
    if not engine.get("success"):
        return {}

    result = engine.get("result") or {}
    data = result.get("data") or {}

    merchant = data.get("merchant") or {}
    transaction = data.get("transaction") or {}
    financial = data.get("financial") or {}

    total = financial.get("grand_total") or {}
    tax = financial.get("total_tax") or {}

    currency = read_ai_field(transaction.get("currency"))

    amount = None
    tax_amount = None

    if total.get("certainty") == "clear":
        amount = total.get("amount")
        currency = total.get("currency") or currency

    if tax.get("certainty") == "clear":
        if currency and tax.get("currency") == currency:
            tax_amount = tax.get("amount")

    return {
        "merchant": read_ai_field(merchant.get("name")),
        "amount": amount,
        "date": read_ai_field(transaction.get("transaction_date")),
        "invoice_number": read_ai_field(transaction.get("invoice_number")),
        "currency": currency,
        "tax_amount": tax_amount,
        "receipt_number": read_ai_field(transaction.get("receipt_number")),
        "transaction_reference": read_ai_field(
            transaction.get("transaction_reference")
        ),
        "transaction_time": read_ai_field(
            transaction.get("transaction_time")
        ),
        "tax_registration": read_ai_field(
            merchant.get("tax_registration")
        )
    }


# 8. Normalize extracted text

def normalize_text(value):
    if value is None:
        return None

    return " ".join(str(value).casefold().split()) or None


# 9. Compare OCR and Gemini results

def compare_engine_results(local_fields, ai_fields):
    comparisons = []

    for field in STANDARD_FIELDS:
        local = local_fields.get(field)
        ai = ai_fields.get(field)

        if field in ["amount", "tax_amount"]:
            first = normalize_amount(local)
            second = normalize_amount(ai)

        else:
            first = normalize_text(local)
            second = normalize_text(ai)

        if first is None and second is None:
            status = "Unavailable"

        elif first is None:
            status = "AI only"

        elif second is None:
            status = "OCR only"

        elif field in ["amount", "tax_amount"] and (
            not local_fields.get("currency")
            or not ai_fields.get("currency")
            or normalize_text(local_fields["currency"])
            != normalize_text(ai_fields["currency"])
        ):
            status = "Currency comparison unavailable"

        elif first == second:
            status = "Agreement"

        else:
            status = "Disagreement"

        comparisons.append({
            "field": field,
            "local_value": local,
            "ai_value": ai,
            "status": status,
            "requires_review": True
        })

    return comparisons


# 10. Main receipt processing function

def process_receipt_intelligence(
    file_path,
    profile="indian",
    exhaustive=False,
    use_external_ai=True,
    test_mode=False
):
    receipt = validate_ai_receipt(file_path)
    path = receipt["path"]

    original_hash = hashlib.sha256(
        path.read_bytes()
    ).hexdigest()

    local_engine = run_local_ocr(
        path, profile, exhaustive
    )

    ai_engine = {
        "success": False,
        "status": "Disabled",
        "result": None
    }

    if use_external_ai:
        ai_engine = run_gemini_extraction(path)

    final_hash = hashlib.sha256(
        path.read_bytes()
    ).hexdigest()

    if original_hash != final_hash:
        raise ValueError("Receipt changed during processing.")

    if ai_engine["success"]:
        ai_hash = ai_engine["result"].get("receipt_sha256")

        if ai_hash != original_hash:
            raise ValueError("AI receipt fingerprint mismatch.")

    local_fields = get_local_fields(local_engine)
    ai_fields = get_ai_fields(ai_engine)

    local_success = local_engine["success"]
    ai_success = ai_engine["success"]

    status = "Partial"
    warnings = []

    if local_success and ai_success:
        mode = "Hybrid"

        if (
            local_engine["status"] == "Completed"
            and ai_engine["status"] == "Completed"
        ):
            status = "Completed"

    elif local_success:
        mode = "Local OCR only"
        warnings.append("AI extraction unavailable or disabled.")

    elif ai_success:
        mode = "AI only"
        warnings.append("Local OCR unavailable.")

    else:
        mode = "Manual review required"
        status = "Failed"

    for engine in [local_engine, ai_engine]:
        result = engine.get("result") or {}
        warnings.extend(result.get("warnings", []))

    intelligence = {
        "success": local_success or ai_success,
        "status": status,
        "engine": "EXPENDUR Receipt Intelligence",
        "engine_version": "2.1",
        "processing_mode": mode,
        "receipt_sha256": original_hash,
        "mime_type": receipt["mime_type"],
        "file_size": receipt["file_size"],
        "page_count": receipt["page_count"],
        "language_profile": profile,
        "original_file_unchanged": True,
        "local_engine": local_engine,
        "ai_engine": ai_engine,
        "local_fields": local_fields,
        "ai_fields": ai_fields,
        "comparisons": compare_engine_results(
            local_fields, ai_fields
        ),
        "warnings": warnings,
        "requires_review": True,
        "processed_at": datetime.now(timezone.utc).isoformat()
    }

    intelligence["validation"] = validate_receipt_intelligence(
        intelligence
    )

    return intelligence