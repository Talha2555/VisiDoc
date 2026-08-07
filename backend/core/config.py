from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    GEMINI_API_KEY: str
    DATABASE_URL: str
    QDRANT_URL: str
    QDRANT_API_KEY: str
    JWT_SECRET: str
    REDIS_URL: str
    LANGCHAIN_API_KEY: str
    GROQ_API_KEY: str
    
    class Config:
        env_file = ".env"

settings = Settings()
