
# ==========================================
# EXPENDUR - IMAGE PREPROCESSING TEST
# ==========================================

import cv2
import json

from pathlib import Path

from image_preprocessing import preprocess_receipt


# 1. Ask for the receipt location

receipt_path = input(
    "Enter receipt image path: "
).strip().strip('"')


try:

    # 2. Process the receipt

    result = preprocess_receipt(
        receipt_path
    )

    # 3. Create a local test output folder

    output_folder = Path(
        "preprocessing_test"
    )

    output_folder.mkdir(
        exist_ok=True
    )

    # 4. Save the generated image variants

    for name, image in result["images"].items():

        if name == "original":

            image = cv2.cvtColor(
                image,
                cv2.COLOR_RGB2BGR
            )

        output_path = (
            output_folder / (name + ".png")
        )

        saved = cv2.imwrite(
            str(output_path),
            image
        )

        if not saved:

            raise OSError(
                "Unable to save " + name
            )

        print("Saved:", output_path)


    # 5. Display quality measurements

    print("\nIMAGE QUALITY REPORT\n")

    print(
        json.dumps(
            result["quality"],
            indent=4
        )
    )

    print("\nPREPROCESSING SUCCESSFUL")


except Exception as error:

    print("\nPREPROCESSING FAILED")

    print("Error:", str(error))
