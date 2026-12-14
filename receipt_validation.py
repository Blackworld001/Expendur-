# EXPENDUR - Receipt Validation

import re

from decimal import Decimal, InvalidOperation
from datetime import date, datetime, timezone


# 1. Validate monetary values

def parse_decimal(value):
    if value is None:
        return None

    value = str(value).strip()

    if len(value) > 40:
        return None

    if not re.fullmatch(r"[+-]?[0-9]+(?:\.[0-9]+)?", value):
        return None

    try:
        number = Decimal(value)

        if number.is_finite():
            return number

    except InvalidOperation:
        pass

    return None


# 2. Validate currency

def normalize_currency(value):
    if value is None:
        return None

    currency = str(value).strip().upper()

    if re.fullmatch(r"[A-Z]{3}", currency):
        return currency

    return None


# 3. Validate individual receipt fields

def validate_field(field, value):
    if value is None:
        return None

    value = str(value).strip()

    if not value:
        return None

    if field in ["amount", "tax_amount"]:
        if parse_decimal(value) is None:
            return None

    elif field == "currency":
        return normalize_currency(value)

    elif field == "date":
        try:
            return date.fromisoformat(value).isoformat()

        except ValueError:
            return None

    return value[:500]


# 4. Reconcile OCR and AI results

def validate_receipt_intelligence(intelligence):
    reconciled_fields = {}
    findings = []

    for comparison in intelligence.get("comparisons", []):
        field = comparison["field"]
        status = comparison["status"]

        local = validate_field(
            field, comparison.get("local_value")
        )

        ai = validate_field(
            field, comparison.get("ai_value")
        )

        value = None
        source = None

        if status == "Agreement":
            value = ai
            source = "OCR and Gemini"

        elif status == "AI only":
            value = ai
            source = "Gemini"

        elif status == "OCR only":
            value = local
            source = "EasyOCR"

        elif status in [
            "Disagreement",
            "Currency comparison unavailable"
        ]:
            findings.append({
                "field": field,
                "severity": "Warning",
                "message": status
            })

        if value is None:
            source = None

        # Display a candidate value without treating
        # conflicting information as verified.

        display_value = value
        display_source = source

        if display_value is None:
            if ai is not None:
                display_value = ai
                display_source = "Gemini"

            elif local is not None:
                display_value = local
                display_source = "EasyOCR"

        reconciled_fields[field] = {
            "suggested_value": value,
            "display_value": display_value,
            "display_source": display_source,
            "source": source,
            "local_value": local,
            "ai_value": ai,
            "comparison_status": status,
            "verified": False,
            "requires_review": True
        }

    return {
        "validation_version": "2.1",
        "status": "Review required",
        "receipt_sha256": intelligence.get("receipt_sha256"),
        "reconciled_fields": reconciled_fields,
        "findings": findings,
        "statistics": {
            "warnings": len(findings)
        },
        "requires_review": True,
        "validated_at": datetime.now(timezone.utc).isoformat()
    }