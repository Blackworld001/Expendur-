
# EXPENDUR - Notification Management Service

from flask import Blueprint, jsonify, session, current_app
from firebase_admin import firestore
from google.cloud.firestore_v1.base_query import FieldFilter

from firebase_config import db
from security import require_roles


# ==========================================
# 1. BLUEPRINT CONFIGURATION
# ==========================================

notification_bp = Blueprint(
    "notifications",
    __name__,
    url_prefix="/api/notifications"
)

notifications = db.collection("notifications")

ALLOWED_ROLES = [
    "employee",
    "manager",
    "finance",
    "auditor",
    "super_admin"
]


# ==========================================
# 2. CREATE A NOTIFICATION
# ==========================================

def create_notification(
    transaction,
    recipient_uid,
    event_type,
    title,
    message,
    expense_id
):

    notification_reference = notifications.document()

    notification_data = {
        "notification_id": notification_reference.id,
        "recipient_uid": recipient_uid,
        "event_type": event_type,
        "title": title,
        "message": message,
        "expense_id": expense_id,
        "is_read": False,
        "read_at": None,
        "created_at": firestore.SERVER_TIMESTAMP
    }

    transaction.create(
        notification_reference,
        notification_data
    )

    return notification_reference.id


# ==========================================
# 3. FORMAT NOTIFICATION INFORMATION
# ==========================================

def serialize_notification(notification):

    created_at = notification.get("created_at")

    if created_at:
        created_at = created_at.isoformat()

    read_at = notification.get("read_at")

    if read_at:
        read_at = read_at.isoformat()

    return {
        "id": notification.get("notification_id"),
        "event_type": notification.get("event_type"),
        "title": notification.get("title"),
        "message": notification.get("message"),
        "expense_id": notification.get("expense_id"),
        "is_read": notification.get("is_read", False),
        "created_at": created_at,
        "read_at": read_at
    }


# ==========================================
# 4. RETRIEVE PERSONAL NOTIFICATIONS
# ==========================================

@notification_bp.route("", methods=["GET"])
@require_roles(*ALLOWED_ROLES)
def list_notifications():

    try:

        user_id = session["uid"]

        documents = notifications.where(
            filter=FieldFilter(
                "recipient_uid",
                "==",
                user_id
            )
        ).stream(timeout=10)

        notification_list = []
        unread_count = 0

        for document in documents:

            notification = document.to_dict()

            if not notification.get("is_read", False):
                unread_count = unread_count + 1

            notification_list.append(
                serialize_notification(notification)
            )

        def notification_date(notification):
            return notification.get("created_at") or ""

        notification_list.sort(
            key=notification_date,
            reverse=True
        )

        return jsonify({
            "success": True,
            "notifications": notification_list[:50],
            "count": len(notification_list),
            "unread_count": unread_count
        })

    except Exception:

        current_app.logger.exception(
            "Notification retrieval failed."
        )

        return jsonify({
            "success": False,
            "message": "Unable to retrieve notifications."
        }), 503


# ==========================================
# 5. SECURE NOTIFICATION READ UPDATE
# ==========================================

@firestore.transactional
def update_read_status(
    transaction,
    notification_reference,
    user_id
):

    document = notification_reference.get(
        transaction=transaction
    )

    if not document.exists:
        raise LookupError("Notification not found.")

    notification = document.to_dict()

    if notification.get("recipient_uid") != user_id:
        raise LookupError("Notification not found.")

    if notification.get("is_read") is True:
        return

    transaction.update(
        notification_reference,
        {
            "is_read": True,
            "read_at": firestore.SERVER_TIMESTAMP
        }
    )


# ==========================================
# 6. MARK ONE NOTIFICATION AS READ
# ==========================================

@notification_bp.route(
    "/<notification_id>/read",
    methods=["POST"]
)
@require_roles(*ALLOWED_ROLES)
def mark_notification_read(notification_id):

    try:

        user_id = session["uid"]

        notification_reference = notifications.document(
            notification_id
        )

        transaction = db.transaction()

        update_read_status(
            transaction,
            notification_reference,
            user_id
        )

        return jsonify({
            "success": True,
            "message": "Notification marked as read."
        })

    except LookupError as error:

        return jsonify({
            "success": False,
            "message": str(error)
        }), 404

    except Exception:

        current_app.logger.exception(
            "Notification update failed."
        )

        return jsonify({
            "success": False,
            "message": "Unable to update notification."
        }), 503


# ==========================================
# 7. MARK ALL PERSONAL NOTIFICATIONS AS READ
# ==========================================

@notification_bp.route(
    "/read-all",
    methods=["POST"]
)
@require_roles(*ALLOWED_ROLES)
def mark_all_notifications_read():

    try:

        user_id = session["uid"]

        documents = notifications.where(
            filter=FieldFilter(
                "recipient_uid",
                "==",
                user_id
            )
        ).stream(timeout=10)

        unread_references = []

        for document in documents:

            notification = document.to_dict()

            if not notification.get("is_read", False):

                unread_references.append(
                    document.reference
                )

        updated_count = 0

        for reference in unread_references:

            transaction = db.transaction()

            update_read_status(
                transaction,
                reference,
                user_id
            )

            updated_count = updated_count + 1

        return jsonify({
            "success": True,
            "message": "Notifications marked as read.",
            "updated_count": updated_count
        })

    except Exception:

        current_app.logger.exception(
            "Notification update failed."
        )

        return jsonify({
            "success": False,
            "message": "Unable to update notifications."
        }), 503
