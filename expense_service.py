# EXPENDUR - expense_service.py
# Creates, edits and submits reimbursement claims.

"""
EXPENDUR - Employee Expense Management

This module manages employee expenses, validates
expense information and communicates with Firestore.
"""

import re
from datetime import date
from pathlib import Path
from decimal import Decimal, InvalidOperation
from uuid import uuid4
from google.cloud.firestore_v1.base_query import FieldFilter

from flask import Blueprint, jsonify, session, request, current_app
from firebase_admin import firestore

from firebase_config import db
from security import require_roles
from notification_service import create_notification

# ==================================================
# 1. Blueprint Configuration
# ==================================================

expense_bp = Blueprint(
    "expense",
    __name__,
    url_prefix="/api/employee"
)


# ==================================================
# 2. Firestore Collections
# ==================================================

expenses_collection = db.collection("expenses")
history_collection = db.collection("expense_history")
users_collection = db.collection("users")
categories_collection = db.collection("categories")


# ==================================================
# 3. Expense Status Constants
# ==================================================

class ExpenseStatus:

    DRAFT = "Draft"
    SUBMITTED = "Submitted"
    PROCESSING = "Processing"

    PENDING_MANAGER = "Pending manager review"
    PENDING_FINANCE = "Pending finance review"

    INFORMATION_REQUIRED = "Information required"
    UNDER_INVESTIGATION = "Under investigation"

    APPROVED = "Approved"
    REJECTED = "Rejected"
    ON_HOLD = "On hold"
    REIMBURSED = "Reimbursed"


# ==================================================
# 4. Application Constants
# ==================================================

CURRENCY = "INR"

PAYMENT_METHODS = {
    "Cash",
    "UPI",
    "Credit Card",
    "Debit Card",
    "Bank Transfer",
    "Other"
}


# ==================================================
# 5. Expense Reference Generator
# ==================================================

def generate_expense_id():
    """
    Generate a unique reference for an expense.
    """

    unique_reference = uuid4().hex.upper()

    return f"EXP-{unique_reference}"


# ==================================================
# 6. Financial Amount Conversion
# ==================================================

def convert_amount_to_paise(amount):
    """
    Convert a rupee amount into integer paise.
    """

    try:
        amount_decimal = Decimal(str(amount))

        if not amount_decimal.is_finite():
            raise ValueError("Invalid expense amount.")

        if amount_decimal <= 0:
            raise ValueError(
                "Expense amount must be greater than zero."
            )

        if amount_decimal > Decimal("10000000"):
            raise ValueError(
                "Expense amount exceeds the allowed limit."
            )

        amount_in_paise = amount_decimal * 100

        if amount_in_paise != amount_in_paise.to_integral_value():
            raise ValueError(
                "Amount cannot have more than two decimal places."
            )

        return int(amount_in_paise)

    except InvalidOperation as error:
        raise ValueError(
            "Enter a valid expense amount."
        ) from error


# ==================================================
# 7. Expense Date Validation
# ==================================================

def validate_expense_date(expense_date):
    """
    Validate the date entered by the employee.
    """

    try:
        parsed_date = date.fromisoformat(expense_date)

    except (ValueError, TypeError) as error:
        raise ValueError(
            "Enter a valid expense date."
        ) from error

    if parsed_date > date.today():
        raise ValueError(
            "Expense date cannot be in the future."
        )

    return parsed_date.isoformat()


# ==================================================
# 8. Expense Document Model
# ==================================================

def build_expense_document(
    employee_uid,
    employee,
    category_id,
    category,
    expense_data
):
    """
    Prepare a new expense document for Firestore.

    New expenses are initially created as drafts.
    """

    expense_id = generate_expense_id()

    expense_document = {
        # Expense identity
        "expense_id": expense_id,

        # Employee information
        "employee_uid": employee_uid,
        "employee_id": employee.get("employee_id", ""),
        "employee_name": employee.get("name", ""),

        # Organization information
        "department_id": employee.get("department_id", ""),
        "department_name": employee.get("department", ""),
        "manager_id": employee.get("manager_id", ""),

        # Category information
        "category_id": category_id,
        "category_name": category.get("name", ""),

        # Expense information
        "title": expense_data["title"],
        "description": expense_data.get("description", ""),
        "merchant": expense_data.get("merchant", ""),

        # Financial information
        "amount_minor": convert_amount_to_paise(
            expense_data["amount"]
        ),
        "currency": CURRENCY,
        "payment_method": expense_data["payment_method"],

        # Expense date
        "expense_date": validate_expense_date(
            expense_data["expense_date"]
        ),

        # Workflow information
        "status": ExpenseStatus.DRAFT,
        "submitted_at": None,

        # Receipt information
        "receipt_ids": [],

        # Policy validation
        "policy_violations": [],

        # Fraud detection
        "risk_score": None,
        "risk_level": None,
        "fraud_flags": [],

        # Record timestamps
        "created_at": firestore.SERVER_TIMESTAMP,
        "updated_at": firestore.SERVER_TIMESTAMP
    }

    return expense_document


# ==================================================
# 9. Employee API Connection Test
# ==================================================

@expense_bp.route("/health", methods=["GET"])
@require_roles("employee")
def expense_health():
    """
    Verify that the employee expense API is accessible
    to an authenticated employee.
    """

    return jsonify({
        "success": True,
        "module": "Expense Management",
        "status": "Ready",
        "employee_uid": session["uid"]
    }), 200
# ==================================================
# 10. Expense Input Validation
# ==================================================

def validate_text(
    data,
    field_name,
    maximum_length,
    required=True
):
    """
    Validate and normalize a text field.
    """

    value = data.get(field_name, "")

    if not isinstance(value, str):
        raise ValueError(
            f"{field_name} must be text."
        )

    value = value.strip()

    if required and not value:
        raise ValueError(
            f"{field_name} is required."
        )

    if len(value) > maximum_length:
        raise ValueError(
            f"{field_name} cannot exceed "
            f"{maximum_length} characters."
        )

    return value


def validate_expense_data(data):
    """
    Validate expense information received
    from the employee expense form.
    """

    if not isinstance(data, dict):
        raise ValueError("Invalid expense data.")

    title = validate_text(data, "title", 150)

    description = validate_text(
        data,
        "description",
        1000,
        required=False
    )

    merchant = validate_text(
        data,
        "merchant",
        150,
        required=False
    )

    category_id = validate_text(
        data,
        "category_id",
        15
    )

    if not re.fullmatch(
        r"[A-Z0-9_-]{2,15}",
        category_id
    ):
        raise ValueError("Invalid expense category.")

    payment_method = validate_text(
        data,
        "payment_method",
        30
    )

    if payment_method not in PAYMENT_METHODS:
        raise ValueError("Invalid payment method.")

    expense_date = validate_expense_date(
        data.get("expense_date")
    )

    amount = data.get("amount")

    # Verify the amount before database operations.
    convert_amount_to_paise(amount)

    return {
        "title": title,
        "description": description,
        "merchant": merchant,
        "category_id": category_id,
        "payment_method": payment_method,
        "expense_date": expense_date,
        "amount": amount
    }
# ==================================================
# 11. Authenticated Employee Profile
# ==================================================

def get_current_employee():
    """
    Retrieve the authenticated employee
    from the Firestore users collection.
    """

    employee_uid = session.get("uid")

    if not employee_uid:
        raise PermissionError(
            "Authentication required."
        )

    employee_reference = users_collection.document(
        employee_uid
    )

    employee_snapshot = employee_reference.get(
        timeout=10
    )

    if not employee_snapshot.exists:
        raise PermissionError(
            "Employee profile not found."
        )

    employee = employee_snapshot.to_dict()

    if employee.get("active") is not True:
        raise PermissionError(
            "Employee account is inactive."
        )

    if employee.get("role") != "employee":
        raise PermissionError(
            "Employee access required."
        )

    return employee_uid, employee
# ==================================================
# 12. Expense Category Validation
# ==================================================

def get_active_category(category_id):
    """
    Retrieve and validate an expense category.
    """

    category_reference = categories_collection.document(
        category_id
    )

    category_snapshot = category_reference.get(
        timeout=10
    )

    if not category_snapshot.exists:
        raise ValueError(
            "Expense category does not exist."
        )

    category = category_snapshot.to_dict()

    if category.get("active") is not True:
        raise ValueError(
            "Selected expense category is inactive."
        )

    return category
# ==================================================
# 13. Employee Profile API
# ==================================================

@expense_bp.route("/profile", methods=["GET"])
@require_roles("employee")
def get_employee_profile():
    """
    Return the authenticated employee's profile.
    """

    try:
        employee_uid, employee = get_current_employee()

        profile = {
            "uid": employee_uid,
            "employee_id": employee.get(
                "employee_id", ""
            ),
            "name": employee.get("name", ""),
            "email": employee.get("email", ""),
            "role": employee.get("role", ""),
            "department": employee.get(
                "department", ""
            ),
            "department_id": employee.get(
                "department_id", ""
            ),
            "manager_id": employee.get(
                "manager_id", ""
            )
        }

        return jsonify({
            "success": True,
            "employee": profile
        }), 200

    except PermissionError as error:

        return jsonify({
            "success": False,
            "message": str(error)
        }), 403

    except Exception:

        current_app.logger.exception(
            "Failed to retrieve employee profile."
        )

        return jsonify({
            "success": False,
            "message": "Unable to retrieve employee profile."
        }), 503
# ==================================================
# 14. Active Expense Categories API
# ==================================================

@expense_bp.route("/categories", methods=["GET"])
@require_roles("employee")
def get_expense_categories():
    """
    Return all active expense categories.
    """

    try:
        category_documents = (
            categories_collection
            .where(
                filter=FieldFilter("active", "==", True)
            )
            .stream(timeout=10)
        )

        categories = []

        for document in category_documents:

            category = document.to_dict()

            categories.append({
                "id": document.id,
                "code": category.get("code", ""),
                "name": category.get("name", ""),
                "description": category.get(
                    "description", ""
                )
            })

        def category_name(category):
            return category["name"].lower()

        categories.sort(key=category_name)

        return jsonify({
            "success": True,
            "categories": categories
        }), 200

    except Exception:

        current_app.logger.exception(
            "Failed to retrieve expense categories."
        )

        return jsonify({
            "success": False,
            "message": "Unable to retrieve categories."
        }), 503
# ==================================================
# 15. Expense History Management
# ==================================================

def add_expense_history(
    batch,
    expense_id,
    employee_uid,
    action,
    previous_status,
    new_status,
    description
):
    """
    Add an expense activity record
    to a Firestore write batch.
    """

    history_reference = history_collection.document()

    history_document = {
        "expense_id": expense_id,
        "performed_by": employee_uid,
        "action": action,
        "previous_status": previous_status,
        "new_status": new_status,
        "description": description,
        "created_at": firestore.SERVER_TIMESTAMP
    }

    batch.create(
        history_reference,
        history_document
    )
  
# ==================================================
# 16. Create Expense API
# ==================================================

@expense_bp.route("/expenses", methods=["POST"])
@require_roles("employee")
def create_expense():
    """
    Create a new expense draft and its
    corresponding activity history.
    """

    try:
        # Step 1: Receive frontend information.
        expense_data = request.get_json(silent=True)

        # Step 2: Validate expense information.
        validated_data = validate_expense_data(
            expense_data
        )

        # Step 3: Retrieve the authenticated employee.
        employee_uid, employee = get_current_employee()

        # Step 4: Validate the selected category.
        category_id = validated_data["category_id"]

        category = get_active_category(category_id)

        # Step 5: Prepare the expense document.
        expense_document = build_expense_document(
            employee_uid=employee_uid,
            employee=employee,
            category_id=category_id,
            category=category,
            expense_data=validated_data
        )

        expense_id = expense_document["expense_id"]

        expense_reference = expenses_collection.document(
            expense_id
        )

        # Step 6: Create a Firestore write batch.
        batch = db.batch()

        # Step 7: Add the expense document.
        batch.create(
            expense_reference,
            expense_document
        )

        # Step 8: Add the expense history record.
        add_expense_history(
            batch=batch,
            expense_id=expense_id,
            employee_uid=employee_uid,
            action="EXPENSE_CREATED",
            previous_status=None,
            new_status=ExpenseStatus.DRAFT,
            description="Employee created an expense draft."
        )

        # Step 9: Save both documents.
        batch.commit()

        # Step 10: Return the successful response.
        return jsonify({
            "success": True,
            "message": "Expense draft created successfully.",
            "expense_id": expense_id,
            "status": ExpenseStatus.DRAFT
        }), 201

    except ValueError as error:

        return jsonify({
            "success": False,
            "message": str(error)
        }), 400

    except PermissionError as error:

        return jsonify({
            "success": False,
            "message": str(error)
        }), 403

    except Exception:

        current_app.logger.exception(
            "Failed to create expense."
        )

        return jsonify({
            "success": False,
            "message": "Unable to create expense."
        }), 503


# ==================================================
# 17. Expense Ownership Verification
# ==================================================

def get_owned_expense(expense_id, employee_uid):
    """Return an expense only when it belongs to the employee."""
    if not re.fullmatch(r"EXP-[A-F0-9]{32}", expense_id):
        raise LookupError("Expense not found.")

    reference = expenses_collection.document(expense_id)
    snapshot = reference.get(timeout=10)

    if not snapshot.exists:
        raise LookupError("Expense not found.")

    expense = snapshot.to_dict()

    if expense.get("employee_uid") != employee_uid:
        raise LookupError("Expense not found.")

    return reference, expense


# ==================================================
# 18. Expense Response Formatter
# ==================================================

def format_timestamp(timestamp):
    """Convert a Firestore timestamp to an ISO-format string."""
    return timestamp.isoformat() if timestamp is not None else None


def serialize_expense(expense):
    """Map database fields to the existing frontend field names."""
    return {
        "id": expense.get("expense_id", ""),
        "title": expense.get("title", ""),
        "merchant": expense.get("merchant", ""),
        "description": expense.get("description", ""),
        "amount": expense.get("amount_minor", 0) / 100,
        "currency": expense.get("currency", "INR"),
        "date": expense.get("expense_date", ""),
        "category_id": expense.get("category_id", ""),
        "category": expense.get("category_name", ""),
        "method": expense.get("payment_method", ""),
        "employee": expense.get("employee_name", ""),
        "status": expense.get("status", ""),
        "clarification": expense.get("clarification"),
        "resubmission_count": expense.get("resubmission_count", 0),
        "risk": expense.get("risk_score"),
        "receipt_ids": expense.get("receipt_ids", []),
        "created_at": format_timestamp(expense.get("created_at")),
        "updated_at": format_timestamp(expense.get("updated_at")),
        "submitted_at": format_timestamp(expense.get("submitted_at")),
    }


# ==================================================
# 19. Retrieve Employee Expenses
# ==================================================

@expense_bp.route("/expenses", methods=["GET"])
@require_roles("employee")
def get_employee_expenses():
    """List only the authenticated employee's expenses."""
    try:
        employee_uid, _ = get_current_employee()
        documents = expenses_collection.where(
            filter=FieldFilter("employee_uid", "==", employee_uid)
        ).stream(timeout=10)

        expenses = []
        for document in documents:
            expenses.append(serialize_expense(document.to_dict()))

        def last_updated(expense):
            return expense["updated_at"] or ""

        expenses.sort(key=last_updated, reverse=True)

        requested_status = request.args.get("status")
        if requested_status:
            expenses = [
                expense for expense in expenses
                if expense["status"] == requested_status
            ]

        return jsonify({
            "success": True,
            "count": len(expenses),
            "expenses": expenses,
        }), 200

    except PermissionError as error:
        return jsonify({"success": False, "message": str(error)}), 403

    except Exception:
        current_app.logger.exception("Failed to retrieve employee expenses.")
        return jsonify({
            "success": False,
            "message": "Unable to retrieve expenses.",
        }), 503


# ==================================================
# 20. Retrieve Individual Expense
# ==================================================

@expense_bp.route("/expenses/<expense_id>", methods=["GET"])
@require_roles("employee")
def get_expense_details(expense_id):
    """Return one expense after checking its ownership."""
    try:
        employee_uid, _ = get_current_employee()
        _, expense = get_owned_expense(expense_id, employee_uid)

        return jsonify({
            "success": True,
            "expense": serialize_expense(expense),
        }), 200

    except LookupError as error:
        return jsonify({"success": False, "message": str(error)}), 404

    except PermissionError as error:
        return jsonify({"success": False, "message": str(error)}), 403

    except Exception:
        current_app.logger.exception("Failed to retrieve expense details.")
        return jsonify({
            "success": False,
            "message": "Unable to retrieve expense details.",
        }), 503

# ==========================================
# 21. EXPENSE EDITING AND RESUBMISSION
# ==========================================

@firestore.transactional
def change_draft(
    transaction,
    reference,
    uid,
    employee,
    data,
    submit
):

    # Retrieve the original expense

    snapshot = reference.get(
        transaction=transaction
    )

    if not snapshot.exists:
        raise LookupError("Expense not found.")

    expense = snapshot.to_dict()

    # Verify expense ownership

    if expense.get("employee_uid") != uid:
        raise LookupError("Expense not found.")

    previous_status = expense.get("status")

    editable_statuses = [

        ExpenseStatus.DRAFT,
        ExpenseStatus.INFORMATION_REQUIRED

    ]

    if previous_status not in editable_statuses:

        raise ValueError(
            "This expense cannot be modified."
        )

    changes = {}

    # Validate edited expense information

    if data is not None:

        category = categories_collection.document(
            data["category_id"]
        ).get(transaction=transaction)

        if not category.exists:

            raise ValueError(
                "Select an active category."
            )

        if category.to_dict().get("active") is not True:

            raise ValueError(
                "Select an active category."
            )

        changes = {

            "title": data["title"],
            "description": data["description"],
            "merchant": data["merchant"],
            "category_id": data["category_id"],
            "category_name": category.to_dict()["name"],
            "amount_minor": convert_amount_to_paise(
                data["amount"]
            ),
            "expense_date": data["expense_date"],
            "payment_method": data["payment_method"]

        }

    # Validate the expense before submission

    if submit:

        receipt_ids = expense.get("receipt_ids", [])

        if not receipt_ids:

            raise ValueError(
                "Attach at least one receipt before submitting."
            )

        directory = Path(
            current_app.config["UPLOAD_FOLDER"]
        ).resolve()

        # Verify every attached receipt

        for receipt_id in receipt_ids:

            receipt = db.collection(
                "receipts"
            ).document(receipt_id).get(
                transaction=transaction
            )

            if not receipt.exists:

                raise ValueError(
                    "A linked receipt is unavailable."
                )

            metadata = receipt.to_dict()

            if metadata.get("employee_uid") != uid:

                raise ValueError(
                    "A linked receipt is invalid."
                )

            if metadata.get("expense_id") != reference.id:

                raise ValueError(
                    "A linked receipt is invalid."
                )

            path = (
                directory /
                metadata.get("stored_filename", "")
            ).resolve()

            if path.parent != directory:

                raise ValueError(
                    "An original receipt is invalid."
                )

            if not path.is_file():

                raise ValueError(
                    "An original receipt is unavailable."
                )

        # Verify the reporting manager

        manager_id = employee.get("manager_id")

        if not manager_id:

            raise ValueError(
                "Ask Admin to assign a reporting manager."
            )

        manager = users_collection.document(
            manager_id
        ).get(transaction=transaction)

        if not manager.exists:

            raise ValueError(
                "Reporting manager is unavailable."
            )

        manager_data = manager.to_dict()

        if manager_data.get("active") is not True:

            raise ValueError(
                "Reporting manager is inactive."
            )

        if manager_data.get("role") != "manager":

            raise ValueError(
                "Reporting manager is invalid."
            )

        if (
            manager_data.get("department_id")
            != employee.get("department_id")
        ):

            raise ValueError(
                "Reporting manager department is invalid."
            )

        # Verify the expense category

        category_id = changes.get(
            "category_id",
            expense["category_id"]
        )

        category = categories_collection.document(
            category_id
        ).get(transaction=transaction)

        if not category.exists:

            raise ValueError(
                "Select an active category."
            )

        if category.to_dict().get("active") is not True:

            raise ValueError(
                "Select an active category."
            )

        # Prepare submission changes

        changes["status"] = (
            ExpenseStatus.PENDING_MANAGER
        )

        changes["manager_id"] = manager_id

        changes["department_id"] = employee.get(
            "department_id", ""
        )

        changes["department_name"] = employee.get(
            "department", ""
        )

        changes["submitted_at"] = (
            firestore.SERVER_TIMESTAMP
        )

        # Handle resubmission after clarification

        if previous_status == ExpenseStatus.INFORMATION_REQUIRED:

            changes["clarification.resolved"] = True

            changes["clarification.resolved_at"] = (
                firestore.SERVER_TIMESTAMP
            )

            changes["resubmission_count"] = (
                expense.get("resubmission_count", 0) + 1
            )

            # Previous decision remains in activity history

            changes["manager_decision"] = None

            # Old analysis must not be treated as current

            changes["risk_score"] = None
            changes["risk_level"] = None
            changes["fraud_flags"] = []
            changes["policy_violations"] = []

            changes["analysis_status"] = "Pending"

    # Determine the activity history description

    if submit:

        if previous_status == ExpenseStatus.INFORMATION_REQUIRED:

            action = "EXPENSE_RESUBMITTED"

            description = (
                "Employee corrected and resubmitted the expense."
            )

        else:

            action = "EXPENSE_SUBMITTED"

            description = "Employee submitted expense."

    else:

        if previous_status == ExpenseStatus.INFORMATION_REQUIRED:

            action = "CLARIFICATION_EDITED"

            description = (
                "Employee updated expense information for clarification."
            )

        else:

            action = "EXPENSE_EDITED"

            description = "Employee edited draft."

    # Save expense changes

    changes["updated_at"] = firestore.SERVER_TIMESTAMP

    transaction.update(
        reference,
        changes
    )

    new_status = changes.get(
        "status",
        previous_status
    )

    # Record activity history

    
    # Record activity history

    add_expense_history(
        transaction,
        reference.id,
        uid,
        action,
        previous_status,
        new_status,
        description
    )

    # ==========================================
    # Generate manager notification
    # ==========================================

    if submit:

        employee_name = employee.get(
            "name",
            "Employee"
        )

        expense_title = changes.get(
            "title",
            expense.get("title", "Reimbursement")
        )

        if previous_status == ExpenseStatus.INFORMATION_REQUIRED:

            notification_type = "EXPENSE_RESUBMITTED"

            notification_title = (
                "Corrected reimbursement received"
            )

            notification_message = (
                employee_name +
                " has corrected and resubmitted the claim: " +
                expense_title +
                ". Please review the updated information."
            )

        else:

            notification_type = "EXPENSE_SUBMITTED"

            notification_title = (
                "New reimbursement request"
            )

            notification_message = (
                employee_name +
                " has submitted a new reimbursement: " +
                expense_title +
                ". Your review is required."
            )

        create_notification(
            transaction,
            manager_id,
            notification_type,
            notification_title,
            notification_message,
            reference.id
        )

    return new_status



def modify_draft(expense_id, submit=False):
    try:
        uid, employee = get_current_employee()
        reference, _ = get_owned_expense(expense_id, uid)
        data = None if submit else validate_expense_data(request.get_json(silent=True))
        new_status = change_draft(
            db.transaction(), reference, uid, employee, data, submit
        )
        return jsonify(success=True, status=new_status)
    except LookupError as error:
        return jsonify(success=False, message=str(error)), 404
    except ValueError as error:
        return jsonify(success=False, message=str(error)), 400
    except PermissionError as error:
        return jsonify(success=False, message=str(error)), 403
    except Exception:
        current_app.logger.exception('Draft operation failed.')
        return jsonify(success=False, message='Unable to update expense.'), 503


@expense_bp.route('/expenses/<expense_id>', methods=['PUT'])
@require_roles('employee')
def edit_expense(expense_id):
    return modify_draft(expense_id)


@expense_bp.route('/expenses/<expense_id>/submit', methods=['POST'])
@require_roles('employee')
def submit_expense(expense_id):
    return modify_draft(expense_id, submit=True)


# ==================================================
# 22. Expense Activity History
# ==================================================

@expense_bp.route('/expenses/<expense_id>/history', methods=['GET'])
@require_roles('employee')
def get_expense_history(expense_id):
    try:
        uid, _ = get_current_employee()
        get_owned_expense(expense_id, uid)
        documents = history_collection.where(filter=FieldFilter('expense_id', '==', expense_id)).stream(timeout=10)
        history = []
        for document in documents:
            record = document.to_dict()
            history.append(dict(action=record.get('action'), description=record.get('description'),
                                previous_status=record.get('previous_status'), new_status=record.get('new_status'),
                                created_at=format_timestamp(record.get('created_at'))))
        def creation_date(record):
            return record['created_at'] or ''

        history.sort(key=creation_date, reverse=True)
        return jsonify(success=True, history=history)
    except LookupError as error:
        return jsonify(success=False, message=str(error)), 404
    except PermissionError as error:
        return jsonify(success=False, message=str(error)), 403
    except Exception:
        current_app.logger.exception('Expense history retrieval failed.')
        return jsonify(success=False, message='Unable to retrieve history.'), 503
# ==================================================
# EMPLOYEE CLAIM REVISION HISTORY
# ==================================================

@expense_bp.route(
    "/expenses/<expense_id>/revisions",
    methods=["GET"]
)
@require_roles("employee")
def get_expense_revisions(expense_id):

    try:

        employee_uid = session["uid"]

        # 1. Retrieve the original expense document.

        expense_reference = expenses_collection.document(
            expense_id
        )

        expense_document = expense_reference.get(
            timeout=10
        )

        # 2. Check whether the expense exists.

        if not expense_document.exists:

            return jsonify({
                "success": False,
                "message": "Expense not found."
            }), 404

        expense = expense_document.to_dict()

        # 3. Prevent access to another employee's claim.

        if expense.get("employee_uid") != employee_uid:

            return jsonify({
                "success": False,
                "message": "Expense not found."
            }), 404

        # 4. Retrieve previous claim versions.

        revision_documents = (
            db.collection("expense_revisions")
            .where(
                filter=FieldFilter(
                    "expense_id",
                    "==",
                    expense_id
                )
            )
            .stream(timeout=10)
        )

        revision_list = []

        # 5. Prepare each previous version.

        for document in revision_documents:

            revision = document.to_dict()

            if revision.get("employee_uid") != employee_uid:
                continue

            created_at = revision.get("created_at")

            if created_at:
                created_at = created_at.isoformat()

            submitted_at = revision.get("submitted_at")

            if submitted_at:
                submitted_at = submitted_at.isoformat()

            amount_minor = revision.get("amount_minor")

            amount = None

            if amount_minor is not None:
                amount = amount_minor / 100

            revision_data = {

                "id": document.id,

                "title": revision.get("title", ""),

                "merchant": revision.get("merchant", ""),

                "amount": amount,

                "expense_date": revision.get(
                    "expense_date", ""
                ),

                "category": revision.get(
                    "category_name", ""
                ),

                "payment_method": revision.get(
                    "payment_method", ""
                ),

                "description": revision.get(
                    "description", ""
                ),

                "reason": revision.get("reason", ""),

                "remarks": revision.get("remarks", ""),

                "receipt_count": len(
                    revision.get("receipt_ids", [])
                ),

                "submitted_at": submitted_at,

                "created_at": created_at

            }

            revision_list.append(revision_data)

        # 6. Arrange versions from oldest to newest.

        def revision_date(revision):

            return revision.get("created_at") or ""

        revision_list.sort(key=revision_date)

        # 7. Assign version numbers.

        version_number = 1

        for revision in revision_list:

            revision["version"] = version_number

            version_number = version_number + 1

        # 8. Return revision history to the frontend.

        response = jsonify({

            "success": True,

            "expense_id": expense_id,

            "revisions": revision_list,

            "count": len(revision_list),

            "resubmission_count": expense.get(
                "resubmission_count", 0
            )

        })

        response.headers["Cache-Control"] = "no-store"

        return response, 200

    except Exception:

        current_app.logger.exception(
            "Expense revision retrieval failed."
        )

        return jsonify({

            "success": False,

            "message": "Unable to retrieve expense revisions."

        }), 503