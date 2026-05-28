import requests
import urllib.parse
from typing import Dict, Optional
from backend.config import Config


class WeatherService:
    """Service for fetching real‑time weather from Open‑Meteo (free, no API key)."""

    WEATHER_CODES = {
        0: "Clear sky",
        1: "Mainly clear",
        2: "Partly cloudy",
        3: "Overcast",
        45: "Foggy",
        48: "Depositing rime fog",
        51: "Light drizzle",
        53: "Moderate drizzle",
        55: "Dense drizzle",
        61: "Slight rain",
        63: "Moderate rain",
        65: "Heavy rain",
        71: "Slight snowfall",
        73: "Moderate snowfall",
        75: "Heavy snowfall",
        80: "Slight rain showers",
        81: "Moderate rain showers",
        82: "Violent rain showers",
        95: "Thunderstorm",
        96: "Thunderstorm with slight hail",
        99: "Thunderstorm with heavy hail",
    }

    def get_weather(self, lat: float, lon: float) -> Dict:
        """Fetch current weather for a location."""
        params = urllib.parse.urlencode({
            "latitude": lat,
            "longitude": lon,
            "current_weather": "true",
            "timezone": "Asia/Kolkata",
        })
        url = f"{Config.WEATHER_API_URL}?{params}"

        try:
            resp = requests.get(url, timeout=10)
            if resp.status_code == 200:
                data = resp.json()
                cw = data.get("current_weather", {})
                code = cw.get("weathercode")
                return {
                    "temperature": cw.get("temperature"),
                    "windspeed": cw.get("windspeed"),
                    "winddirection": cw.get("winddirection"),
                    "weathercode": code,
                    "description": self.WEATHER_CODES.get(code, "Unknown"),
                    "is_hazardous": code in [45, 48, 61, 63, 65, 71, 73, 75, 80, 81, 82, 95, 96, 99],
                }
        except Exception as e:
            print(f"Weather API error: {e}")

        return {
            "temperature": None,
            "windspeed": None,
            "weathercode": None,
            "description": "Unavailable",
            "is_hazardous": False,
        }