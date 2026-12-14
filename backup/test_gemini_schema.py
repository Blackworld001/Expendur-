# ==========================================
# EXPENDUR - GEMINI SCHEMA COMPATIBILITY TEST
# Phase 8.8 - Troubleshooting
# ==========================================


# 1. Import required libraries

from pydantic import BaseModel
from google.genai import types

from gemini_service import (
    get_gemini_client,
    GEMINI_MODEL
)


# ==========================================
# 2. Define a simple test schema
# ==========================================

class TestReceipt(BaseModel):

    merchant: str

    amount: str

    currency: str


# ==========================================
# 3. Test structured output
# ==========================================

def test_schema():

    print("\n===================================")
    print("GEMINI SCHEMA COMPATIBILITY TEST")
    print("===================================")

    print("Model:", GEMINI_MODEL)

    try:

        with get_gemini_client() as client:

            response = client.models.generate_content(

                model=GEMINI_MODEL,

                contents=(
                    "Extract information from this "
                    "synthetic receipt: "
                    "Merchant: Sample Store. "
                    "Total: INR 250.00."
                ),

                config=types.GenerateContentConfig(

                    response_mime_type="application/json",

                    response_schema=TestReceipt

                )

            )

            print("\nRaw JSON response:")
            print(response.text)

            validated_data = (
                TestReceipt.model_validate_json(
                    response.text
                )
            )

            print("\nValidated information:")

            print(
                "Merchant:",
                validated_data.merchant
            )

            print(
                "Amount:",
                validated_data.amount
            )

            print(
                "Currency:",
                validated_data.currency
            )

            print("\nSCHEMA TEST PASSED")

    except Exception as error:

        print("\nSCHEMA TEST FAILED")

        print(
            "Error type:",
            type(error).__name__
        )

        print(
            "Error code:",
            getattr(error, "code", None)
        )

        print(
            "Error status:",
            getattr(error, "status", None)
        )

        print(
            "Error message:",
            getattr(
                error,
                "message",
                "No detailed message available."
            )
        )


# ==========================================
# 4. Execute independent test
# ==========================================

if __name__ == "__main__":

    test_schema()