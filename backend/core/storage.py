import os
import uuid
import logging
import tempfile
from abc import ABC, abstractmethod
from contextlib import contextmanager
from typing import Optional, List, Generator
from backend.core.config import settings

logger = logging.getLogger(__name__)

# Base local directories
UPLOAD_DIR = "data/uploads"
DOCSTORE_DIR = "data/docstore"


class StorageError(Exception):
    """Base exception for storage errors."""
    pass


class StorageConnectionError(StorageError):
    """Raised when the storage service is unreachable or credentials are misconfigured."""
    pass


class StorageFileNotFoundError(StorageError):
    """Raised when a requested file or object is not found."""
    pass


class BaseStorage(ABC):
    """Abstract interface for file and media object storage."""

    @abstractmethod
    def save_upload(self, document_id: str, ext: str, content: bytes) -> str:
        """Save a raw uploaded document. Returns the key or relative path."""
        pass

    @abstractmethod
    def get_upload_bytes(self, document_id: str, ext: str = ".pdf") -> Optional[bytes]:
        """Fetch raw document bytes."""
        pass

    @abstractmethod
    def upload_exists(self, document_id: str, ext: str = ".pdf") -> bool:
        """Check if an uploaded document exists."""
        pass

    @abstractmethod
    def delete_upload(self, document_id: str, ext_list: Optional[List[str]] = None) -> None:
        """Delete raw document files."""
        pass

    @abstractmethod
    def save_docstore_image(self, image_id: str, ext: str, image_bytes: bytes) -> str:
        """Save an extracted docstore image/keyframe. Returns the key or relative path."""
        pass

    @abstractmethod
    def get_docstore_image_bytes(self, image_id: str, ext: str = "png") -> Optional[bytes]:
        """Fetch docstore image bytes."""
        pass

    @abstractmethod
    def docstore_image_exists(self, image_id: str, ext: str = "png") -> bool:
        """Check if a docstore image exists."""
        pass

    @abstractmethod
    def delete_docstore_image(self, image_id: str, ext: str = "png") -> None:
        """Delete a docstore image."""
        pass

    @abstractmethod
    @contextmanager
    def get_local_filepath(self, document_id: str, ext: str) -> Generator[str, None, None]:
        """
        Yield a valid local filesystem path for libraries requiring POSIX paths (e.g. PyMuPDF, FFmpeg, Whisper).
        Guarantees unique temp filenames and cleanup in a finally block.
        """
        pass


class LocalStorage(BaseStorage):
    """Local filesystem storage implementation for development."""

    def __init__(self):
        os.makedirs(UPLOAD_DIR, exist_ok=True)
        os.makedirs(DOCSTORE_DIR, exist_ok=True)

    def _normalize_ext(self, ext: str) -> str:
        if not ext.startswith("."):
            return f".{ext}"
        return ext

    def save_upload(self, document_id: str, ext: str, content: bytes) -> str:
        ext = self._normalize_ext(ext)
        path = os.path.join(UPLOAD_DIR, f"{document_id}{ext}")
        with open(path, "wb") as f:
            f.write(content)
        return path

    def get_upload_bytes(self, document_id: str, ext: str = ".pdf") -> Optional[bytes]:
        ext = self._normalize_ext(ext)
        path = os.path.join(UPLOAD_DIR, f"{document_id}{ext}")
        if not os.path.exists(path):
            return None
        with open(path, "rb") as f:
            return f.read()

    def upload_exists(self, document_id: str, ext: str = ".pdf") -> bool:
        ext = self._normalize_ext(ext)
        path = os.path.join(UPLOAD_DIR, f"{document_id}{ext}")
        return os.path.exists(path)

    def delete_upload(self, document_id: str, ext_list: Optional[List[str]] = None) -> None:
        extensions = ext_list or [".pdf", ".mp3", ".wav", ".mp4"]
        for ext in extensions:
            ext = self._normalize_ext(ext)
            path = os.path.join(UPLOAD_DIR, f"{document_id}{ext}")
            if os.path.exists(path):
                try:
                    os.remove(path)
                except Exception as e:
                    logger.warning(f"LocalStorage: Failed to remove {path}: {e}")

    def save_docstore_image(self, image_id: str, ext: str, image_bytes: bytes) -> str:
        clean_ext = ext.lstrip(".")
        path = os.path.join(DOCSTORE_DIR, f"{image_id}.{clean_ext}")
        with open(path, "wb") as f:
            f.write(image_bytes)
        return path

    def get_docstore_image_bytes(self, image_id: str, ext: str = "png") -> Optional[bytes]:
        clean_ext = ext.lstrip(".")
        path = os.path.join(DOCSTORE_DIR, f"{image_id}.{clean_ext}")
        if not os.path.exists(path):
            return None
        with open(path, "rb") as f:
            return f.read()

    def docstore_image_exists(self, image_id: str, ext: str = "png") -> bool:
        clean_ext = ext.lstrip(".")
        path = os.path.join(DOCSTORE_DIR, f"{image_id}.{clean_ext}")
        return os.path.exists(path)

    def delete_docstore_image(self, image_id: str, ext: str = "png") -> None:
        clean_ext = ext.lstrip(".")
        path = os.path.join(DOCSTORE_DIR, f"{image_id}.{clean_ext}")
        if os.path.exists(path):
            try:
                os.remove(path)
            except Exception as e:
                logger.warning(f"LocalStorage: Failed to remove docstore image {path}: {e}")

    @contextmanager
    def get_local_filepath(self, document_id: str, ext: str) -> Generator[str, None, None]:
        ext = self._normalize_ext(ext)
        path = os.path.join(UPLOAD_DIR, f"{document_id}{ext}")
        if not os.path.exists(path):
            raise StorageFileNotFoundError(f"Local file not found: {path}")
        yield path


class R2Storage(BaseStorage):
    """Cloudflare R2 (S3-compatible) object storage implementation for production."""

    def __init__(self):
        try:
            import boto3
            from botocore.config import Config
        except ImportError:
            raise StorageConnectionError(
                "boto3 package is required for R2Storage. Please install boto3."
            )

        if not settings.R2_ACCOUNT_ID and not settings.R2_ENDPOINT_URL:
            raise StorageConnectionError("R2_ACCOUNT_ID or R2_ENDPOINT_URL must be configured.")
        if not settings.R2_ACCESS_KEY_ID or not settings.R2_SECRET_ACCESS_KEY:
            raise StorageConnectionError("R2_ACCESS_KEY_ID and R2_SECRET_ACCESS_KEY must be configured.")
        if not settings.R2_BUCKET_NAME:
            raise StorageConnectionError("R2_BUCKET_NAME must be configured.")

        endpoint_url = settings.R2_ENDPOINT_URL or f"https://{settings.R2_ACCOUNT_ID}.r2.cloudflarestorage.com"
        self.bucket_name = settings.R2_BUCKET_NAME

        try:
            self.s3_client = boto3.client(
                "s3",
                endpoint_url=endpoint_url,
                aws_access_key_id=settings.R2_ACCESS_KEY_ID,
                aws_secret_access_key=settings.R2_SECRET_ACCESS_KEY,
                region_name="auto",
                config=Config(
                    signature_version="s3v4",
                    retries={"max_attempts": 3, "mode": "standard"},
                    connect_timeout=10,
                    read_timeout=30,
                ),
            )
            logger.info(f"Initialized R2Storage connected to bucket '{self.bucket_name}' at {endpoint_url}")
        except Exception as e:
            raise StorageConnectionError(f"Failed to initialize S3/R2 client: {e}")

    def _normalize_ext(self, ext: str) -> str:
        if not ext.startswith("."):
            return f".{ext}"
        return ext

    def _upload_key(self, document_id: str, ext: str) -> str:
        ext = self._normalize_ext(ext)
        return f"uploads/{document_id}{ext}"

    def _docstore_key(self, image_id: str, ext: str) -> str:
        clean_ext = ext.lstrip(".")
        return f"docstore/{image_id}.{clean_ext}"

    def save_upload(self, document_id: str, ext: str, content: bytes) -> str:
        key = self._upload_key(document_id, ext)
        ext_lower = ext.lower().lstrip(".")
        content_type = "application/pdf" if ext_lower == "pdf" else "video/mp4" if ext_lower == "mp4" else "audio/mpeg" if ext_lower == "mp3" else "application/octet-stream"
        try:
            self.s3_client.put_object(
                Bucket=self.bucket_name,
                Key=key,
                Body=content,
                ContentType=content_type,
            )
            logger.info(f"R2Storage: Successfully uploaded {key} ({len(content)} bytes)")
            return key
        except Exception as e:
            logger.error(f"R2Storage: Failed to upload {key}: {e}")
            raise StorageConnectionError(f"Object storage upload failed for {key}: {e}")

    def get_upload_bytes(self, document_id: str, ext: str = ".pdf") -> Optional[bytes]:
        key = self._upload_key(document_id, ext)
        try:
            resp = self.s3_client.get_object(Bucket=self.bucket_name, Key=key)
            return resp["Body"].read()
        except self.s3_client.exceptions.NoSuchKey:
            logger.warning(f"R2Storage: Object not found: {key}")
            return None
        except Exception as e:
            err_str = str(e).lower()
            if "404" in err_str or "nosuchkey" in err_str:
                return None
            logger.error(f"R2Storage: Error fetching {key}: {e}")
            raise StorageConnectionError(f"Object storage retrieval failed for {key}: {e}")

    def upload_exists(self, document_id: str, ext: str = ".pdf") -> bool:
        key = self._upload_key(document_id, ext)
        try:
            self.s3_client.head_object(Bucket=self.bucket_name, Key=key)
            return True
        except Exception:
            return False

    def delete_upload(self, document_id: str, ext_list: Optional[List[str]] = None) -> None:
        extensions = ext_list or [".pdf", ".mp3", ".wav", ".mp4"]
        for ext in extensions:
            key = self._upload_key(document_id, ext)
            try:
                self.s3_client.delete_object(Bucket=self.bucket_name, Key=key)
                logger.info(f"R2Storage: Deleted object {key}")
            except Exception as e:
                logger.warning(f"R2Storage: Failed to delete {key}: {e}")

    def save_docstore_image(self, image_id: str, ext: str, image_bytes: bytes) -> str:
        key = self._docstore_key(image_id, ext)
        clean_ext = ext.lstrip(".").lower()
        content_type = f"image/{clean_ext}" if clean_ext != "jpg" else "image/jpeg"
        try:
            self.s3_client.put_object(
                Bucket=self.bucket_name,
                Key=key,
                Body=image_bytes,
                ContentType=content_type,
            )
            return key
        except Exception as e:
            logger.error(f"R2Storage: Failed to upload docstore image {key}: {e}")
            raise StorageConnectionError(f"Docstore image upload failed for {key}: {e}")

    def get_docstore_image_bytes(self, image_id: str, ext: str = "png") -> Optional[bytes]:
        key = self._docstore_key(image_id, ext)
        try:
            resp = self.s3_client.get_object(Bucket=self.bucket_name, Key=key)
            return resp["Body"].read()
        except Exception as e:
            err_str = str(e).lower()
            if "404" in err_str or "nosuchkey" in err_str:
                return None
            logger.warning(f"R2Storage: Error fetching docstore image {key}: {e}")
            return None

    def docstore_image_exists(self, image_id: str, ext: str = "png") -> bool:
        key = self._docstore_key(image_id, ext)
        try:
            self.s3_client.head_object(Bucket=self.bucket_name, Key=key)
            return True
        except Exception:
            return False

    def delete_docstore_image(self, image_id: str, ext: str = "png") -> None:
        key = self._docstore_key(image_id, ext)
        try:
            self.s3_client.delete_object(Bucket=self.bucket_name, Key=key)
        except Exception as e:
            logger.warning(f"R2Storage: Failed to delete docstore image {key}: {e}")

    @contextmanager
    def get_local_filepath(self, document_id: str, ext: str) -> Generator[str, None, None]:
        """
        Downloads the file from R2 to a uniquely-named temporary local file,
        yields the path, and guarantees cleanup in a finally block.
        """
        ext = self._normalize_ext(ext)
        content = self.get_upload_bytes(document_id, ext)
        if content is None:
            raise StorageFileNotFoundError(f"R2Storage: Document {document_id}{ext} not found in bucket.")

        # Create collision-safe temporary file
        unique_suffix = uuid.uuid4().hex[:8]
        temp_filename = f"visidoc_{document_id}_{unique_suffix}{ext}"
        temp_path = os.path.join(tempfile.gettempdir(), temp_filename)

        with open(temp_path, "wb") as f:
            f.write(content)

        try:
            yield temp_path
        finally:
            if os.path.exists(temp_path):
                try:
                    os.remove(temp_path)
                    logger.debug(f"Cleaned up temporary processing file {temp_path}")
                except Exception as e:
                    logger.warning(f"Failed to clean up temporary file {temp_path}: {e}")


# Singleton instance
_storage_instance: Optional[BaseStorage] = None

def get_storage() -> BaseStorage:
    """Returns the configured storage manager (LocalStorage or R2Storage)."""
    global _storage_instance
    if _storage_instance is None:
        backend = (settings.STORAGE_BACKEND or "local").lower().strip()
        if backend == "r2":
            logger.info("Initializing Cloudflare R2 object storage backend...")
            _storage_instance = R2Storage()
        else:
            logger.info("Initializing Local filesystem storage backend...")
            _storage_instance = LocalStorage()
    return _storage_instance
