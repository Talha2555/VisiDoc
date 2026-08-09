import os
import logging
from typing import List
from groq import Groq
from langchain_core.documents import Document as LangchainDocument
from backend.core.config import settings

logger = logging.getLogger(__name__)

def format_timestamp(seconds: float) -> str:
    """Format seconds into HH:MM:SS or MM:SS."""
    seconds = int(seconds)
    m, s = divmod(seconds, 60)
    h, m = divmod(m, 60)
    if h > 0:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"

def process_audio(file_path: str, document_id: str) -> List[LangchainDocument]:
    """Transcribe audio using Groq Whisper API and return Langchain chunks."""
    try:
        import httpx
        client = Groq(api_key=settings.GROQ_API_KEY, http_client=httpx.Client())
        
        with open(file_path, "rb") as f:
            transcription = client.audio.transcriptions.create(
                file=(os.path.basename(file_path), f.read()),
                model="whisper-large-v3-turbo",
                response_format="verbose_json",
                timestamp_granularities=["segment"]
            )
        
        chunks = []
        
        if getattr(transcription, "segments", None):
            for segment in transcription.segments:
                # segment is an object/dict with start, end, text
                # When using Groq python SDK, it returns a TranscriptionVerbose object
                start_sec = segment.get("start", 0.0) if isinstance(segment, dict) else getattr(segment, "start", 0.0)
                end_sec = segment.get("end", 0.0) if isinstance(segment, dict) else getattr(segment, "end", 0.0)
                text = segment.get("text", "") if isinstance(segment, dict) else getattr(segment, "text", "")
                text = text.strip()
                
                if text:
                    formatted_timestamp = f"{format_timestamp(start_sec)} - {format_timestamp(end_sec)}"
                    chunks.append(LangchainDocument(
                        page_content=text,
                        metadata={
                            "document_id": document_id,
                            "type": "audio",
                            "start_sec": start_sec,
                            "end_sec": end_sec,
                            "formatted_timestamp": formatted_timestamp
                        }
                    ))
        elif getattr(transcription, "text", None):
            # Fallback if no segments are returned
            text = transcription.text.strip()
            if text:
                chunks.append(LangchainDocument(
                    page_content=text,
                    metadata={
                        "document_id": document_id,
                        "type": "audio",
                        "start_sec": 0.0,
                        "end_sec": 0.0,
                        "formatted_timestamp": "00:00 - 00:00"
                    }
                ))
                
        return chunks
        
    except Exception as e:
        logger.error(f"Audio transcription failed for {file_path}: {e}")
        raise
