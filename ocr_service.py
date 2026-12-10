# EXPENDUR - ocr_service.py
# Reads receipt text and extracts candidate financial fields.

"""EXPENDUR Indian-first receipt OCR. All extracted fields are candidates."""
import re
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from threading import Lock

MAX_SIDE = 2600
MAX_PAGES = 5
MAX_TEXT = 30000
_lock = Lock()
_reader = None
_reader_profile = None
PROFILES = {'latin': ['en', 'de'], 'indian': ['en', 'hi', 'mr']}

# 1. Load one compatible reader at a time; no network downloads.
def get_reader(profile='latin'):
    import easyocr
    global _reader, _reader_profile
    if profile not in PROFILES:
        raise ValueError('Unknown OCR language profile.')
    if _reader_profile != profile or _reader is None:
        _reader = None
        _reader = easyocr.Reader(PROFILES[profile], gpu=False, download_enabled=False)
        _reader_profile = profile
    return _reader

# 2. Preserve detail and improve local contrast.
def prepare_image(image):
    import cv2
    import numpy as np
    from PIL import Image, ImageOps
    image = ImageOps.exif_transpose(image).convert('RGB')
    scale = min(2, MAX_SIDE / max(image.size))
    image = image.resize(tuple(max(1, round(n * scale)) for n in image.size), Image.Resampling.LANCZOS)
    gray = cv2.cvtColor(np.asarray(image), cv2.COLOR_RGB2GRAY)
    return cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(gray)

# 3. Bounded image/PDF loading.
def receipt_pages(path):
    from PIL import Image
    if path.suffix.lower() == '.pdf':
        import pypdfium2 as pdfium
        document = pdfium.PdfDocument(str(path))
        try:
            if not 1 <= len(document) <= MAX_PAGES:
                raise ValueError('OCR supports PDFs of one to five pages.')
            for index in range(len(document)):
                page = document[index]
                try:
                    bitmap = page.render(scale=min(3, MAX_SIDE / max(page.get_size())))
                    try:
                        yield prepare_image(bitmap.to_pil())
                    finally:
                        bitmap.close()
                finally:
                    page.close()
        finally:
            document.close()
    elif path.suffix.lower() in {'.jpg', '.jpeg', '.png'}:
        with Image.open(path) as image:
            if image.width * image.height > 25_000_000:
                raise ValueError('Image too large.')
            yield prepare_image(image)
    else:
        raise ValueError('Unsupported receipt format.')

# 4. Reconstruct horizontal rows from bounding boxes.
def reconstruct_rows(detections):
    boxes = []
    for points, text, confidence in detections:
        if not text.strip():
            continue
        xs, ys = zip(*points)
        boxes.append((min(xs), (min(ys)+max(ys))/2, max(1, max(ys)-min(ys)), text.strip(), float(confidence)))
    rows = []
    def vertical_position(box):
        return box[1]

    for box in sorted(boxes, key=vertical_position):
        if rows and abs(box[1] - rows[-1][0][1]) <= 0.55 * min(box[2], rows[-1][0][2]):
            rows[-1].append(box)
        else:
            rows.append([box])
    def horizontal_position(box):
        return box[0]

    text_rows = []
    for row in rows:
        words = []
        for box in sorted(row, key=horizontal_position):
            words.append(box[3])
        text_rows.append(' '.join(words))
    return text_rows

# 5. Currency and money parsing. Ambiguous currencies remain unknown.
def find_currency(lines):
    text = '\n'.join(lines)
    found = set()
    for code, pattern in {'INR': r'₹|\bINR\b|\bRs\.?\s*\d', 'CHF': r'\bCHF\b', 'USD': r'\bUSD\b|US\$', 'EUR': r'€|\bEUR\b', 'GBP': r'£|\bGBP\b'}.items():
        if re.search(pattern, text, re.I):
            found.add(code)
    # Prefer currency explicitly on a payable total row.
    for line in lines:
        if re.search(r'\b(?:grand total|net payable|total)\b', line, re.I) and not re.search(r'subtotal|tax|gst', line, re.I):
            codes = re.findall(r'\b(?:INR|CHF|USD|EUR|GBP)\b', line, re.I)
            if len(set(c.upper() for c in codes)) == 1:
                return codes[0].upper()
    return next(iter(found)) if len(found) == 1 else None

MONEY = re.compile(r'(?<![\w.,/-])\d+(?:[,.]\d+)*(?![\w.,/%-])')
def amount_from_line(line):
    for token in reversed(MONEY.findall(line)):
        if ',' in token and '.' in token:
            token = token.replace(',', '') if token.rfind('.') > token.rfind(',') else token.replace('.', '').replace(',', '.')
        elif ',' in token:
            token = token.replace(',', '.') if len(token.split(',')[-1]) == 2 and token.count(',') == 1 else token.replace(',', '')
        try:
            value = Decimal(token)
            if 0 <= value <= 100000000 and value == value.quantize(Decimal('.01')):
                return int(value * 100)
        except InvalidOperation:
            continue
    return None

# 6. Ranked labels and nearby values.
def find_amount(lines, labels, excluded=r'$^'):
    for label in labels:
        for index, line in enumerate(lines):
            if re.search(excluded, line, re.I):
                continue
            match = re.search(label, line, re.I)
            if not match:
                continue
            tail = line[match.end():]
            value = amount_from_line(tail)
            if value is not None:
                return value
            if index + 1 < len(lines):
                following = lines[index+1]
                if re.fullmatch(r'[\s₹$€£\d.,:]+|(?:INR|CHF|USD|EUR|Rs\.?)\s*[\d.,]+', following, re.I):
                    value = amount_from_line(following)
                    if value is not None:
                        return value
    return None

# 7. Date and reference extraction.
def find_date(lines):
    ordered = sorted(lines, key=lambda s: not bool(re.search(r'\b(?:invoice date|bill date|date)\b', s, re.I)))
    for line in ordered:
        for token in re.findall(r'\b(?:\d{4}[-/.]\d{1,2}[-/.]\d{1,2}|\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4})\b', line):
            token = re.sub(r'[/.]', '-', token)
            for fmt in ('%Y-%m-%d', '%d-%m-%Y', '%m-%d-%Y', '%d-%m-%y', '%m-%d-%y'):
                try:
                    return datetime.strptime(token, fmt).date().isoformat()
                except ValueError:
                    pass
    return None

def find_invoice(lines):
    for line in lines:
        match = re.search(r'\b(?:(?:invoice|bill|receipt|cash memo|order|voucher)\s*(?:no\.?|number|#)|rech\.?\s*nr\.?|ticket)\s*[:#-]?\s*([A-Z0-9][A-Z0-9/-]{0,39})', line, re.I)
        if match:
            return match.group(1)
    return None

# 8. Merchant and document classification candidates.
def find_merchant(lines):
    for index, line in enumerate(lines[:8]):
        if re.search(r'invoice|receipt|\bgst|\bdate\b|\bbill\b|\bphone\b|\btotal\b|revised|^\W+$', line, re.I):
            continue
        if sum(c.isalpha() for c in line) >= 3 and len(line) <= 120:
            name = re.sub(r'^welcome to\s+', '', line, flags=re.I)
            if re.fullmatch(r'(?:berg)?hotel|restaurant|cafe', name, re.I) and index+1 < len(lines):
                name += ' ' + lines[index+1]
            return name[:120]
    return None

def classify(lines):
    text = ' '.join(lines)
    for kind, pattern in [('Fuel', r'\b(?:petrol|diesel|gallons|unleaded|fuel)\b'), ('Hotel', r'\b(?:check.in|room tariff|accommodation)\b'), ('Travel', r'\b(?:pnr|boarding pass|ride fare|toll plaza)\b'), ('Food', r'\b(?:restaurant|cafe|dine.in|table no)\b'), ('GST invoice', r'\b(?:gstin|hsn|sac)\b')]:
        if re.search(pattern, text, re.I):
            return kind
    return 'Unknown'

# 9. Structured fields. Never infer a missing tax as zero.
def extract_fields(lines):
    total = find_amount(lines, [r'\bgrand\s+total\b', r'\b(?:net\s+(?:amount|payable)|amount\s+due|total\s+payable|bill\s+amount)\b', r'\btotal\s+amount\b', r'\btotal\b', r'^\s*amount\b'], r'sub\s*total|tax|gst|discount|savings|quantity|\bitems\b')
    tax = find_amount(lines, [r'\btotal\s+(?:tax|gst)\b', r'^\s*tax(?:\s+amount)?\b', r'\bmwst\b', r'\bvat\b'], r'\b(?:nr|number|registration)\b')
    components = {name: find_amount(lines, [rf'\b{name}\b'], r'\bgstin\b') for name in ('CGST','SGST','IGST')}
    if tax is None and components['CGST'] is not None and components['SGST'] is not None and components['IGST'] is None:
        tax = components['CGST'] + components['SGST']
    if tax is None and components['IGST'] is not None and components['CGST'] is None and components['SGST'] is None:
        tax = components['IGST']
    gstins = re.findall(r'\b\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]\b', ' '.join(lines).upper())
    return {'merchant': find_merchant(lines), 'amount_minor': total, 'date': find_date(lines), 'invoice_number': find_invoice(lines), 'tax_amount_minor': tax, 'currency': find_currency(lines), 'document_type': classify(lines), 'gstin_candidates': list(dict.fromkeys(gstins)), 'gst_components_minor': components}

# 10. Public interface: retains existing result keys.
def process_receipt(file_path, profile='latin'):
    path = Path(file_path)
    if not path.is_file():
        raise FileNotFoundError('Receipt file unavailable.')
    lines, scores = [], []
    pages = 0
    with _lock:
        reader = get_reader(profile)
        for image in receipt_pages(path):
            pages += 1
            detections = reader.readtext(image, detail=1, paragraph=False)
            lines.extend(reconstruct_rows(detections))
            scores.extend(float(conf) for _, text, conf in detections if text.strip())
    if not lines or not scores:
        raise ValueError('No readable text detected.')
    return {'ocr_text': '\n'.join(lines)[:MAX_TEXT], 'recognition_confidence': round(sum(scores)/len(scores), 4), 'pages_processed': pages, 'extracted_fields': extract_fields(lines), 'requires_review': True, 'engine_version': '2.0', 'language_profile': profile}

# 11. Standalone tests do not write to Firestore.
if __name__ == '__main__':
    import argparse
    import json
    parser = argparse.ArgumentParser()
    parser.add_argument('receipt')
    parser.add_argument('--profile', choices=PROFILES, default='latin')
    args = parser.parse_args()
    print(json.dumps(process_receipt(args.receipt, args.profile), indent=2, ensure_ascii=False))
