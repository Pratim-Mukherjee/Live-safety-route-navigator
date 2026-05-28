import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "india-safety-navigator-secret-key")
    DATA_DIR = BASE_DIR / "data"
    PROCESSED_DIR = DATA_DIR / "processed"
    MODEL_DIR = DATA_DIR / "models"

    # Open-Meteo (free, no API key)
    WEATHER_API_URL = "https://api.open-meteo.com/v1/forecast"

    # Overpass API (free, rate-limited)
    OVERPASS_API_URL = "https://overpass-api.de/api/interpreter"

    # Grid resolution for safety lookup
    GRID_RESOLUTION = 0.05

    # Safety score update interval (seconds)
    SAFETY_UPDATE_INTERVAL = 5

    # CORS
    CORS_ORIGINS = ["*"]