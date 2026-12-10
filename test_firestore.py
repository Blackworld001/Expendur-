# EXPENDUR - test_firestore.py
# Manual database connection and CRUD test.


from firebase_config import db
from firebase_admin import firestore


def test_firestore():

    print("=" * 50)
    print("EXPENDUR - FIRESTORE CONNECTION TEST")
    print("=" * 50)

    # Create a reference with a unique document ID
    document = db.collection("system_tests").document()

    created = False

    try:

        # 1. CREATE
        print("\n[1] Testing CREATE operation...")

        test_data = {
            "application": "EXPENDUR",
            "module": "Database Connection",
            "status": "Created",
            "amount": 1500,
            "created_at": firestore.SERVER_TIMESTAMP
        }

        document.set(
            test_data,
            retry=None,
            timeout=15
        )

        created = True

        print("PASS: Document created successfully")
        print("Document ID:", document.id)

        # 2. READ
        print("\n[2] Testing READ operation...")

        snapshot = document.get(
            retry=None,
            timeout=15
        )

        if not snapshot.exists:
            raise RuntimeError("Test document not found")

        data = snapshot.to_dict()

        if data.get("amount") != 1500:
            raise RuntimeError("Unexpected document data")

        print("PASS: Document retrieved successfully")
        print("Application:", data["application"])
        print("Status:", data["status"])
        print("Amount:", data["amount"])

        # 3. UPDATE
        print("\n[3] Testing UPDATE operation...")

        document.update(
            {
                "status": "Updated",
                "amount": 2500,
                "updated_at": firestore.SERVER_TIMESTAMP
            },
            retry=None,
            timeout=15
        )

        updated_snapshot = document.get(
            retry=None,
            timeout=15
        )

        updated_data = updated_snapshot.to_dict() or {}

        if (
            updated_data.get("status") != "Updated"
            or updated_data.get("amount") != 2500
        ):
            raise RuntimeError("Document update failed")

        print("PASS: Document updated successfully")
        print("New status:", updated_data["status"])
        print("New amount:", updated_data["amount"])

        # 4. DELETE
        print("\n[4] Testing DELETE operation...")

        document.delete(
            retry=None,
            timeout=15
        )

        deleted_snapshot = document.get(
            retry=None,
            timeout=15
        )

        if deleted_snapshot.exists:
            raise RuntimeError("Document deletion failed")

        created = False

        print("PASS: Document deleted successfully")

        print("\n" + "=" * 50)
        print("ALL CRUD OPERATIONS PASSED")
        print("FIRESTORE CONNECTION VERIFIED")
        print("=" * 50)

    except Exception as error:

        print("\nFAIL: Firestore test failed")
        print("Error:", error)

        raise

    finally:

        # Clean up test data if an operation fails
        if created:

            try:
                document.delete(
                    retry=None,
                    timeout=15
                )

                print("Temporary test document cleaned up")

            except Exception:
                print("Cleanup failed. Check document:", document.id)


if __name__ == "__main__":

    test_firestore()
