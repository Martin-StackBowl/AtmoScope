"""Local JSON persistence for AtmoScope settings and cached weather data."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from models import AppSettings, WeatherData

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
CACHE_FILE = DATA_DIR / "weather_cache.json"


def load_state() -> tuple[AppSettings, Optional[WeatherData]]:
    """Load persisted settings and cached weather data from JSON.

    Returns default settings and None if no valid cache exists yet.
    """
    if not CACHE_FILE.exists():
        return AppSettings(), None

    try:
        raw = json.loads(CACHE_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return AppSettings(), None

    if not isinstance(raw, dict):
        return AppSettings(), None

    settings = AppSettings.from_dict(raw.get("settings", {}))
    weather: Optional[WeatherData] = None
    if isinstance(raw.get("weather"), dict):
        try:
            weather = WeatherData.from_dict(raw["weather"])
        except (KeyError, TypeError, ValueError):
            weather = None

    return settings, weather


def save_state(settings: AppSettings, weather: Optional[WeatherData]) -> None:
    """Persist settings and latest weather data atomically to JSON."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    payload = {
        "settings": settings.to_dict(),
        "weather": weather.to_dict() if weather is not None else None,
    }
    tmp_file = CACHE_FILE.with_suffix(".tmp")
    tmp_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    tmp_file.replace(CACHE_FILE)


def format_temp(temp_c: float, unit: str) -> str:
    """Convert Celsius temperature to the selected display unit."""
    value = temp_c * 9.0 / 5.0 + 32.0 if unit == "F" else temp_c
    return f"{round(value)}°"
