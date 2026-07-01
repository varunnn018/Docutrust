from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings


BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
UPLOAD_DIR = DATA_DIR / "uploads"
TRACE_DIR = DATA_DIR / "traces"


class Settings(BaseSettings):
    app_name: str = "DocuTrust"
    mongo_uri: str | None = None
    mongo_database: str = "docutrust"
    client_id: str = "demo-enterprise"
    min_relevance_score: float = 0.18
    min_valid_chunks: int = 2
    max_chunks: int = 6
    use_local_models: bool = True

    class Config:
        env_file = ".env"
        env_prefix = "DOCUTRUST_"


@lru_cache
def get_settings() -> Settings:
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    TRACE_DIR.mkdir(parents=True, exist_ok=True)
    return Settings()
