# EXPENDUR - manager_service.py
# Read reimbursement claims assigned to the logged-in manager.

from flask import Blueprint, jsonify, session, current_app
from google.cloud.firestore_v1.base_query import FieldFilter
from firebase_config import db
from security import require_roles
from expense_service import serialize_expense, ExpenseStatus
from flask import send_file, request
from receipt_service import get_receipt_directory
from firebase_admin import firestore
from notification_service import create_notification
# 1. Create the manager API group.
manager_bp = Blueprint('manager', __name__, url_prefix='/api/manager')
expenses = db.collection('expenses')
receipts = db.collection('receipts')
manager_decisions = db.collection(
    "manager_decisions"
)

manager_activity_history = db.collection(
    "expense_history"
)

# 2. Check whether the manager is allowed to view a claim.
def can_view_claim(claim, manager_id):
    if claim.get('manager_id') != manager_id:
        return False
    if claim.get('status') == ExpenseStatus.DRAFT:
        return False
    if not claim.get('submitted_at'):
        return False
    return True


# 3. Read claims assigned to this manager only.
@manager_bp.route('/expenses', methods=['GET'])
@require_roles('manager')
def list_claims():
    manager_id = session.get('uid')
    try:
        documents = expenses.where(
            filter=FieldFilter('manager_id', '==', manager_id)
        ).stream(timeout=10)
        claims = []
        pending_count = 0
        for document in documents:
            claim = document.to_dict()
            if can_view_claim(claim, manager_id):
                claims.append(serialize_expense(claim))
                if claim.get('status') == ExpenseStatus.PENDING_MANAGER:
                    pending_count = pending_count + 1

        def submission_date(claim):
            return claim.get('submitted_at') or ''

        claims.sort(key=submission_date, reverse=True)
        return jsonify(success=True, expenses=claims,
                       count=len(claims), pending_count=pending_count)
    except Exception:
        current_app.logger.exception('Manager claim retrieval failed.')
        return jsonify(success=False, message='Unable to retrieve claims.'), 503


# 4. Read one claim after checking ownership again.
@manager_bp.route('/expenses/<expense_id>', methods=['GET'])
@require_roles('manager')
def claim_details(expense_id):
    manager_id = session.get('uid')
    try:
        document = expenses.document(expense_id).get(timeout=10)
        if document.exists:
            claim = document.to_dict()
            if can_view_claim(claim, manager_id):
                return jsonify(success=True, expense=serialize_expense(claim))
        return jsonify(success=False, message='Claim not found.'), 404
    except Exception:
        current_app.logger.exception('Manager claim details failed.')
        return jsonify(success=False, message='Unable to retrieve claim.'), 503
    # ==========================================
# 5. CHECK MANAGER RECEIPT ACCESS
# ==========================================

def get_manager_receipt(expense_id, receipt_id):

    manager_id = session.get("uid")

    # Find the reimbursement claim
    document = expenses.document(expense_id).get(timeout=10)

    if not document.exists:
        raise LookupError("Claim not found.")

    claim = document.to_dict()

    # Check whether this manager can access the claim
    if not can_view_claim(claim, manager_id):
        raise LookupError("Claim not found.")

    # Check whether the receipt belongs to this claim
    if receipt_id not in claim.get("receipt_ids", []):
        raise LookupError("Receipt not found.")

    # Retrieve the receipt information
    document = receipts.document(receipt_id).get(timeout=10)

    if not document.exists:
        raise LookupError("Receipt not found.")

    receipt = document.to_dict()

    # Verify the connection between claim and receipt
    if receipt.get("expense_id") != expense_id:
        raise LookupError("Receipt not found.")

    if receipt.get("employee_uid") != claim.get("employee_uid"):
        raise LookupError("Receipt not found.")

    return receipt


# ==========================================
# 6. RETRIEVE ALL RECEIPTS OF A CLAIM
# ==========================================

@manager_bp.route(
    "/expenses/<expense_id>/receipts",
    methods=["GET"]
)
@require_roles("manager")
def list_manager_receipts(expense_id):

    try:

        manager_id = session.get("uid")

        document = expenses.document(expense_id).get(timeout=10)

        if not document.exists:
            raise LookupError("Claim not found.")

        claim = document.to_dict()

        if not can_view_claim(claim, manager_id):
            raise LookupError("Claim not found.")

        receipt_list = []

        # Read each attached receipt
        for receipt_id in claim.get("receipt_ids", []):

            receipt = get_manager_receipt(
                expense_id,
                receipt_id
            )

            preview_url = (
                "/api/manager/expenses/"
                + expense_id
                + "/receipts/"
                + receipt_id
                + "/preview"
            )

            receipt_data = {
                "id": receipt_id,
                "filename": receipt.get("original_filename"),
                "extension": receipt.get("file_extension"),
                "mime_type": receipt.get("mime_type"),
                "file_size": receipt.get("file_size"),
                "preview_url": preview_url
            }

            receipt_list.append(receipt_data)

        return jsonify({
            "success": True,
            "receipts": receipt_list,
            "count": len(receipt_list)
        })

    except LookupError as error:

        return jsonify({
            "success": False,
            "message": str(error)
        }), 404

    except Exception:

        current_app.logger.exception(
            "Manager receipt retrieval failed."
        )

        return jsonify({
            "success": False,
            "message": "Unable to retrieve receipts."
        }), 503


# ==========================================
# 7. SECURE RECEIPT PREVIEW AND DOWNLOAD
# ==========================================

@manager_bp.route(
    "/expenses/<expense_id>/receipts/<receipt_id>/preview",
    methods=["GET"]
)
@require_roles("manager")
def preview_manager_receipt(expense_id, receipt_id):

    try:

        receipt = get_manager_receipt(
            expense_id,
            receipt_id
        )

        # Locate the private receipt folder
        directory = get_receipt_directory()

        file_path = (
            directory / receipt["stored_filename"]
        ).resolve()

        # Prevent access to files outside the receipt folder
        if file_path.parent != directory:
            raise LookupError("Receipt not found.")

        # Check whether the original file exists
        if not file_path.is_file():
            raise LookupError(
                "Original receipt file is unavailable."
            )

        allowed_types = [
            "image/jpeg",
            "image/png",
            "application/pdf"
        ]

        if receipt["mime_type"] not in allowed_types:
            raise LookupError("Unsupported receipt format.")

        # Decide whether to preview or download
        download_file = False

        if request.args.get("download") == "1":
            download_file = True

        response = send_file(
            file_path,
            mimetype=receipt["mime_type"],
            as_attachment=download_file,
            download_name=receipt["original_filename"],
            max_age=0
        )

        # Protect private receipt information
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "SAMEORIGIN"

        return response

    except LookupError as error:

        return jsonify({
            "success": False,
            "message": str(error)
        }), 404

    except Exception:

        current_app.logger.exception(
            "Manager receipt preview failed."
        )

        return jsonify({
            "success": False,
            "message": "Unable to open receipt."
        }), 503
# ==========================================
# 8. MANAGER REJECTION REASONS
# ==========================================

REJECTION_REASONS = [
    "Company policy violation",
    "Invalid supporting receipt",
    "Confirmed duplicate expense",
    "Non-business expense",
    "Other reason"
]
# Reasons for requesting clarification

CLARIFICATION_REASONS = [
    "Missing receipt information",
    "Unreadable receipt",
    "Incorrect claimed amount",
    "Insufficient business justification",
    "Incorrect expense category",
    "Other discrepancy"
]


# Reasons for escalating a claim

ESCALATION_REASONS = [
    "Suspected duplicate receipt",
    "Suspected receipt manipulation",
    "Unusual expense amount",
    "Suspicious transaction details",
    "Possible policy abuse",
    "Other suspicious activity"
]

# ==========================================
# 9. SAVE MANAGER DECISION
# ==========================================
# ==========================================
# 9. SAVE MANAGER DECISION
# ==========================================

@firestore.transactional
def save_manager_decision(
    transaction,
    expense_reference,
    manager_id,
    decision,
    reason,
    remarks
):
    # Retrieve the current reimbursement

    document = expense_reference.get(
        transaction=transaction
    )

    if not document.exists:
        raise LookupError("Claim not found.")

    expense = document.to_dict()

    # Verify manager authorization

    if not can_view_claim(expense, manager_id):
        raise LookupError("Claim not found.")

    if expense.get("status") != ExpenseStatus.PENDING_MANAGER:

        raise ValueError(
            "This claim is no longer awaiting manager review."
        )

    # Retrieve manager information

    manager_reference = db.collection(
        "users"
    ).document(manager_id)

    manager_document = manager_reference.get(
        transaction=transaction
    )

    if not manager_document.exists:
        raise PermissionError("Manager account not found.")

    manager = manager_document.to_dict()

    if manager.get("active") is not True:
        raise PermissionError("Manager account is inactive.")

    if manager.get("role") != "manager":
        raise PermissionError("Manager access required.")

    manager_name = manager.get("name", "Manager")

    # Determine the new status

    if decision == "approve":

        new_status = ExpenseStatus.PENDING_FINANCE

        action = "MANAGER_APPROVED"

        description = (
            "Claim approved by " +
            manager_name +
            " and forwarded to finance."
        )

    elif decision == "reject":

        new_status = ExpenseStatus.REJECTED

        action = "MANAGER_REJECTED"

        description = (
            "Claim rejected by " + manager_name + "."
        )

    elif decision == "clarify":

        new_status = ExpenseStatus.INFORMATION_REQUIRED

        action = "CLARIFICATION_REQUESTED"

        description = (
            "Clarification requested by " +
            manager_name + "."
        )

    elif decision == "escalate":

        new_status = ExpenseStatus.UNDER_INVESTIGATION

        action = "MANAGER_ESCALATED"

        description = (
            "Claim escalated for investigation by " +
            manager_name + "."
        )

    else:

        raise ValueError("Invalid manager decision.")

    # Include the manager's explanation

    if reason:
        description = description + " Reason: " + reason

    if remarks:
        description = description + " Remarks: " + remarks

    # Prepare decision information

    decision_data = {

        "decision": decision,
        "manager_id": manager_id,
        "manager_name": manager_name,
        "reason": reason,
        "remarks": remarks,
        "decided_at": firestore.SERVER_TIMESTAMP

    }

    # Prepare expense changes

    changes = {

        "status": new_status,
        "manager_decision": decision_data,
        "updated_at": firestore.SERVER_TIMESTAMP

    }

    # Preserve a snapshot before clarification edits

    if decision == "clarify":

        revision_reference = db.collection(
            "expense_revisions"
        ).document()

        transaction.create(
            revision_reference,
            {
                "expense_id": expense_reference.id,
                "employee_uid": expense.get("employee_uid"),
                "manager_id": manager_id,
                "title": expense.get("title"),
                "merchant": expense.get("merchant"),
                "amount_minor": expense.get("amount_minor"),
                "expense_date": expense.get("expense_date"),
                "category_id": expense.get("category_id"),
                "category_name": expense.get("category_name"),
                "payment_method": expense.get("payment_method"),
                "description": expense.get("description"),
                "receipt_ids": expense.get("receipt_ids", []),
                "submitted_at": expense.get("submitted_at"),
                "reason": reason,
                "remarks": remarks,
                "created_at": firestore.SERVER_TIMESTAMP
            }
        )

        changes["clarification"] = {

            "reason": reason,
            "instructions": remarks,
            "requested_by": manager_id,
            "manager_name": manager_name,
            "requested_at": firestore.SERVER_TIMESTAMP,
            "resolved": False

        }

    # Create an auditor investigation case

    if decision == "escalate":

        investigation_reference = db.collection(
            "investigations"
        ).document()

        transaction.create(
            investigation_reference,
            {
                "investigation_id": investigation_reference.id,
                "expense_id": expense_reference.id,
                "employee_uid": expense.get("employee_uid"),
                "employee_name": expense.get("employee_name"),
                "manager_id": manager_id,
                "manager_name": manager_name,
                "reason": reason,
                "description": remarks,
                "source": "Manager escalation",
                "status": "Open",
                "assigned_auditor": None,
                "created_at": firestore.SERVER_TIMESTAMP,
                "updated_at": firestore.SERVER_TIMESTAMP
            }
        )

        changes["investigation_id"] = (
            investigation_reference.id
        )

    # Update the original reimbursement

    transaction.update(
        expense_reference,
        changes
    )

    # Preserve the permanent decision snapshot.
    decision_record_id = create_manager_decision_record(
        transaction,
        expense_reference.id,
        expense,
        manager_id,
        manager_name,
        decision,
        reason,
        remarks,
        new_status
    )

    # Preserve the existing employee activity record and link it
    # to the decision snapshot in the same transaction.
    history_reference = manager_activity_history.document()
    transaction.create(history_reference, {
        "expense_id": expense_reference.id,
        "performed_by": manager_id,
        "action": action,
        "previous_status": ExpenseStatus.PENDING_MANAGER,
        "new_status": new_status,
        "description": description,
        "created_at": firestore.SERVER_TIMESTAMP,
        "manager_decision_id": decision_record_id
    })

    # ==========================================
    # Generate employee notification
    # ==========================================

    employee_uid = expense.get("employee_uid")

    expense_title = expense.get(
        "title",
        "Reimbursement"
    )

    # Notification for manager approval

    if decision == "approve":

        notification_type = "MANAGER_APPROVED"

        notification_title = (
            "Reimbursement approved"
        )

        notification_message = (
            manager_name +
            " has approved your reimbursement: " +
            expense_title +
            ". Your claim has been forwarded to finance."
        )

    # Notification for manager rejection

    elif decision == "reject":

        notification_type = "MANAGER_REJECTED"

        notification_title = (
            "Reimbursement rejected"
        )

        notification_message = (
            manager_name +
            " has rejected your reimbursement: " +
            expense_title +
            ". Open the claim to review the decision."
        )

    # Notification for clarification

    elif decision == "clarify":

        notification_type = "CLARIFICATION_REQUESTED"

        notification_title = (
            "Action required"
        )

        notification_message = (
            manager_name +
            " has requested corrections to your reimbursement: " +
            expense_title +
            ". Please review the instructions and resubmit."
        )

    # Notification for auditor escalation

    elif decision == "escalate":

        notification_type = "MANAGER_ESCALATED"

        notification_title = (
            "Claim under investigation"
        )

        notification_message = (
            "Your reimbursement: " +
            expense_title +
            " requires additional review. "
            "You can track its current status in My Claims."
        )

    # Save notification for the employee

    create_notification(
        transaction,
        employee_uid,
        notification_type,
        notification_title,
        notification_message,
        expense_reference.id
    )

    return new_status

# ==========================================
# 10. MANAGER DECISION API
# ==========================================
# ==========================================
# 10. MANAGER DECISION API
# ==========================================

@manager_bp.route(
    "/expenses/<expense_id>/decision",
    methods=["POST"]
)
@require_roles("manager")
def manager_decision(expense_id):

    try:

        manager_id = session.get("uid")

        data = request.get_json(silent=True)

        if not isinstance(data, dict):

            raise ValueError(
                "Invalid decision information."
            )

        decision = data.get("decision", "")
        reason = data.get("reason", "")
        remarks = data.get("remarks", "")

        # Validate data types

        if not isinstance(decision, str):
            raise ValueError("Invalid decision.")

        if not isinstance(reason, str):
            raise ValueError("Invalid reason.")

        if not isinstance(remarks, str):
            raise ValueError("Invalid remarks.")

        decision = decision.strip()
        reason = reason.strip()
        remarks = remarks.strip()

        allowed_decisions = [
            "approve",
            "reject",
            "clarify",
            "escalate"
        ]

        if decision not in allowed_decisions:

            raise ValueError(
                "Select a valid manager decision."
            )

        if len(remarks) > 1000:

            raise ValueError(
                "Remarks cannot exceed 1000 characters."
            )

        # Validate rejection reason

        if decision == "reject":

            if reason not in REJECTION_REASONS:

                raise ValueError(
                    "Select a valid rejection reason."
                )

        # Validate clarification reason

        elif decision == "clarify":

            if reason not in CLARIFICATION_REASONS:

                raise ValueError(
                    "Select a valid clarification reason."
                )

        # Validate escalation reason

        elif decision == "escalate":

            if reason not in ESCALATION_REASONS:

                raise ValueError(
                    "Select a valid escalation reason."
                )

        else:

            reason = ""

        # Explanation is required except for approval

        if decision != "approve":

            if len(remarks) < 10:

                raise ValueError(
                    "Provide an explanation of at least 10 characters."
                )

        expense_reference = expenses.document(
            expense_id
        )

        transaction = db.transaction()

        new_status = save_manager_decision(
            transaction,
            expense_reference,
            manager_id,
            decision,
            reason,
            remarks
        )

        # Prepare response message

        if decision == "approve":

            message = "Claim forwarded to finance."

        elif decision == "reject":

            message = "Claim rejected successfully."

        elif decision == "clarify":

            message = "Clarification requested successfully."

        else:

            message = "Investigation case created successfully."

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

    except Exception:

        current_app.logger.exception(
            "Manager decision failed."
        )

        return jsonify({

            "success": False,
            "message": "Unable to save manager decision."

        }), 503
# ==================================================
# PERMANENT MANAGER DECISION RECORD
# ==================================================

def create_manager_decision_record(
    transaction,
    expense_id,
    expense,
    manager_id,
    manager_name,
    decision,
    reason,
    remarks,
    new_status
):

    # 1. Generate a unique decision document.

    decision_reference = (
        manager_decisions.document()
    )

    # 2. Prepare a snapshot of the claim
    # at the time of the manager's decision.

    decision_data = {

        "decision_id": decision_reference.id,

        "expense_id": expense_id,

        "employee_uid": expense.get(
            "employee_uid"
        ),

        "employee_name": expense.get(
            "employee_name", ""
        ),

        "manager_id": manager_id,

        "manager_name": manager_name,

        "title": expense.get("title", ""),

        "merchant": expense.get("merchant", ""),

        "category": expense.get(
            "category_name", ""
        ),

        "amount_minor": expense.get(
            "amount_minor"
        ),

        "currency": expense.get(
            "currency", "INR"
        ),

        "expense_date": expense.get(
            "expense_date", ""
        ),

        "decision": decision,

        "reason": reason,

        "remarks": remarks,

        "previous_status": (
            ExpenseStatus.PENDING_MANAGER
        ),

        "new_status": new_status,

        "resubmission_count": expense.get(
            "resubmission_count", 0
        ),

        "receipt_ids": expense.get(
            "receipt_ids", []
        ),

        "submitted_at": expense.get(
            "submitted_at"
        ),

        "decided_at": firestore.SERVER_TIMESTAMP

    }

    # 3. Save the decision within the existing
    # Firestore transaction.

    transaction.create(
        decision_reference,
        decision_data
    )

    return decision_reference.id

# ==================================================
# 12. MANAGER DECISION HISTORY API
# ==================================================

@manager_bp.route("/decision-history", methods=["GET"])
@require_roles("manager")
def get_manager_decision_history():
    try:
        # 1. Identify the logged-in manager.
        manager_id = session["uid"]
        history_list = []
        saved_decision_ids = set()

        # 2. Retrieve permanent snapshots for this manager only.
        decision_documents = manager_decisions.where(
            filter=FieldFilter("manager_id", "==", manager_id)
        ).stream(timeout=10)

        for document in decision_documents:
            decision = document.to_dict()
            if decision.get("manager_id") != manager_id:
                continue

            saved_decision_ids.add(document.id)
            decided_at = decision.get("decided_at")
            if decided_at:
                decided_at = decided_at.isoformat()

            amount = None
            amount_minor = decision.get("amount_minor")
            if amount_minor is not None:
                amount = amount_minor / 100

            history_list.append({
                "id": document.id,
                "expense_id": decision.get("expense_id"),
                "employee_name": decision.get("employee_name"),
                "title": decision.get("title"),
                "merchant": decision.get("merchant"),
                "category": decision.get("category"),
                "amount": amount,
                "currency": decision.get("currency", "INR"),
                "decision": decision.get("decision"),
                "reason": decision.get("reason", ""),
                "remarks": decision.get("remarks", ""),
                "previous_status": decision.get("previous_status"),
                "new_status": decision.get("new_status"),
                "resubmission_count": decision.get("resubmission_count", 0),
                "decided_at": decided_at,
                "legacy": False
            })

        # 3. Recognize decisions saved before snapshots existed.
        decision_actions = {
            "MANAGER_APPROVED": "approve",
            "MANAGER_REJECTED": "reject",
            "CLARIFICATION_REQUESTED": "clarify",
            "MANAGER_ESCALATED": "escalate"
        }

        old_documents = manager_activity_history.where(
            filter=FieldFilter("performed_by", "==", manager_id)
        ).stream(timeout=10)

        for document in old_documents:
            record = document.to_dict()
            if record.get("performed_by") != manager_id:
                continue
            action = record.get("action")
            if action not in decision_actions:
                continue
            if record.get("manager_decision_id") in saved_decision_ids:
                continue

            created_at = record.get("created_at")
            if created_at:
                created_at = created_at.isoformat()

            # Do not invent historical amounts or other missing fields.
            history_list.append({
                "id": document.id,
                "expense_id": record.get("expense_id"),
                "employee_name": None,
                "title": None,
                "merchant": None,
                "category": None,
                "amount": None,
                "currency": None,
                "decision": decision_actions[action],
                "reason": None,
                "remarks": None,
                "description": record.get("description", ""),
                "previous_status": record.get("previous_status"),
                "new_status": record.get("new_status"),
                "resubmission_count": None,
                "decided_at": created_at,
                "legacy": True
            })

        # 4. Sort decisions from newest to oldest.
        def decision_date(record):
            return record.get("decided_at") or ""

        history_list.sort(key=decision_date, reverse=True)

        # 5. Count decisions, not unique reimbursement claims.
        statistics = {
            "approved": 0,
            "rejected": 0,
            "clarification": 0,
            "escalated": 0
        }
        for record in history_list:
            decision = record.get("decision")
            if decision == "approve":
                statistics["approved"] += 1
            elif decision == "reject":
                statistics["rejected"] += 1
            elif decision == "clarify":
                statistics["clarification"] += 1
            elif decision == "escalate":
                statistics["escalated"] += 1

        # 6. Return the private history response.
        response = jsonify({
            "success": True,
            "history": history_list,
            "count": len(history_list),
            "statistics": statistics
        })
        response.headers["Cache-Control"] = "no-store"
        return response, 200

    except Exception:
        current_app.logger.exception(
            "Manager decision history retrieval failed."
        )
        return jsonify({
            "success": False,
            "message": "Unable to retrieve manager decision history."
        }), 503