import logging
from datetime import datetime, timezone
import httpx
from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from pydantic import BaseModel, EmailStr
import uuid

from backend.db.session import get_db
from backend.db.models import User
from backend.core.security import get_password_hash, verify_password, create_access_token, decode_access_token
from backend.core.config import settings

logger = logging.getLogger(__name__)

router = APIRouter()

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="api/auth/login")

async def send_discord_signup_notification(email: str):
    webhook_url = settings.DISCORD_SIGNUP_WEBHOOK_URL.strip() if settings.DISCORD_SIGNUP_WEBHOOK_URL else ""
    if not webhook_url:
        logger.debug("Discord webhook URL not configured, skipping signup notification.")
        return

    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    payload = {
        "embeds": [
            {
                "title": "🎓 New VisiDoc Signup",
                "description": "A new researcher has registered for VisiDoc.",
                "color": 0x0F766E,  # Lens Teal #0F766E
                "fields": [
                    {
                        "name": "User Email",
                        "value": f"`{email}`",
                        "inline": True,
                    },
                    {
                        "name": "Timestamp",
                        "value": now_iso,
                        "inline": True,
                    },
                ],
                "footer": {
                    "text": "VisiDoc Intelligence Engine • Notification Service",
                },
            }
        ]
    }

    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.post(webhook_url, json=payload)
            if resp.status_code not in (200, 204):
                logger.warning(f"Discord signup webhook returned status {resp.status_code}: {resp.text}")
            else:
                logger.info(f"Discord signup notification delivered for {email}")
    except Exception as exc:
        logger.warning(f"Failed to deliver Discord signup notification for {email}: {exc}")

class UserCreate(BaseModel):
    email: EmailStr
    password: str

class UserResponse(BaseModel):
    id: uuid.UUID
    email: str
    is_active: bool
    
    class Config:
        from_attributes = True

async def get_current_user(token: str = Depends(oauth2_scheme), db: AsyncSession = Depends(get_db)):
    payload = decode_access_token(token)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    user_id: str = payload.get("sub")
    if user_id is None:
        raise HTTPException(status_code=401, detail="Invalid token payload")
        
    result = await db.execute(select(User).where(User.id == uuid.UUID(user_id)))
    user = result.scalars().first()
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return user

@router.post("/register", response_model=UserResponse)
async def register(
    user_in: UserCreate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    if not getattr(settings, "ALLOW_PUBLIC_REGISTRATION", False):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Public registration is disabled",
        )

    result = await db.execute(select(User).where(User.email == user_in.email))
    existing_user = result.scalars().first()
    if existing_user:
        raise HTTPException(status_code=400, detail="Email already registered")
        
    hashed_pwd = get_password_hash(user_in.password)
    new_user = User(email=user_in.email, hashed_password=hashed_pwd)
    db.add(new_user)
    await db.commit()
    await db.refresh(new_user)

    # Fire-and-forget Discord notification (best-effort, non-blocking)
    background_tasks.add_task(send_discord_signup_notification, user_in.email)

    return new_user

@router.post("/login")
async def login(form_data: OAuth2PasswordRequestForm = Depends(), db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.email == form_data.username))
    user = result.scalars().first()
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    access_token = create_access_token(data={"sub": str(user.id)})
    return {"access_token": access_token, "token_type": "bearer"}

@router.post("/logout")
async def logout():
    # In a simple JWT setup, logout is handled client-side by dropping the token.
    # To truly invalidate, we'd need a token blacklist in Redis (Phase 2+).
    return {"msg": "Logged out successfully (remove token from client)"}

@router.get("/profile", response_model=UserResponse)
async def profile(current_user: User = Depends(get_current_user)):
    return current_user
