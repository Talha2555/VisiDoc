import asyncio
from backend.db.session import AsyncSessionLocal
from sqlalchemy import text

async def migrate():
    async with AsyncSessionLocal() as session:
        print("1. Adding modality column to documents table if not exists...")
        await session.execute(text("ALTER TABLE documents ADD COLUMN IF NOT EXISTS modality VARCHAR(20) DEFAULT 'pdf';"))
        
        print("2. Backfilling existing document modalities...")
        await session.execute(text("UPDATE documents SET modality = 'video' WHERE LOWER(filename) LIKE '%.mp4' OR LOWER(filename) LIKE '%.mov' OR LOWER(filename) LIKE '%.avi';"))
        await session.execute(text("UPDATE documents SET modality = 'audio' WHERE LOWER(filename) LIKE '%.mp3' OR LOWER(filename) LIKE '%.wav' OR LOWER(filename) LIKE '%.m4a';"))
        await session.execute(text("UPDATE documents SET modality = 'pdf' WHERE modality IS NULL OR modality = '';"))
        await session.commit()
        
        # Verify
        res = await session.execute(text("SELECT id, filename, modality, status FROM documents ORDER BY created_at DESC;"))
        rows = res.fetchall()
        print(f"=== MIGRATED {len(rows)} DOCUMENTS ===")
        for r in rows:
            print(f"Doc {r[0]}: {r[1]} | Modality: {r[2]} | Status: {r[3]}")

if __name__ == "__main__":
    asyncio.run(migrate())
