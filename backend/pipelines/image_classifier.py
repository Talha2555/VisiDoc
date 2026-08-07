import io
import logging
from PIL import Image
import pytesseract

logger = logging.getLogger(__name__)

def classify_image(image_bytes: bytes) -> str:
    """
    Classifies an image as 'text' (OCR branch) or 'figure' (Vision branch).
    Uses a lightweight heuristic: text density via Pytesseract.
    """
    try:
        img = Image.open(io.BytesIO(image_bytes))
        
        # Extract text via OCR
        text = pytesseract.image_to_string(img).strip()
        text_len = len(text)
        
        width, height = img.size
        area = width * height
        density = text_len / area if area > 0 else 0
        
        # Heuristic: 
        # If the extracted text has fewer than 150 characters, it's likely a figure 
        # or chart with sparse labels. If it's very dense, it's a scanned text block.
        # For this prototype, we route to Gemini Vision if text is sparse.
        if text_len < 150:
            logger.info(f"Classified as figure. Text length: {text_len}, Density: {density:.6f}")
            return "figure"
        else:
            logger.info(f"Classified as text. Text length: {text_len}, Density: {density:.6f}")
            return "text"
            
    except Exception as e:
        logger.error(f"Image classification failed: {e}")
        # Default to figure if classification fails
        return "figure"
