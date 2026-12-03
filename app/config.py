"""Centralized environment-based configuration (no hardcoded secrets)."""

import os
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
except ImportError:
    pass


BASE_DIR = Path(__file__).resolve().parent.parent
MODEL_DIR = BASE_DIR / "models"
FRONTEND_DIR = BASE_DIR / "frontend"


class Settings:
    DB_HOST: str = os.getenv("DB_HOST", "127.0.0.1")
    DB_PORT: int = int(os.getenv("DB_PORT", "3306"))
    DB_USER: str = os.getenv("DB_USER", "root")
    DB_PASSWORD: str = os.getenv("DB_PASSWORD", "")
    DB_NAME: str = os.getenv("DB_NAME", "crop_stress_db")

    WEATHER_PROVIDER: str = os.getenv("WEATHER_PROVIDER", "open-meteo").strip().lower()
    WEATHER_API_KEY: str = os.getenv("WEATHER_API_KEY", "").strip()
    WEATHER_TIMEOUT_SECONDS: float = float(os.getenv("WEATHER_TIMEOUT_SECONDS", "6"))
    WEATHER_CACHE_MINUTES: int = int(os.getenv("WEATHER_CACHE_MINUTES", "30"))

    ALLOWED_ORIGINS: list[str] = [
        origin.strip()
        for origin in os.getenv("ALLOWED_ORIGINS", "*").split(",")
        if origin.strip()
    ]


settings = Settings()
print("DATABASE CONFIG CHECK:")
print("DB_HOST:", settings.DB_HOST)
print("DB_PORT:", settings.DB_PORT)
print("DB_NAME:", settings.DB_NAME)
print("DB_USER is set:", bool(settings.DB_USER))
print("DB_PASSWORD is set:", bool(settings.DB_PASSWORD))
