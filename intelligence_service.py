# EXPENDUR - Receipt Intelligence API
# Phase 10.5 - Duplicate Detection Integration

from flask import Blueprint, jsonify, session, current_app

from security import require_roles

from intelligence_worker import (
    queue_intelligence_job,
    get_job_status,
    get_processing_context,
    get_saved_comparison
)

from intelligence_storage import (
    retrieve_receipt_intelligence,
    validate_reference
)

from duplicate_service import check_receipt_duplicates


# 1. Create manager intelligence blueprint

intelligence_bp = Blueprint(
    "intelligence",
    __name__,
    url_prefix="/api/manager"
)


# 2. Start OCR and AI processing

@intelligence_bp.route(
    "/expenses/<expense_id>/receipts/<receipt_id>/intelligence/process",
    methods=["POST"]
)
@require_roles("manager")
def start_receipt_intelligence(expense_id, receipt_id):

    try:

        validate_reference(expense_id)
        validate_reference(receipt_id)

        manager_uid = session["uid"]

        job = queue_intelligence_job(
            expense_id,
            receipt_id,
            manager_uid
        )

        return jsonify({
            "success": True,
            "message": "Receipt processing requested.",
            "job": job
        }), 202

    except (LookupError, PermissionError):

        return jsonify({
            "success": False,
            "message": "Receipt not found or access denied."
        }), 404

    except ValueError as error:

        return jsonify({
            "success": False,
            "message": str(error)
        }), 409

    except RuntimeError as error:

        return jsonify({
            "success": False,
            "message": str(error)
        }), 503

    except Exception:

        current_app.logger.exception(
            "Unable to start receipt processing."
        )

        return jsonify({
            "success": False,
            "message": "Receipt processing is unavailable."
        }), 503


# 3. Retrieve receipt processing status

@intelligence_bp.route(
    "/expenses/<expense_id>/receipts/<receipt_id>/intelligence/status",
    methods=["GET"]
)
@require_roles("manager")
def receipt_intelligence_status(expense_id, receipt_id):

    try:

        validate_reference(expense_id)
        validate_reference(receipt_id)

        manager_uid = session["uid"]

        expense, receipt = get_processing_context(
            expense_id,
            receipt_id,
            manager_uid,
            require_pending=False
        )

        revision = expense.get("resubmission_count", 0)

        job = get_job_status(expense_id, receipt_id)

        if job and job.get("claim_revision") == revision:

            return jsonify({
                "success": True,
                "job": job
            })

        saved = retrieve_receipt_intelligence(
            expense_id,
            receipt_id,
            manager_uid
        )

        intelligence = saved.get("intelligence")

        if intelligence is None:

            return jsonify({
                "success": True,
                "job": {
                    "status": "Not processed",
                    "message": "Receipt has not been processed."
                }
            })

        version_id = saved["version_id"]

        comparison = get_saved_comparison(
            expense_id,
            receipt_id,
            version_id,
            revision,
            receipt["sha256"]
        )

        status = "Partial"
        message = "Receipt analysis is available."

        if comparison is None:

            status = "Comparison required"
            message = "Claim comparison is required."

        elif (
            intelligence.get("processing_mode") == "Hybrid"
            and intelligence.get("status") == "Completed"
        ):

            status = "Completed"

        return jsonify({
            "success": True,
            "job": {
                "status": status,
                "message": message,
                "version_id": version_id,
                "claim_revision": revision,
                "processing_mode": intelligence.get(
                    "processing_mode"
                )
            }
        })

    except (LookupError, PermissionError):

        return jsonify({
            "success": False,
            "message": "Receipt not found or access denied."
        }), 404

    except Exception:

        current_app.logger.exception(
            "Unable to retrieve receipt processing status."
        )

        return jsonify({
            "success": False,
            "message": "Processing status is unavailable."
        }), 503


# 4. Prepare complete receipt information for frontend

def build_intelligence_summary(intelligence):

    local_engine = intelligence.get("local_engine") or {}
    ai_engine = intelligence.get("ai_engine") or {}

    local_result = local_engine.get("result") or {}
    ai_result = ai_engine.get("result") or {}

    raw_text = local_result.get("ocr_text") or ""

    structured_data = ai_result.get("data") or {}

    return {
        "processing_mode": intelligence.get("processing_mode"),
        "status": intelligence.get("status"),

        "local_fields": intelligence.get("local_fields", {}),
        "ai_fields": intelligence.get("ai_fields", {}),

        "structured_data": structured_data,
        "raw_text": raw_text,

        "validation": intelligence.get("validation", {}),
        "warnings": intelligence.get("warnings", []),

        "requires_review": True
    }


# 5. Retrieve complete OCR and AI results

@intelligence_bp.route(
    "/expenses/<expense_id>/receipts/<receipt_id>/intelligence",
    methods=["GET"]
)
@require_roles("manager")
def get_receipt_intelligence(expense_id, receipt_id):

    try:

        validate_reference(expense_id)
        validate_reference(receipt_id)

        manager_uid = session["uid"]

        expense, receipt = get_processing_context(
            expense_id,
            receipt_id,
            manager_uid,
            require_pending=False
        )

        revision = expense.get("resubmission_count", 0)

        saved = retrieve_receipt_intelligence(
            expense_id,
            receipt_id,
            manager_uid
        )

        intelligence = saved.get("intelligence")

        if intelligence is None:

            return jsonify({
                "success": True,
                "status": "Not processed",
                "intelligence": None,
                "comparison": None
            })

        version_id = saved["version_id"]

        saved_comparison = get_saved_comparison(
            expense_id,
            receipt_id,
            version_id,
            revision,
            receipt["sha256"]
        )

        comparison_result = None

        if saved_comparison is not None:

            comparison_result = saved_comparison.get(
                "comparison_result"
            )

        summary = build_intelligence_summary(
            intelligence
        )

        return jsonify({
            "success": True,
            "status": "Available",
            "version_id": version_id,
            "claim_revision": revision,
            "intelligence": summary,
            "comparison": comparison_result
        })

    except (LookupError, PermissionError):

        return jsonify({
            "success": False,
            "message": "Receipt not found or access denied."
        }), 404

    except Exception:

        current_app.logger.exception(
            "Unable to retrieve receipt intelligence."
        )

        return jsonify({
            "success": False,
            "message": "Receipt intelligence is unavailable."
        }), 503


# 6. Check duplicate receipts across submitted expenses

@intelligence_bp.route(
    "/expenses/<expense_id>/receipts/<receipt_id>/duplicates",
    methods=["POST"]
)
@require_roles("manager")
def get_receipt_duplicates(expense_id, receipt_id):

    try:

        validate_reference(expense_id)
        validate_reference(receipt_id)

        manager_uid = session["uid"]

        expense, receipt = get_processing_context(
            expense_id,
            receipt_id,
            manager_uid,
            require_pending=False
        )

        duplicate_result = check_receipt_duplicates(
    receipt,
    manager_uid
)

        # Recheck authorization after the database scan.

        current_expense, current_receipt = get_processing_context(
            expense_id,
            receipt_id,
            manager_uid,
            require_pending=False
        )

        if current_receipt.get("sha256") != receipt.get("sha256"):

            return jsonify({
                "success": False,
                "message": "Receipt changed during duplicate checking."
            }), 409

        if current_expense.get("resubmission_count", 0) != expense.get(
            "resubmission_count", 0
        ):

            return jsonify({
                "success": False,
                "message": "Claim changed. Please refresh the page."
            }), 409

        return jsonify({
            "success": True,
            "expense_id": expense_id,
            "receipt_id": receipt_id,
            "duplicates": duplicate_result
        })

    except (LookupError, PermissionError):

        return jsonify({
            "success": False,
            "message": "Receipt not found or access denied."
        }), 404

    except ValueError:

        return jsonify({
            "success": False,
            "message": "Receipt is not eligible for duplicate checking."
        }), 409

    except Exception:

        current_app.logger.exception(
            "Unable to complete duplicate receipt checking."
        )

        return jsonify({
            "success": False,
            "message": "Duplicate checking is temporarily unavailable."
        }), 503