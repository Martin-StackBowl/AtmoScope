# AtmoScope

A live weather dashboard built with **Flet** and **Open-Meteo**, featuring local JSON persistence, offline fallback, pull-to-refresh across views, city search, and light/dark theming.

## Features

- **Home Screen**: Greeting, city search (Open-Meteo Geocoding), current weather card (temperature, feels-like, condition, humidity, wind), 4-hour preview, and weather details (UV index, chance of rain, sunrise/sunset, visibility).
- **Forecast Screen**: Segmented toggle between **Hourly** and **7-day** forecasts.
- **Settings Dialog**: Switch appearance (`Light`, `Dark`, `System`) and temperature units (`°C`, `°F`).
- **Offline-Ready JSON Persistence**: Weather data and user preferences are cached in `data/weather_cache.json`. On subsequent launches, cached data loads immediately and refreshes in the background when online.
- **Pull-to-Refresh**: Pulling down on either Home or Forecast refreshes the shared weather data and updates both screens.

## Project Structure

- `main.py` — Application entry point, state coordination, and navigation.
- `models.py` — Dataclasses for `Location`, `CurrentWeather`, `HourlyForecastItem`, `DailyForecastItem`, `WeatherData`, and `AppSettings`.
- `services/weather_api.py` — Async client for Open-Meteo Forecast, Open-Meteo Geocoding, and IP geolocation.
- `services/storage.py` — Atomic JSON persistence (`data/weather_cache.json`) and unit formatting.
- `ui/` — Theme tokens, reusable widgets, Home view, Forecast view, and Settings dialog.

## How to Run

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Run the app:
   ```bash
   python main.py
   ```
