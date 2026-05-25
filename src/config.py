from pydantic_settings import BaseSettings
from typing import Optional

class Settings(BaseSettings):
    DATABASE_URL: str = "postgresql://northwind:northwind@localhost:5432/northwind_pipeline"
    NORTHWIND_SOURCE: str = "https://raw.githubusercontent.com/jpwhite3/northwind-SQLite3/4f56e7f5906dfd23b25244c5bfe8fb5da6402efd/dist/northwind.db"
    API_KEY: str = "demo-api-key-change-me"
    LOG_LEVEL: str = "INFO"
    BATCH_SIZE: int = 100
    DEDUP_WINDOW_HOURS: int = 24
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"

settings = Settings()