# EXPENDUR - app.py
# Starts Flask, registers APIs and opens the correct dashboard.

from flask import (
    Flask,
    render_template,
    abort,
    request,
    session,
    jsonify,
    redirect
)

from organization_service import organization_bp
from expense_service import expense_bp
from receipt_service import receipt_bp
from manager_service import manager_bp
from notification_service import notification_bp
from intelligence_service import intelligence_bp
from finance_service import finance_bp
from security import require_roles
from config import Config

from firebase_config import firebase_app, db
from firebase_admin import auth as firebase_auth
from time import time

from auth_service import (
    authenticate_user,
    AuthenticationError,
    AuthorizationError
)


# ==========================================
# DASHBOARD PAGES
# ==========================================

PAGES = {
    "employee": [
        "Overview",
        "New expense",
        "My expenses",
        "Drafts",
        "Expense details",
        "Edit expense",
        "Receipt upload",
        "Receipt vault",
        "Receipt verification",
        "Reimbursements",
        "Expense history",
        "Notifications",
        "My profile",
        "Settings"
    ],

    "manager": [
        "Overview",
        "Pending approvals",
        "Approval details",
        "Approval history",
        "Clarification requests",
        "Team expenses",
        "Team members",
        "Team analytics",
        "Notifications",
        "My profile",
        "Settings"
    ],

    "finance": [
        "Overview",
        "All expenses",
        "Finance approvals",
        "Approval details",
        "Approval history",
        "Reimbursements",
        "Payment queue",
        "Payment details",
        "Payment history",
        "Policies",
        "Policy editor",
        "Compliance overview",
        "Reports",
        "Analytics",
        "AI assistant",
        "Notifications",
        "My profile",
        "Settings"
    ],

    "auditor": [
        "Overview",
        "Fraud alerts",
        "Fraud alert details",
        "Risk analysis",
        "Receipt forensics",
        "Duplicate receipts",
        "Duplicate comparison",
        "Investigations",
        "Investigation details",
        "Evidence viewer",
        "Investigation history",
        "Audit logs",
        "Reports",
        "Notifications",
        "My profile",
        "Settings"
    ],

    "admin": [
        "Overview",
        "Employees",
        "Add employee",
        "Edit employee",
        "Employee details",
        "Departments",
        "Department details",
        "Roles",
        "Permissions",
        "Expense categories",
        "Policies",
        "Audit logs",
        "System settings",
        "Notifications",
        "My profile"
    ]
}


# Main navigation only; detail routes remain available to existing workflows.
NAVIGATION = {
    "employee": ["Overview", "New expense", "My expenses"],
    "manager": ["Overview", "Pending approvals", "Approval history", "Team expenses"],
    "finance": ["Overview", "Finance approvals", "Reimbursements", "Policies", "Reports"],
    "auditor": ["Overview", "Fraud alerts", "Investigations", "Audit logs", "Reports"],
    "admin": ["Overview", "Employees", "Departments", "Roles", "Expense categories", "System settings", "Audit logs"],
}
DISPLAY_NAMES = {
    "New expense": "Request reimbursement", "My expenses": "My claims",
    "Pending approvals": "Review claims", "Finance approvals": "Review claims",
    "Fraud alerts": "Risk alerts", "Roles": "Roles & permissions",
}

# ==========================================
# DASHBOARD ICONS
# ==========================================

ICONS = {
    "Overview": "layout-dashboard",
    "New expense": "file-plus",
    "My expenses": "wallet",
    "Drafts": "files",
    "Expense details": "file-text",
    "Edit expense": "file-pen-line",
    "Receipt upload": "upload-cloud",
    "Receipt vault": "archive",
    "Receipt verification": "scan-line",
    "Reimbursements": "hand-coins",
    "Expense history": "history",
    "Notifications": "bell",
    "My profile": "circle-user-round",
    "Settings": "settings",
    "Pending approvals": "clipboard-list",
    "Approval details": "clipboard-check",
    "Approval history": "list-checks",
    "Clarification requests": "message-square-text",
    "Team expenses": "users",
    "Team members": "contact-round",
    "Team analytics": "chart-column",
    "All expenses": "layers",
    "Finance approvals": "badge-check",
    "Payment queue": "credit-card",
    "Payment details": "receipt-text",
    "Payment history": "calendar-clock",
    "Policies": "book-open",
    "Policy editor": "book-open-check",
    "Compliance overview": "shield-check",
    "Reports": "file-chart-column",
    "Analytics": "chart-pie",
    "AI assistant": "messages-square",
    "Fraud alerts": "shield-alert",
    "Fraud alert details": "siren",
    "Risk analysis": "gauge",
    "Receipt forensics": "fingerprint",
    "Duplicate receipts": "copy",
    "Duplicate comparison": "scan-search",
    "Investigations": "folder-search",
    "Investigation details": "folder-open",
    "Evidence viewer": "microscope",
    "Investigation history": "folder-clock",
    "Audit logs": "scroll-text",
    "Employees": "users-round",
    "Add employee": "user-plus",
    "Edit employee": "user-round-pen",
    "Employee details": "contact",
    "Departments": "building-2",
    "Department details": "building",
    "Roles": "shield",
    "Permissions": "key-round",
    "Expense categories": "tags",
    "System settings": "settings-2"
}


# ==========================================
# FLASK APPLICATION INITIALIZATION
# ==========================================

app = Flask(__name__)

app.config.from_object(Config)
app.register_blueprint(organization_bp)
app.register_blueprint(expense_bp)
app.register_blueprint(receipt_bp)
app.register_blueprint(manager_bp)
app.register_blueprint(notification_bp)
app.register_blueprint(intelligence_bp)
app.register_blueprint(finance_bp)
# ==========================================
# PREVENT CACHING OF PROTECTED INFORMATION
# ==========================================

@app.after_request
def prevent_sensitive_caching(response):

    if (
        request.endpoint == "portal"
        or request.path.startswith("/api/")
    ):

        response.headers["Cache-Control"] = (
            "no-store, no-cache, must-revalidate, max-age=0"
        )

        response.headers["Pragma"] = "no-cache"

        response.headers["Expires"] = "0"

    return response
# ==========================================
# TEMPLATE HELPER FUNCTIONS
# ==========================================

def slug(name):

    return name.lower().replace(" ", "-")


app.jinja_env.globals.update(
    slug=slug,
    nav_icons=ICONS
)


# ==========================================
# PUBLIC FRONTEND ROUTES
# ==========================================

@app.route("/")
def home():

    return render_template(
        "index.html",
        page="home",
        roles=PAGES
    )


@app.route(
    '/<any("login","forgot-password","reset-password",'
    '"unauthorized","session-expired"):page>'
)
def auth(page):

    return render_template(
        "login.html",
        page=page,
        roles=PAGES
    )


# ==========================================
# DASHBOARD ROUTES
# ==========================================

def session_valid():
    try:
        issued=session.get("issued_at",0)
        if time()-issued>1800:
            return False
        account=firebase_auth.get_user(session["uid"],app=firebase_app)
        profile=db.collection("users").document(session["uid"]).get(timeout=10).to_dict() or {}
        return not account.disabled and issued*1000 >= (account.tokens_valid_after_timestamp or 0) and profile.get("active") is True and profile.get("role")==session.get("role")
    except Exception:
        return False

@app.before_request
def validate_protected_api_session():
    if request.path.startswith("/api/admin/") or request.path=="/api/auth/me":
        if session.get("uid") and not session_valid():
            session.clear()
            return jsonify(success=False,authenticated=False,message="Session expired. Sign in again."),401

@app.route("/<role>/")
@app.route("/<role>/<page>")
def portal(role, page="overview"):

    if role not in PAGES:

        abort(404)

    # Require a verified Flask session.
    if not session.get("uid"):
        return redirect("/login")

    if not session_valid():
        session.clear()
        return redirect("/session-expired")

    role_mapping = {
        "employee": "employee",
        "manager": "manager",
        "finance": "finance",
        "auditor": "auditor",
        "super_admin": "admin"
    }

    if role_mapping.get(session.get("role")) != role:
        return redirect("/unauthorized")

    if role == "employee" and page in {"receipt-upload", "receipt-vault", "receipt-verification"}:
        return redirect("/employee/my-expenses")

    valid_pages = []
    for name in PAGES[role]:
        valid_pages.append(slug(name))

    if page not in valid_pages:

        abort(404)

    for name in PAGES[role]:
        if slug(name) == page:
            title = name
            break

    return render_template(
        f"{role}dashboard.html",
        role=role,
        page=page,
        title=title,
        pages=NAVIGATION[role],
        display_names=DISPLAY_NAMES,
        roles=PAGES
    )


# ==========================================
# BACKEND HEALTH API
# ==========================================

@app.route("/api/health", methods=["GET"])
def api_health():

    try:

        db.collection("system_tests").document(
            "health_check"
        ).get(
            retry=None,
            timeout=5
        )

        return jsonify({
            "application": app.config["APP_NAME"],
            "version": app.config["APP_VERSION"],
            "status": "running",

            "firebase": {
                "initialized": True,
                "firestore_client_ready": True,
                "connection_verified": True,
                "database_status": "connected"
            }

        }), 200

    except Exception:

        app.logger.warning(
            "Firestore health check failed",
            exc_info=True
        )

        return jsonify({
            "application": app.config["APP_NAME"],
            "version": app.config["APP_VERSION"],
            "status": "degraded",

            "firebase": {
                "initialized": True,
                "firestore_client_ready": True,
                "connection_verified": False,
                "database_status": "unavailable"
            }

        }), 503


# ==========================================
# FIREBASE WEB CONFIGURATION API
# ==========================================

@app.route("/api/auth/config", methods=["GET"])
def firebase_web_config():

    return jsonify({

        "apiKey": app.config[
            "FIREBASE_WEB_API_KEY"
        ],

        "authDomain": app.config[
            "FIREBASE_AUTH_DOMAIN"
        ],

        "projectId": app.config[
            "FIREBASE_PROJECT_ID"
        ],

        "storageBucket": app.config[
            "FIREBASE_STORAGE_BUCKET"
        ],

        "messagingSenderId": app.config[
            "FIREBASE_MESSAGING_SENDER_ID"
        ],

        "appId": app.config[
            "FIREBASE_APP_ID"
        ]

    }), 200


# ==========================================
# REAL LOGIN API
# ==========================================

@app.route("/api/auth/login", methods=["POST"])
def api_login():

    # Verify request origin
    if request.headers.get("Origin") != request.host_url.rstrip("/"):

        return jsonify({
            "success": False,
            "message": "Invalid request origin."
        }), 403

    # Retrieve JSON request
    data = request.get_json(silent=True)

    if not isinstance(data, dict):

        return jsonify({
            "success": False,
            "message": "Invalid request."
        }), 400

    id_token = data.get("idToken")

    try:

        # Verify Firebase identity and Firestore role
        user = authenticate_user(id_token)

        # Clear previous session
        session.clear()

        # Establish new authenticated session
        session["uid"] = user["uid"]
        session["role"] = user["role"]
        session["issued_at"] = time()

        return jsonify({
            "success": True,
            "message": "Login successful.",
            "user": user
        }), 200

    except AuthenticationError as error:

        return jsonify({
            "success": False,
            "message": str(error)
        }), 401

    except AuthorizationError as error:

        return jsonify({
            "success": False,
            "message": str(error)
        }), 403

    except Exception:

        app.logger.exception(
            "Authentication service failed"
        )

        return jsonify({
            "success": False,
            "message": "Authentication service unavailable."
        }), 503


# ==========================================
# CURRENT USER API
# ==========================================

@app.route("/api/auth/me", methods=["GET"])
def current_user():

    uid = session.get("uid")

    if not uid:

        return jsonify({
            "authenticated": False
        }), 401

    return jsonify({
        "authenticated": True,
        "uid": uid,
        "role": session.get("role")
    }), 200
# ==========================================
# LOGOUT API
# ==========================================

@app.route("/api/auth/logout", methods=["POST"])
def api_logout():

    # Verify request origin
    if request.headers.get("Origin") != request.host_url.rstrip("/"):

        return jsonify({
            "success": False,
            "message": "Invalid request origin."
        }), 403

    # Clear authenticated session
    session.clear()

    return jsonify({
        "success": True,
        "message": "Logged out successfully."
    }), 200
@app.route("/api/admin/verify", methods=["GET"])
@require_roles("super_admin")
def verify_admin():

    return jsonify({
        "success": True,
        "message": "Super Admin access verified.",
        "uid": session.get("uid"),
        "role": session.get("role")
    }), 200
# ==========================================
# ERROR HANDLER
# ==========================================

@app.errorhandler(404)
def missing(error):

    # Return JSON for unknown API endpoints
    if request.path.startswith("/api/"):

        return jsonify({
            "success": False,
            "message": "API endpoint not found."
        }), 404

    # Preserve existing frontend error page
    return render_template(
        "login.html",
        page="not-found",
        roles=PAGES
    ), 404


# ==========================================
# APPLICATION STARTUP
# ALWAYS KEEP THIS AT THE BOTTOM
# ==========================================

if __name__ == "__main__":

    app.run(
        host=app.config["HOST"],
        port=app.config["PORT"],
        debug=app.config["DEBUG"],
        use_reloader=False
    )
