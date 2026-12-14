from pathlib import Path
from config import Config
from receipt_intelligence import process_receipt_intelligence

# 1. Locate the same receipt

receipt = Path(Config.UPLOAD_FOLDER) / (
    "REC-1C6F30CC5989432B8020E54B4DACF342.jpg"
)

# 2. Run combined OCR and Gemini processing

print("Starting hybrid receipt processing...")

result = process_receipt_intelligence(
    receipt,
    profile="indian",
    use_external_ai=True
)

# 3. Display processing results

print("\nProcessing mode:", result.get("processing_mode"))
print("Status:", result.get("status"))

local = result.get("local_engine", {})
ai = result.get("ai_engine", {})

print("\nOCR success:", local.get("success"))
print("Gemini success:", ai.get("success"))
print("Gemini status:", ai.get("status"))
print("Gemini error:", ai.get("error_type"))

ai_result = ai.get("result") or {}

print("API error code:", ai_result.get("error_code"))
print("API error type:", ai_result.get("error_type"))

# 4. Display extracted fields

print("\nOCR fields:")

for field, value in result.get("local_fields", {}).items():
    print(field, ":", value)

print("\nGemini fields:")

for field, value in result.get("ai_fields", {}).items():
    print(field, ":", value)

print("\nWarnings:", result.get("warnings"))