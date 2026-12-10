# EXPENDUR - config.py
# Loads settings from the private environment file.


import os
from pathlib import Path
from dotenv import load_dotenv


# Main project directory
BASE_DIR = Path(__file__).resolve().parent


# Load environment variables
load_dotenv(BASE_DIR / ".env")


# Convert environment strings into Boolean values
def get_bool(name, default=False):

    value = os.getenv(name, str(default))

    return value.strip().lower() in {
        "true", "1", "yes", "on"
    }


class Config:

    # Application information
    APP_NAME = os.getenv("APP_NAME", "EXPENDUR")

    APP_VERSION = os.getenv("APP_VERSION", "1.0.0")

    # Server configuration
    HOST = os.getenv("FLASK_HOST", "127.0.0.1")

    PORT = int(os.getenv("FLASK_PORT", "5000"))

    DEBUG = get_bool("FLASK_DEBUG", False)

    # Security configuration
    SECRET_KEY = os.getenv("SECRET_KEY")

    SESSION_COOKIE_HTTPONLY = True

    SESSION_COOKIE_SAMESITE = "Lax"

    SESSION_COOKIE_SECURE = get_bool(
        "SESSION_COOKIE_SECURE", False
    )

    # Receipt upload configuration
    UPLOAD_FOLDER = BASE_DIR / "uploads" / "receipts"

    MAX_UPLOAD_MB = int(
        os.getenv("MAX_UPLOAD_MB", "10")
    )

    MAX_CONTENT_LENGTH = (MAX_UPLOAD_MB + 1) * 1024 * 1024

    ALLOWED_EXTENSIONS = {
        "png",
        "jpg",
        "jpeg",
        "pdf"
    }

    # Firebase configuration
    FIREBASE_PROJECT_ID = os.getenv("FIREBASE_PROJECT_ID")

    FIREBASE_CREDENTIALS = os.getenv(
        "GOOGLE_APPLICATION_CREDENTIALS"
    )

    if FIREBASE_CREDENTIALS:

        FIREBASE_CREDENTIALS = str(
            (BASE_DIR / FIREBASE_CREDENTIALS).resolve()
        )

    # AI configuration
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
    # Firebase Web Application Configuration
    FIREBASE_WEB_API_KEY = os.getenv(
        "FIREBASE_WEB_API_KEY"
    )

    FIREBASE_AUTH_DOMAIN = os.getenv(
        "FIREBASE_AUTH_DOMAIN"
    )

    FIREBASE_STORAGE_BUCKET = os.getenv(
        "FIREBASE_STORAGE_BUCKET"
    )

    FIREBASE_MESSAGING_SENDER_ID = os.getenv(
        "FIREBASE_MESSAGING_SENDER_ID"
    )

    FIREBASE_APP_ID = os.getenv(
        "FIREBASE_APP_ID"
    )