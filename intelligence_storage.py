
# ==========================================
# EXPENDUR - INTELLIGENCE STORAGE
# Phase 8.12
# ==========================================


# ==========================================
# 1. Import required libraries
# ==========================================

import json
import hashlib
import re
import os

from pathlib import Path
from uuid import uuid4

from firebase_admin import firestore

from firebase_config import db
from config import Config


# ==========================================
# 2. Firestore collections
# ==========================================

receipts_collection = db.collection(
    "receipts"
)

expenses_collection = db.collection(
    "expenses"
)

intelligence_collection = db.collection(
    "receipt_intelligence"
)

versions_collection = db.collection(
    "intelligence_versions"
)

comparisons_collection = db.collection(
    "claim_comparisons"
)

users_collection = db.collection(
    "users"
)


# ==========================================
# 3. Storage configuration
# ==========================================

STORAGE_VERSION = "1.0"

MAX_JSON_SIZE = 50 * 1024 * 1024

MAX_METADATA_SIZE = 64 * 1024


# ==========================================
# 4. Generate unique references
# ==========================================

def generate_version_id():

    return "INT-" + uuid4().hex.upper()


def generate_comparison_id():

    return "CMP-" + uuid4().hex.upper()


# ==========================================
# 5. Private intelligence directory
# ==========================================

def get_intelligence_directory():

    receipt_directory = Path(
        Config.UPLOAD_FOLDER
    ).resolve()

    directory = (

        receipt_directory.parent

        / "intelligence"

    ).resolve()

    directory.mkdir(

        parents=True,

        exist_ok=True

    )

    return directory


# ==========================================
# 6. Calculate file fingerprint
# ==========================================

def calculate_storage_hash(file_path):

    sha256 = hashlib.sha256()

    with open(file_path, "rb") as file:

        while True:

            chunk = file.read(65536)

            if not chunk:
                break

            sha256.update(chunk)

    return sha256.hexdigest()


# ==========================================
# 7. Validate reference format
# ==========================================

def validate_reference(value):

    if not isinstance(value, str):

        raise ValueError(
            "Invalid document reference."
        )

    if not re.fullmatch(
        r"[A-Za-z0-9_-]{1,128}",
        value
    ):

        raise ValueError(
            "Invalid document reference."
        )


# ==========================================
# 8. Resolve private storage filename
# ==========================================

def resolve_storage_file(filename):

    if not isinstance(filename, str):

        raise ValueError(
            "Invalid storage filename."
        )

    if not re.fullmatch(

        r"INT-[A-F0-9]{32}\.json",

        filename

    ):

        raise ValueError(
            "Invalid intelligence filename."
        )

    directory = get_intelligence_directory()

    file_path = (

        directory / filename

    ).resolve()

    if file_path.parent != directory:

        raise ValueError(
            "Invalid storage location."
        )

    return file_path


# ==========================================
# 9. Serialize intelligence data
# ==========================================

def serialize_intelligence(intelligence):

    if not isinstance(intelligence, dict):

        raise ValueError(
            "Invalid intelligence data."
        )

    json_text = json.dumps(

        intelligence,

        ensure_ascii=False,

        indent=2,

        allow_nan=False

    )

    file_bytes = json_text.encode("utf-8")

    if len(file_bytes) > MAX_JSON_SIZE:

        raise ValueError(
            "Intelligence result exceeds storage limit."
        )

    return file_bytes


# ==========================================
# 10. Save complete intelligence privately
# ==========================================

def save_intelligence_file(
    version_id,
    intelligence
):

    filename = version_id + ".json"

    file_path = resolve_storage_file(
        filename
    )

    if file_path.exists():

        raise FileExistsError(
            "Intelligence version already exists."
        )

    file_bytes = serialize_intelligence(
        intelligence
    )

    temporary_path = (

        file_path.parent

        / (filename + "." + uuid4().hex + ".tmp")

    )

    try:

        with temporary_path.open("xb") as file:

            file.write(file_bytes)

            file.flush()

            os.fsync(file.fileno())

        # Publish only after the complete file
        # has been successfully written.

        os.replace(
            temporary_path,
            file_path
        )

    finally:

        temporary_path.unlink(
            missing_ok=True
        )

    return {

        "storage_filename": filename,

        "file_size": len(file_bytes),

        "file_sha256": hashlib.sha256(
            file_bytes
        ).hexdigest()

    }


# ==========================================
# 11. Read and verify stored intelligence
# ==========================================

def read_intelligence_file(
    filename,
    expected_hash
):

    file_path = resolve_storage_file(
        filename
    )

    if not file_path.is_file():

        raise FileNotFoundError(
            "Intelligence file is unavailable."
        )

    with file_path.open("rb") as file:

        file_bytes = file.read(
            MAX_JSON_SIZE + 1
        )

    if len(file_bytes) > MAX_JSON_SIZE:

        raise ValueError(
            "Stored intelligence is too large."
        )

    actual_hash = hashlib.sha256(
        file_bytes
    ).hexdigest()

    if actual_hash != expected_hash:

        raise ValueError(
            "Intelligence file integrity check failed."
        )

    intelligence = json.loads(
        file_bytes.decode("utf-8")
    )

    if not isinstance(intelligence, dict):

        raise ValueError(
            "Invalid stored intelligence."
        )

    return intelligence


# ==========================================
# 12. Validate expense and receipt relationship
# ==========================================

def validate_receipt_relationship(
    expense,
    receipt,
    expense_id,
    receipt_id
):

    if not expense or not receipt:

        raise LookupError(
            "Expense or receipt not found."
        )

    if expense.get("expense_id") != expense_id:

        raise ValueError(
            "Expense reference mismatch."
        )

    if receipt.get("receipt_id") != receipt_id:

        raise ValueError(
            "Receipt reference mismatch."
        )

    if receipt.get("expense_id") != expense_id:

        raise ValueError(
            "Receipt belongs to another expense."
        )

    if receipt_id not in expense.get(
        "receipt_ids", []
    ):

        raise ValueError(
            "Receipt is not linked to the expense."
        )

    if receipt.get("employee_uid") != expense.get(
        "employee_uid"
    ):

        raise ValueError(
            "Receipt ownership mismatch."
        )


# ==========================================
# 13. Validate original receipt integrity
# ==========================================

def verify_original_receipt(
    receipt,
    intelligence
):

    directory = Path(
        Config.UPLOAD_FOLDER
    ).resolve()

    filename = receipt.get(
        "stored_filename"
    )

    if not isinstance(filename, str):

        raise ValueError(
            "Receipt filename is missing."
        )

    file_path = (

        directory / filename

    ).resolve()

    if file_path.parent != directory:

        raise ValueError(
            "Invalid receipt storage location."
        )

    if not file_path.is_file():

        raise FileNotFoundError(
            "Original receipt is unavailable."
        )

    actual_hash = calculate_storage_hash(
        file_path
    )

    if actual_hash != receipt.get("sha256"):

        raise ValueError(
            "Original receipt fingerprint mismatch."
        )

    if actual_hash != intelligence.get(
        "receipt_sha256"
    ):

        raise ValueError(
            "Intelligence belongs to a different receipt."
        )

    return actual_hash


# ==========================================
# 14. Validate manager authorization
# ==========================================

def validate_manager_access(
    manager,
    manager_uid,
    expense,
    require_pending=False
):

    if not manager:

        raise PermissionError(
            "Access denied."
        )

    if manager.get("role") != "manager":

        raise PermissionError(
            "Access denied."
        )

    if manager.get("active") is not True:

        raise PermissionError(
            "Access denied."
        )

    if expense.get("manager_id") != manager_uid:

        raise PermissionError(
            "Access denied."
        )

    if not expense.get("submitted_at"):

        raise PermissionError(
            "Claim has not been submitted."
        )

    if expense.get("status") == "Draft":

        raise PermissionError(
            "Draft claims cannot be reviewed."
        )

    if require_pending:

        if expense.get("status") != (
            "Pending manager review"
        ):

            raise ValueError(
                "Claim is not pending manager review."
            )
# ==========================================
# 14A. VALIDATE FINANCE READ ACCESS
# ==========================================

def validate_finance_read_access(profile, expense):

    # 1. Verify finance account.

    if not profile:

        raise PermissionError("Access denied.")

    if profile.get("role") != "finance":

        raise PermissionError("Access denied.")

    if profile.get("active") is not True:

        raise PermissionError("Access denied.")

    # 2. Verify submitted expense.

    if not expense.get("submitted_at"):

        raise PermissionError(
            "Claim has not been submitted."
        )

    # 3. Verify finance-related status.

    allowed_statuses = [
        "Pending finance review",
        "Approved",
        "Rejected",
        "On hold",
        "Reimbursed"
    ]

    if expense.get("status") not in allowed_statuses:

        raise PermissionError(
            "Claim is not available for finance review."
        )

    # 4. Verify manager approval.

    manager_decision = expense.get(
        "manager_decision"
    ) or {}

    if manager_decision.get("decision") != "approve":

        raise PermissionError(
            "Manager approval is required."
        )

# ==========================================
# 15. Build compact extracted fields
# ==========================================
# ==========================================
# 15. Build compact extracted fields
# ==========================================

def build_extracted_fields(intelligence):

    validation = intelligence.get("validation", {})

    reconciled_fields = validation.get(
        "reconciled_fields", {}
    )

    extracted_fields = {}

    field_names = [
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

    for field_name in field_names:

        field = reconciled_fields.get(field_name, {})

        # Value suitable for automated comparison.

        value = field.get("suggested_value")

        if value is not None:
            value = str(value)[:500]

        # Value suitable for displaying to the manager.

        display_value = field.get("display_value")

        if display_value is None:
            display_value = value

        if display_value is not None:
            display_value = str(display_value)[:500]

        # Preserve the original engine values.

        local_value = field.get("local_value")
        ai_value = field.get("ai_value")

        if local_value is not None:
            local_value = str(local_value)[:500]

        if ai_value is not None:
            ai_value = str(ai_value)[:500]

        extracted_fields[field_name] = {
            "value": value,

            "display_value": display_value,

            "source": str(
                field.get("source") or ""
            )[:100],

            "display_source": str(
                field.get("display_source")
                or field.get("source")
                or ""
            )[:100],

            "local_value": local_value,

            "ai_value": ai_value,

            "comparison_status": str(
                field.get("comparison_status") or ""
            )[:100],

            "requires_review": True
        }

    return extracted_fields
# ==========================================
# 16. Validate compact Firestore metadata
# ==========================================

def validate_metadata_size(metadata):

    metadata_bytes = json.dumps(

        metadata,

        ensure_ascii=False,

        allow_nan=False

    ).encode("utf-8")

    if len(metadata_bytes) > MAX_METADATA_SIZE:

        raise ValueError(
            "Firestore metadata is too large."
        )


# ==========================================
# 17. Build version document
# ==========================================

def build_version_document(
    version_id,
    expense,
    receipt,
    intelligence,
    storage_information,
    manager_uid
):

    document = {

        "version_id": version_id,

        "receipt_id": receipt["receipt_id"],

        "expense_id": expense["expense_id"],

        "employee_uid": expense["employee_uid"],

        "receipt_sha256": receipt["sha256"],

        "storage_version": STORAGE_VERSION,

        "engine_version": intelligence.get(
            "engine_version"
        ),

        "processing_mode": intelligence.get(
            "processing_mode"
        ),

        "status": intelligence.get(
            "status"
        ),

        "language_profile": intelligence.get(
            "language_profile"
        ),

        "page_count": intelligence.get(
            "page_count"
        ),

        "extracted_fields": build_extracted_fields(
            intelligence
        ),

        "storage_filename": storage_information[
            "storage_filename"
        ],

        "file_sha256": storage_information[
            "file_sha256"
        ],

        "file_size": storage_information[
            "file_size"
        ],

        "created_by": manager_uid,

        "requires_review": True

    }

    validate_metadata_size(document)

    document["created_at"] = (
        firestore.SERVER_TIMESTAMP
    )

    return document


# ==========================================
# 18. Build current intelligence document
# ==========================================

def build_current_document(version_document):

    return {

        "receipt_id": version_document[
            "receipt_id"
        ],

        "expense_id": version_document[
            "expense_id"
        ],

        "employee_uid": version_document[
            "employee_uid"
        ],

        "receipt_sha256": version_document[
            "receipt_sha256"
        ],

        "current_version_id": version_document[
            "version_id"
        ],

        "status": version_document["status"],

        "processing_mode": version_document[
            "processing_mode"
        ],

        "extracted_fields": version_document[
            "extracted_fields"
        ],

        "requires_review": True,

        "updated_at": firestore.SERVER_TIMESTAMP

    }


# ==========================================
# 19. Save version and current record atomically
# ==========================================

@firestore.transactional
def commit_intelligence_version(
    transaction,
    expense_id,
    receipt_id,
    manager_uid,
    expected_revision,
    version_document,
    expected_current_version
):

    expense_reference = (
        expenses_collection.document(expense_id)
    )

    receipt_reference = (
        receipts_collection.document(receipt_id)
    )

    manager_reference = (
        users_collection.document(manager_uid)
    )

    current_reference = (
        intelligence_collection.document(receipt_id)
    )

    version_reference = versions_collection.document(

        version_document["version_id"]

    )

    # Complete all reads before any writes.

    expense = expense_reference.get(
        transaction=transaction
    ).to_dict()

    receipt = receipt_reference.get(
        transaction=transaction
    ).to_dict()

    manager = manager_reference.get(
        transaction=transaction
    ).to_dict()

    current = current_reference.get(
        transaction=transaction
    ).to_dict() or {}

    validate_receipt_relationship(

        expense,

        receipt,

        expense_id,

        receipt_id

    )

    validate_manager_access(

        manager,

        manager_uid,

        expense,

        require_pending=True

    )

    if expense.get(
        "resubmission_count", 0
    ) != expected_revision:

        raise ValueError(
            "Claim revision changed during processing."
        )

    if receipt.get("sha256") != version_document[
        "receipt_sha256"
    ]:

        raise ValueError(
            "Receipt fingerprint changed."
        )

    if current.get(
        "current_version_id"
    ) != expected_current_version:

        raise ValueError(
            "A newer intelligence version already exists."
        )

    # Preserve every extraction version.

    transaction.create(

        version_reference,

        version_document

    )

    transaction.set(

        current_reference,

        build_current_document(
            version_document
        )

    )

    # Add only the new intelligence fields.
    # Preserve existing receipt metadata.

    transaction.update(

        receipt_reference,

        {

            "intelligence_status": version_document[
                "status"
            ],

            "intelligence_version_id": version_document[
                "version_id"
            ],

            "intelligence_updated_at": (
                firestore.SERVER_TIMESTAMP
            )

        }

    )


# ==========================================
# 20. Main intelligence storage function
# ==========================================

def store_receipt_intelligence(
    expense_id,
    receipt_id,
    manager_uid,
    intelligence,
    expected_revision,
    expected_current_version=None
):

    validate_reference(expense_id)

    validate_reference(receipt_id)

    validate_reference(manager_uid)

    if not isinstance(intelligence, dict):

        raise ValueError(
            "Invalid intelligence result."
        )

    if not intelligence.get("success"):

        raise ValueError(
            "Successful extraction is required."
        )

    if not intelligence.get("validation"):

        raise ValueError(
            "Receipt validation is required."
        )

    expense = expenses_collection.document(
        expense_id
    ).get(timeout=10).to_dict()

    receipt = receipts_collection.document(
        receipt_id
    ).get(timeout=10).to_dict()

    manager = users_collection.document(
        manager_uid
    ).get(timeout=10).to_dict()

    validate_receipt_relationship(

        expense,

        receipt,

        expense_id,

        receipt_id

    )

    validate_manager_access(

        manager,

        manager_uid,

        expense,

        require_pending=True

    )

    if expense.get(
        "resubmission_count", 0
    ) != expected_revision:

        raise ValueError(
            "Claim revision changed."
        )

    verify_original_receipt(

        receipt,

        intelligence

    )

    version_id = generate_version_id()

    storage_information = save_intelligence_file(

        version_id,

        intelligence

    )

    commit_attempted = False

    try:

        version_document = build_version_document(

            version_id,

            expense,

            receipt,

            intelligence,

            storage_information,

            manager_uid

        )

        commit_attempted = True

        commit_intelligence_version(

            db.transaction(),

            expense_id,

            receipt_id,

            manager_uid,

            expected_revision,

            version_document,

            expected_current_version

        )

    except Exception:

        # If a Firestore commit was attempted,
        # retain the file because the outcome
        # might be uncertain.

        if not commit_attempted:

            file_path = resolve_storage_file(

                storage_information[
                    "storage_filename"
                ]

            )

            file_path.unlink(
                missing_ok=True
            )

        raise

    return {

        "success": True,

        "receipt_id": receipt_id,

        "expense_id": expense_id,

        "version_id": version_id,

        "status": intelligence.get("status"),

        "storage": "Firestore and private local JSON"

    }

# ==========================================
# 21. SECURE INTELLIGENCE RETRIEVAL
# ==========================================

@firestore.transactional
def get_authorized_version(
    transaction,
    expense_id,
    receipt_id,
    manager_uid
):

    # 1. Retrieve expense.

    expense = expenses_collection.document(
        expense_id
    ).get(
        transaction=transaction
    ).to_dict()

    # 2. Retrieve receipt.

    receipt = receipts_collection.document(
        receipt_id
    ).get(
        transaction=transaction
    ).to_dict()

    # 3. Retrieve requesting user.

    profile = users_collection.document(
        manager_uid
    ).get(
        transaction=transaction
    ).to_dict()

    # 4. Verify receipt ownership.

    validate_receipt_relationship(
        expense,
        receipt,
        expense_id,
        receipt_id
    )

    # 5. Verify role-specific read permissions.

    if not profile:

        raise PermissionError("Access denied.")

    if profile.get("role") == "finance":

        validate_finance_read_access(
            profile,
            expense
        )

    else:

        validate_manager_access(
            profile,
            manager_uid,
            expense
        )

    # 6. Retrieve current intelligence.

    current = intelligence_collection.document(
        receipt_id
    ).get(
        transaction=transaction
    ).to_dict()

    if not current:

        return None

    # 7. Verify intelligence version.

    version_id = current.get(
        "current_version_id"
    )

    validate_reference(version_id)

    if receipt.get(
        "intelligence_version_id"
    ) != version_id:

        raise ValueError(
            "Current receipt version mismatch."
        )

    version = versions_collection.document(
        version_id
    ).get(
        transaction=transaction
    ).to_dict()

    if not version:

        raise LookupError(
            "Intelligence version is unavailable."
        )

    # 8. Verify intelligence ownership.

    for document in [current, version]:

        if document.get("receipt_id") != receipt_id:

            raise ValueError(
                "Receipt reference mismatch."
            )

        if document.get("expense_id") != expense_id:

            raise ValueError(
                "Expense reference mismatch."
            )

        if document.get("employee_uid") != expense.get(
            "employee_uid"
        ):

            raise ValueError(
                "Intelligence ownership mismatch."
            )

        if document.get("receipt_sha256") != receipt.get(
            "sha256"
        ):

            raise ValueError(
                "Intelligence fingerprint mismatch."
            )

    # 9. Verify version identity.

    if version.get("version_id") != version_id:

        raise ValueError(
            "Intelligence version mismatch."
        )

    # 10. Return authorized information.

    return {
        "version": version,
        "receipt": receipt
    }
# ==========================================
# 22. Retrieve complete intelligence
# ==========================================

def retrieve_receipt_intelligence(
    expense_id,
    receipt_id,
    manager_uid
):

    validate_reference(expense_id)

    validate_reference(receipt_id)

    validate_reference(manager_uid)

    authorized = get_authorized_version(

        db.transaction(),

        expense_id,

        receipt_id,

        manager_uid

    )

    if authorized is None:

        return {

            "success": True,

            "status": "Not processed",

            "intelligence": None

        }

    version = authorized["version"]

    intelligence = read_intelligence_file(

        version["storage_filename"],

        version["file_sha256"]

    )

    verify_original_receipt(

        authorized["receipt"],

        intelligence

    )

    return {

        "success": True,

        "status": version["status"],

        "version_id": version["version_id"],

        "receipt_id": receipt_id,

        "intelligence": intelligence

    }


# ==========================================
# 23. Save claim comparison atomically
# ==========================================

@firestore.transactional
def commit_claim_comparison(
    transaction,
    expense_id,
    receipt_id,
    manager_uid,
    version_id,
    comparison_id,
    comparison_result
):

    expense = expenses_collection.document(
        expense_id
    ).get(
        transaction=transaction
    ).to_dict()

    receipt = receipts_collection.document(
        receipt_id
    ).get(
        transaction=transaction
    ).to_dict()

    manager = users_collection.document(
        manager_uid
    ).get(
        transaction=transaction
    ).to_dict()

    current = intelligence_collection.document(
        receipt_id
    ).get(
        transaction=transaction
    ).to_dict()

    version = versions_collection.document(
        version_id
    ).get(
        transaction=transaction
    ).to_dict()

    validate_receipt_relationship(

        expense,

        receipt,

        expense_id,

        receipt_id

    )

    validate_manager_access(

        manager,

        manager_uid,

        expense,

        require_pending=True

    )

    if not current or not version:

        raise LookupError(
            "Intelligence version not found."
        )

    if current.get(
        "current_version_id"
    ) != version_id:

        raise ValueError(
            "Intelligence version has changed."
        )

    for document in [current, version]:

        if document.get("receipt_id") != receipt_id:

            raise ValueError(
                "Receipt reference mismatch."
            )

        if document.get("expense_id") != expense_id:

            raise ValueError(
                "Expense reference mismatch."
            )

        if document.get("employee_uid") != expense.get(
            "employee_uid"
        ):

            raise ValueError(
                "Intelligence ownership mismatch."
            )

        if document.get("receipt_sha256") != receipt.get(
            "sha256"
        ):

            raise ValueError(
                "Receipt fingerprint mismatch."
            )

    if comparison_result.get(
        "expense_id"
    ) != expense_id:

        raise ValueError(
            "Comparison expense mismatch."
        )

    if comparison_result.get(
        "receipt_id"
    ) != receipt_id:

        raise ValueError(
            "Comparison receipt mismatch."
        )

    if comparison_result.get(
        "receipt_sha256"
    ) != receipt.get("sha256"):

        raise ValueError(
            "Comparison fingerprint mismatch."
        )

    revision = expense.get(
        "resubmission_count", 0
    )

    if comparison_result.get(
        "claim_revision"
    ) != revision:

        raise ValueError(
            "Comparison belongs to an older claim revision."
        )

    comparison_document = {

        "comparison_id": comparison_id,

        "expense_id": expense_id,

        "receipt_id": receipt_id,

        "employee_uid": expense["employee_uid"],

        "version_id": version_id,

        "claim_revision": revision,

        "receipt_sha256": receipt["sha256"],

        "comparison_result": comparison_result,

        "created_by": manager_uid

    }

    validate_metadata_size(
        comparison_document
    )

    comparison_document["created_at"] = (
        firestore.SERVER_TIMESTAMP
    )

    transaction.create(

        comparisons_collection.document(
            comparison_id
        ),

        comparison_document

    )

    transaction.update(

        intelligence_collection.document(
            receipt_id
        ),

        {

            "latest_comparison_id": comparison_id,

            "comparison_claim_revision": revision,

            "updated_at": firestore.SERVER_TIMESTAMP

        }

    )


# ==========================================
# 24. Main comparison storage function
# ==========================================

def store_claim_comparison(
    expense_id,
    receipt_id,
    manager_uid,
    version_id,
    comparison_result
):

    validate_reference(expense_id)

    validate_reference(receipt_id)

    validate_reference(manager_uid)

    validate_reference(version_id)

    if not isinstance(comparison_result, dict):

        raise ValueError(
            "Invalid comparison result."
        )

    if not comparison_result.get("success"):

        raise ValueError(
            "Successful comparison is required."
        )

    comparison_id = generate_comparison_id()

    commit_claim_comparison(

        db.transaction(),

        expense_id,

        receipt_id,

        manager_uid,

        version_id,

        comparison_id,

        comparison_result

    )

    return {

        "success": True,

        "comparison_id": comparison_id,

        "version_id": version_id,

        "expense_id": expense_id,

        "receipt_id": receipt_id

    }
