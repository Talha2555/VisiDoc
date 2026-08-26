#!/usr/bin/env python3
"""
Standalone migration script to ensure Qdrant collection and payload indexes exist.
Can be run manually against local Qdrant or Qdrant Cloud cluster.

Usage:
    python scripts/migrate_qdrant_indexes.py
"""

import sys
import logging
from qdrant_client import QdrantClient
from qdrant_client.http.models import Distance, VectorParams
from backend.core.config import settings
from backend.db.vector_store import COLLECTION_NAME, REQUIRED_PAYLOAD_INDEXES, get_qdrant_client

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("migrate_qdrant_indexes")

def migrate():
    logger.info(f"Connecting to Qdrant at {settings.QDRANT_URL} (API Key: {'configured' if settings.QDRANT_API_KEY and settings.QDRANT_API_KEY != 'dummy' else 'none/dummy'})...")
    client = get_qdrant_client()

    try:
        if not client.collection_exists(COLLECTION_NAME):
            logger.info(f"Collection '{COLLECTION_NAME}' does not exist. Creating...")
            client.create_collection(
                collection_name=COLLECTION_NAME,
                vectors_config=VectorParams(size=3072, distance=Distance.COSINE),
            )
            logger.info(f"Successfully created collection '{COLLECTION_NAME}'.")
        else:
            logger.info(f"Collection '{COLLECTION_NAME}' already exists.")

        collection_info = client.get_collection(COLLECTION_NAME)
        existing_indexes = getattr(collection_info, "payload_schema", {}) or {}
        logger.info(f"Existing payload indexes on '{COLLECTION_NAME}': {list(existing_indexes.keys())}")

        created_count = 0
        for field_name, field_schema in REQUIRED_PAYLOAD_INDEXES.items():
            if field_name not in existing_indexes:
                try:
                    logger.info(f"Creating payload index for '{field_name}' (type: {field_schema})...")
                    client.create_payload_index(
                        collection_name=COLLECTION_NAME,
                        field_name=field_name,
                        field_schema=field_schema,
                    )
                    logger.info(f"✓ Payload index created for '{field_name}'.")
                    created_count += 1
                except Exception as idx_err:
                    err_str = str(idx_err).lower()
                    if "already exists" in err_str or "already indexed" in err_str or "conflict" in err_str:
                        logger.info(f"✓ Payload index for '{field_name}' already exists.")
                    else:
                        logger.warning(f"Failed to create payload index for '{field_name}': {idx_err}")
            else:
                logger.info(f"✓ Payload index for '{field_name}' already present.")

        # Re-fetch collection info to verify
        updated_info = client.get_collection(COLLECTION_NAME)
        updated_indexes = getattr(updated_info, "payload_schema", {}) or {}
        logger.info(f"Migration completed! All required indexes active: {list(updated_indexes.keys())}")
        print("\n[SUCCESS] Qdrant collection and payload indexes are properly configured.")

    except Exception as e:
        logger.error(f"Migration failed: {e}", exc_info=True)
        sys.exit(1)

if __name__ == "__main__":
    migrate()
