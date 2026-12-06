"""Core configuration for Quant Intelligence OS."""
from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "Quant Intelligence OS"
    APP_SUBTITLE: str = "Quantitative Trading, Market Research & Intelligence Platform"
    APP_VERSION: str = "1.0.0"
    APP_ENV: str = "development"
    DEBUG: bool = False

    # Strict Paper-Trading Mode Isolation
    TRADING_MODE: str = "paper"
    LIVE_TRADING_ENABLED: bool = False

    # Server
    HOST: str = "0.0.0.0"
    PORT: int = 4008
    FRONTEND_URL: str = "http://localhost:3008"
    BACKEND_URL: str = "http://localhost:4008"
    CORS_ORIGINS: str = "http://localhost:3008,http://127.0.0.1:3008,https://quant.stillworks.in"

    # Security
    SECRET_KEY: str = "dev-only-insecure-key-change-in-production-32chars"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440

    # Database & Storage
    DATABASE_URL: str = "sqlite+aiosqlite:///../data/quant_os.db"
    DATA_DIR: str = "../data"
    PARQUET_DIR: str = "../data/parquet"
    RAW_STORAGE_DIR: str = "../data/raw"

    # Local AI (Ollama)
    OLLAMA_BASE_URL: str = "http://127.0.0.1:11434"
    OLLAMA_MODEL: str = "llama3.1:8b"
    OLLAMA_TIMEOUT_SECONDS: int = 45

    # Free Optional Provider Keys
    FRED_API_KEY: str = ""
    EIA_API_KEY: str = ""
    NOAA_CDO_TOKEN: str = ""

    # Compliance
    OPEN_METEO_NONCOMMERCIAL_OK: bool = True

    LOG_LEVEL: str = "INFO"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    def ensure_dirs(self) -> None:
        for d in (self.DATA_DIR, self.PARQUET_DIR, self.RAW_STORAGE_DIR):
            Path(d).mkdir(parents=True, exist_ok=True)


settings = Settings()
