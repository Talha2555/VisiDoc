import asyncio
from backend.db.session import engine
from sqlalchemy import text

async def run_migration():
    async with engine.begin() as conn:
        await conn.execute(text("ALTER TABLE chat_history ADD COLUMN IF NOT EXISTS session_key VARCHAR;"))
        await conn.execute(text("CREATE INDEX IF NOT EXISTS ix_chat_history_session_key ON chat_history (session_key);"))
    print("MIGRATION_COMPLETE: session_key added to chat_history")

if __name__ == "__main__":
    asyncio.run(run_migration())
