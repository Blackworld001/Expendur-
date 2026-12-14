# EXPENDUR - Duplicate Receipt Detection
# Transaction-based duplicate verification

import logging
import re

from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

import imagehash
from PIL import Image, ImageOps
from google.cloud.firestore_v1.base_query import FieldFilter

from firebase_config import db
from config import Config
from intelligence_storage import (
    calculate_storage_hash,
    validate_finance_read_access
)

# 1. Configuration

receipts_collection = db.collection("receipts")
expenses_collection = db.collection("expenses")
intelligence_collection = db.collection("receipt_intelligence")
users_collection = db.collection("users")

IMAGE_EXTENSIONS = ["jpg", "jpeg", "png"]

HASH_SIZE = 8
SIMILARITY_THRESHOLD = 6
MAX_SCAN_RECEIPTS = 200
MAX_IMAGE_PIXELS = 25_000_000

logger = logging.getLogger(__name__)


# 2. Retrieve submitted expense

def get_submitted_expense(receipt):
    expense_id = receipt.get("expense_id")
    if not expense_id:
        return None
    snapshot = expenses_collection.document(
        expense_id
    ).get(timeout=10)
    if not snapshot.exists:
        return None
    expense = snapshot.to_dict()
    if expense.get("status") == "Draft":
        return None
    if not expense.get("submitted_at"):
        return None
    if expense.get("employee_uid") != receipt.get("employee_uid"):
        return None
    if receipt.get("receipt_id") not in expense.get("receipt_ids", []):
        return None
    return expense


# 3. Verify candidate receipt

def is_candidate_receipt(receipt, candidate):
    if candidate.get("receipt_id") == receipt.get("receipt_id"):
        return False
    if candidate.get("expense_id") == receipt.get("expense_id"):
        return False
    if not candidate.get("employee_uid"):
        return False
    return True


# 4. Normalize transaction information

def normalize_text(value):
    if value is None:
        return ""
    value = str(value).strip().casefold()
    value = re.sub(r"[\W_]+", " ", value)
    return " ".join(value.split())


def normalize_identifier(value):
    if value is None:
        return ""
    value = str(value).strip().casefold()
    if value in [
        "",
        "none",
        "unknown",
        "not available",
        "unreadable",
        "n/a",
        "null"
    ]:
        return ""
    return value


def normalize_amount(value):
    if value is None:
        return None
    try:
        amount = Decimal(str(value).strip())
        if not amount.is_finite():
            return None
        if amount <= 0:
            return None
        return amount
    except (InvalidOperation, ValueError):
        return None


def normalize_date(value):
    if not value:
        return None
    try:
        return date.fromisoformat(
            str(value).strip()
        ).isoformat()
    except ValueError:
        return None


def normalize_currency(value):
    if not value:
        return ""
    currency = str(value).strip().upper()
    if not re.fullmatch(r"[A-Z]{3}", currency):
        return ""
    return currency


# 5. Read reliable extracted values

def get_field_value(fields, field_name):
    field = fields.get(field_name, {})
    if not isinstance(field, dict):
        return None
    allowed_statuses = [
        "Agreement",
        "AI only",
        "OCR only"
    ]
    if field.get("comparison_status") not in allowed_statuses:
        return None
    return field.get("value")


# 6. Retrieve extracted transaction information

def get_transaction_information(receipt):
    receipt_id = receipt.get("receipt_id")
    if not receipt_id:
        return None
    snapshot = intelligence_collection.document(
        receipt_id
    ).get(timeout=10)
    if not snapshot.exists:
        return None
    intelligence = snapshot.to_dict()
    # Verify receipt identity and ownership.
    if intelligence.get("receipt_id") != receipt_id:
        return None
    if intelligence.get("expense_id") != receipt.get("expense_id"):
        return None
    if intelligence.get("employee_uid") != receipt.get("employee_uid"):
        return None
    if intelligence.get("receipt_sha256") != receipt.get("sha256"):
        return None
    version_id = receipt.get("intelligence_version_id")
    if not version_id:
        return None
    if intelligence.get("current_version_id") != version_id:
        return None
    fields = intelligence.get("extracted_fields", {})
    information = {
        "merchant": get_field_value(
            fields, "merchant"
        ),
        "invoice_number": get_field_value(
            fields, "invoice_number"
        ),
        "receipt_number": get_field_value(
            fields, "receipt_number"
        ),
        "transaction_reference": get_field_value(
            fields, "transaction_reference"
        ),
        "date": get_field_value(
            fields, "date"
        ),
        "time": get_field_value(
            fields, "transaction_time"
        ),
        "amount": get_field_value(
            fields, "amount"
        ),
        "currency": get_field_value(
            fields, "currency"
        ),
        "tax_registration": get_field_value(
            fields, "tax_registration"
        )
    }
    return information


# 7. Prepare normalized transaction information

def normalize_transaction(information):
    if information is None:
        return None
    return {
        "merchant": normalize_text(
            information.get("merchant")
        ),
        "invoice_number": normalize_identifier(
            information.get("invoice_number")
        ),
        "receipt_number": normalize_identifier(
            information.get("receipt_number")
        ),
        "transaction_reference": normalize_identifier(
            information.get("transaction_reference")
        ),
        "date": normalize_date(
            information.get("date")
        ),
        "time": normalize_identifier(
            information.get("time")
        ),
        "amount": normalize_amount(
            information.get("amount")
        ),
        "currency": normalize_currency(
            information.get("currency")
        ),
        "tax_registration": normalize_identifier(
            information.get("tax_registration")
        )
    }


# 8. Compare transaction identifiers

def compare_transactions(first, second):
    result = {
        "matched": False,
        "conflict": False,
        "complete": False,
        "reason": "Insufficient transaction information",
        "matching_fields": [],
        "different_fields": []
    }
    first = normalize_transaction(first)
    second = normalize_transaction(second)
    if first is None or second is None:
        return result
    identifier_fields = [
        "invoice_number",
        "receipt_number",
        "transaction_reference"
    ]
    matching_identifiers = []
    different_identifiers = []
    for field in identifier_fields:
        first_value = first.get(field)
        second_value = second.get(field)
        if not first_value or not second_value:
            continue
        if first_value == second_value:
            matching_identifiers.append(field)
        else:
            different_identifiers.append(field)
    result["matching_fields"].extend(
        matching_identifiers
    )
    result["different_fields"].extend(
        different_identifiers
    )
    # Compare merchant, date, amount and currency.
    supporting_fields = [
        "merchant",
        "date",
        "amount",
        "currency"
    ]
    all_supporting_fields_match = True
    for field in supporting_fields:
        first_value = first.get(field)
        second_value = second.get(field)
        if first_value is None or first_value == "":
            all_supporting_fields_match = False
            continue
        if second_value is None or second_value == "":
            all_supporting_fields_match = False
            continue
        if first_value == second_value:
            result["matching_fields"].append(field)
        else:
            result["different_fields"].append(field)
            all_supporting_fields_match = False
    # Compare optional transaction time and merchant tax ID.
    for field in ["time", "tax_registration"]:
        first_value = first.get(field)
        second_value = second.get(field)
        if not first_value or not second_value:
            continue
        if first_value == second_value:
            result["matching_fields"].append(field)
        else:
            result["different_fields"].append(field)
    # Different transaction identifiers prevent a strong match.
    if different_identifiers:
        result["conflict"] = True
        result["complete"] = True
        result["reason"] = (
            "Different invoice, receipt or transaction reference."
        )
        return result
    # Matching items or amounts alone are insufficient.
    if not matching_identifiers:
        result["reason"] = (
            "No common reliable transaction identifier."
        )
        return result
    # A matching identifier must have consistent supporting data.
    if result["different_fields"]:
        result["conflict"] = True
        result["reason"] = (
            "Matching transaction identifier but conflicting details."
        )
        return result
    if not all_supporting_fields_match:
        result["reason"] = (
            "Matching identifier but incomplete transaction details."
        )
        return result
    result["matched"] = True
    result["complete"] = True
    result["reason"] = (
        "Matching transaction identifier, merchant, date, "
        "amount and currency."
    )
    return result


# 9. Locate original receipt securely

def get_receipt_path(receipt):
    filename = receipt.get("stored_filename")
    if not filename:
        return None
    directory = Path(Config.UPLOAD_FOLDER).resolve()
    file_path = (directory / filename).resolve()
    if file_path.parent != directory:
        return None
    if not file_path.is_file():
        return None
    return file_path


# 10. Generate perceptual image hash

def calculate_image_hash(file_path):
    with Image.open(file_path) as image:
        if image.width * image.height > MAX_IMAGE_PIXELS:
            raise ValueError("Image resolution is too large.")
        image = ImageOps.exif_transpose(image)
        image = image.convert("L")
        fingerprint = imagehash.phash(
            image,
            hash_size=HASH_SIZE
        )
        return str(fingerprint)


# 11. Retrieve or generate image fingerprint

def get_image_fingerprint(receipt):
    extension = receipt.get(
        "file_extension", ""
    ).lower()
    if extension not in IMAGE_EXTENSIONS:
        return None
    receipt_id = receipt.get("receipt_id")
    original_hash = receipt.get("sha256")
    if not receipt_id or not original_hash:
        return None
    try:
        file_path = get_receipt_path(receipt)
        if file_path is None:
            return None
        if calculate_storage_hash(file_path) != original_hash:
            return None
        saved_hash = receipt.get("perceptual_hash")
        if (
            isinstance(saved_hash, str)
            and re.fullmatch(r"[0-9a-fA-F]{16}", saved_hash)
            and receipt.get("perceptual_hash_source") == original_hash
            and receipt.get("perceptual_hash_version") == "phash-8-v1"
        ):
            return saved_hash
        fingerprint = calculate_image_hash(file_path)
        receipts_collection.document(receipt_id).update({
            "perceptual_hash": fingerprint,
            "perceptual_hash_source": original_hash,
            "perceptual_hash_version": "phash-8-v1"
        })
        return fingerprint
    except Exception:
        logger.exception(
            "Unable to generate receipt fingerprint."
        )
        return None


# 12. Compare visual fingerprints

def compare_image_hashes(first_hash, second_hash):
    if not first_hash or not second_hash:
        return None
    first = imagehash.hex_to_hash(first_hash)
    second = imagehash.hex_to_hash(second_hash)
    return int(first - second)


# 13. Prepare internal matching record

def build_match(
    receipt,
    candidate,
    expense,
    match_type,
    reason,
    comparison=None,
    image_distance=None
):
    return {
        "receipt": candidate,
        "expense": expense,
        "receipt_id": candidate.get("receipt_id"),
        "expense_id": candidate.get("expense_id"),
        "employee_uid": candidate.get("employee_uid"),
        "match_type": match_type,
        "reason": reason,
        "comparison": comparison or {},
        "image_distance": image_distance,
        "same_employee": (
            receipt.get("employee_uid")
            == candidate.get("employee_uid")
        )
    }


# 14. Exact duplicate file detection

def find_exact_duplicates(receipt):
    matches = []
    query = receipts_collection.where(
        filter=FieldFilter(
            "sha256",
            "==",
            receipt["sha256"]
        )
    )
    for snapshot in query.stream(timeout=15):
        candidate = snapshot.to_dict()
        candidate["receipt_id"] = snapshot.id
        if not is_candidate_receipt(receipt, candidate):
            continue
        expense = get_submitted_expense(candidate)
        if expense is None:
            continue
        matches.append(
            build_match(
                receipt,
                candidate,
                expense,
                "Exact file match",
                "Both uploaded files have the same SHA-256 hash."
            )
        )
    return matches


# 15. Transaction and visual verification

def find_additional_duplicates(
    receipt,
    exact_matches,
    current_information
):
    transaction_matches = []
    review_records = []
    coverage = {
        "scanned_receipts": 0,
        "eligible_receipts": 0,
        "compared_images": 0,
        "compared_information": 0,
        "unavailable_images": 0,
        "unavailable_information": 0,
        "scan_limit_reached": False,
        "current_image_available": False,
        "current_information_available": False
    }
    current_image_hash = get_image_fingerprint(
        receipt
    )
    normalized_information = normalize_transaction(
        current_information
    )
    coverage["current_image_available"] = (
        current_image_hash is not None
    )
    if normalized_information is not None:
        has_identifier = bool(
            normalized_information["invoice_number"]
            or normalized_information["receipt_number"]
            or normalized_information["transaction_reference"]
        )
        has_supporting_fields = bool(
            normalized_information["merchant"]
            and normalized_information["date"]
            and normalized_information["amount"]
            and normalized_information["currency"]
        )
        coverage["current_information_available"] = (
            has_identifier and has_supporting_fields
        )
    exact_receipt_ids = set()
    for match in exact_matches:
        exact_receipt_ids.add(
            match["receipt_id"]
        )
    query = receipts_collection.limit(
        MAX_SCAN_RECEIPTS + 1
    )
    for snapshot in query.stream(timeout=30):
        if coverage["scanned_receipts"] >= MAX_SCAN_RECEIPTS:
            coverage["scan_limit_reached"] = True
            break
        coverage["scanned_receipts"] += 1
        candidate = snapshot.to_dict()
        candidate["receipt_id"] = snapshot.id
        if snapshot.id in exact_receipt_ids:
            continue
        if not is_candidate_receipt(receipt, candidate):
            continue
        expense = get_submitted_expense(candidate)
        if expense is None:
            continue
        coverage["eligible_receipts"] += 1
        # A. Compare transaction information first.
        candidate_information = get_transaction_information(
            candidate
        )
        comparison = compare_transactions(
            current_information,
            candidate_information
        )
        if comparison["complete"]:
            coverage["compared_information"] += 1
        else:
            coverage["unavailable_information"] += 1
        # B. Compare visual fingerprints.
        image_distance = None
        visually_similar = False
        if current_image_hash is not None:
            candidate_hash = get_image_fingerprint(
                candidate
            )
            if candidate_hash is not None:
                coverage["compared_images"] += 1
                image_distance = compare_image_hashes(
                    current_image_hash,
                    candidate_hash
                )
                visually_similar = (
                    image_distance <= SIMILARITY_THRESHOLD
                )
            else:
                coverage["unavailable_images"] += 1
        # C. Strong transaction match.
        if comparison["matched"]:
            transaction_matches.append(
                build_match(
                    receipt,
                    candidate,
                    expense,
                    "Transaction match",
                    comparison["reason"],
                    comparison,
                    image_distance
                )
            )
            continue
        # D. Similar images are supporting evidence only.
        if visually_similar:
            if comparison["conflict"]:
                match_type = "Conflicting evidence"
                reason = (
                    "Receipts look similar but transaction "
                    "details differ. Review manually."
                )
            else:
                match_type = "Visual review required"
                reason = (
                    "Receipts look similar but there is "
                    "insufficient transaction evidence."
                )
            review_records.append(
                build_match(
                    receipt,
                    candidate,
                    expense,
                    match_type,
                    reason,
                    comparison,
                    image_distance
                )
            )
        # E. Matching identifier with conflicting data.
        elif (
            comparison["conflict"]
            and comparison["matching_fields"]
            and any(
                field in comparison["matching_fields"]
                for field in [
                    "invoice_number",
                    "receipt_number",
                    "transaction_reference"
                ]
            )
        ):
            review_records.append(
                build_match(
                    receipt,
                    candidate,
                    expense,
                    "Conflicting transaction details",
                    comparison["reason"],
                    comparison,
                    image_distance
                )
            )
    return transaction_matches, review_records, coverage


# 16. Prepare safe transaction details for display

def public_transaction_information(information):
    if information is None:
        information = {}
    fields = [
        "merchant",
        "invoice_number",
        "receipt_number",
        "transaction_reference",
        "date",
        "time",
        "amount",
        "currency",
        "tax_registration"
    ]
    result = {}
    for field in fields:
        value = information.get(field)
        if value is None or value == "":
            result[field] = None
        else:
            result[field] = str(value)
    return result

# ==========================================
# 16A. VERIFY DUPLICATE REVIEW PERMISSIONS
# ==========================================

def authorize_duplicate_review(user_uid, expense):

    # 1. Retrieve the requesting user's profile.

    if not user_uid:

        raise PermissionError(
            "User identity is required."
        )

    snapshot = users_collection.document(
        user_uid
    ).get(timeout=10)

    if not snapshot.exists:

        raise PermissionError("Access denied.")

    profile = snapshot.to_dict()

    # 2. Verify active account.

    if profile.get("active") is not True:

        raise PermissionError("Account inactive.")

    role = profile.get("role")

    # 3. Verify manager permissions.

    if role == "manager":

        if expense.get("manager_id") != user_uid:

            raise PermissionError(
                "Manager is not assigned to this claim."
            )

        return role

    # 4. Verify finance permissions.

    if role == "finance":

        validate_finance_read_access(
            profile,
            expense
        )

        return role

    # 5. Reject unsupported roles.

    raise PermissionError("Access denied.")
# 17. Retrieve authorized employee and receipt details
# ==========================================
# 17. RETRIEVE AUTHORIZED MATCHING DETAILS
# ==========================================

def get_matching_employee_details(
    matches,
    manager_uid,
    current_information
):

    records = []

    for match in matches:

        # 1. Prepare a restricted record by default.

        record = {
            "employee_name": "Restricted employee",
            "employee_number": "Restricted",
            "expense_id": None,
            "receipt_id": None,
            "submitted_at": None,
            "claim_status": None,
            "match_type": match["match_type"],
            "same_employee": match["same_employee"],
            "reason": "A matching or similar receipt exists.",
            "transaction": None,
            "comparison": None,
            "preview_url": None,
            "mime_type": None,
            "filename": None,
            "restricted": True
        }

        expense_id = match.get("expense_id")

        employee_uid = match.get("employee_uid")

        if not expense_id or not employee_uid:

            records.append(record)

            continue

        try:

            # 2. Verify matching receipt relationship.

            candidate = match["receipt"]

            expense = get_submitted_expense(
                candidate
            )

            if expense is None:

                records.append(record)

                continue

            # 3. Verify reviewer permissions.

            role = authorize_duplicate_review(
                manager_uid,
                expense
            )

            # 4. Retrieve employee information.

            employee_snapshot = (
                users_collection.document(employee_uid)
                .get(timeout=10)
            )

            if not employee_snapshot.exists:

                records.append(record)

                continue

            employee = employee_snapshot.to_dict()

            # Preserve existing manager restrictions.

            if role == "manager":

                if employee.get("manager_id") != manager_uid:

                    records.append(record)

                    continue

            # 5. Retrieve extracted transaction details.

            candidate_information = (
                get_transaction_information(candidate)
            )

            comparison = compare_transactions(
                current_information,
                candidate_information
            )

            # 6. Format submission date.

            submitted_at = expense.get("submitted_at")

            if hasattr(submitted_at, "isoformat"):

                submitted_at = submitted_at.isoformat()

            # 7. Prepare role-specific preview URL.

            preview_url = (
                f"/api/{role}/expenses/{expense_id}/receipts/"
                f"{candidate['receipt_id']}/preview"
            )

            # 8. Prepare authorized matching record.

            record = {

                "employee_name": (
                    employee.get("name")
                    or "Unknown employee"
                ),

                "employee_number": (
                    employee.get("employee_id")
                    or "Not available"
                ),

                "expense_id": expense_id,

                "receipt_id": candidate.get("receipt_id"),

                "submitted_at": submitted_at,

                "claim_status": expense.get("status"),

                "match_type": match["match_type"],

                "same_employee": match["same_employee"],

                "reason": match["reason"],

                "transaction": public_transaction_information(
                    candidate_information
                ),

                "comparison": comparison,

                "image_distance": match.get("image_distance"),

                "mime_type": candidate.get("mime_type"),

                "filename": candidate.get("original_filename"),

                "preview_url": preview_url,

                "restricted": False
            }

        except PermissionError:

            # Keep the restricted record.
            # Do not expose unauthorized information.

            pass

        except Exception:

            logger.exception(
                "Unable to retrieve matching receipt details."
            )

        records.append(record)

    return records
# 18. Main duplicate detection function
def check_receipt_duplicates(receipt, manager_uid):

    # 1. Verify required receipt information.

    required_fields = [
        "receipt_id",
        "expense_id",
        "employee_uid",
        "sha256"
    ]

    for field in required_fields:

        if not receipt.get(field):

            raise ValueError(
                "Receipt information is incomplete."
            )

    # 2. Verify requesting user.

    if not manager_uid:

        raise PermissionError(
            "User identity is required."
        )

    # 3. Retrieve submitted expense.

    expense = get_submitted_expense(receipt)

    if expense is None:

        raise ValueError(
            "Receipt must belong to a submitted claim."
        )

    # 4. Verify manager or finance permissions.

    authorize_duplicate_review(
        manager_uid,
        expense
    )    # Retrieve current transaction details.
    current_information = get_transaction_information(
        receipt
    )
    # Method 1: Exact file detection.
    exact_matches = find_exact_duplicates(
        receipt
    )
    # Method 2: Transaction-based detection.
    # Method 3: Supporting visual evidence.
    transaction_matches, review_records, coverage = (
        find_additional_duplicates(
            receipt,
            exact_matches,
            current_information
        )
    )
    # Only exact and transaction matches count as duplicates.
    all_matches = (
        exact_matches + transaction_matches
    )
        # Count transaction matches independently.

    transaction_match_count = len(transaction_matches)
    incomplete_exact_matches = 0

    for match in exact_matches:

        candidate = match["receipt"]

        candidate_information = get_transaction_information(
            candidate
        )

        comparison = compare_transactions(
            current_information,
            candidate_information
        )

        if comparison.get("matched"):

            transaction_match_count += 1

        elif not comparison.get("complete"):

            incomplete_exact_matches += 1

    if incomplete_exact_matches > 0:

        coverage["unavailable_information"] += (
            incomplete_exact_matches
        )
    same_employee_count = 0
    other_employee_count = 0
    for match in all_matches:
        if match["same_employee"]:
            same_employee_count += 1
        else:
            other_employee_count += 1
    total_matches = len(all_matches)
    # Retrieve authorized matching employee records.
    matching_records = get_matching_employee_details(
        all_matches,
        manager_uid,
        current_information
    )
    manual_review_records = get_matching_employee_details(
        review_records,
        manager_uid,
        current_information
    )
    # Determine comparison coverage.
    limited_check = (
        coverage["scan_limit_reached"]
        or not coverage["current_information_available"]
        or coverage["unavailable_information"] > 0
        or not coverage["current_image_available"]
        or coverage["unavailable_images"] > 0
    )
    if limited_check:
        coverage["status"] = "Partial"
    else:
        coverage["status"] = "Completed"
    # Determine final duplicate verification status.
    if total_matches > 0:
        status = "Potential duplicate"
        message = (
            "Matching receipt files or transaction identifiers "
            "were found in other submitted expenses. "
            "Review the matching receipts before approval."
        )
    elif len(review_records) > 0:
        status = "Manual review required"
        message = (
            "Similar receipts or conflicting transaction details "
            "were found. These are not counted as duplicate "
            "transactions."
        )
    elif limited_check:
        status = "Limited duplicate check"
        message = (
            "No duplicate transactions were found in the "
            "available checks. Some transaction information "
            "or receipt images were unavailable."
        )
    else:
        status = "No duplicate found"
        message = (
            "No matching receipt files or transaction "
            "identifiers were found among the checked expenses."
        )
    return {
        "status": status,
        "message": message,
        "method": (
            "SHA-256, transaction identifiers "
            "and supporting image comparison"
        ),
        "exact_matches": len(exact_matches),
        "transaction_matches": transaction_match_count,
        "information_matches": transaction_match_count,
        "incomplete_exact_matches": incomplete_exact_matches,
        "similar_matches": 0,
        # Visual similarity is no longer counted as a duplicate.
        "visual_review_count": len(review_records),
        "total_matches": total_matches,
        "same_employee_matches": same_employee_count,
        "other_employee_matches": other_employee_count,
        "current_transaction": public_transaction_information(
            current_information
        ),
        "matching_records": matching_records,
        "review_records": manual_review_records,
        "coverage": coverage,
        "requires_review": (
            total_matches > 0
            or len(review_records) > 0
            or limited_check
            
        )
    }