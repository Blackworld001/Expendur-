
# EXPENDUR - auth_service.py
# Checks Firebase login and account details.

import time

from firebase_admin import auth
from firebase_config import firebase_app, db


# 1. Supported application roles

ALLOWED_ROLES = {
    "employee",
    "manager",
    "finance",
    "auditor",
    "super_admin"
}


# 2. Authentication exceptions

class AuthenticationError(Exception):
    pass


class AuthorizationError(Exception):
    pass


# 3. Authenticate the Firebase user

def authenticate_user(id_token):

    start_time = time.monotonic()

    print(
        "[AUTH 1] Authentication request received.",
        flush=True
    )

    # 4. Validate the authentication token

    if not isinstance(id_token, str) or not id_token:

        raise AuthenticationError(
            "Authentication token is required."
        )

    # 5. Verify Firebase ID token

    print(
        "[AUTH 2] Verifying Firebase ID token...",
        flush=True
    )

    try:

        decoded_token = auth.verify_id_token(
            id_token,
            app=firebase_app,
            check_revoked=True
        )

    except (
        ValueError,
        auth.InvalidIdTokenError,
        auth.ExpiredIdTokenError,
        auth.RevokedIdTokenError,
        auth.UserDisabledError
    ) as error:

        print(
            "[AUTH ERROR] Token verification rejected.",
            flush=True
        )

        raise AuthenticationError(
            "Invalid or expired authentication."
        ) from error

    except Exception as error:

        print(
            "[AUTH ERROR] Firebase verification:",
            type(error).__name__,
            flush=True
        )

        raise

    print(
        "[AUTH 3] Firebase token verified successfully.",
        flush=True
    )

    # 6. Retrieve verified Firebase UID

    uid = decoded_token["uid"]

    # 7. Retrieve user profile from Firestore

    print(
        "[AUTH 4] Retrieving Firestore user profile...",
        flush=True
    )

    try:

        snapshot = db.collection("users").document(
            uid
        ).get(
            timeout=10
        )

    except Exception as error:

        print(
            "[AUTH ERROR] Firestore profile retrieval:",
            type(error).__name__,
            flush=True
        )

        raise

    print(
        "[AUTH 5] Firestore request completed.",
        flush=True
    )

    # 8. Check whether the profile exists

    if not snapshot.exists:

        raise AuthorizationError(
            "Your EXPENDUR account is not configured."
        )

    profile = snapshot.to_dict() or {}

    # 9. Verify account status

    if profile.get("active") is not True:

        raise AuthorizationError(
            "Your account is inactive."
        )

    print(
        "[AUTH 6] Account is active.",
        flush=True
    )

    # 10. Verify assigned role

    role = profile.get("role")

    if role not in ALLOWED_ROLES:

        raise AuthorizationError(
            "Your account has an invalid role."
        )

    print(
        "[AUTH 7] Account role verified.",
        flush=True
    )

    # 11. Prepare verified user information

    user_information = {
        "uid": uid,
        "name": profile.get("name", "User"),
        "email": decoded_token.get("email", ""),
        "role": role,
        "employee_id": profile.get("employee_id", ""),
        "department": profile.get("department", "")
    }

    elapsed_time = round(
        time.monotonic() - start_time,
        2
    )

    print(
        "[AUTH 8] Authentication completed in",
        elapsed_time,
        "seconds.",
        flush=True
    )

    # 12. Return authenticated user

    return user_information
