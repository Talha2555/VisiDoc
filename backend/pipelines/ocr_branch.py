import io
import logging
from PIL import Image
import pytesseract

logger = logging.getLogger(__name__)

class OCRProcessingError(Exception):
    """Raised when OCR processing fails."""
    pass

def process_image_with_ocr(image_bytes: bytes) -> str:
    """
    Extracts text from an image using Pytesseract.
    """
    try:
        img = Image.open(io.BytesIO(image_bytes))
        text = pytesseract.image_to_string(img).strip()
        return text
    except Exception as e:
        logger.error(f"OCR processing failed: {e}")
        raise OCRProcessingError(str(e)) from e
