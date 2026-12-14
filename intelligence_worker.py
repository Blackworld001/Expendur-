
# EXPENDUR - Receipt Processing Worker

import logging

from pathlib import Path
from datetime import datetime, timezone
from concurrent.futures import ThreadPoolExecutor
from threading import Lock

from firebase_admin import auth
from firebase_config import db, firebase_app
from config import Config

from receipt_intelligence import process_receipt_intelligence
from claim_comparison import compare_claim_with_receipt

from intelligence_storage import (
    retrieve_receipt_intelligence,
    store_receipt_intelligence,
    store_claim_comparison,
    validate_manager_access,
    validate_receipt_relationship,
    calculate_storage_hash
)


# 1. Background processing configuration

logger = logging.getLogger(__name__)

executor = ThreadPoolExecutor(max_workers=1)
job_lock = Lock()
processing_jobs = {}

ACTIVE_STATUSES = ["Queued", "Processing"]


def current_timestamp():
    return datetime.now(timezone.utc).isoformat()


def generate_job_key(expense_id, receipt_id):
    return expense_id + ":" + receipt_id


# 2. Retrieve database records

def get_document(collection, document_id):
    document = db.collection(collection).document(
        document_id
    ).get(timeout=10).to_dict()

    if document is None:
        raise LookupError("Record not found.")

    return document


# 3. Check manager permissions

def get_processing_context(
    expense_id, receipt_id, manager_uid,
    require_pending=True
):
    account = auth.get_user(
        manager_uid, app=firebase_app
    )

    if account.disabled:
        raise PermissionError("Account disabled.")

    expense = get_document("expenses", expense_id)
    receipt = get_document("receipts", receipt_id)
    manager = get_document("users", manager_uid)

    validate_manager_access(
        manager, manager_uid, expense,
        require_pending=require_pending
    )

    validate_receipt_relationship(
        expense, receipt, expense_id, receipt_id
    )

    return expense, receipt


# 4. Locate and verify original receipt

def get_original_receipt_path(receipt):
    directory = Path(Config.UPLOAD_FOLDER).resolve()

    path = (
        directory / receipt["stored_filename"]
    ).resolve()

    if path.parent != directory:
        raise ValueError("Invalid receipt location.")

    if not path.is_file():
        raise FileNotFoundError("Receipt unavailable.")

    if calculate_storage_hash(path) != receipt["sha256"]:
        raise ValueError("Receipt fingerprint mismatch.")

    return path


# 5. Manage processing status

def update_job(job_key, status, message, **details):
    with job_lock:
        job = processing_jobs[job_key]

        job.update(details)
        job["status"] = status
        job["message"] = message
        job["updated_at"] = current_timestamp()


def get_job_status(expense_id, receipt_id):
    key = generate_job_key(expense_id, receipt_id)

    with job_lock:
        job = processing_jobs.get(key)

        if job is None:
            return None

        return dict(job)


# 6. Retrieve an existing comparison

def get_saved_comparison(
    expense_id, receipt_id, version_id,
    revision, receipt_hash
):
    try:
        current = get_document(
            "receipt_intelligence", receipt_id
        )

        if current.get("expense_id") != expense_id:
            return None

        if current.get("current_version_id") != version_id:
            return None

        if current.get("comparison_claim_revision") != revision:
            return None

        comparison_id = current.get("latest_comparison_id")

        if not comparison_id:
            return None

        comparison = get_document(
            "claim_comparisons", comparison_id
        )

    except LookupError:
        return None

    expected = {
        "expense_id": expense_id,
        "receipt_id": receipt_id,
        "version_id": version_id,
        "claim_revision": revision,
        "receipt_sha256": receipt_hash
    }

    for field, value in expected.items():
        if comparison.get(field) != value:
            return None

    result = comparison.get("comparison_result")

    if not isinstance(result, dict):
        return None

    if result.get("success") is not True:
        return None

    return comparison


# 7. Verify that claim has not changed

def check_revision(
    expense_id, receipt_id, manager_uid, revision
):
    expense, receipt = get_processing_context(
        expense_id, receipt_id, manager_uid
    )

    if expense.get("resubmission_count", 0) != revision:
        raise ValueError("Claim revision changed.")

    return expense, receipt


# 8. Process the receipt

def execute_intelligence_job(
    expense_id, receipt_id, manager_uid, revision
):
    key = generate_job_key(expense_id, receipt_id)

    try:
        update_job(
            key, "Processing", "Reading receipt."
        )

        expense, receipt = check_revision(
            expense_id, receipt_id, manager_uid, revision
        )

        path = get_original_receipt_path(receipt)

        stored = retrieve_receipt_intelligence(
            expense_id, receipt_id, manager_uid
        )

        intelligence = stored.get("intelligence")
        version_id = stored.get("version_id")

                # Reuse successful hybrid extraction only.

        reused = (
            intelligence is not None
            and intelligence.get("processing_mode") == "Hybrid"
            and intelligence.get("status") == "Completed"
            and intelligence.get("engine_version") == "2.1"
        )

        if not reused:

            previous_version = version_id

            new_intelligence = process_receipt_intelligence(
                path,
                profile="indian",
                use_external_ai=True
            )

            if not new_intelligence.get("success"):
                raise ValueError("Receipt extraction failed.")

            # Do not replace an existing AI result
            # with a weaker OCR-only result.

            if intelligence is not None:

                old_ai = intelligence.get("ai_engine") or {}
                new_ai = new_intelligence.get("ai_engine") or {}

                if old_ai.get("success") and not new_ai.get("success"):
                    raise ValueError(
                        "AI extraction unavailable. "
                        "Previous result preserved."
                    )

            intelligence = new_intelligence

            check_revision(
                expense_id,
                receipt_id,
                manager_uid,
                revision
            )

            saved = store_receipt_intelligence(
                expense_id,
                receipt_id,
                manager_uid,
                intelligence,
                expected_revision=revision,
                expected_current_version=previous_version
            )

            version_id = saved["version_id"]
        # Compare receipt with the current claim.

        expense, receipt = check_revision(
            expense_id, receipt_id, manager_uid, revision
        )

        update_job(
            key, "Processing", "Comparing receipt and claim."
        )

        comparison = get_saved_comparison(
            expense_id,
            receipt_id,
            version_id,
            revision,
            receipt["sha256"]
        )

        comparison_reused = comparison is not None

        if comparison_reused:
            comparison_id = comparison["comparison_id"]

        else:
            result = compare_claim_with_receipt(
                expense, intelligence, receipt_id
            )

            if not result.get("success"):
                raise ValueError("Comparison failed.")

            saved = store_claim_comparison(
                expense_id,
                receipt_id,
                manager_uid,
                version_id,
                result
            )

            comparison_id = saved["comparison_id"]

        # Mark processing complete.

        status = "Partial"

        if intelligence.get("status") == "Completed":
            if intelligence.get("processing_mode") == "Hybrid":
                status = "Completed"

        update_job(
            key,
            status,
            "Receipt intelligence is ready for review.",
            version_id=version_id,
            comparison_id=comparison_id,
            processing_mode=intelligence.get("processing_mode"),
            intelligence_reused=reused,
            comparison_reused=comparison_reused
        )

    except Exception:
        logger.exception("Receipt processing failed.")

        update_job(
            key,
            "Failed",
            "Processing failed. Review receipt or retry."
        )


# 9. Queue background processing

def queue_intelligence_job(
    expense_id, receipt_id, manager_uid
):
    expense, receipt = get_processing_context(
        expense_id, receipt_id, manager_uid
    )

    revision = expense.get("resubmission_count", 0)
    key = generate_job_key(expense_id, receipt_id)

    with job_lock:

        existing = processing_jobs.get(key)

        if existing:
            if existing["status"] in ACTIVE_STATUSES:
                if existing["claim_revision"] != revision:
                    raise RuntimeError(
                        "Previous revision is still processing."
                    )

                return dict(existing)

        active_count = 0

        for job in processing_jobs.values():
            if job["status"] in ACTIVE_STATUSES:
                active_count += 1

        if active_count >= 5:
            raise RuntimeError("Processing queue is full.")

        # Remove old temporary status records.

        if len(processing_jobs) >= 100:
            removable = []

            for old_key, job in processing_jobs.items():
                if job["status"] not in ACTIVE_STATUSES:
                    removable.append(old_key)

            for old_key in removable:
                del processing_jobs[old_key]

        new_job = {
            "expense_id": expense_id,
            "receipt_id": receipt_id,
            "claim_revision": revision,
            "status": "Queued",
            "message": "Waiting for receipt processing.",
            "created_at": current_timestamp(),
            "updated_at": current_timestamp(),
            "version_id": None,
            "comparison_id": None,
            "processing_mode": None,
            "intelligence_reused": False,
            "comparison_reused": False
        }

        processing_jobs[key] = new_job

        try:
            executor.submit(
                execute_intelligence_job,
                expense_id,
                receipt_id,
                manager_uid,
                revision
            )

        except Exception:
            del processing_jobs[key]
            raise

        return dict(new_job)
