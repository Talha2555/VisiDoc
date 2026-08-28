import os
import uuid
import logging
import tempfile
import cv2
import ffmpeg
import time
from typing import List, Tuple
from langchain_core.documents import Document as LangchainDocument
from backend.pipelines.audio_pipeline import process_audio, format_timestamp
from backend.pipelines.image_classifier import classify_image
from backend.pipelines.ocr_branch import process_image_with_ocr
from backend.pipelines.vision_branch import process_image_with_vision
from backend.core.storage import get_storage

logger = logging.getLogger(__name__)

def process_video(file_path: str, document_id: str) -> Tuple[List[LangchainDocument], List[str]]:
    """Process video file: extract audio for transcription, and frames for vision processing.
    Returns: (list of chunks, list of error messages)
    """
    chunks = []
    errors = []
    
    # 1. Audio Extraction & Processing
    audio_path = ""
    try:
        logger.info(f"Extracting audio from {file_path}")
        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as temp_audio:
            audio_path = temp_audio.name
            
        (
            ffmpeg
            .input(file_path)
            .output(audio_path, acodec='libmp3lame', q=4, vn=None)
            .overwrite_output()
            .run(capture_stdout=True, capture_stderr=True)
        )
        
        logger.info(f"Processing audio track for {file_path}")
        audio_chunks = process_audio(audio_path, document_id)
        chunks.extend(audio_chunks)
        
    except ffmpeg.Error as e:
        err_msg = f"FFmpeg audio extraction failed: {e.stderr.decode() if e.stderr else str(e)}"
        logger.error(err_msg)
        errors.append(err_msg)
    except Exception as e:
        err_msg = f"Audio processing failed for video {file_path}: {str(e)}"
        logger.error(err_msg)
        errors.append(err_msg)
    finally:
        if audio_path and os.path.exists(audio_path):
            os.remove(audio_path)
            
    # 2. Keyframe Extraction & Processing
    try:
        logger.info(f"Extracting keyframes from {file_path}")
        cap = cv2.VideoCapture(file_path)
        if not cap.isOpened():
            raise ValueError(f"OpenCV could not open {file_path}")
            
        fps = cap.get(cv2.CAP_PROP_FPS)
        if fps <= 0:
            fps = 30.0 # fallback
            
        frame_interval = int(fps * 15) # 1 frame every 15 seconds
        max_vision_frames = 10
        processed_vision_frames = 0
        
        frame_count = 0
        success, frame = cap.read()
        
        while success:
            if frame_count % frame_interval == 0:
                timestamp_sec = frame_count / fps
                
                # Convert frame to bytes (PNG)
                ret, buffer = cv2.imencode('.png', frame)
                if ret:
                    image_bytes = buffer.tobytes()
                    classification = classify_image(image_bytes)
                    
                    if classification == "text":
                        try:
                            text = process_image_with_ocr(image_bytes)
                            if text:
                                chunks.append(LangchainDocument(
                                    page_content=text,
                                    metadata={
                                        "document_id": document_id,
                                        "type": "video_frame",
                                        "timestamp_sec": timestamp_sec,
                                        "formatted_timestamp": format_timestamp(timestamp_sec)
                                    }
                                ))
                        except Exception as ocr_err:
                            err_msg = f"Keyframe at {format_timestamp(timestamp_sec)} OCR failed: {ocr_err}"
                            logger.warning(err_msg)
                            errors.append(err_msg)
                    else:
                        if processed_vision_frames >= max_vision_frames:
                            logger.warning(f"Reached max vision frames ({max_vision_frames}) for video {file_path}. Skipping remaining keyframes.")
                            break
                            
                        # Sleep to respect 15 RPM limit (1 req / 4s)
                        time.sleep(4)
                        
                        try:
                            summary = process_image_with_vision(image_bytes)
                            if summary:
                                processed_vision_frames += 1
                                image_id = str(uuid.uuid4())
                                get_storage().save_docstore_image(image_id, "png", image_bytes)
                                    
                                chunks.append(LangchainDocument(
                                    page_content=summary,
                                    metadata={
                                        "document_id": document_id,
                                        "type": "video_frame",
                                        "image_id": image_id,
                                        "ext": "png",
                                        "timestamp_sec": timestamp_sec,
                                        "formatted_timestamp": format_timestamp(timestamp_sec)
                                    }
                                ))
                        except Exception as vis_err:
                            err_msg = f"Keyframe at {format_timestamp(timestamp_sec)} vision failed: {vis_err}"
                            logger.warning(err_msg)
                            errors.append(err_msg)
                            
            success, frame = cap.read()
            frame_count += 1
            
        cap.release()
        
    except Exception as e:
        err_msg = f"Video keyframe extraction failed for {file_path}: {str(e)}"
        logger.error(err_msg)
        errors.append(err_msg)
        
    return chunks, errors
