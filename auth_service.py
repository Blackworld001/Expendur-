# EXPENDUR - auth_service.py
# Checks Firebase login and account details.


from firebase_admin import auth

from firebase_config import firebase_app, db


ALLOWED_ROLES = {
    "employee",
    "manager",
    "finance",
    "auditor",
    "super_admin"
}


class AuthenticationError(Exception):

    pass


class AuthorizationError(Exception):

    pass


def authenticate_user(id_token):

    if not isinstance(id_token, str) or not id_token:

        raise AuthenticationError(
            "Authentication token is required."
        )

    # Verify Firebase ID token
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

        raise AuthenticationError(
            "Invalid or expired authentication."
        ) from error

    # Retrieve verified Firebase UID
    uid = decoded_token["uid"]

    # Retrieve user profile from Firestore
    snapshot = db.collection("users").document(
        uid
    ).get(
        timeout=10
    )

    if not snapshot.exists:

        raise AuthorizationError(
            "Your EXPENDUR account is not configured."
        )

    profile = snapshot.to_dict() or {}

    # Verify account status
    if profile.get("active") is not True:

        raise AuthorizationError(
            "Your account is inactive."
        )

    # Verify assigned role
    role = profile.get("role")

    if role not in ALLOWED_ROLES:

        raise AuthorizationError(
            "Your account has an invalid role."
        )

    # Return verified user information
    return {
        "uid": uid,
        "name": profile.get("name", "User"),
        "email": decoded_token.get("email", ""),
        "role": role,
        "employee_id": profile.get("employee_id", ""),
        "department": profile.get("department", "")
    }
