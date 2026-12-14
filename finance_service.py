# ==========================================
# EXPENDUR - FINANCE SERVICE
# ==========================================
from flask import send_file
from flask import request
from firebase_admin import firestore
from intelligence_storage import (
    validate_reference,
    validate_receipt_relationship,
    retrieve_receipt_intelligence,
    calculate_storage_hash
)
from datetime import datetime, date
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
import hashlib
import re
from intelligence_worker import (
    get_saved_comparison,
    get_original_receipt_path
)

from intelligence_service import (
    build_intelligence_summary
)

from duplicate_service import (
    check_receipt_duplicates
)
import logging

from flask import (
    Blueprint,
    jsonify,
    session
)

from google.cloud.firestore_v1.base_query import (
    FieldFilter
)

from firebase_config import db
from security import require_roles
from expense_service import serialize_expense


logger = logging.getLogger(__name__)


# ==========================================
# 1. FINANCE BLUEPRINT AND COLLECTIONS
# ==========================================

finance_bp = Blueprint(
    "finance",
    __name__,
    url_prefix="/api/finance"
)

expenses = db.collection("expenses")

users = db.collection("users")
receipts = db.collection("receipts")
finance_decisions = db.collection(
    "finance_decisions"
)

expense_history = db.collection(
    "expense_history"
)
# ==========================================
# 2. FINANCE EXPENSE STATUSES
# ==========================================

FINANCE_STATUSES = [
    "Pending finance review",
    "Approved",
    "Rejected",
    "On hold",
    "Reimbursed"
]


# ==========================================
# 3. VERIFY FINANCE CLAIM ACCESS
# ==========================================

def can_view_finance_claim(claim):

    # The employee must have submitted the claim.

    if not claim.get("submitted_at"):
        return False

    # Only finance-related statuses are allowed.

    if claim.get("status") not in FINANCE_STATUSES:
        return False

    # The manager must have approved the claim.

    manager_decision = claim.get(
        "manager_decision"
    ) or {}

    if manager_decision.get("decision") != "approve":
        return False

    return True


# ==========================================
# 4. RETRIEVE FINANCE CLAIMS
# ==========================================

def get_finance_claims():

    claims = []

    documents = expenses.where(
        filter=FieldFilter(
            "status",
            "in",
            FINANCE_STATUSES
        )
    ).stream(timeout=10)

    for document in documents:

        claim = document.to_dict()

        if can_view_finance_claim(claim):

            claims.append(claim)

    return claims


# ==========================================
# 5. FINANCE AUTHORIZATION API
# ==========================================

@finance_bp.route("/verify", methods=["GET"])
@require_roles("finance")
def verify_finance():

    return jsonify({

        "success": True,

        "message": "Finance access verified.",

        "uid": session.get("uid"),

        "role": session.get("role")

    }), 200


# ==========================================
# 6. FINANCE PROFILE API
# ==========================================

@finance_bp.route("/profile", methods=["GET"])
@require_roles("finance")
def finance_profile():

    try:

        finance_uid = session.get("uid")

        document = users.document(
            finance_uid
        ).get(timeout=10)

        if not document.exists:

            return jsonify({

                "success": False,

                "message": "Finance profile not found."

            }), 404

        profile = document.to_dict()

        return jsonify({

            "success": True,

            "profile": {

                "uid": finance_uid,

                "name": profile.get("name"),

                "email": profile.get("email"),

                "employee_id": profile.get(
                    "employee_id"
                ),

                "department": profile.get(
                    "department"
                ),

                "role": profile.get("role"),

                "active": profile.get("active")

            }

        }), 200

    except Exception:

        logger.exception(
            "Finance profile retrieval failed."
        )

        return jsonify({

            "success": False,

            "message": "Unable to retrieve profile."

        }), 503


# ==========================================
# 7. ALL FINANCE EXPENSES API
# ==========================================

@finance_bp.route("/expenses", methods=["GET"])
@require_roles("finance")
def list_finance_expenses():

    try:

        claims = get_finance_claims()

        expense_list = []

        for claim in claims:

            expense_list.append(
                serialize_expense(claim)
            )

        def submission_date(claim):

            return claim.get("submitted_at") or ""

        expense_list.sort(
            key=submission_date,
            reverse=True
        )

        return jsonify({

            "success": True,

            "expenses": expense_list,

            "count": len(expense_list)

        }), 200

    except Exception:

        logger.exception(
            "Finance expense retrieval failed."
        )

        return jsonify({

            "success": False,

            "message": "Unable to retrieve expenses."

        }), 503


# ==========================================
# 8. SINGLE EXPENSE DETAILS API
# ==========================================

@finance_bp.route(
    "/expenses/<expense_id>",
    methods=["GET"]
)
@require_roles("finance")
def finance_expense_details(expense_id):

    try:

        document = expenses.document(
            expense_id
        ).get(timeout=10)

        if not document.exists:

            raise LookupError("Claim not found.")

        claim = document.to_dict()

        if not can_view_finance_claim(claim):

            raise LookupError("Claim not found.")

        expense = serialize_expense(claim)

        manager_decision = claim.get(
            "manager_decision"
        ) or {}

        decided_at = manager_decision.get(
            "decided_at"
        )

        if decided_at:

            decided_at = decided_at.isoformat()

        expense["manager_decision"] = {

            "decision": manager_decision.get(
                "decision"
            ),

            "manager_name": manager_decision.get(
                "manager_name"
            ),

            "reason": manager_decision.get(
                "reason"
            ),

            "remarks": manager_decision.get(
                "remarks"
            ),

            "decided_at": decided_at

        }
                # Retrieve latest finance decision.

        finance_decision = claim.get(
            "finance_decision"
        ) or {}

        finance_decided_at = finance_decision.get(
            "decided_at"
        )

        if finance_decided_at:

            finance_decided_at = (
                finance_decided_at.isoformat()
            )

        expense["finance_decision"] = {

            "decision": finance_decision.get(
                "decision"
            ),

            "finance_name": finance_decision.get(
                "finance_name"
            ),

            "reason": finance_decision.get(
                "reason"
            ),

            "remarks": finance_decision.get(
                "remarks"
            ),

            "decided_at": finance_decided_at,

            "previous_status": finance_decision.get(
                "previous_status"
            ),

            "new_status": finance_decision.get(
                "new_status"
            )

        }

        return jsonify({

            "success": True,

            "expense": expense

        }), 200

    except LookupError as error:

        return jsonify({

            "success": False,

            "message": str(error)

        }), 404

    except Exception:

        logger.exception(
            "Finance expense details failed."
        )

        return jsonify({

            "success": False,

            "message": "Unable to retrieve claim."

        }), 503


# ==========================================
# 9. FINANCE APPROVAL QUEUE API
# ==========================================

@finance_bp.route("/approvals", methods=["GET"])
@require_roles("finance")
def finance_approval_queue():

    try:

        documents = expenses.where(
            filter=FieldFilter(
    "status",
    "in",
    [
        "Pending finance review",
        "On hold"
    ]
)
        ).stream(timeout=10)

        approval_list = []

        for document in documents:

            claim = document.to_dict()

            if can_view_finance_claim(claim):

                approval_list.append(
                    serialize_expense(claim)
                )

        def submission_date(claim):

            return claim.get("submitted_at") or ""

        approval_list.sort(
            key=submission_date,
            reverse=True
        )

        return jsonify({

            "success": True,

            "expenses": approval_list,

            "count": len(approval_list)

        }), 200

    except Exception:

        logger.exception(
            "Finance approval queue failed."
        )

        return jsonify({

            "success": False,

            "message": "Unable to retrieve approvals."

        }), 503


# ==========================================
# 10. FINANCE DASHBOARD STATISTICS API
# ==========================================

@finance_bp.route("/dashboard", methods=["GET"])
@require_roles("finance")
def finance_dashboard():

    try:

        claims = get_finance_claims()

        statistics = {

            "total_claims": 0,

            "pending_claims": 0,

            "approved_claims": 0,

            "rejected_claims": 0,

            "on_hold_claims": 0,

            "reimbursed_claims": 0

        }

        currency_totals = {}

        pending_expenses = []

        for claim in claims:

            statistics["total_claims"] += 1

            status = claim.get("status")

            currency = claim.get("currency")

            amount_minor = claim.get(
                "amount_minor"
            )

            # Count claims according to their status.

            if status == "Pending finance review":

                statistics["pending_claims"] += 1

                pending_expenses.append(
                    serialize_expense(claim)
                )

            elif status == "Approved":

                statistics["approved_claims"] += 1

            elif status == "Rejected":

                statistics["rejected_claims"] += 1

            elif status == "On hold":

                statistics["on_hold_claims"] += 1

            elif status == "Reimbursed":

                statistics["reimbursed_claims"] += 1

            # Only calculate amounts when valid.

            if not currency:

                continue

            if type(amount_minor) is not int:

                continue

            if amount_minor <= 0:

                continue

            # Keep different currencies separate.

            if currency not in currency_totals:

                currency_totals[currency] = {

                    "total_amount_minor": 0,

                    "pending_amount_minor": 0,

                    "approved_amount_minor": 0,

                    "reimbursed_amount_minor": 0

                }

            totals = currency_totals[currency]

            totals["total_amount_minor"] += (
                amount_minor
            )

            if status == "Pending finance review":

                totals["pending_amount_minor"] += (
                    amount_minor
                )

            elif status == "Approved":

                totals["approved_amount_minor"] += (
                    amount_minor
                )

            elif status == "Reimbursed":

                totals["reimbursed_amount_minor"] += (
                    amount_minor
                )

        # Convert minor units into display amounts.

        financial_totals = {}

        for currency in currency_totals:

            totals = currency_totals[currency]

            financial_totals[currency] = {

                "total_amount": (
                    totals["total_amount_minor"] / 100
                ),

                "pending_amount": (
                    totals["pending_amount_minor"] / 100
                ),

                "approved_amount": (
                    totals["approved_amount_minor"] / 100
                ),

                "reimbursed_amount": (
                    totals["reimbursed_amount_minor"] / 100
                )

            }

        def submission_date(claim):

            return claim.get("submitted_at") or ""

        pending_expenses.sort(
            key=submission_date,
            reverse=True
        )

        return jsonify({

            "success": True,

            "statistics": statistics,

            "financial_totals": financial_totals,

            "recent_approvals": pending_expenses[:5]

        }), 200

    except Exception:

        logger.exception(
            "Finance dashboard retrieval failed."
        )

        return jsonify({

            "success": False,

            "message": "Unable to retrieve dashboard."

        }), 503
        # ==========================================
# 11. SECURE FINANCE RECEIPT ACCESS
# ==========================================

def get_finance_claim(expense_id):

    validate_reference(expense_id)

    document = expenses.document(
        expense_id
    ).get(timeout=10)

    if not document.exists:

        raise LookupError("Claim not found.")

    claim = document.to_dict()

    if not can_view_finance_claim(claim):

        raise PermissionError("Access denied.")

    return claim


def get_finance_receipt(expense_id, receipt_id):

    validate_reference(receipt_id)

    claim = get_finance_claim(expense_id)

    document = receipts.document(
        receipt_id
    ).get(timeout=10)

    if not document.exists:

        raise LookupError("Receipt not found.")

    receipt = document.to_dict()

    validate_receipt_relationship(
        claim,
        receipt,
        expense_id,
        receipt_id
    )

    return claim, receipt
# ==========================================
# 12. FINANCE RECEIPT LIST API
# ==========================================

@finance_bp.route(
    "/expenses/<expense_id>/receipts",
    methods=["GET"]
)
@require_roles("finance")
def finance_receipt_list(expense_id):

    try:

        claim = get_finance_claim(expense_id)

        receipt_list = []

        receipt_ids = claim.get("receipt_ids", [])

        for receipt_id in receipt_ids:

            current_claim, receipt = get_finance_receipt(
                expense_id,
                receipt_id
            )

            preview_url = (
                f"/api/finance/expenses/{expense_id}"
                f"/receipts/{receipt_id}/preview"
            )

            receipt_list.append({

                "receipt_id": receipt_id,

                "filename": receipt.get(
                    "original_filename"
                ),

                "mime_type": receipt.get(
                    "mime_type"
                ),

                "extension": receipt.get(
                    "file_extension"
                ),

                "file_size": receipt.get(
                    "file_size"
                ),

                "intelligence_status": receipt.get(
                    "intelligence_status",
                    "Not processed"
                ),

                "preview_url": preview_url

            })

        return jsonify({

            "success": True,

            "expense_id": expense_id,

            "receipts": receipt_list,

            "count": len(receipt_list)

        }), 200

    except (LookupError, PermissionError, ValueError):

        return jsonify({

            "success": False,

            "message": "Claim or receipt unavailable."

        }), 404

    except Exception:

        logger.exception(
            "Finance receipt list failed."
        )

        return jsonify({

            "success": False,

            "message": "Unable to retrieve receipts."

        }), 503
        # ==========================================
# 13. FINANCE RECEIPT PREVIEW API
# ==========================================

@finance_bp.route(
    "/expenses/<expense_id>/receipts/<receipt_id>/preview",
    methods=["GET"]
)
@require_roles("finance")
def finance_receipt_preview(expense_id, receipt_id):

    try:

        claim, receipt = get_finance_receipt(
            expense_id,
            receipt_id
        )

        # Locate and verify original receipt.

        file_path = get_original_receipt_path(
            receipt
        )

        mime_type = receipt.get("mime_type")

        allowed_types = [
            "image/jpeg",
            "image/png",
            "application/pdf"
        ]

        if mime_type not in allowed_types:

            return jsonify({

                "success": False,

                "message": "Unsupported receipt type."

            }), 415

        # Return original receipt securely.

        response = send_file(

            file_path,

            mimetype=mime_type,

            as_attachment=False,

            download_name=(
                receipt.get("original_filename")
                or "receipt"
            )

        )

        response.headers["Cache-Control"] = (
            "private, no-store"
        )

        response.headers["X-Content-Type-Options"] = (
            "nosniff"
        )

        response.headers["X-Frame-Options"] = (
            "SAMEORIGIN"
        )

        return response

    except (
        LookupError,
        PermissionError,
        FileNotFoundError,
        ValueError
    ):

        return jsonify({

            "success": False,

            "message": (
                "Receipt unavailable or integrity "
                "verification failed."
            )

        }), 404

    except Exception:

        logger.exception(
            "Finance receipt preview failed."
        )

        return jsonify({

            "success": False,

            "message": "Unable to display receipt."

        }), 503
        # ==========================================
# 14. FINANCE RECEIPT INTELLIGENCE API
# ==========================================

@finance_bp.route(
    "/expenses/<expense_id>/receipts/<receipt_id>/intelligence",
    methods=["GET"]
)
@require_roles("finance")
def finance_receipt_intelligence(
    expense_id,
    receipt_id
):

    try:

        finance_uid = session["uid"]

        claim, receipt = get_finance_receipt(
            expense_id,
            receipt_id
        )

        revision = claim.get(
            "resubmission_count", 0
        )

        # Retrieve previously processed intelligence.

        saved = retrieve_receipt_intelligence(
            expense_id,
            receipt_id,
            finance_uid
        )

        intelligence = saved.get("intelligence")

        # Handle receipts without saved analysis.

        if intelligence is None:

            return jsonify({

                "success": True,

                "status": "Not processed",

                "intelligence": None,

                "comparison": None,

                "message": (
                    "No saved receipt analysis is available."
                )

            }), 200

        version_id = saved["version_id"]

        # Retrieve previously saved claim comparison.

        saved_comparison = get_saved_comparison(

            expense_id,

            receipt_id,

            version_id,

            revision,

            receipt["sha256"]

        )

        comparison = None

        if saved_comparison is not None:

            comparison = saved_comparison.get(
                "comparison_result"
            )

        # Prepare information for frontend.

        summary = build_intelligence_summary(
            intelligence
        )

        # Recheck current claim and receipt.

        current_claim, current_receipt = (
            get_finance_receipt(
                expense_id,
                receipt_id
            )
        )

        if (

            current_claim.get(
                "resubmission_count", 0
            ) != revision

            or current_receipt.get("sha256")
            != receipt.get("sha256")

            or current_receipt.get(
                "intelligence_version_id"
            ) != version_id

        ):

            return jsonify({

                "success": False,

                "message": (
                    "Receipt information changed. "
                    "Please refresh."
                )

            }), 409

        return jsonify({

            "success": True,

            "status": "Available",

            "version_id": version_id,

            "claim_revision": revision,

            "intelligence": summary,

            "comparison": comparison

        }), 200

    except (
        LookupError,
        PermissionError,
        FileNotFoundError,
        ValueError
    ):

        return jsonify({

            "success": False,

            "message": (
                "Saved receipt information is unavailable."
            )

        }), 404

    except Exception:

        logger.exception(
            "Finance intelligence retrieval failed."
        )

        return jsonify({

            "success": False,

            "message": (
                "Unable to retrieve receipt intelligence."
            )

        }), 503
        # ==========================================
# 15. FINANCE DUPLICATE VERIFICATION API
# ==========================================

@finance_bp.route(
    "/expenses/<expense_id>/receipts/<receipt_id>/duplicates",
    methods=["POST"]
)
@require_roles("finance")
def finance_receipt_duplicates(
    expense_id,
    receipt_id
):

    try:

        finance_uid = session["uid"]

        claim, receipt = get_finance_receipt(
            expense_id,
            receipt_id
        )

        revision = claim.get(
            "resubmission_count", 0
        )

        # Verify original receipt integrity.

        get_original_receipt_path(receipt)

        # Reuse existing duplicate detection engine.

        duplicate_result = check_receipt_duplicates(
            receipt,
            finance_uid
        )

        # Recheck authorization after scanning.

        current_claim, current_receipt = (
            get_finance_receipt(
                expense_id,
                receipt_id
            )
        )

        if (

            current_claim.get(
                "resubmission_count", 0
            ) != revision

            or current_receipt.get("sha256")
            != receipt.get("sha256")

            or current_receipt.get(
                "intelligence_version_id"
            ) != receipt.get(
                "intelligence_version_id"
            )

        ):

            return jsonify({

                "success": False,

                "message": (
                    "Claim or receipt changed. "
                    "Please refresh."
                )

            }), 409

        return jsonify({

            "success": True,

            "expense_id": expense_id,

            "receipt_id": receipt_id,

            "duplicates": duplicate_result

        }), 200

    except (
        LookupError,
        PermissionError,
        FileNotFoundError
    ):

        return jsonify({

            "success": False,

            "message": (
                "Receipt not found or access denied."
            )

        }), 404

    except ValueError:

        return jsonify({

            "success": False,

            "message": (
                "Receipt is not eligible for "
                "duplicate verification."
            )

        }), 409

    except Exception:

        logger.exception(
            "Finance duplicate verification failed."
        )

        return jsonify({

            "success": False,

            "message": (
                "Unable to complete duplicate verification."
            )

        }), 503
        # ==========================================
# 16. FINANCE DECISION CONFIGURATION
# ==========================================

FINANCE_DECISION_STATUSES = {

    "approve": "Approved",

    "reject": "Rejected",

    "hold": "On hold"

}


FINANCE_REJECTION_REASONS = [

    "Confirmed duplicate expense",

    "Invalid supporting receipt",

    "Incorrect claimed amount",

    "Company policy violation",

    "Non-business expense",

    "Other reason"

]


FINANCE_HOLD_REASONS = [

    "Potential duplicate receipt",

    "Receipt information mismatch",

    "Additional verification required",

    "Policy verification required",

    "Other reason"

]
# ==========================================
# 17. VALIDATE FINANCE DECISION
# ==========================================

def validate_finance_decision(data):

    # 1. Verify submitted information.

    if not isinstance(data, dict):

        raise ValueError(
            "Invalid decision information."
        )

    decision = data.get("decision", "")

    reason = data.get("reason", "")

    remarks = data.get("remarks", "")

    expected_status = data.get(
        "expected_status", ""
    )


    # 2. Verify data types.

    for value in [
        decision,
        reason,
        remarks,
        expected_status
    ]:

        if not isinstance(value, str):

            raise ValueError(
                "Invalid decision information."
            )


    # 3. Remove unnecessary spaces.

    decision = decision.strip()

    reason = reason.strip()

    remarks = remarks.strip()

    expected_status = expected_status.strip()


    # 4. Verify selected decision.

    if decision not in FINANCE_DECISION_STATUSES:

        raise ValueError(
            "Select a valid finance decision."
        )


    # 5. Verify expected claim status.

    if expected_status not in [
        "Pending finance review",
        "On hold"
    ]:

        raise ValueError(
            "Invalid claim status."
        )


    # 6. Verify remarks length.

    if len(remarks) > 1000:

        raise ValueError(
            "Remarks cannot exceed 1000 characters."
        )


    # 7. Validate rejection reason.

    if decision == "reject":

        if reason not in FINANCE_REJECTION_REASONS:

            raise ValueError(
                "Select a valid rejection reason."
            )


    # 8. Validate hold reason.

    elif decision == "hold":

        if reason not in FINANCE_HOLD_REASONS:

            raise ValueError(
                "Select a valid hold reason."
            )


    # 9. Approval does not require a reason.

    else:

        reason = ""


    # 10. Require explanation for reject and hold.

    if decision != "approve":

        if len(remarks) < 10:

            raise ValueError(
                "Provide at least 10 characters "
                "of explanation."
            )


    return decision, reason, remarks, expected_status
# ==========================================
# 18. SAVE FINANCE DECISION
# ==========================================

@firestore.transactional
def save_finance_decision(
    transaction,
    expense_id,
    finance_uid,
    decision,
    reason,
    remarks,
    expected_status
):

    # 1. Retrieve expense.

    expense_reference = expenses.document(
        expense_id
    )

    expense_document = expense_reference.get(
        transaction=transaction
    )

    if not expense_document.exists:

        raise LookupError(
            "Claim not found."
        )

    expense = expense_document.to_dict()


    # 2. Verify finance claim access.

    if not can_view_finance_claim(expense):

        raise PermissionError(
            "Claim is not available for finance review."
        )


    # 3. Retrieve current claim status.

    previous_status = expense.get("status")

    if previous_status != expected_status:

        raise RuntimeError(
            "Claim status has changed. Please refresh."
        )

    if previous_status not in [
        "Pending finance review",
        "On hold"
    ]:

        raise RuntimeError(
            "This claim cannot be reviewed again."
        )


    # 4. Prevent repeated hold decisions.

    if (
        previous_status == "On hold"
        and decision == "hold"
    ):

        raise RuntimeError(
            "This claim is already on hold."
        )


    # 5. Retrieve finance officer.

    finance_document = users.document(
        finance_uid
    ).get(
        transaction=transaction
    )

    if not finance_document.exists:

        raise PermissionError(
            "Finance account not found."
        )

    finance_profile = finance_document.to_dict()

    if finance_profile.get("active") is not True:

        raise PermissionError(
            "Finance account is inactive."
        )

    if finance_profile.get("role") != "finance":

        raise PermissionError(
            "Finance access required."
        )

    finance_name = (
        finance_profile.get("name")
        or "Finance officer"
    )


    # 6. Determine new expense status.

    new_status = FINANCE_DECISION_STATUSES[
        decision
    ]


    # 7. Generate permanent decision reference.

    decision_reference = (
        finance_decisions.document()
    )


    # 8. Prepare decision information.

    decision_data = {

        "decision_id": decision_reference.id,

        "expense_id": expense_id,

        "finance_id": finance_uid,

        "finance_name": finance_name,

        "decision": decision,

        "reason": reason,

        "remarks": remarks,

        "previous_status": previous_status,

        "new_status": new_status,

        "decided_at": firestore.SERVER_TIMESTAMP

    }


    # 9. Prepare permanent claim snapshot.

    decision_record = dict(decision_data)

    decision_record.update({

        "employee_uid": expense.get(
            "employee_uid"
        ),

        "employee_name": expense.get(
            "employee_name"
        ),

        "title": expense.get("title"),

        "merchant": expense.get("merchant"),

        "category": expense.get(
            "category_name"
        ),

        "amount_minor": expense.get(
            "amount_minor"
        ),

        "currency": expense.get("currency"),

        "expense_date": expense.get(
            "expense_date"
        ),

        "receipt_ids": expense.get(
            "receipt_ids", []
        ),

        "resubmission_count": expense.get(
            "resubmission_count", 0
        ),

        "manager_decision": expense.get(
            "manager_decision"
        )

    })


    # 10. Prepare activity history.

    history_reference = expense_history.document()

    if decision == "approve":

        action = "FINANCE_APPROVED"

        description = (
            "Claim approved by " +
            finance_name +
            " and awaiting reimbursement."
        )

    elif decision == "reject":

        action = "FINANCE_REJECTED"

        description = (
            "Claim rejected by " +
            finance_name + "."
        )

    else:

        action = "FINANCE_ON_HOLD"

        description = (
            "Claim placed on hold by " +
            finance_name + "."
        )


    history_data = {

        "expense_id": expense_id,

        "employee_uid": expense.get(
            "employee_uid"
        ),

        "action": action,

        "description": description,

        "previous_status": previous_status,

        "new_status": new_status,

        "performed_by": finance_uid,

        "performed_by_name": finance_name,

        "performed_by_role": "finance",

        "finance_decision_id": decision_reference.id,

        "created_at": firestore.SERVER_TIMESTAMP

    }


    # 11. Update current expense.

    transaction.update(

        expense_reference,

        {

            "status": new_status,

            "finance_decision": decision_data,

            "updated_at": firestore.SERVER_TIMESTAMP

        }

    )


    # 12. Save permanent decision record.

    transaction.create(

        decision_reference,

        decision_record

    )


    # 13. Save expense activity history.

    transaction.create(

        history_reference,

        history_data

    )


    # 14. Return updated status.

    return new_status
# ==========================================
# 19. FINANCE DECISION API
# ==========================================

@finance_bp.route(
    "/expenses/<expense_id>/decision",
    methods=["POST"]
)
@require_roles("finance")
def finance_expense_decision(expense_id):

    try:

        # 1. Verify expense reference.

        validate_reference(expense_id)


        # 2. Identify logged-in finance officer.

        finance_uid = session["uid"]


        # 3. Retrieve submitted decision.

        data = request.get_json(
            silent=True
        )


        # 4. Validate submitted information.

        (
            decision,
            reason,
            remarks,
            expected_status

        ) = validate_finance_decision(data)


        # 5. Start Firestore transaction.

        transaction = db.transaction()


        # 6. Save finance decision.

        new_status = save_finance_decision(

            transaction,

            expense_id,

            finance_uid,

            decision,

            reason,

            remarks,

            expected_status

        )


        # 7. Prepare response message.

        if decision == "approve":

            message = (
                "Claim approved successfully. "
                "Awaiting reimbursement."
            )

        elif decision == "reject":

            message = (
                "Claim rejected successfully."
            )

        else:

            message = (
                "Claim placed on hold."
            )


        return jsonify({

            "success": True,

            "message": message,

            "status": new_status

        }), 200


    except LookupError as error:

        return jsonify({

            "success": False,

            "message": str(error)

        }), 404


    except PermissionError as error:

        return jsonify({

            "success": False,

            "message": str(error)

        }), 403


    except ValueError as error:

        return jsonify({

            "success": False,

            "message": str(error)

        }), 400


    except RuntimeError as error:

        return jsonify({

            "success": False,

            "message": str(error)

        }), 409


    except Exception:

        logger.exception(
            "Finance decision failed."
        )

        return jsonify({

            "success": False,

            "message": (
                "Unable to save finance decision. "
                "Refresh the claim before retrying."
            )

        }), 503
        
# ==========================================
# 20. REIMBURSEMENT CONFIGURATION
# ==========================================

reimbursements = db.collection("reimbursements")

reimbursement_references = db.collection(
    "reimbursement_references"
)

REIMBURSEMENT_METHODS = [
    "NEFT",
    "IMPS",
    "RTGS",
    "UPI",
    "Cheque",
    "Cash"
]


# ==========================================
# 21. REIMBURSEMENT HELPER FUNCTIONS
# ==========================================

def reimbursement_today():

    try:

        return datetime.now(
            ZoneInfo("Asia/Kolkata")
        ).date()

    except ZoneInfoNotFoundError:

        from datetime import timezone, timedelta

        return datetime.now(
            timezone(
                timedelta(hours=5, minutes=30)
            )
        ).date()


def reimbursement_iso(value):

    if value is None:
        return None

    if hasattr(value, "isoformat"):
        return value.isoformat()

    return str(value)


def reimbursement_date(value):

    if not value:
        return None

    if isinstance(value, datetime):

        if value.tzinfo is not None:

            from datetime import timezone, timedelta

            value = value.astimezone(
                timezone(
                    timedelta(hours=5, minutes=30)
                )
            )

        return value.date()

    if isinstance(value, date):
        return value

    try:

        parsed = datetime.fromisoformat(
            str(value).replace("Z", "+00:00")
        )

        return reimbursement_date(parsed)

    except (ValueError, TypeError):

        return None


def can_reimburse_claim(claim):

    if not can_view_finance_claim(claim):
        return False

    if claim.get("status") != "Approved":
        return False

    decision = claim.get("finance_decision") or {}

    if decision.get("decision") != "approve":
        return False

    if claim.get("reimbursement_id"):
        return False

    return True


def get_reimbursement_claims():

    documents = expenses.where(
        filter=FieldFilter(
            "status",
            "==",
            "Approved"
        )
    ).stream(timeout=15)

    claims = []

    for document in documents:

        claim = document.to_dict()

        if can_reimburse_claim(claim):

            claims.append(
                (document.id, claim)
            )

    return claims


# ==========================================
# 22. SERIALIZE REIMBURSEMENT QUEUE
# ==========================================

def serialize_reimbursement_claim(
    expense_id,
    claim
):

    result = serialize_expense(claim)

    finance_decision = claim.get(
        "finance_decision"
    ) or {}

    manager_decision = claim.get(
        "manager_decision"
    ) or {}

    approved_at = finance_decision.get(
        "decided_at"
    )

    approved_date = reimbursement_date(
        approved_at
    )

    waiting_days = None

    if approved_date is not None:

        waiting_days = max(
            0,
            (
                reimbursement_today()
                - approved_date
            ).days
        )

    amount_minor = claim.get("amount_minor")

    result.update({

        "id": expense_id,

        "expense_id": expense_id,

        "employee_uid": claim.get(
            "employee_uid"
        ),

        "employee_name": claim.get(
            "employee_name"
        ),

        "department": claim.get(
            "department"
        ) or result.get("department"),

        "amount_minor": amount_minor,

        "approved_amount": (
            amount_minor / 100
            if type(amount_minor) is int
            else None
        ),

        "currency": claim.get("currency"),

        "approved_at": reimbursement_iso(
            approved_at
        ),

        "waiting_days": waiting_days,

        "reimbursement_id": claim.get(
            "reimbursement_id"
        ),

        "reimbursement_status": (
            "Reimbursed"
            if claim.get("status") == "Reimbursed"
            else "Awaiting payment"
        ),

        "manager_decision": {

            "decision": manager_decision.get(
                "decision"
            ),

            "manager_name": manager_decision.get(
                "manager_name"
            ),

            "decided_at": reimbursement_iso(
                manager_decision.get("decided_at")
            ),

            "remarks": manager_decision.get(
                "remarks"
            )

        },

        "finance_decision": {

            "decision": finance_decision.get(
                "decision"
            ),

            "finance_name": finance_decision.get(
                "finance_name"
            ),

            "decided_at": reimbursement_iso(
                approved_at
            ),

            "remarks": finance_decision.get(
                "remarks"
            )

        }

    })

    return result


def serialize_reimbursement(record):

    result = dict(record)

    amount_minor = record.get("amount_minor")

    result["amount"] = (
        amount_minor / 100
        if type(amount_minor) is int
        else None
    )

    for field in [
        "payment_date",
        "processed_at",
        "approved_at",
        "expense_date",
        "created_at"
    ]:

        result[field] = reimbursement_iso(
            record.get(field)
        )

    return result


# ==========================================
# 23. LIVE REIMBURSEMENT QUEUE API
# ==========================================

@finance_bp.route(
    "/reimbursements",
    methods=["GET"]
)
@require_roles("finance")
def finance_reimbursement_queue():

    try:

        records = []

        for expense_id, claim in (
            get_reimbursement_claims()
        ):

            records.append(
                serialize_reimbursement_claim(
                    expense_id,
                    claim
                )
            )

        # Oldest approved claims appear first.

        records.sort(
            key=lambda record: (
                record.get("approved_at") or ""
            )
        )

        return jsonify({

            "success": True,

            "expenses": records,

            "count": len(records)

        }), 200

    except Exception:

        logger.exception(
            "Reimbursement queue failed."
        )

        return jsonify({

            "success": False,

            "message": (
                "Unable to retrieve "
                "reimbursement queue."
            )

        }), 503


# ==========================================
# 24. REIMBURSEMENT SUMMARY API
# ==========================================

@finance_bp.route(
    "/reimbursements/summary",
    methods=["GET"]
)
@require_roles("finance")
def finance_reimbursement_summary():

    try:

        pending_claims = get_reimbursement_claims()

        payment_documents = reimbursements.stream(
            timeout=15
        )

        completed_count = 0

        totals = {}

        aging = {

            "0_3_days": 0,

            "4_7_days": 0,

            "8_15_days": 0,

            "over_15_days": 0,

            "unknown": 0

        }

        aging_amounts = {}

        def initialize_currency(currency):

            if currency not in totals:

                totals[currency] = {

                    "pending_amount_minor": 0,

                    "reimbursed_amount_minor": 0

                }

            if currency not in aging_amounts:

                aging_amounts[currency] = {

                    key: 0
                    for key in aging

                }

        # 1. Calculate outstanding claims.

        for expense_id, claim in pending_claims:

            currency = claim.get("currency")

            amount_minor = claim.get(
                "amount_minor"
            )

            finance_decision = claim.get(
                "finance_decision"
            ) or {}

            approved_date = reimbursement_date(
                finance_decision.get("decided_at")
            )

            if approved_date is None:

                bucket = "unknown"

            else:

                days = max(
                    0,
                    (
                        reimbursement_today()
                        - approved_date
                    ).days
                )

                if days <= 3:

                    bucket = "0_3_days"

                elif days <= 7:

                    bucket = "4_7_days"

                elif days <= 15:

                    bucket = "8_15_days"

                else:

                    bucket = "over_15_days"

            aging[bucket] += 1

            if (
                not currency
                or type(amount_minor) is not int
                or amount_minor <= 0
            ):

                continue

            initialize_currency(currency)

            totals[currency][
                "pending_amount_minor"
            ] += amount_minor

            aging_amounts[currency][
                bucket
            ] += amount_minor

        # 2. Calculate completed reimbursements.

        for document in payment_documents:

            record = document.to_dict()

            if record.get("status") != "Reimbursed":
                continue

            completed_count += 1

            currency = record.get("currency")

            amount_minor = record.get(
                "amount_minor"
            )

            if (
                not currency
                or type(amount_minor) is not int
                or amount_minor <= 0
            ):

                continue

            initialize_currency(currency)

            totals[currency][
                "reimbursed_amount_minor"
            ] += amount_minor

        # 3. Convert minor units to display amounts.

        financial_totals = {}

        for currency, values in totals.items():

            financial_totals[currency] = {

                "pending_amount": (
                    values["pending_amount_minor"]
                    / 100
                ),

                "reimbursed_amount": (
                    values["reimbursed_amount_minor"]
                    / 100
                )

            }

        aging_financial_totals = {}

        for currency, values in aging_amounts.items():

            aging_financial_totals[currency] = {

                key: amount / 100

                for key, amount in values.items()

            }

        return jsonify({

            "success": True,

            "statistics": {

                "pending_reimbursements": len(
                    pending_claims
                ),

                "completed_reimbursements": (
                    completed_count
                )

            },

            "financial_totals": financial_totals,

            "aging": aging,

            "aging_financial_totals": (
                aging_financial_totals
            )

        }), 200

    except Exception:

        logger.exception(
            "Reimbursement summary failed."
        )

        return jsonify({

            "success": False,

            "message": (
                "Unable to retrieve "
                "reimbursement statistics."
            )

        }), 503


# ==========================================
# 25. REIMBURSEMENT HISTORY API
# ==========================================

@finance_bp.route(
    "/reimbursements/history",
    methods=["GET"]
)
@require_roles("finance")
def finance_reimbursement_history():

    try:

        documents = reimbursements.where(
            filter=FieldFilter(
                "status",
                "==",
                "Reimbursed"
            )
        ).stream(timeout=15)

        records = []

        for document in documents:

            record = document.to_dict()

            records.append(
                serialize_reimbursement(record)
            )

        records.sort(

            key=lambda record: (
                record.get("processed_at") or ""
            ),

            reverse=True

        )

        return jsonify({

            "success": True,

            "reimbursements": records,

            "count": len(records)

        }), 200

    except Exception:

        logger.exception(
            "Reimbursement history failed."
        )

        return jsonify({

            "success": False,

            "message": (
                "Unable to retrieve "
                "reimbursement history."
            )

        }), 503


# ==========================================
# 26. REIMBURSEMENT DETAILS API
# ==========================================

@finance_bp.route(
    "/reimbursements/<expense_id>",
    methods=["GET"]
)
@require_roles("finance")
def finance_reimbursement_details(expense_id):

    try:

        validate_reference(expense_id)

        claim = get_finance_claim(expense_id)

        if claim.get("status") not in [
            "Approved",
            "Reimbursed"
        ]:

            raise RuntimeError(
                "Claim is not eligible "
                "for reimbursement."
            )

        payment = None

        payment_document = reimbursements.document(
            expense_id
        ).get(timeout=10)

        if payment_document.exists:

            payment = serialize_reimbursement(
                payment_document.to_dict()
            )

        if (
            claim.get("status") == "Reimbursed"
            and payment is None
        ):

            raise RuntimeError(
                "Payment record is unavailable. "
                "Contact the administrator."
            )

        return jsonify({

            "success": True,

            "expense": (
                serialize_reimbursement_claim(
                    expense_id,
                    claim
                )
            ),

            "reimbursement": payment,

            "can_record_payment": (
                can_reimburse_claim(claim)
                and payment is None
            )

        }), 200

    except (
        LookupError,
        PermissionError,
        ValueError
    ):

        return jsonify({

            "success": False,

            "message": "Claim unavailable."

        }), 404

    except RuntimeError as error:

        return jsonify({

            "success": False,

            "message": str(error)

        }), 409

    except Exception:

        logger.exception(
            "Reimbursement details failed."
        )

        return jsonify({

            "success": False,

            "message": (
                "Unable to retrieve "
                "reimbursement details."
            )

        }), 503


# ==========================================
# 27. VALIDATE PAYMENT INFORMATION
# ==========================================

def validate_reimbursement_payment(data):

    if not isinstance(data, dict):

        raise ValueError(
            "Invalid payment information."
        )

    method = data.get("payment_method", "")

    reference = data.get(
        "transaction_reference", ""
    )

    payment_date = data.get(
        "payment_date", ""
    )

    remarks = data.get("remarks", "")

    expected_status = data.get(
        "expected_status", ""
    )

    confirmed = data.get(
        "confirmed", False
    )

    for value in [
        method,
        reference,
        payment_date,
        remarks,
        expected_status
    ]:

        if not isinstance(value, str):

            raise ValueError(
                "Invalid payment information."
            )

    method = method.strip()

    reference = reference.strip()

    payment_date = payment_date.strip()

    remarks = remarks.strip()

    expected_status = expected_status.strip()

    # 1. Validate payment method.

    if method not in REIMBURSEMENT_METHODS:

        raise ValueError(
            "Select a valid payment method."
        )

    # 2. Validate transaction reference.

    if not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9._/-]{2,99}",
        reference
    ):

        raise ValueError(
            "Enter a valid payment reference "
            "containing 3 to 100 characters."
        )

    # 3. Validate payment date.

    if not re.fullmatch(
        r"\d{4}-\d{2}-\d{2}",
        payment_date
    ):

        raise ValueError(
            "Enter a valid payment date."
        )

    try:

        parsed_date = date.fromisoformat(
            payment_date
        )

    except ValueError:

        raise ValueError(
            "Enter a valid payment date."
        )

    if parsed_date > reimbursement_today():

        raise ValueError(
            "Payment date cannot be in the future."
        )

    # 4. Validate remarks.

    if len(remarks) > 1000:

        raise ValueError(
            "Remarks cannot exceed 1000 characters."
        )

    # 5. Verify claim status.

    if expected_status != "Approved":

        raise ValueError(
            "Invalid expected expense status."
        )

    # 6. Require explicit confirmation.

    if confirmed is not True:

        raise ValueError(
            "Confirm that the payment "
            "has been completed."
        )

    return {

        "payment_method": method,

        "transaction_reference": reference,

        "payment_date": payment_date,

        "remarks": remarks,

        "expected_status": expected_status

    }


# ==========================================
# 28. PAYMENT REFERENCE IDENTIFICATION
# ==========================================

def get_payment_reference_id(reference):

    normalized_reference = (
        reference.strip().upper()
    )

    return hashlib.sha256(
        normalized_reference.encode("utf-8")
    ).hexdigest()


# ==========================================
# 29. ATOMIC REIMBURSEMENT TRANSACTION
# ==========================================

@firestore.transactional
def save_reimbursement_payment(
    transaction,
    expense_id,
    finance_uid,
    payment
):

    # 1. Retrieve expense.

    expense_reference = expenses.document(
        expense_id
    )

    expense_document = expense_reference.get(
        transaction=transaction
    )

    if not expense_document.exists:

        raise LookupError(
            "Claim not found."
        )

    claim = expense_document.to_dict()

    # 2. Verify finance access.

    if not can_view_finance_claim(claim):

        raise PermissionError(
            "Claim is unavailable for finance."
        )

    # 3. Verify current status.

    if claim.get("status") == "Reimbursed":

        raise RuntimeError(
            "This claim has already been reimbursed."
        )

    if claim.get("status") != (
        payment["expected_status"]
    ):

        raise RuntimeError(
            "Claim status has changed. "
            "Please refresh."
        )

    if not can_reimburse_claim(claim):

        raise RuntimeError(
            "Claim is not eligible "
            "for reimbursement."
        )

    # 4. Retrieve trusted approved amount.

    amount_minor = claim.get(
        "amount_minor"
    )

    currency = claim.get("currency")

    if (
        type(amount_minor) is not int
        or amount_minor <= 0
    ):

        raise ValueError(
            "Approved expense amount is invalid."
        )

    if (
        not isinstance(currency, str)
        or not re.fullmatch(
            r"[A-Z]{3}",
            currency
        )
    ):

        raise ValueError(
            "Expense currency is invalid."
        )

    employee_uid = claim.get("employee_uid")

    if (
        not isinstance(employee_uid, str)
        or not employee_uid.strip()
    ):

        raise ValueError(
            "Employee information is unavailable."
        )

    # 5. Verify finance officer.

    finance_document = users.document(
        finance_uid
    ).get(
        transaction=transaction
    )

    if not finance_document.exists:

        raise PermissionError(
            "Finance account not found."
        )

    finance_profile = finance_document.to_dict()

    if finance_profile.get("active") is not True:

        raise PermissionError(
            "Finance account is inactive."
        )

    if finance_profile.get("role") != "finance":

        raise PermissionError(
            "Finance access required."
        )

    finance_name = (
        finance_profile.get("name")
        or "Finance officer"
    )

    # 6. Validate approval information.

    finance_decision = claim.get(
        "finance_decision"
    ) or {}

    approved_at = finance_decision.get(
        "decided_at"
    )

    approved_date = reimbursement_date(
        approved_at
    )

    if approved_date is None:

        raise ValueError(
            "Finance approval date is unavailable."
        )

    # 7. Prevent payment before approval.

    actual_payment_date = date.fromisoformat(
        payment["payment_date"]
    )

    if actual_payment_date < approved_date:

        raise ValueError(
            "Payment date cannot be before "
            "finance approval."
        )

    # 8. Verify permanent finance approval record.

    decision_id = finance_decision.get(
        "decision_id"
    )

    if not decision_id:

        raise RuntimeError(
            "Finance approval reference is missing."
        )

    validate_reference(decision_id)

    decision_document = finance_decisions.document(
        decision_id
    ).get(
        transaction=transaction
    )

    if not decision_document.exists:

        raise RuntimeError(
            "Finance approval record is unavailable."
        )

    approved_record = decision_document.to_dict()

    if (
        approved_record.get("expense_id")
        != expense_id

        or approved_record.get("decision")
        != "approve"

        or approved_record.get("new_status")
        != "Approved"

        or approved_record.get("amount_minor")
        != amount_minor

        or approved_record.get("currency")
        != currency

        or approved_record.get("employee_uid")
        != employee_uid

        or approved_record.get(
            "resubmission_count", 0
        )
        != claim.get("resubmission_count", 0)
    ):

        raise RuntimeError(
            "Expense information does not match "
            "the approved finance record."
        )

    # 9. Prevent multiple reimbursements
    # for the same expense.

    reimbursement_reference = (
        reimbursements.document(expense_id)
    )

    existing_payment = (
        reimbursement_reference.get(
            transaction=transaction
        )
    )

    if existing_payment.exists:

        raise RuntimeError(
            "A reimbursement record "
            "already exists for this claim."
        )

    # 10. Prevent reused transaction references.

    reference_id = get_payment_reference_id(
        payment["transaction_reference"]
    )

    payment_reference = (
        reimbursement_references.document(
            reference_id
        )
    )

    existing_reference = payment_reference.get(
        transaction=transaction
    )

    if existing_reference.exists:

        raise RuntimeError(
            "This payment reference "
            "has already been recorded."
        )

    # All transaction reads are completed.
    # Database writes start below.

    # 11. Generate reimbursement ID.

    reimbursement_id = "RMB-" + expense_id

    # 12. Prepare permanent payment record.

    reimbursement_data = {

        "reimbursement_id": reimbursement_id,

        "expense_id": expense_id,

        "employee_uid": employee_uid,

        "employee_name": claim.get(
            "employee_name"
        ),

        "employee_id": claim.get(
            "employee_id"
        ),

        "department": claim.get(
            "department"
        ),

        "title": claim.get("title"),

        "category": claim.get(
            "category_name"
        ),

        "merchant": claim.get("merchant"),

        "expense_date": claim.get(
            "expense_date"
        ),

        "amount_minor": amount_minor,

        "currency": currency,

        "payment_method": payment[
            "payment_method"
        ],

        "transaction_reference": payment[
            "transaction_reference"
        ],

        "payment_date": payment[
            "payment_date"
        ],

        "remarks": payment["remarks"],

        "processed_by": finance_uid,

        "processed_by_name": finance_name,

        "processed_by_role": "finance",

        "finance_decision_id": decision_id,

        "approved_at": approved_at,

        "processed_at": firestore.SERVER_TIMESTAMP,

        "created_at": firestore.SERVER_TIMESTAMP,

        "status": "Reimbursed",

        "payment_verification": (
            "Manually confirmed"
        )

    }

    # 13. Prepare expense activity history.

    history_reference = expense_history.document()

    history_data = {

        "expense_id": expense_id,

        "employee_uid": employee_uid,

        "action": "EXPENSE_REIMBURSED",

        "description": (
            "Reimbursement recorded by "
            + finance_name
            + "."
        ),

        "previous_status": "Approved",

        "new_status": "Reimbursed",

        "performed_by": finance_uid,

        "performed_by_name": finance_name,

        "performed_by_role": "finance",

        "reimbursement_id": reimbursement_id,

        "amount_minor": amount_minor,

        "currency": currency,

        "created_at": firestore.SERVER_TIMESTAMP

    }

    # 14. Create permanent reimbursement.

    transaction.create(

        reimbursement_reference,

        reimbursement_data

    )

    # 15. Reserve transaction reference.

    transaction.create(

        payment_reference,

        {

            "expense_id": expense_id,

            "reimbursement_id": reimbursement_id,

            "transaction_reference": payment[
                "transaction_reference"
            ],

            "payment_method": payment[
                "payment_method"
            ],

            "created_at": (
                firestore.SERVER_TIMESTAMP
            )

        }

    )

    # 16. Update original expense.

    transaction.update(

        expense_reference,

        {

            "status": "Reimbursed",

            "reimbursement_id": reimbursement_id,

            "reimbursed_at": (
                firestore.SERVER_TIMESTAMP
            ),

            "reimbursement": {

                "reimbursement_id": reimbursement_id,

                "amount_minor": amount_minor,

                "currency": currency,

                "payment_method": payment[
                    "payment_method"
                ],

                "transaction_reference": payment[
                    "transaction_reference"
                ],

                "payment_date": payment[
                    "payment_date"
                ],

                "processed_by": finance_uid,

                "processed_by_name": finance_name,

                "processed_at": (
                    firestore.SERVER_TIMESTAMP
                )

            },

            "updated_at": firestore.SERVER_TIMESTAMP

        }

    )

    # 17. Save expense activity history.

    transaction.create(

        history_reference,

        history_data

    )

    return reimbursement_id


# ==========================================
# 30. RECORD REIMBURSEMENT PAYMENT API
# ==========================================

@finance_bp.route(
    "/reimbursements/<expense_id>/payment",
    methods=["POST"]
)
@require_roles("finance")
def finance_record_reimbursement(expense_id):

    try:

        # 1. Verify expense reference.

        validate_reference(expense_id)

        # 2. Identify logged-in finance officer.

        finance_uid = session["uid"]

        # 3. Retrieve payment information.

        data = request.get_json(
            silent=True
        )

        # 4. Validate submitted information.

        payment = validate_reimbursement_payment(
            data
        )

        # 5. Start atomic Firestore transaction.

        transaction = db.transaction()

        # 6. Save reimbursement.

        reimbursement_id = (
            save_reimbursement_payment(

                transaction,

                expense_id,

                finance_uid,

                payment

            )
        )

        return jsonify({

            "success": True,

            "message": (
                "Reimbursement recorded successfully."
            ),

            "expense_id": expense_id,

            "reimbursement_id": reimbursement_id,

            "status": "Reimbursed"

        }), 200

    except LookupError as error:

        return jsonify({

            "success": False,

            "message": str(error)

        }), 404

    except PermissionError as error:

        return jsonify({

            "success": False,

            "message": str(error)

        }), 403

    except ValueError as error:

        return jsonify({

            "success": False,

            "message": str(error)

        }), 400

    except RuntimeError as error:

        return jsonify({

            "success": False,

            "message": str(error)

        }), 409

    except Exception:

        logger.exception(
            "Reimbursement recording failed."
        )

        return jsonify({

            "success": False,

            "message": (
                "Unable to record reimbursement. "
                "Refresh the claim before retrying."
            )

        }), 503
