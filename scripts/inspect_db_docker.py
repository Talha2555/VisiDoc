import asyncio
from sqlalchemy import select
from backend.db.session import AsyncSessionLocal
from backend.db.models import User, Document

async def main():
    async with AsyncSessionLocal() as session:
        # Get users
        res_users = await session.execute(select(User))
        users = res_users.scalars().all()
        print("Users:")
        for u in users:
            print(f"- ID: {u.id}, Email: {u.email}")
            
        # Get docs
        res_docs = await session.execute(select(Document))
        docs = res_docs.scalars().all()
        print("\nDocuments:")
        for d in docs:
            print(f"- ID: {d.id}, Filename: {d.filename}, Status: {d.status}, User ID: {d.user_id}")

if __name__ == "__main__":
    asyncio.run(main())
