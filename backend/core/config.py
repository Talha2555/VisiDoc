from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    GEMINI_API_KEY: str
    DATABASE_URL: str
    QDRANT_URL: str
    QDRANT_API_KEY: str
    JWT_SECRET: str
    REDIS_URL: str
    LANGCHAIN_API_KEY: str
    LANGCHAIN_TRACING_V2: str = "false"
    LANGCHAIN_PROJECT: str = "visidoc"
    GROQ_API_KEY: str
    DISCORD_SIGNUP_WEBHOOK_URL: str = ""
    
    # Pluggable Storage Configuration (local or r2)
    STORAGE_BACKEND: str = "local"
    R2_ACCOUNT_ID: str = ""
    R2_ACCESS_KEY_ID: str = ""
    R2_SECRET_ACCESS_KEY: str = ""
    R2_BUCKET_NAME: str = ""
    R2_ENDPOINT_URL: str = ""
    
    # Public Registration Control
    ALLOW_PUBLIC_REGISTRATION: bool = False
    
    # Optional production / staging database overrides
    PROD_DATABASE_URL: str = ""

    class Config:
        env_file = ".env"
        extra = "ignore"

settings = Settings()
