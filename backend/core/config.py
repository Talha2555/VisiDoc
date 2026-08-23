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
    
    class Config:
        env_file = ".env"

settings = Settings()
