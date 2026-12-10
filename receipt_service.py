# EXPENDUR - receipt_service.py
# Stores private receipts and checks access. Employee OCR is disabled.


"""
EXPENDUR - Receipt Management Service

Responsibilities:
    1. Secure receipt uploads
    2. File content validation
    3. Private receipt storage
    4. Firestore receipt metadata
    5. Expense and receipt linking
    6. Authorized receipt retrieval
"""

import hashlib
import warnings

from pathlib import Path
from uuid import uuid4

from flask import (
    Blueprint,
    jsonify,
    request,
    session,
    current_app,
    send_file
)

from firebase_admin import firestore
from werkzeug.utils import secure_filename
from PIL import Image, UnidentifiedImageError
from pypdf import PdfReader

from firebase_config import db
from security import require_roles
from ocr_service import process_receipt
from datetime import date
from threading import Lock


# ==================================================
# 1. Blueprint Configuration
# ==================================================

receipt_bp = Blueprint(
    "receipt",
    __name__,
    url_prefix="/api/employee"
)


# ==================================================
# 2. Firestore Collections
# ==================================================

receipts_collection = db.collection("receipts")
expenses_collection = db.collection("expenses")
history_collection = db.collection("expense_history")


# ==================================================
# 3. Receipt Configuration
# ==================================================

ALLOWED_FORMATS = {
    "jpg": "JPEG",
    "jpeg": "JPEG",
    "png": "PNG",
    "pdf": "PDF"
}

MIME_TYPES = {
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "png": "image/png",
    "pdf": "application/pdf"
}

MAX_RECEIPT_SIZE = 10 * 1024 * 1024
MAX_RECEIPTS_PER_EXPENSE = 5
MAX_IMAGE_PIXELS = 25_000_000
MAX_PDF_PAGES = 20


# ==================================================
# 4. Private Storage Directory
# ==================================================

def get_receipt_directory():
    """
    Return the private receipt storage directory.
    Create it automatically when required.
    """

    directory = Path(
        current_app.config["UPLOAD_FOLDER"]
    ).resolve()

    directory.mkdir(
        parents=True,
        exist_ok=True
    )

    return directory


# ==================================================
# 5. Receipt Reference Generator
# ==================================================

def generate_receipt_id():
    """
    Generate a unique receipt reference.
    """

    return f"REC-{uuid4().hex.upper()}"


# ==================================================
# 6. File Extension Validation
# ==================================================

def validate_filename(filename):
    """
    Validate and sanitize the original filename.
    """

    if not filename:
        raise ValueError("Select a receipt file.")

    safe_name = secure_filename(filename)

    if "." not in safe_name:
        raise ValueError("File extension is missing.")

    extension = safe_name.rsplit(".", 1)[1].lower()

    if extension not in ALLOWED_FORMATS:
        raise ValueError(
            "Only JPG, JPEG, PNG and PDF files are allowed."
        )

    return safe_name, extension


# ==================================================
# 7. Actual File Content Validation
# ==================================================

def validate_file_content(file_path, extension):
    """
    Verify actual file content instead of trusting
    the filename extension supplied by the browser.
    """

    if extension == "pdf":

        try:
            with file_path.open("rb") as pdf_file:

                reader = PdfReader(
                    pdf_file,
                    strict=True
                )

                if reader.is_encrypted:
                    raise ValueError(
                        "Encrypted PDFs are not supported."
                    )

                page_count = len(reader.pages)

                if not 1 <= page_count <= MAX_PDF_PAGES:
                    raise ValueError(
                        "PDF must contain between "
                        "1 and 20 pages."
                    )

        except ValueError:
            raise

        except Exception as error:
            raise ValueError(
                "Invalid or damaged PDF document."
            ) from error

        return

    try:

        with warnings.catch_warnings():

            warnings.simplefilter(
                "error",
                Image.DecompressionBombWarning
            )

            with Image.open(file_path) as image:

                expected_format = ALLOWED_FORMATS[
                    extension
                ]

                if image.format != expected_format:
                    raise ValueError(
                        "File content does not match "
                        "its extension."
                    )

                if (
                    image.width * image.height
                    > MAX_IMAGE_PIXELS
                ):
                    raise ValueError(
                        "Image resolution is too large."
                    )

                image.verify()

    except ValueError:
        raise

    except (
        UnidentifiedImageError,
        OSError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning
    ) as error:

        raise ValueError(
            "Invalid, damaged or oversized image."
        ) from error


# ==================================================
# 8. SHA-256 Receipt Fingerprint
# ==================================================

def calculate_file_hash(file_path):
    """
    Generate a SHA-256 fingerprint of the receipt.

    This fingerprint will later support exact
    duplicate receipt detection.
    """

    sha256 = hashlib.sha256()

    with file_path.open("rb") as file:

        while True:
            chunk = file.read(8192)
            if not chunk:
                break
            sha256.update(chunk)

    return sha256.hexdigest()


# ==================================================
# 9. Expense Ownership Verification
# ==================================================

def get_employee_expense(expense_id, employee_uid):
    """
    Retrieve an expense only if it belongs
    to the authenticated employee.
    """

    expense_reference = expenses_collection.document(
        expense_id
    )

    snapshot = expense_reference.get(timeout=10)

    if not snapshot.exists:
        raise LookupError("Expense not found.")

    expense = snapshot.to_dict()

    if expense.get("employee_uid") != employee_uid:
        raise LookupError("Expense not found.")

    return expense_reference, expense


# ==================================================
# 10. Receipt Metadata Model
# ==================================================

def build_receipt_document(
    receipt_id,
    expense_id,
    employee_uid,
    original_name,
    stored_name,
    extension,
    file_size,
    file_hash
):
    """
    Prepare receipt metadata for Firestore.
    """

    return {
        "receipt_id": receipt_id,
        "expense_id": expense_id,
        "employee_uid": employee_uid,

        "original_filename": original_name,
        "stored_filename": stored_name,

        "file_extension": extension,
        "mime_type": MIME_TYPES[extension],
        "file_size": file_size,
        "sha256": file_hash,

        "ocr_status": "Pending",
        "ocr_text": None,

        "extracted_merchant": None,
        "extracted_amount_minor": None,
        "extracted_date": None,

        "verification_status": "Pending",
        "duplicate_status": "Not checked",
        "fraud_flags": [],

        "created_at": firestore.SERVER_TIMESTAMP,
        "updated_at": firestore.SERVER_TIMESTAMP
    }


# ==================================================
# 11. Atomic Receipt and Expense Linking
# ==================================================

@firestore.transactional
def link_receipt(
    transaction,
    expense_reference,
    receipt_reference,
    receipt_document,
    employee_uid
):
    """
    Create receipt metadata and link it to an expense
    within a Firestore transaction.
    """

    snapshot = expense_reference.get(
        transaction=transaction
    )

    if not snapshot.exists:
        raise LookupError("Expense not found.")

    expense = snapshot.to_dict()

    if expense.get("employee_uid") != employee_uid:
        raise LookupError("Expense not found.")

    if expense.get("status") not in ["Draft", "Information required"]:
        raise ValueError(
            "Receipts can only be attached to drafts or claims requiring clarification."
        )

    receipt_ids = expense.get("receipt_ids", [])

    if len(receipt_ids) >= MAX_RECEIPTS_PER_EXPENSE:
        raise ValueError(
            "Maximum five receipts per expense."
        )

    transaction.create(
        receipt_reference,
        receipt_document
    )

    transaction.update(
        expense_reference,
        {
            "receipt_ids": firestore.ArrayUnion([
                receipt_document["receipt_id"]
            ]),
            "updated_at": firestore.SERVER_TIMESTAMP
        }
    )

    history_reference = history_collection.document()

    transaction.create(
        history_reference,
        {
            "expense_id": receipt_document["expense_id"],
            "performed_by": employee_uid,
            "action": "RECEIPT_UPLOADED",
            "previous_status": expense.get("status"),
            "new_status": expense.get("status"),
            "description": "Employee attached a receipt.",
            "created_at": firestore.SERVER_TIMESTAMP
        }
    )


# ==================================================
# 12. Receipt Upload API
# ==================================================

@receipt_bp.route(
    "/expenses/<expense_id>/receipts",
    methods=["POST"]
)
@require_roles("employee")
def upload_receipt(expense_id):
    """
    Upload a receipt and attach it to an expense.
    """

    file_path = None
    receipt_reference = None
    commit_attempted = False
    database_saved = False

    try:

        employee_uid = session["uid"]

        expense_reference, expense = get_employee_expense(
            expense_id,
            employee_uid
        )

        if expense.get("status") not in ["Draft", "Information required"]:
            raise ValueError(
                "Receipts can only be attached to drafts or claims requiring clarification."
            )

        uploaded_file = request.files.get("receipt")

        if uploaded_file is None:
            raise ValueError("No receipt file provided.")

        original_name, extension = validate_filename(
            uploaded_file.filename
        )

        receipt_id = generate_receipt_id()

        stored_name = f"{receipt_id}.{extension}"

        file_path = (
            get_receipt_directory() / stored_name
        )

        # Save the original receipt privately.
        uploaded_file.save(file_path)

        file_size = file_path.stat().st_size

        if file_size == 0:
            raise ValueError("Receipt file is empty.")

        if file_size > MAX_RECEIPT_SIZE:
            raise ValueError(
                "Receipt must not exceed 10 MB."
            )

        validate_file_content(
            file_path,
            extension
        )

        file_hash = calculate_file_hash(file_path)

        receipt_document = build_receipt_document(
            receipt_id=receipt_id,
            expense_id=expense_id,
            employee_uid=employee_uid,
            original_name=original_name,
            stored_name=stored_name,
            extension=extension,
            file_size=file_size,
            file_hash=file_hash
        )

        receipt_reference = receipts_collection.document(
            receipt_id
        )

        transaction = db.transaction()

        commit_attempted = True

        link_receipt(
            transaction,
            expense_reference,
            receipt_reference,
            receipt_document,
            employee_uid
        )

        database_saved = True

        return jsonify({
            "success": True,
            "message": "Receipt uploaded successfully.",
            "receipt_id": receipt_id,
            "expense_id": expense_id,
            "ocr_status": "Pending"
        }), 201

    except LookupError as error:

        return jsonify({
            "success": False,
            "message": str(error)
        }), 404

    except ValueError as error:

        return jsonify({
            "success": False,
            "message": str(error)
        }), 400

    except Exception:

        current_app.logger.exception(
            "Receipt upload failed."
        )

        return jsonify({
            "success": False,
            "message": "Unable to upload receipt."
        }), 503

    finally:

        # Avoid deleting a file if the database commit
        # succeeded but its response was interrupted.
        if file_path and not database_saved:

            safe_to_delete = not commit_attempted

            if commit_attempted and receipt_reference:

                try:
                    snapshot = receipt_reference.get(
                        timeout=5
                    )

                    safe_to_delete = not snapshot.exists

                except Exception:
                    safe_to_delete = False

            if safe_to_delete:

                try:
                    file_path.unlink(missing_ok=True)

                except OSError:
                    current_app.logger.exception(
                        "Receipt cleanup failed."
                    )


# ==================================================
# 13. Retrieve Expense Receipts
# ==================================================

@receipt_bp.route(
    "/expenses/<expense_id>/receipts",
    methods=["GET"]
)
@require_roles("employee")
def get_expense_receipts(expense_id):
    """
    Retrieve receipt metadata for an owned expense.
    """

    try:

        employee_uid = session["uid"]

        _, expense = get_employee_expense(
            expense_id,
            employee_uid
        )

        receipts = []

        for receipt_id in expense.get("receipt_ids", []):

            snapshot = receipts_collection.document(
                receipt_id
            ).get(timeout=10)

            if not snapshot.exists:
                continue

            receipt = snapshot.to_dict()

            if receipt.get("employee_uid") != employee_uid:
                continue

            if receipt.get("expense_id") != expense_id:
                continue

            receipts.append({
                "id": receipt_id,
                "filename": receipt.get(
                    "original_filename", ""
                ),
                "file_size": receipt.get("file_size", 0),
                "mime_type": receipt.get("mime_type", ""),
                "ocr_status": receipt.get("ocr_status"),
                "ocr_result": receipt.get("ocr_result"),
                "reviewed_fields": receipt.get("reviewed_fields"),
                "comparison": compare_fields(receipt.get("reviewed_fields") or (receipt.get("ocr_result") or {}).get("extracted_fields", {}), expense),
                "editable": expense.get("status") in ["Draft", "Information required"],
                "verification_status": receipt.get(
                    "verification_status"
                ),
                "preview_url": (
                    f"/api/employee/receipts/"
                    f"{receipt_id}/preview"
                )
            })

        return jsonify({
            "success": True,
            "receipts": receipts,
            "count": len(receipts)
        }), 200

    except LookupError as error:

        return jsonify({
            "success": False,
            "message": str(error)
        }), 404

    except Exception:

        current_app.logger.exception(
            "Unable to retrieve receipts."
        )

        return jsonify({
            "success": False,
            "message": "Unable to retrieve receipts."
        }), 503


# ==================================================
# 14. Secure Receipt Preview
# ==================================================

@receipt_bp.route(
    "/receipts/<receipt_id>/preview",
    methods=["GET"]
)
@require_roles("employee")
def preview_receipt(receipt_id):
    """
    Serve a private receipt to its authorized owner.
    """

    try:

        snapshot = receipts_collection.document(
            receipt_id
        ).get(timeout=10)

        if not snapshot.exists:
            raise LookupError("Receipt not found.")

        receipt = snapshot.to_dict()

        if receipt.get("employee_uid") != session["uid"]:
            raise LookupError("Receipt not found.")

        _, expense = get_employee_expense(
            receipt["expense_id"],
            session["uid"]
        )

        if receipt_id not in expense.get("receipt_ids", []):
            raise LookupError("Receipt not found.")

        directory = get_receipt_directory()

        file_path = (
            directory / receipt["stored_filename"]
        ).resolve()

        if file_path.parent != directory:
            raise LookupError("Receipt not found.")

        if not file_path.is_file():
            raise LookupError(
                "Original receipt file is unavailable."
            )

        response = send_file(
            file_path,
            mimetype=receipt["mime_type"],
            as_attachment=(
                receipt["file_extension"] == "pdf"
            ),
            download_name=receipt["original_filename"],
            max_age=0
        )

        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"

        return response

    except LookupError as error:

        return jsonify({
            "success": False,
            "message": str(error)
        }), 404

    except Exception:

        current_app.logger.exception(
            "Receipt retrieval failed."
        )

        return jsonify({
            "success": False,
            "message": "Unable to retrieve receipt."
        }), 503


# ==================================================
# 15. Receipt API Health Check
# ==================================================

@receipt_bp.route(
    "/receipts/health",
    methods=["GET"]
)
@require_roles("employee")
def receipt_health():
    """
    Verify receipt service initialization.
    """

    get_receipt_directory()

    return jsonify({
        "success": True,
        "module": "Receipt Management",
        "status": "Ready",
        "storage": "Private local storage",
        "allowed_formats": list(ALLOWED_FORMATS),
        "maximum_file_size_mb": 10,
        "maximum_receipts_per_expense": 5
    }), 200


# ==================================================
# 16. OCR authorization and comparison
# ==================================================

_scan_lock = Lock()


def owned_receipt(receipt_id):
    reference = receipts_collection.document(receipt_id)
    snapshot = reference.get(timeout=10)
    receipt = snapshot.to_dict() if snapshot.exists else None
    if not receipt or receipt.get("employee_uid") != session["uid"]:
        raise LookupError("Receipt not found.")
    expense_ref, expense = get_employee_expense(receipt["expense_id"], session["uid"])
    if receipt_id not in expense.get("receipt_ids", []):
        raise LookupError("Receipt not found.")
    return reference, receipt, expense_ref, expense


def compare_fields(fields, expense):
    """Compare candidates, not proof of fraud or authenticity."""
    result = {}
    for key, expense_key in (("merchant", "merchant"), ("amount_minor", "amount_minor"), ("date", "expense_date")):
        left, right = fields.get(key), expense.get(expense_key)
        if left is None or left == "" or right is None or right == "":
            result[key] = "Unknown"
        else:
            result[key] = "Match" if str(left).strip().casefold() == str(right).strip().casefold() else "Different"
    return result


@firestore.transactional
def save_ocr(transaction, reference, expense_ref, uid, updates, action):
    """Recheck ownership and draft state at commit time."""
    receipt = reference.get(transaction=transaction).to_dict() or {}
    expense = expense_ref.get(transaction=transaction).to_dict() or {}
    if receipt.get("employee_uid") != uid or expense.get("employee_uid") != uid or reference.id not in expense.get("receipt_ids", []):
        raise LookupError("Receipt not found.")
    if expense.get("status") != "Draft":
        raise ValueError("Only draft receipts can be changed.")
    if action == "OCR_SCANNED" and receipt.get("ocr_result"):
        return
    if action == "OCR_REVIEWED" and not receipt.get("ocr_result"):
        raise ValueError("Scan the receipt first.")
    transaction.update(reference, {**updates, "updated_at": firestore.SERVER_TIMESTAMP})
    transaction.create(history_collection.document(), {
        "expense_id": expense_ref.id, "performed_by": uid,
        "action": action, "previous_status": "Draft", "new_status": "Draft",
        "description": "Receipt OCR processed" if action == "OCR_SCANNED" else "Employee reviewed receipt OCR fields",
        "created_at": firestore.SERVER_TIMESTAMP
    })


# ==================================================
# 17. Run OCR and cache original recognition output
# ==================================================

@receipt_bp.route("/receipts/<receipt_id>/scan", methods=["POST"])
@require_roles("employee")
def scan_receipt(receipt_id):
    return jsonify(success=False, message="OCR is reserved for the upcoming manager review workflow."), 403

def _legacy_scan_receipt(receipt_id):
    if not _scan_lock.acquire(blocking=False):
        return jsonify(success=False, message="Another receipt is being scanned. Try again shortly."), 409
    try:
        reference, receipt, expense_ref, expense = owned_receipt(receipt_id)
        if receipt.get("ocr_result"):
            return jsonify(success=True, message="Existing OCR result reused.")
        if expense.get("status") != "Draft":
            raise ValueError("Only draft receipts can be scanned.")
        directory = get_receipt_directory()
        path = (directory / receipt["stored_filename"]).resolve()
        if path.parent != directory or not path.is_file():
            raise LookupError("Original receipt file is unavailable.")
        result = process_receipt(path)
        fields = result["extracted_fields"]
        save_ocr(db.transaction(), reference, expense_ref, session["uid"], {
            "ocr_result": result, "ocr_status": "Completed",
            "ocr_text": result["ocr_text"], "extracted_merchant": fields.get("merchant"),
            "extracted_amount_minor": fields.get("amount_minor"), "extracted_date": fields.get("date"),
            "verification_status": "Pending employee review"
        }, "OCR_SCANNED")
        return jsonify(success=True, message="Receipt scanned. Review the extracted information.")
    except LookupError as error:
        return jsonify(success=False, message=str(error)), 404
    except ValueError as error:
        return jsonify(success=False, message=str(error)), 400
    except Exception:
        current_app.logger.exception("OCR processing failed")
        return jsonify(success=False, message="OCR failed. Check the receipt and try again."), 503
    finally:
        _scan_lock.release()


# ==================================================
# 18. Validate and preserve employee-reviewed fields
# ==================================================

@receipt_bp.route("/receipts/<receipt_id>/review", methods=["PUT"])
@require_roles("employee")
def review_receipt(receipt_id):
    return jsonify(success=False, message="Receipt verification is reserved for authorized reviewers."), 403

def _legacy_review_receipt(receipt_id):
    try:
        reference, receipt, expense_ref, expense = owned_receipt(receipt_id)
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            raise ValueError("Invalid review data.")
        fields = {}
        for key, limit in (("merchant", 120), ("invoice_number", 80), ("date", 10)):
            value = data.get(key)
            if value is not None and (not isinstance(value, str) or len(value) > limit):
                raise ValueError("Invalid " + key)
            fields[key] = value.strip() or None if value else None
        if fields["date"]:
            fields["date"] = date.fromisoformat(fields["date"]).isoformat()
        for key in ("amount_minor", "tax_amount_minor"):
            value = data.get(key)
            if value is not None and (type(value) is not int or not 0 <= value <= 100_000_000_000):
                raise ValueError("Invalid " + key)
            fields[key] = value
        save_ocr(db.transaction(), reference, expense_ref, session["uid"], {
            "reviewed_fields": fields, "reviewed_by": session["uid"],
            "reviewed_at": firestore.SERVER_TIMESTAMP,
            "verification_status": "Employee reviewed"
        }, "OCR_REVIEWED")
        return jsonify(success=True, message="Review saved. Original OCR retained.")
    except LookupError as error:
        return jsonify(success=False, message=str(error)), 404
    except ValueError as error:
        return jsonify(success=False, message=str(error)), 400
    except Exception:
        current_app.logger.exception("OCR review failed")
        return jsonify(success=False, message="Unable to save review."), 503
