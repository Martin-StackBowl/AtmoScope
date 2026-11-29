# AtmoScope

*A closer look at the sky.*

A live weather dashboard built with **Flet** and **Open-Meteo**, featuring local JSON persistence, offline fallback, swipe-to-refresh, city search, and light/dark theming.

## Features

- **Home Screen**: Time-based greeting, a search bar, a current weather card (location, last updated time, temperature, feels-like, and condition), a 4-hour preview, and a weather details grid (UV index, chance of rain, humidity, wind, sunrise/sunset, visibility). The top bar has a refresh button and a settings button.
- **Search Screen**: Tap the search bar on Home to open a dedicated full-screen search. Type a city name to look it up with Open-Meteo Geocoding, then select a result to load its weather.
- **Forecast Screen**: Opened from **See more** on Home. Shows the current location in the top bar and a segmented toggle between **Hourly** and **7-day** forecasts. The 7-day view shows daily high and low temperatures and highlights today.
- **Preferences Screen**: A full screen (replacing the old settings dialog) with three sections:
  - **Appearance**: `Light`, `Dark`, or `System` theme.
  - **Units**: Temperature in `°C` or `°F`.
  - **About**: App name and tagline, version, and weather data source (Open-Meteo).
- **Offline-Ready JSON Persistence**: Weather data and user preferences are cached in `data/weather_cache.json`. On later launches, cached data loads immediately and refreshes in the background when online.
- **Refresh**: Swipe down on the Home or Forecast screen, or tap the refresh button on Home, to fetch the latest weather. Both screens update at once.

## Project Structure

- `main.py`: Application entry point, state coordination, and navigation.
- `models.py`: Dataclasses for `Location`, `CurrentWeather`, `HourlyForecastItem`, `DailyForecastItem`, `WeatherData`, and `AppSettings`.
- `services/weather_api.py`: Async client for Open-Meteo Forecast, Open-Meteo Geocoding, and IP geolocation.
- `services/storage.py`: Atomic JSON persistence (`data/weather_cache.json`) and unit formatting.
- `ui/`: Theme tokens, reusable widgets, and the Home, Search, Forecast, and Preferences views.

## How to Run

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Run the app:
   ```bash
   python main.py
   ```

## Credits

Weather data provided by [Open-Meteo](https://open-meteo.com/).
