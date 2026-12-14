
# ==========================================
# EXPENDUR - IMAGE PREPROCESSING SERVICE
# Phase 8.4
# ==========================================

import cv2
import numpy as np

from pathlib import Path
from PIL import Image, ImageOps


# ==========================================
# 1. Configuration
# ==========================================

MAX_IMAGE_SIDE = 2600
MAX_IMAGE_PIXELS = 25_000_000

SUPPORTED_FORMATS = [
    ".jpg",
    ".jpeg",
    ".png"
]


# ==========================================
# 2. Load original receipt
# ==========================================

def load_receipt_image(file_path):

    path = Path(file_path)

    if not path.is_file():

        raise FileNotFoundError(
            "Receipt image not found."
        )

    if path.suffix.lower() not in SUPPORTED_FORMATS:

        raise ValueError(
            "Unsupported image format."
        )

    with Image.open(path) as image:

        total_pixels = image.width * image.height

        if total_pixels > MAX_IMAGE_PIXELS:

            raise ValueError(
                "Receipt image is too large."
            )

        # Correct orientation using EXIF metadata

        image = ImageOps.exif_transpose(image)

        # Convert transparent backgrounds to white

        rgba_image = image.convert("RGBA")

        background = Image.new(
            "RGBA",
            rgba_image.size,
            "white"
        )

        background.alpha_composite(rgba_image)

        return background.convert("RGB")


# ==========================================
# 3. Optimize image resolution
# ==========================================

def resize_receipt(image):

    width, height = image.size

    largest_side = max(width, height)

    scale = min(
        2.0,
        MAX_IMAGE_SIDE / largest_side
    )

    new_width = max(1, round(width * scale))
    new_height = max(1, round(height * scale))

    resized_image = image.resize(
        (new_width, new_height),
        Image.Resampling.LANCZOS
    )

    return resized_image


# ==========================================
# 4. Convert image to grayscale
# ==========================================

def convert_to_grayscale(image):

    image_array = np.array(image)

    grayscale_image = cv2.cvtColor(
        image_array,
        cv2.COLOR_RGB2GRAY
    )

    return grayscale_image


# ==========================================
# 5. Assess image quality
# ==========================================

def assess_image_quality(grayscale_image):

    height, width = grayscale_image.shape

    brightness = float(
        np.mean(grayscale_image)
    )

    contrast = float(
        np.std(grayscale_image)
    )

    sharpness = float(
        cv2.Laplacian(
            grayscale_image,
            cv2.CV_64F
        ).var()
    )

    warnings = []

    if brightness < 60:

        warnings.append(
            "Image may be too dark."
        )

    if brightness > 245:

        warnings.append(
            "Image may be overexposed."
        )

    if contrast < 25:

        warnings.append(
            "Image has low contrast."
        )

    if sharpness < 100:

        warnings.append(
            "Image may be blurry."
        )

    if min(width, height) < 300:

        warnings.append(
            "Image resolution is low."
        )

    return {

        "width": width,

        "height": height,

        "brightness": round(brightness, 2),

        "contrast": round(contrast, 2),

        "sharpness": round(sharpness, 2),

        "warnings": warnings

    }


# ==========================================
# 6. Reduce image noise
# ==========================================

def reduce_noise(grayscale_image):

    denoised_image = cv2.fastNlMeansDenoising(

        grayscale_image,

        None,

        10,

        7,

        21

    )

    return denoised_image


# ==========================================
# 7. Enhance local contrast
# ==========================================

def enhance_contrast(grayscale_image):

    clahe = cv2.createCLAHE(

        clipLimit=2.0,

        tileGridSize=(8, 8)

    )

    enhanced_image = clahe.apply(
        grayscale_image
    )

    return enhanced_image


# ==========================================
# 8. Improve text sharpness
# ==========================================

def sharpen_image(grayscale_image):

    blurred_image = cv2.GaussianBlur(

        grayscale_image,

        (0, 0),

        1.0

    )

    sharpened_image = cv2.addWeighted(

        grayscale_image,

        1.5,

        blurred_image,

        -0.5,

        0

    )

    return sharpened_image


# ==========================================
# 9. Adaptive thresholding
# ==========================================

def create_binary_image(grayscale_image):

    smallest_side = min(
        grayscale_image.shape
    )

    if smallest_side < 3:

        raise ValueError(
            "Receipt dimensions are too small."
        )

    block_size = min(31, smallest_side)

    if block_size % 2 == 0:

        block_size = block_size - 1

    binary_image = cv2.adaptiveThreshold(

        grayscale_image,

        255,

        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,

        cv2.THRESH_BINARY,

        block_size,

        11

    )

    return binary_image


# ==========================================
# 10. Complete preprocessing pipeline
# ==========================================

def preprocess_receipt(file_path):

    original_image = load_receipt_image(
        file_path
    )

    original_grayscale = convert_to_grayscale(
        original_image
    )

    # Assess quality before enhancement

    quality = assess_image_quality(
        original_grayscale
    )

    resized_image = resize_receipt(
        original_image
    )

    grayscale_image = convert_to_grayscale(
        resized_image
    )

    denoised_image = reduce_noise(
        grayscale_image
    )

    enhanced_image = enhance_contrast(
        denoised_image
    )

    sharpened_image = sharpen_image(
        enhanced_image
    )

    binary_image = create_binary_image(
        enhanced_image
    )

    return {

        "quality": quality,

        "images": {

            "original": np.array(original_image),

            "grayscale": grayscale_image,

            "enhanced": enhanced_image,

            "sharpened": sharpened_image,

            "binary": binary_image

        }

    }
