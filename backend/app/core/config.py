import os
from pydantic_settings import BaseSettings
from typing import List

class Settings(BaseSettings):
    PROJECT_NAME: str = "Nexora POS"
    ENVIRONMENT: str = "development"
    
    # Base de Datos
    DATABASE_URL: str = "sqlite+aiosqlite:///./nexorapos.db"
    
    # Redis
    REDIS_URL: str = "redis://redis:6379/0"
    
    # Seguridad
    JWT_SECRET: str = "super_secret_key_nexora_pos_2026_mayol_studio"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    
    # Orígenes de CORS permitidos
    CORS_ORIGINS: List[str] = ["*"]

    class Config:
        env_file = ".env"
        extra = "ignore"

settings = Settings()
# Asegurarse de que si DATABASE_URL está en el entorno se use, SQLAlchemy asyncpg requiere postgresql+asyncpg://
if os.environ.get("DATABASE_URL"):
    settings.DATABASE_URL = os.environ.get("DATABASE_URL")
