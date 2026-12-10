from firebase_config import firebase_app, db
from flask import jsonify
from config import Config
from flask import Flask, render_template, abort
PAGES = {'employee': ['Overview', 'New expense', 'My expenses', 'Drafts', 'Expense details', 'Edit expense', 'Receipt upload', 'Receipt vault', 'Receipt verification', 'Reimbursements', 'Expense history', 'Notifications', 'My profile', 'Settings'], 'manager': ['Overview', 'Pending approvals', 'Approval details', 'Approval history', 'Clarification requests', 'Team expenses', 'Team members', 'Team analytics', 'Notifications', 'My profile', 'Settings'], 'finance': ['Overview', 'All expenses', 'Finance approvals', 'Approval details', 'Approval history', 'Reimbursements', 'Payment queue', 'Payment details', 'Payment history', 'Policies', 'Policy editor', 'Compliance overview', 'Reports', 'Analytics', 'AI assistant', 'Notifications', 'My profile', 'Settings'], 'auditor': ['Overview', 'Fraud alerts', 'Fraud alert details', 'Risk analysis', 'Receipt forensics', 'Duplicate receipts', 'Duplicate comparison', 'Investigations', 'Investigation details', 'Evidence viewer', 'Investigation history', 'Audit logs', 'Reports', 'Notifications', 'My profile', 'Settings'], 'admin': ['Overview', 'Employees', 'Add employee', 'Edit employee', 'Employee details', 'Departments', 'Department details', 'Roles', 'Permissions', 'Expense categories', 'Policies', 'Audit logs', 'System settings', 'Notifications', 'My profile']}
ICONS = {'Overview': 'layout-dashboard', 'New expense': 'file-plus', 'My expenses': 'wallet', 'Drafts': 'files', 'Expense details': 'file-text', 'Edit expense': 'file-pen-line', 'Receipt upload': 'upload-cloud', 'Receipt vault': 'archive', 'Receipt verification': 'scan-line', 'Reimbursements': 'hand-coins', 'Expense history': 'history', 'Notifications': 'bell', 'My profile': 'circle-user-round', 'Settings': 'settings', 'Pending approvals': 'clipboard-list', 'Approval details': 'clipboard-check', 'Approval history': 'list-checks', 'Clarification requests': 'message-square-text', 'Team expenses': 'users', 'Team members': 'contact-round', 'Team analytics': 'chart-column', 'All expenses': 'layers', 'Finance approvals': 'badge-check', 'Payment queue': 'credit-card', 'Payment details': 'receipt-text', 'Payment history': 'calendar-clock', 'Policies': 'book-open', 'Policy editor': 'book-open-check', 'Compliance overview': 'shield-check', 'Reports': 'file-chart-column', 'Analytics': 'chart-pie', 'AI assistant': 'messages-square', 'Fraud alerts': 'shield-alert', 'Fraud alert details': 'siren', 'Risk analysis': 'gauge', 'Receipt forensics': 'fingerprint', 'Duplicate receipts': 'copy', 'Duplicate comparison': 'scan-search', 'Investigations': 'folder-search', 'Investigation details': 'folder-open', 'Evidence viewer': 'microscope', 'Investigation history': 'folder-clock', 'Audit logs': 'scroll-text', 'Employees': 'users-round', 'Add employee': 'user-plus', 'Edit employee': 'user-round-pen', 'Employee details': 'contact', 'Departments': 'building-2', 'Department details': 'building', 'Roles': 'shield', 'Permissions': 'key-round', 'Expense categories': 'tags', 'System settings': 'settings-2'}

app = Flask(__name__)
app.config.from_object(Config)
def slug(name):
    return name.lower().replace(' ', '-')

app.jinja_env.globals.update(slug=slug, nav_icons=ICONS)

@app.route('/')
def home():
    return render_template('index.html', page='home', roles=PAGES)

@app.route('/<any("login","forgot-password","reset-password","unauthorized","session-expired"):page>')
def auth(page):
    return render_template('login.html', page=page, roles=PAGES)

@app.route('/<role>/')
@app.route('/<role>/<page>')
def portal(role, page='overview'):
    if role not in PAGES or page not in [slug(name) for name in PAGES[role]]:
        abort(404)
    title = next(name for name in PAGES[role] if slug(name) == page)
    return render_template(f'{role}dashboard.html', role=role, page=page,
                           title=title, pages=PAGES[role], roles=PAGES)

@app.errorhandler(404)
def missing(error):
    return render_template('login.html', page='not-found', roles=PAGES), 404

@app.route("/api/health", methods=["GET"])

@app.route("/api/health", methods=["GET"])
def api_health():

    try:

        # Perform a real Firestore read operation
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


if __name__ == "__main__":

    app.run(
        host=app.config["HOST"],
        port=app.config["PORT"],
        debug=app.config["DEBUG"]
    )