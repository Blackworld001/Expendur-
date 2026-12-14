
# ==========================================
# EXPENDUR - INTELLIGENCE STORAGE TEST
# Phase 8.12
# ==========================================

import unittest
import json

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from intelligence_storage import (

    generate_version_id,

    generate_comparison_id,

    validate_reference,

    resolve_storage_file,

    save_intelligence_file,

    read_intelligence_file,

    calculate_storage_hash,

    validate_receipt_relationship,

    validate_manager_access,

    verify_original_receipt,

    validate_metadata_size,

    build_extracted_fields

)


# ==========================================
# 1. Automated storage tests
# ==========================================

class IntelligenceStorageTests(unittest.TestCase):

    def setUp(self):

        self.temporary_directory = (
            TemporaryDirectory()
        )

        self.directory = Path(
            self.temporary_directory.name
        ).resolve()

        self.directory_patch = patch(

            "intelligence_storage.get_intelligence_directory",

            return_value=self.directory

        )

        self.directory_patch.start()

        self.addCleanup(
            self.temporary_directory.cleanup
        )

        self.addCleanup(
            self.directory_patch.stop
        )

        self.intelligence = {

            "success": True,

            "status": "Completed",

            "engine_version": "1.0",

            "receipt_sha256": "TEST-HASH",

            "validation": {

                "reconciled_fields": {

                    "merchant": {

                        "suggested_value": "Test Merchant",

                        "source": "OCR and Gemini",

                        "comparison_status": "Agreement"

                    }

                }

            },

            "raw_text": "Synthetic receipt data"

        }

        self.expense = {

            "expense_id": "EXP-TEST-001",

            "employee_uid": "EMP-TEST",

            "manager_id": "MANAGER-TEST",

            "receipt_ids": ["REC-TEST-001"],

            "status": "Pending manager review",

            "submitted_at": "TEST-TIMESTAMP"

        }

        self.receipt = {

            "receipt_id": "REC-TEST-001",

            "expense_id": "EXP-TEST-001",

            "employee_uid": "EMP-TEST"

        }

        self.manager = {

            "role": "manager",

            "active": True

        }

    # Test 1 - Version ID generation

    def test_01_version_id(self):

        version_id = generate_version_id()

        self.assertTrue(
            version_id.startswith("INT-")
        )

        self.assertEqual(
            len(version_id), 36
        )

    # Test 2 - Unique version IDs

    def test_02_unique_versions(self):

        self.assertNotEqual(

            generate_version_id(),

            generate_version_id()

        )

    # Test 3 - Comparison ID generation

    def test_03_comparison_id(self):

        self.assertTrue(

            generate_comparison_id().startswith(
                "CMP-"
            )

        )

    # Test 4 - Valid reference

    def test_04_valid_reference(self):

        validate_reference(
            "REC-TEST-001"
        )

    # Test 5 - Invalid reference

    def test_05_invalid_reference(self):

        with self.assertRaises(ValueError):

            validate_reference("../secret")

    # Test 6 - Path traversal protection

    def test_06_path_traversal(self):

        with self.assertRaises(ValueError):

            resolve_storage_file(
                "../../credentials.json"
            )

    # Test 7 - Intelligence file creation

    def test_07_save_file(self):

        information = save_intelligence_file(

            generate_version_id(),

            self.intelligence

        )

        file_path = resolve_storage_file(

            information["storage_filename"]

        )

        self.assertTrue(
            file_path.is_file()
        )

    # Test 8 - Intelligence file retrieval

    def test_08_read_file(self):

        information = save_intelligence_file(

            generate_version_id(),

            self.intelligence

        )

        result = read_intelligence_file(

            information["storage_filename"],

            information["file_sha256"]

        )

        self.assertEqual(

            result,

            self.intelligence

        )

    # Test 9 - Fingerprint verification

    def test_09_file_hash(self):

        information = save_intelligence_file(

            generate_version_id(),

            self.intelligence

        )

        file_path = resolve_storage_file(

            information["storage_filename"]

        )

        self.assertEqual(

            calculate_storage_hash(file_path),

            information["file_sha256"]

        )

    # Test 10 - Modified file detection

    def test_10_modified_file(self):

        information = save_intelligence_file(

            generate_version_id(),

            self.intelligence

        )

        file_path = resolve_storage_file(

            information["storage_filename"]

        )

        file_path.write_text(

            '{"modified": true}',

            encoding="utf-8"

        )

        with self.assertRaises(ValueError):

            read_intelligence_file(

                information["storage_filename"],

                information["file_sha256"]

            )

    # Test 11 - Missing file detection

    def test_11_missing_file(self):

        filename = generate_version_id() + ".json"

        with self.assertRaises(FileNotFoundError):

            read_intelligence_file(

                filename,

                "TEST-HASH"

            )

    # Test 12 - Existing version protected

    def test_12_version_overwrite(self):

        version_id = generate_version_id()

        save_intelligence_file(

            version_id,

            self.intelligence

        )

        with self.assertRaises(FileExistsError):

            save_intelligence_file(

                version_id,

                self.intelligence

            )

    # Test 13 - Preserve multiple versions

    def test_13_multiple_versions(self):

        first = save_intelligence_file(

            generate_version_id(),

            self.intelligence

        )

        second = save_intelligence_file(

            generate_version_id(),

            self.intelligence

        )

        self.assertNotEqual(

            first["storage_filename"],

            second["storage_filename"]

        )

        self.assertEqual(

            len(list(self.directory.glob("*.json"))),

            2

        )

    # Test 14 - No leftover temporary file

    def test_14_temporary_cleanup(self):

        save_intelligence_file(

            generate_version_id(),

            self.intelligence

        )

        self.assertEqual(

            len(list(self.directory.glob("*.tmp"))),

            0

        )

    # Test 15 - Valid receipt relationship

    def test_15_valid_relationship(self):

        validate_receipt_relationship(

            self.expense,

            self.receipt,

            "EXP-TEST-001",

            "REC-TEST-001"

        )

    # Test 16 - Incorrect expense relationship

    def test_16_wrong_expense(self):

        self.receipt["expense_id"] = "OTHER-EXP"

        with self.assertRaises(ValueError):

            validate_receipt_relationship(

                self.expense,

                self.receipt,

                "EXP-TEST-001",

                "REC-TEST-001"

            )

    # Test 17 - Incorrect employee ownership

    def test_17_wrong_employee(self):

        self.receipt["employee_uid"] = "OTHER-EMP"

        with self.assertRaises(ValueError):

            validate_receipt_relationship(

                self.expense,

                self.receipt,

                "EXP-TEST-001",

                "REC-TEST-001"

            )

    # Test 18 - Unlinked receipt

    def test_18_unlinked_receipt(self):

        self.expense["receipt_ids"] = []

        with self.assertRaises(ValueError):

            validate_receipt_relationship(

                self.expense,

                self.receipt,

                "EXP-TEST-001",

                "REC-TEST-001"

            )

    # Test 19 - Authorized manager

    def test_19_authorized_manager(self):

        validate_manager_access(

            self.manager,

            "MANAGER-TEST",

            self.expense,

            require_pending=True

        )

    # Test 20 - Unauthorized manager

    def test_20_unauthorized_manager(self):

        with self.assertRaises(PermissionError):

            validate_manager_access(

                self.manager,

                "OTHER-MANAGER",

                self.expense

            )

    # Test 21 - Inactive manager

    def test_21_inactive_manager(self):

        self.manager["active"] = False

        with self.assertRaises(PermissionError):

            validate_manager_access(

                self.manager,

                "MANAGER-TEST",

                self.expense

            )

    # Test 22 - Incorrect role

    def test_22_wrong_role(self):

        self.manager["role"] = "employee"

        with self.assertRaises(PermissionError):

            validate_manager_access(

                self.manager,

                "MANAGER-TEST",

                self.expense

            )

    # Test 23 - Draft claim blocked

    def test_23_draft_claim(self):

        self.expense["status"] = "Draft"

        with self.assertRaises(PermissionError):

            validate_manager_access(

                self.manager,

                "MANAGER-TEST",

                self.expense

            )

    # Test 24 - Processed claim cannot be rewritten

    def test_24_non_pending_claim(self):

        self.expense["status"] = "Approved"

        with self.assertRaises(ValueError):

            validate_manager_access(

                self.manager,

                "MANAGER-TEST",

                self.expense,

                require_pending=True

            )

    # Test 25 - Compact metadata

    def test_25_extracted_fields(self):

        fields = build_extracted_fields(
            self.intelligence
        )

        self.assertEqual(

            fields["merchant"]["value"],

            "Test Merchant"

        )

    # Test 26 - Oversized metadata rejected

    def test_26_oversized_metadata(self):

        metadata = {

            "large_text": "A" * 100000

        }

        with self.assertRaises(ValueError):

            validate_metadata_size(metadata)

    # Test 27 - Original receipt integrity

    def test_27_original_receipt_integrity(self):

        original_file = (

            self.directory / "receipt.jpg"

        )

        original_file.write_bytes(
            b"Synthetic receipt bytes"
        )

        fingerprint = calculate_storage_hash(
            original_file
        )

        self.receipt["stored_filename"] = (
            "receipt.jpg"
        )

        self.receipt["sha256"] = fingerprint

        self.intelligence["receipt_sha256"] = (
            fingerprint
        )

        with patch(

            "intelligence_storage.Config.UPLOAD_FOLDER",

            str(self.directory)

        ):

            result = verify_original_receipt(

                self.receipt,

                self.intelligence

            )

        self.assertEqual(
            result, fingerprint
        )

    # Test 28 - Modified original receipt

    def test_28_modified_original(self):

        original_file = (

            self.directory / "receipt.jpg"

        )

        original_file.write_bytes(
            b"Original receipt"
        )

        fingerprint = calculate_storage_hash(
            original_file
        )

        self.receipt["stored_filename"] = (
            "receipt.jpg"
        )

        self.receipt["sha256"] = fingerprint

        self.intelligence["receipt_sha256"] = (
            fingerprint
        )

        original_file.write_bytes(
            b"Modified receipt"
        )

        with patch(

            "intelligence_storage.Config.UPLOAD_FOLDER",

            str(self.directory)

        ):

            with self.assertRaises(ValueError):

                verify_original_receipt(

                    self.receipt,

                    self.intelligence

                )

    # Test 29 - Non-finite JSON rejected

    def test_29_invalid_json_number(self):

        self.intelligence["invalid"] = float("nan")

        with self.assertRaises(ValueError):

            save_intelligence_file(

                generate_version_id(),

                self.intelligence

            )

    # Test 30 - Maximum file size enforced

    def test_30_file_size_limit(self):

        with patch(

            "intelligence_storage.MAX_JSON_SIZE",

            10

        ):

            with self.assertRaises(ValueError):

                save_intelligence_file(

                    generate_version_id(),

                    self.intelligence

                )


# ==========================================
# 2. Execute automated tests
# ==========================================

if __name__ == "__main__":

    unittest.main(
        verbosity=2
    )
