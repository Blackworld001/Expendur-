
# ==========================================
# EXPENDUR - AVAILABLE GEMINI MODELS
# ==========================================

import os

from pathlib import Path
from dotenv import load_dotenv
from google import genai


# 1. Load environment variables

BASE_DIR = Path(__file__).resolve().parent

load_dotenv(BASE_DIR / ".env")


# 2. Retrieve API key

api_key = os.getenv("GEMINI_API_KEY", "").strip()


# 3. Retrieve available Gemini models

def list_available_models():

    if not api_key:

        print("Gemini API key is missing.")
        return

    try:

        with genai.Client(api_key=api_key) as client:

            print("\n===================================")
            print("AVAILABLE GEMINI MODELS")
            print("===================================\n")

            count = 0

            for model in client.models.list():

                actions = model.supported_actions or []

                if "generateContent" in actions:

                    count = count + 1

                    print(str(count) + ".", model.name)

            print("\nTotal supported models:", count)

    except Exception as error:

        print("Unable to retrieve models.")

        print("Error type:", type(error).__name__)

        print("Error code:", getattr(
            error, "code", "Unknown"
        ))

        print("Error status:", getattr(
            error, "status", "Unknown"
        ))


# 4. Run independent test

if __name__ == "__main__":

    list_available_models()
