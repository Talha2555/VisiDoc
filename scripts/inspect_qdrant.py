import asyncio
from qdrant_client import QdrantClient
from backend.core.config import settings

async def main():
    client = QdrantClient(url=settings.QDRANT_URL)
    collection_name = "visidoc_chunks"
    
    if not client.collection_exists(collection_name):
        print(f"Collection {collection_name} does not exist.")
        return
        
    info = client.get_collection(collection_name)
    print("Collection Info:")
    print("Status:", info.status)
    print("Vectors Config:", info.config.params.vectors)

if __name__ == "__main__":
    asyncio.run(main())
