# ==========================================
# EXPENDUR - SECURITY SERVICE
# ==========================================

from functools import wraps
from time import time

from flask import session, jsonify, request

from firebase_admin import auth

from firebase_config import db, firebase_app


# Maximum session duration: 30 minutes

SESSION_DURATION = 1800


# ==========================================
# 1. CHECK USER IDENTITY AND PERMISSIONS
# ==========================================

def require_roles(*allowed_roles):

    def decorator(function):

        @wraps(function)
        def wrapper(*args, **kwargs):

            # 1. Retrieve authenticated session

            uid = session.get("uid")

            if not uid:

                return jsonify({
                    "success": False,
                    "message": "Authentication required."
                }), 401


            # 2. Verify session duration

            issued_at = session.get("issued_at", 0)

            current_time = time()

            if not isinstance(issued_at, (int, float)):

                session.clear()

                return jsonify({
                    "success": False,
                    "message": "Invalid session."
                }), 401

            if (
                issued_at <= 0
                or issued_at > current_time
                or current_time - issued_at > SESSION_DURATION
            ):

                session.clear()

                return jsonify({
                    "success": False,
                    "message": "Session expired. Please log in again."
                }), 401


            # 3. Verify Firebase account

            try:

                account = auth.get_user(
                    uid,
                    app=firebase_app
                )

                if account.disabled:

                    session.clear()

                    return jsonify({
                        "success": False,
                        "message": "Account disabled."
                    }), 403


                # 4. Check whether sessions were revoked

                revoked_at = (
                    account.tokens_valid_after_timestamp or 0
                )

                if issued_at * 1000 < revoked_at:

                    session.clear()

                    return jsonify({
                        "success": False,
                        "message": "Session revoked. Please log in again."
                    }), 401


                # 5. Retrieve latest Firestore profile

                snapshot = (
                    db.collection("users")
                    .document(uid)
                    .get(timeout=10)
                )

                if not snapshot.exists:

                    session.clear()

                    return jsonify({
                        "success": False,
                        "message": "Account not configured."
                    }), 403

                profile = snapshot.to_dict()


                # 6. Verify active account

                if profile.get("active") is not True:

                    session.clear()

                    return jsonify({
                        "success": False,
                        "message": "Account inactive."
                    }), 403


                # 7. Verify current role

                current_role = profile.get("role")

                if current_role != session.get("role"):

                    session.clear()

                    return jsonify({
                        "success": False,
                        "message": "Permissions changed. Please log in again."
                    }), 401


                # 8. Verify endpoint permissions

                if current_role not in allowed_roles:

                    return jsonify({
                        "success": False,
                        "message": "Access denied."
                    }), 403


                # 9. Protect requests that modify data

                if request.method not in {
                    "GET", "HEAD", "OPTIONS"
                }:

                    origin = request.headers.get("Origin")

                    expected_origin = (
                        request.host_url.rstrip("/")
                    )

                    if origin != expected_origin:

                        return jsonify({
                            "success": False,
                            "message": "Invalid request origin."
                        }), 403


            # 10. Handle missing Firebase account

            except auth.UserNotFoundError:

                session.clear()

                return jsonify({
                    "success": False,
                    "message": "Account no longer exists."
                }), 401


            # 11. Handle authorization service failure

            except Exception:

                return jsonify({
                    "success": False,
                    "message": "Authorization service unavailable."
                }), 503


            # 12. Execute the protected API function

            return function(*args, **kwargs)

        return wrapper

    return decorator