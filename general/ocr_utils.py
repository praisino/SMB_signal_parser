import pytesseract
from PIL import Image, ImageEnhance, ImageFilter
import os
import tempfile

# Set tesseract_cmd to the bundled portable binary
TESSERACT_PATH = os.path.join(
    os.getcwd(), 'tesseract-portable', 'tesseract.exe'
)
pytesseract.pytesseract.tesseract_cmd = TESSERACT_PATH

# Custom Tesseract config string for OCR
CUSTOM_TESSERACT_CONFIG = r'--oem 3 --psm 6 -c tessedit_char_whitelist=0123456789.-@'


def preprocess_for_ocr(img, upscale=2, contrast_factor=2.0, thresh=140):
    # 1) Load image

    # 2) Upscale to help Tesseract
    w, h = img.size
    img = img.resize((w * upscale, h * upscale), Image.LANCZOS)

    # 3) Convert to grayscale
    gray = img.convert('L')

    # 4) Boost contrast
    enhancer = ImageEnhance.Contrast(gray)
    gray = enhancer.enhance(contrast_factor)

    # 5) Binarize via fixed threshold (positional mode arg, no mode=)
    bw = gray.point(lambda x: 0 if x < thresh else 255, '1')

    # 6) Denoise & sharpen
    bw = bw.filter(ImageFilter.MedianFilter(size=3))
    # Convert to 'L' mode before sharpening to avoid ValueError
    bw = bw.convert('L')
    bw = bw.filter(ImageFilter.UnsharpMask(radius=2, percent=150, threshold=3))

    return bw


def extract_text_from_image(file_storage):
    """Extract text from an uploaded image file (Flask FileStorage)."""
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix='.png')
    try:
        file_storage.save(tmp.name)
        image = Image.open(tmp.name)
        proc_img = preprocess_for_ocr(image)
        text = pytesseract.image_to_string(proc_img, lang='eng', config=CUSTOM_TESSERACT_CONFIG)
        return text
    finally:
        tmp.close()
        os.remove(tmp.name)