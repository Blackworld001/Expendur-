# EXPENDUR - security.py
# Checks user identity and permissions before allowing requests.

from functools import wraps

from flask import session, jsonify, request

from firebase_admin import auth

from firebase_config import db, firebase_app


def require_roles(*allowed_roles):

    def decorator(function):

        @wraps(function)
        def wrapper(*args, **kwargs):

            uid = session.get("uid")

            if not uid:
                return jsonify({
                    "success": False,
                    "message": "Authentication required."
                }), 401

            try:
                # Verify that the Firebase account still exists
                # and has not been disabled.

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

                # Read the latest Firestore user profile.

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

                if profile.get("active") is not True:

                    session.clear()

                    return jsonify({
                        "success": False,
                        "message": "Account inactive."
                    }), 403

                current_role = profile.get("role")

                if current_role != session.get("role"):

                    session.clear()

                    return jsonify({
                        "success": False,
                        "message": "Permissions changed. Please log in again."
                    }), 401

                if current_role not in allowed_roles:

                    return jsonify({
                        "success": False,
                        "message": "Access denied."
                    }), 403

                # Protect requests that modify data.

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

            except auth.UserNotFoundError:

                session.clear()

                return jsonify({
                    "success": False,
                    "message": "Account no longer exists."
                }), 401

            except Exception:

                return jsonify({
                    "success": False,
                    "message": "Authorization service unavailable."
                }), 503

            return function(*args, **kwargs)

        return wrapper

    return decorator