# EXPENDUR - firebase_config.py
# Connects the server to Firebase.


import firebase_admin

from firebase_admin import credentials, firestore
from pathlib import Path

from config import Config


def initialize_firebase():

    # Validate Firebase project ID
    if not Config.FIREBASE_PROJECT_ID:
        raise RuntimeError(
            "Firebase project ID is missing."
        )

    # Validate credentials configuration
    if not Config.FIREBASE_CREDENTIALS:
        raise RuntimeError(
            "Firebase credentials path is missing."
        )

    # Check whether the credentials file exists
    credential_path = Path(
        Config.FIREBASE_CREDENTIALS
    )

    if not credential_path.is_file():
        raise FileNotFoundError(
            "Firebase credentials file not found."
        )

    # Check whether Firebase is already initialized
    try:

        firebase_app = firebase_admin.get_app()

    except ValueError:

        # Load service account credentials
        credential = credentials.Certificate(
            str(credential_path)
        )

        # Initialize Firebase Admin SDK
        firebase_app = firebase_admin.initialize_app(
            credential,
            {
                "projectId": Config.FIREBASE_PROJECT_ID
            }
        )

    # Verify the initialized project
    if firebase_app.project_id != Config.FIREBASE_PROJECT_ID:
        raise RuntimeError(
            "Firebase project ID mismatch."
        )

    return firebase_app


# Initialize Firebase application
firebase_app = initialize_firebase()


# Create Firestore database client
db = firestore.client(app=firebase_app)
