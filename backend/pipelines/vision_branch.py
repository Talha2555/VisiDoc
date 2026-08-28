import base64
import logging
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.messages import HumanMessage
from backend.core.config import settings
from tenacity import retry, wait_exponential, stop_after_attempt

logger = logging.getLogger(__name__)

@retry(
    wait=wait_exponential(multiplier=5, min=15, max=60), 
    stop=stop_after_attempt(5)
)
def _invoke_vision(llm, message):
    return llm.invoke([message])

class VisionProcessingError(Exception):
    """Raised when Gemini Vision processing fails."""
    pass

def process_image_with_vision(image_bytes: bytes, mime_type: str = "image/png") -> str:
    """
    Extracts a semantic summary from a complex figure using Gemini Vision.
    """
    try:
        b64_image = base64.b64encode(image_bytes).decode("utf-8")
        
        message = HumanMessage(
            content=[
                {"type": "text", "text": "Provide a detailed semantic summary of this figure or diagram. Describe its components, labels, and overall meaning."},
                {"type": "image_url", "image_url": {"url": f"data:{mime_type};base64,{b64_image}"}}
            ]
        )
        
        # Using gemini-3.1-flash-lite as the pinned multimodal model
        llm = ChatGoogleGenerativeAI(
            model="gemini-3.1-flash-lite",
            google_api_key=settings.GEMINI_API_KEY
        )
        
        response = _invoke_vision(llm, message)
        content = response.content
        if isinstance(content, list):
            text_parts = []
            for part in content:
                if isinstance(part, str):
                    text_parts.append(part)
                elif isinstance(part, dict) and "text" in part:
                    text_parts.append(part["text"])
            return " ".join(text_parts)
        return str(content)
    except Exception as e:
        logger.error(f"Vision processing failed: {e}")
        raise VisionProcessingError(str(e)) from e
