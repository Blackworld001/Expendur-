# EXPENDUR

### Hybrid AI Expense Policy & Receipt Fraud Auditor

EXPENDUR is an intelligent expense management and financial auditing platform developed as an MCA mini project. The system aims to automate expense submissions, approval workflows, receipt verification, policy compliance, fraud detection and financial reporting.

## Technology Stack

| Component | Technology |
|---|---|
| Frontend | HTML5, CSS3, Vanilla JavaScript |
| Backend | Python, Flask |
| Template Engine | Jinja2 |
| Database | Firebase Cloud Firestore |
| Authentication (planned) | Firebase Authentication |
| Backend Database Access | Firebase Admin SDK |
| API Communication | Fetch API, JSON |
| Data Visualization | Chart.js |
| Icons | Lucide |
| Receipt OCR (planned) | EasyOCR |
| Image Analysis (planned) | Pillow, ImageHash |
| AI Assistant (planned) | Gemini API |
| Version Control | Git and GitHub |
| Development Environment | Visual Studio Code |

## User Roles

- Employee
- Manager
- Finance Officer
- Auditor
- Super Administrator

## Project Modules

1. Authentication and Authorization
2. Employee and Organization Management
3. Expense Management
4. Receipt Management
5. Optical Character Recognition
6. Policy and Compliance Management
7. Duplicate Receipt Detection
8. Receipt Forensics
9. Risk Scoring and Fraud Detection
10. Approval Workflow
11. Finance and Reimbursement
12. Auditor Investigations
13. Analytics and Reporting
14. Audit Logs
15. AI Assistant

## Project Structure

```text
EXPENDUR/
├── app.py
├── config.py
├── firebase_config.py
├── test_firestore.py
├── requirements.txt
├── README.md
├── .gitignore
├── .env.example
├── templates/
│   ├── index.html
│   ├── login.html
│   ├── base.html
│   ├── employeedashboard.html
│   ├── managerdashboard.html
│   ├── financedashboard.html
│   ├── auditordashboard.html
│   └── admindashboard.html
├── static/
├── credentials/          # Local only
├── .env                  # Local only
└── venv/                 # Local only
```

## Prerequisites

- Python 3.11 recommended
- Git
- Visual Studio Code
- Internet connection
- Authorized Firebase project access

## Installation

### 1. Clone the repository

```powershell
git clone <repository-url>
cd <repository-folder>
```

### 2. Create a virtual environment

```powershell
python -m venv venv
```

### 3. Activate the virtual environment

```powershell
.\venv\Scripts\Activate.ps1
```

### 4. Install dependencies

```powershell
python -m pip install -r requirements.txt
```

### 5. Configure environment variables

```powershell
Copy-Item .env.example .env
```

Generate a secure Flask secret key:

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

Add the generated key and authorized Firebase project ID to the `.env` file.

### 6. Configure Firebase credentials

Create a local credentials folder:

```powershell
New-Item -ItemType Directory -Path credentials -Force
```

Obtain authorized development credentials from the Firebase project administrator.

Save the service account file as:

```text
credentials/firebase-service-account.json
```

Never commit this file to GitHub.

### 7. Verify dependencies

```powershell
python -m pip check
```

### 8. Test Firestore connectivity

```powershell
python test_firestore.py
```

All CRUD operations should pass.

### 9. Start the application

```powershell
python app.py
```

Open the application at:

http://127.0.0.1:5000

## Backend Health Check

Endpoint:

```text
GET /api/health
```

URL:

http://127.0.0.1:5000/api/health

A successful response indicates that Flask is running and Firestore read connectivity is available.

## Development Status

- Project planning and architecture: Completed
- Frontend development: Implemented; comprehensive testing pending
- Flask backend foundation: Implemented
- Firebase Admin SDK integration: Completed
- Firestore CRUD testing: Completed
- Real authentication and authorization: Pending
- Business module integration: Pending
- OCR and AI integration: Pending
- Final testing and deployment: Pending

The existing dashboard data and login workflow are currently for demonstration purposes. Do not use the application for real financial information until security and business module integration are complete.

## Collaboration Guidelines

- Pull the latest changes before beginning development.
- Create a separate feature branch for each task.
- Test all changes before committing.
- Use descriptive commit messages.
- Submit pull requests before merging into the main branch.
- Never commit credentials, API keys or private receipt files.
- Do not modify unrelated modules without coordinating with the team.

## Security

All sensitive configuration is stored locally using environment variables and authorized service account credentials. Direct client access to Firestore is denied. Server-side authentication and role-based authorization will be implemented during the authentication phase.

## Project Purpose

Developed as an MCA mini project to demonstrate full-stack web development, cloud database integration, financial workflow automation, receipt intelligence and AI-assisted auditing.