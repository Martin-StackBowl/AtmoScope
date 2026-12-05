"""Open-Meteo weather, geocoding, and IP geolocation client."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any

import httpx

from models import (
    CurrentWeather,
    DailyForecastItem,
    HourlyForecastItem,
    Location,
    WeatherData,
)

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
IP_WHO_URL = "https://ipwho.is/"
IP_API_URL = "http://ip-api.com/json/"
REQUEST_TIMEOUT = 10.0

HOURLY_DETAILS = {
    "precipitation_probability": "precipitation_probability",
    "uv_index": "uv_index",
    "wind_speed_kmh": "wind_speed_10m",
    "humidity": "relative_humidity_2m",
    "apparent_temperature_c": "apparent_temperature",
    "dew_point_c": "dew_point_2m",
    "precipitation_mm": "precipitation",
    "rain_mm": "rain",
    "showers_mm": "showers",
    "snowfall_cm": "snowfall",
    "wind_gusts_kmh": "wind_gusts_10m",
    "wind_direction_deg": "wind_direction_10m",
    "cloud_cover": "cloud_cover",
    "visibility_m": "visibility",
}

DAILY_DETAILS = {
    "precipitation_probability_max": "precipitation_probability_max",
    "uv_index_max": "uv_index_max",
    "wind_speed_max_kmh": "wind_speed_10m_max",
    "humidity_mean": "relative_humidity_2m_mean",
    "apparent_temperature_max_c": "apparent_temperature_max",
    "apparent_temperature_min_c": "apparent_temperature_min",
    "precipitation_sum_mm": "precipitation_sum",
    "rain_sum_mm": "rain_sum",
    "showers_sum_mm": "showers_sum",
    "snowfall_sum_cm": "snowfall_sum",
    "wind_gusts_max_kmh": "wind_gusts_10m_max",
    "wind_direction_dominant_deg": "wind_direction_10m_dominant",
    "sunrise_iso": "sunrise",
    "sunset_iso": "sunset",
    "daylight_duration_s": "daylight_duration",
}


class NetworkError(Exception):
    """Raised when a network request fails or times out."""


WMO_CODES: dict[int, tuple[str, str]] = {
    0: ("Clear", "clear"),
    1: ("Mainly clear", "clear"),
    2: ("Partly cloudy", "partly_cloudy"),
    3: ("Cloudy", "cloudy"),
    45: ("Foggy", "fog"),
    48: ("Rime fog", "fog"),
    51: ("Light drizzle", "drizzle_light"),
    53: ("Drizzle", "drizzle"),
    55: ("Heavy drizzle", "drizzle_heavy"),
    56: ("Light freezing drizzle", "freezing_drizzle_light"),
    57: ("Heavy freezing drizzle", "freezing_drizzle"),
    61: ("Light rain", "rain_light"),
    63: ("Rain", "rain"),
    65: ("Heavy rain", "rain_heavy"),
    66: ("Light freezing rain", "freezing_rain_light"),
    67: ("Heavy freezing rain", "freezing_rain"),
    71: ("Light snow", "snow"),
    73: ("Snow", "snow"),
    75: ("Heavy snow", "snow"),
    77: ("Snow grains", "snow"),
    80: ("Light showers", "rain_light"),
    81: ("Showers", "rain"),
    82: ("Heavy showers", "rain_heavy"),
    85: ("Light snow showers", "snow_showers"),
    86: ("Heavy snow showers", "snow_showers"),
    95: ("Thunderstorm", "thunder"),
    96: ("Thunderstorm with light hail", "thunder_hail_light"),
    97: ("Heavy thunderstorm", "thunder"),
    99: ("Thunderstorm with heavy hail", "thunder_hail"),
}

THUNDERSTORM_CODES = (95, 96, 97, 99)
TIMED_CONDITIONS = ((45, 48), (51, 53, 55), (61, 63, 65), (80, 81, 82))


def daily_condition(item: DailyForecastItem, weather: WeatherData, *, compact: bool = False) -> str:
    """Describe the day's most significant condition without implying its duration."""
    code = item.weather_code
    if code not in WMO_CODES:
        return "Conditions unavailable"
    if code < 45:
        return item.condition
    label = {45: "Fog", 48: "Freezing fog"}.get(code, WMO_CODES[code][0])
    if not compact:
        return f"{label} possible"

    # Keep consequential intensities in the complete forecast, with shorter list labels.
    label = {
        51: "Drizzle", 55: "Drizzle", 56: "Freezing drizzle", 57: "Freezing drizzle",
        66: "Freezing rain", 67: "Freezing rain", 80: "Showers", 85: "Snow showers",
        96: "Hail", 99: "Heavy hail",
    }.get(code, label)
    if family := next((family for family in TIMED_CONDITIONS if code in family), None):
        day = date.fromisoformat(item.date_iso)
        by_interval = code >= 51
        hours = weather.hours_on_date(day, by_interval=by_interval)
        read_time = weather.hour_start if by_interval else weather.forecast_time
        starts = [read_time(hour.time_iso) for hour in hours]
        complete = len({start.timestamp() for start in starts}) == weather.hours_in_date(day)
        if complete and any(hour.weather_code == code for hour in hours) and all(hour.weather_code in WMO_CODES for hour in hours):
            parts = {start.hour // 6 for hour, start in zip(hours, starts) if hour.weather_code in family}
            if len(parts) == 1:
                part = ("Overnight", "Morning", "Afternoon", "Evening")[parts.pop()]
                return f"{part} {label.lower()}"
    if code in (56, 57, 66, 67, 82, 85, 86, 95, 97):
        return label
    return f"{label} possible"


def _weather_code(value: int | None) -> int:
    return value if value in WMO_CODES else -1


def wmo_to_info(code: int, is_day: bool = True) -> tuple[str, str]:
    """Map WMO weather code to (condition_label, icon_key)."""
    condition, icon = WMO_CODES.get(code, ("Conditions unavailable", "unknown"))
    if icon == "clear":
        if is_day:
            condition = "Sunny" if code == 0 else "Mainly sunny"
            icon = "clear_day"
        else:
            condition = "Clear" if code == 0 else "Mainly clear"
            icon = "clear_night"
    elif icon == "partly_cloudy" and not is_day:
        icon = "partly_cloudy_night"
    return condition, icon


def uv_category(uv: float) -> str:
    """Return human-readable UV index level."""
    if uv < 3:
        return "Low"
    if uv < 6:
        return "Moderate"
    if uv < 8:
        return "High"
    if uv < 11:
        return "Very high"
    return "Extreme"


async def detect_location_by_ip() -> Location:
    """Detect approximate city/coordinates via IP geolocation (no OS permissions)."""
    async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
        try:
            resp = await client.get(IP_WHO_URL)
            resp.raise_for_status()
            data = resp.json()
            if data.get("success") and data.get("latitude") is not None:
                return Location(
                    name=str(data.get("city") or data.get("region") or "Your area"),
                    country=str(data.get("country") or ""),
                    latitude=float(data["latitude"]),
                    longitude=float(data["longitude"]),
                    timezone=str(data.get("timezone", {}).get("id") or "auto"),
                )
        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            pass

        try:
            resp = await client.get(IP_API_URL)
            resp.raise_for_status()
            data = resp.json()
            if data.get("status") == "success":
                return Location(
                    name=str(data.get("city") or data.get("regionName") or "Your area"),
                    country=str(data.get("country") or ""),
                    latitude=float(data["lat"]),
                    longitude=float(data["lon"]),
                    timezone=str(data.get("timezone") or "auto"),
                )
        except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
            raise NetworkError(
                "No network connection. Connect to the internet to load weather."
            ) from exc

    raise NetworkError("Could not detect your location. Please search for a city.")


async def search_locations(query: str, count: int = 6) -> list[Location]:
    """Search cities worldwide using the Open-Meteo Geocoding API."""
    cleaned = query.strip()
    if not cleaned or count <= 0:
        return []

    params = {
        "name": cleaned,
        "count": min(count * 2, 100),
        "language": "en",
        "format": "json",
    }
    try:
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
            resp = await client.get(GEOCODING_URL, params=params)
            resp.raise_for_status()
            data = resp.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise NetworkError(
            "Unable to search locations. Check your internet connection."
        ) from exc

    results = data.get("results") or []
    locations: list[Location] = []
    seen_coordinates: set[tuple[float, float]] = set()
    for item in results:
        coordinates = (float(item["latitude"]), float(item["longitude"]))
        if coordinates in seen_coordinates:
            continue
        seen_coordinates.add(coordinates)
        locations.append(
            Location(
                name=str(item["name"]),
                country=str(item.get("country") or ""),
                latitude=coordinates[0],
                longitude=coordinates[1],
                region=str(item.get("admin1") or ""),
                timezone=str(item.get("timezone") or "auto"),
            )
        )
        if len(locations) >= count:
            break
    return locations


async def fetch_weather(location: Location) -> WeatherData:
    """Fetch current, hourly, and 7-day weather in one Open-Meteo request."""
    params: dict[str, Any] = {
        "latitude": location.latitude,
        "longitude": location.longitude,
        "timezone": location.timezone or "auto",
        "forecast_days": 7,
        "current": ",".join(
            [
                "temperature_2m",
                "relative_humidity_2m",
                "apparent_temperature",
                "is_day",
                "weather_code",
                "wind_speed_10m",
            ]
        ),
        "hourly": ",".join(
            [
                "temperature_2m",
                "weather_code",
                "is_day",
                *HOURLY_DETAILS.values(),
            ]
        ),
        "daily": ",".join(
            [
                "weather_code",
                "temperature_2m_max",
                "temperature_2m_min",
                *DAILY_DETAILS.values(),
            ]
        ),
    }

    try:
        async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
            resp = await client.get(FORECAST_URL, params=params)
            if resp.is_server_error:
                raise NetworkError(
                    "The weather service is temporarily unavailable. Try again in a moment."
                )
            resp.raise_for_status()
            payload = resp.json()
    except httpx.RequestError as exc:
        raise NetworkError(
            "No network connection. Could not refresh weather data."
        ) from exc
    except (httpx.HTTPStatusError, ValueError) as exc:
        raise NetworkError("Could not refresh weather data.") from exc

    return _parse_weather_payload(location, payload)


def _forecast_value(
    series: dict[str, Any], field: str, index: int
) -> int | float | str | None:
    values = series.get(field) or []
    return values[index] if 0 <= index < len(values) else None


def _parse_weather_payload(location: Location, payload: dict[str, Any]) -> WeatherData:
    """Parse Open-Meteo JSON response into WeatherData."""
    current_raw = payload["current"]
    hourly_raw = payload["hourly"]
    daily_raw = payload["daily"]

    current_time_str = str(current_raw["time"])
    current_hour_prefix = current_time_str[:13]  # YYYY-MM-DDTHH
    hourly_times: list[str] = hourly_raw.get("time", [])

    # Locate the current hour index in hourly arrays for visibility/precip/UV
    hour_idx = next((i for i, t in enumerate(hourly_times) if t[:13] == current_hour_prefix), -1)
    is_day = bool(current_raw.get("is_day", 1))
    current_code = _weather_code(current_raw.get("weather_code"))
    condition, icon_key = wmo_to_info(current_code, is_day=is_day)

    uv_val = _forecast_value(hourly_raw, "uv_index", hour_idx)
    vis_m = _forecast_value(hourly_raw, "visibility", hour_idx)
    vis_km = round(vis_m / 1000, 1) if vis_m is not None else None

    # Probability describes the hour ending at its timestamp.
    interval_end = datetime.fromisoformat(current_time_str).replace(
        minute=0, second=0, microsecond=0
    ) + timedelta(hours=1)
    end_iso = interval_end.isoformat(timespec="minutes")
    rain_idx = next((i for i, t in enumerate(hourly_times) if t[:16] == end_iso), -1)
    precip_val = _forecast_value(hourly_raw, "precipitation_probability", rain_idx)

    sunrise_raw = (daily_raw.get("sunrise") or [""])[0] or ""
    sunset_raw = (daily_raw.get("sunset") or [""])[0] or ""
    sunrise_str = sunrise_raw.split("T")[-1][:5] if "T" in sunrise_raw else "--:--"
    sunset_str = sunset_raw.split("T")[-1][:5] if "T" in sunset_raw else "--:--"

    updated_str = (
        current_time_str.split("T")[-1][:5]
        if "T" in current_time_str
        else datetime.now().strftime("%H:%M")
    )

    current = CurrentWeather(
        temperature_c=float(current_raw["temperature_2m"]),
        apparent_temperature_c=float(current_raw["apparent_temperature"]),
        weather_code=current_code,
        condition=condition,
        icon_key=icon_key,
        is_day=is_day,
        humidity=int(current_raw["relative_humidity_2m"]),
        wind_speed_kmh=float(current_raw["wind_speed_10m"]),
        uv_index=uv_val,
        uv_label=uv_category(uv_val) if uv_val is not None else "—",
        precipitation_probability=precip_val,
        precipitation_end=end_iso,
        sunrise=sunrise_str,
        sunset=sunset_str,
        visibility_km=vis_km,
        updated_at=updated_str,
    )

    # Retain each day's hourly data for the detail screen.
    hourly_items: list[HourlyForecastItem] = []
    temps = hourly_raw.get("temperature_2m", [])
    is_days = hourly_raw.get("is_day", [])

    for i, t_iso in enumerate(hourly_times):
        hh_mm = t_iso.split("T")[-1][:5] if "T" in t_iso else t_iso
        h_is_day = bool(is_days[i]) if i < len(is_days) else True
        h_code = _weather_code(_forecast_value(hourly_raw, "weather_code", i))
        h_cond, h_icon = wmo_to_info(h_code, is_day=h_is_day)
        hourly_items.append(
            HourlyForecastItem(
                time_iso=t_iso,
                hour_label="Now" if i == hour_idx else hh_mm,
                temperature_c=float(temps[i]),
                weather_code=h_code,
                condition=h_cond,
                icon_key=h_icon,
                is_day=h_is_day,
                **{
                    attr: _forecast_value(hourly_raw, field, i)
                    for attr, field in HOURLY_DETAILS.items()
                },
            )
        )

    # 7-day forecast
    daily_items: list[DailyForecastItem] = []
    d_dates = daily_raw.get("time", [])
    d_max = daily_raw.get("temperature_2m_max", [])
    d_min = daily_raw.get("temperature_2m_min", [])

    for i, d_str in enumerate(d_dates):
        d_code = _weather_code(_forecast_value(daily_raw, "weather_code", i))
        d_cond, d_icon = wmo_to_info(d_code, is_day=True)
        if i == 0:
            day_label = "Today"
        else:
            day_label = datetime.strptime(d_str, "%Y-%m-%d").strftime("%a")
        daily_items.append(
            DailyForecastItem(
                date_iso=str(d_str),
                day_label=day_label,
                temp_max_c=float(d_max[i]),
                temp_min_c=float(d_min[i]),
                weather_code=d_code,
                condition=d_cond,
                icon_key=d_icon,
                **{
                    attr: _forecast_value(daily_raw, field, i)
                    for attr, field in DAILY_DETAILS.items()
                },
            )
        )

    return WeatherData(
        location=location,
        current=current,
        hourly=hourly_items,
        daily=daily_items,
        fetched_at_iso=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        current_hour_index=hour_idx,
        forecast_timezone=payload.get("timezone") or "",
        utc_offset_seconds=payload.get("utc_offset_seconds"),
        current_time_iso=current_time_str,
    )
