"""Home screen UI for AtmoScope."""

from __future__ import annotations

from datetime import datetime
from typing import Awaitable, Callable, Optional

import flet as ft

from models import AppSettings, WeatherData
from services.storage import format_temp
from services.weather_api import uv_category, wmo_to_info
from ui.theme import ThemePalette
from ui.widgets import app_logo, weather_detail_card, weather_hero_card, weather_icon


def _greeting_text() -> str:
    hour = datetime.now().hour
    if hour < 12:
        return "Good morning"
    if hour < 18:
        return "Good afternoon"
    return "Good evening"


def build_home_view(
    *,
    palette: ThemePalette,
    settings: AppSettings,
    weather: Optional[WeatherData],
    is_loading: bool,
    error_message: Optional[str],
    search_bar: ft.SearchBar,
    on_open_forecast: Callable[[], None],
    on_open_settings: Callable[[], None],
    on_refresh: Callable[[], Awaitable[None]],
    on_refresh_button: Callable[[], Awaitable[None]],
    is_refreshing_from_button: bool,
    on_retry: Callable[[], Awaitable[None]],
) -> ft.Control:
    """Build the scrollable, pull-to-refresh Home screen."""

    async def retry(_: ft.ControlEvent) -> None:
        await on_retry()

    if is_refreshing_from_button:
        refresh_button = ft.Container(
            width=44,
            height=44,
            border_radius=22,
            bgcolor=palette.header_button_bg,
            alignment=ft.Alignment.CENTER,
            content=ft.ProgressRing(
                width=16,
                height=16,
                color=palette.text_primary,
                stroke_width=2,
                semantics_label="Refreshing weather",
            ),
        )
    else:
        refresh_button = ft.IconButton(
            icon=ft.Icons.REFRESH_ROUNDED,
            icon_color=palette.text_primary,
            icon_size=24,
            bgcolor=palette.header_button_bg,
            width=44,
            height=44,
            tooltip="Refresh weather",
            on_click=on_refresh_button,
        )

    logo = app_logo(palette, size=44)
    logo.offset = ft.Offset(x=0, y=-0.08)
    header = ft.Row(
        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        controls=[
            ft.Row(
                spacing=12,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    logo,
                    ft.Text(
                        "AtmoScope",
                        size=20,
                        weight=ft.FontWeight.BOLD,
                        color=palette.text_primary,
                    ),
                ],
            ),
            ft.Row(
                spacing=8,
                controls=[
                    refresh_button,
                    ft.Container(
                        width=44,
                        height=44,
                        border_radius=22,
                        bgcolor=palette.header_button_bg,
                        alignment=ft.Alignment.CENTER,
                        tooltip="Settings",
                        on_click=lambda _: on_open_settings(),
                        content=ft.Icon(
                            ft.Icons.SETTINGS_OUTLINED,
                            color=palette.text_primary,
                            size=24,
                        ),
                    ),
                ],
            ),
        ],
    )

    greeting = ft.Column(
        spacing=2,
        controls=[
            ft.Text(
                _greeting_text(),
                size=26,
                weight=ft.FontWeight.BOLD,
                color=palette.text_primary,
            ),
            ft.Text(
                "Here's the current weather for your area.",
                size=14,
                color=palette.text_secondary,
            ),
        ],
    )

    body_controls: list[ft.Control] = [header, greeting, search_bar]

    if weather is None:
        if is_loading:
            body_controls.append(
                ft.Container(
                    padding=ft.Padding.symmetric(vertical=48, horizontal=24),
                    border_radius=24,
                    bgcolor=palette.card_bg,
                    border=ft.Border.all(1, palette.card_border),
                    alignment=ft.Alignment.CENTER,
                    content=ft.Column(
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                        spacing=14,
                        controls=[
                            ft.ProgressRing(color=palette.accent),
                            ft.Text(
                                "Loading weather data...",
                                size=15,
                                weight=ft.FontWeight.W_600,
                                color=palette.text_primary,
                            ),
                            ft.Text(
                                "Fetching latest conditions from Open-Meteo",
                                size=13,
                                color=palette.text_secondary,
                            ),
                        ],
                    ),
                )
            )
        else:
            body_controls.append(
                ft.Container(
                    padding=ft.Padding.symmetric(vertical=36, horizontal=24),
                    border_radius=24,
                    bgcolor=palette.card_bg,
                    border=ft.Border.all(1, palette.card_border),
                    alignment=ft.Alignment.CENTER,
                    content=ft.Column(
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                        spacing=12,
                        controls=[
                            ft.Icon(
                                ft.Icons.WIFI_OFF_ROUNDED,
                                size=44,
                                color=palette.accent,
                            ),
                            ft.Text(
                                "Could not load weather",
                                size=18,
                                weight=ft.FontWeight.BOLD,
                                color=palette.text_primary,
                            ),
                            ft.Text(
                                error_message
                                or "Connect to the internet or search for a city to load weather.",
                                size=13,
                                color=palette.text_secondary,
                                text_align=ft.TextAlign.CENTER,
                            ),
                            ft.Container(height=4),
                            ft.Button(
                                content=ft.Text(
                                    "Try again",
                                    color=palette.pill_selected_text,
                                    weight=ft.FontWeight.W_600,
                                ),
                                bgcolor=palette.pill_selected_bg,
                                on_click=retry,
                            ),
                        ],
                    ),
                )
            )
    else:
        loc = weather.location
        cur = weather.current
        unit = settings.unit
        now = weather.local_now
        valid_at = weather.current_valid_at
        valid_label = ""
        if valid_at:
            valid_label = (
                f"Updated {valid_at:%H:%M}" if valid_at.date() == now.date()
                else f"Updated {valid_at:%a %H:%M}"
            )
        upcoming = weather.upcoming_hours(now)
        interval_hours = weather.upcoming_hours(now, ending_today=True)
        active_interval = interval_hours[0] if interval_hours else None
        if active_interval and weather.hour_start(active_interval.time_iso).timestamp() > now.timestamp():
            active_interval = None
        chance = active_interval.precipitation_probability if active_interval else None
        uv = active_interval.uv_index if active_interval else None
        interval_caption = weather.hour_window(active_interval.time_iso) if active_interval else None
        condition, icon = wmo_to_info(cur.weather_code, cur.is_day)

        location_sub = []
        if loc.country:
            location_sub.append(
                ft.TextSpan(loc.country, style=ft.TextStyle(weight=ft.FontWeight.W_500))
            )
        if valid_label:
            location_sub.append(ft.TextSpan(f"{' · ' if loc.country else ''}{valid_label}"))

        hero_card = weather_hero_card(
            palette,
            icon_key=icon,
            temperature=format_temp(cur.temperature_c, unit),
            condition=condition,
            feels_like=f"Feels like {format_temp(cur.apparent_temperature_c, unit)}",
            header=ft.Column(
                spacing=2,
                controls=[
                    ft.Text(
                        "CURRENT WEATHER",
                        size=11,
                        weight=ft.FontWeight.BOLD,
                        color=palette.accent,
                    ),
                    ft.Text(
                        loc.name,
                        size=24,
                        weight=ft.FontWeight.BOLD,
                        color=palette.text_primary,
                        max_lines=2,
                        overflow=ft.TextOverflow.ELLIPSIS,
                    ),
                    ft.Text(
                        spans=location_sub,
                        size=12,
                        color=palette.text_secondary,
                        max_lines=1,
                        overflow=ft.TextOverflow.ELLIPSIS,
                    ),
                ],
            ),
        )

        # Today's forecast section
        today_header = ft.Row(
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Text(
                    "Today's forecast",
                    size=18,
                    weight=ft.FontWeight.BOLD,
                    color=palette.text_primary,
                ),
                ft.Container(
                    padding=ft.Padding.symmetric(horizontal=14, vertical=7),
                    border_radius=18,
                    bgcolor=palette.header_button_bg,
                    on_click=lambda _: on_open_forecast(),
                    content=ft.Row(
                        spacing=4,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            ft.Text(
                                "See more",
                                size=12,
                                weight=ft.FontWeight.W_600,
                                color=palette.text_primary,
                            ),
                            ft.Icon(
                                ft.Icons.CHEVRON_RIGHT_ROUNDED,
                                size=16,
                                color=palette.text_primary,
                            ),
                        ],
                    ),
                ),
            ],
        )

        hourly_cards: list[ft.Control] = []
        for item in upcoming[:4]:
            hourly_cards.append(
                ft.Container(
                    expand=True,
                    height=120,
                    padding=ft.Padding.symmetric(vertical=14, horizontal=8),
                    border_radius=18,
                    bgcolor=palette.card_bg,
                    border=ft.Border.all(1, palette.card_border),
                    on_click=lambda _: on_open_forecast(),
                    content=ft.Column(
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                        spacing=10,
                        controls=[
                            ft.Text(
                                weather.clock_label(item.time_iso),
                                size=12,
                                weight=ft.FontWeight.W_600,
                                color=palette.text_secondary,
                            ),
                            ft.Container(
                                width=33,
                                height=33,
                                alignment=ft.Alignment.CENTER,
                                content=weather_icon(item.icon_key, palette, size=30),
                            ),
                            ft.Text(
                                format_temp(item.temperature_c, unit),
                                size=17,
                                weight=ft.FontWeight.BOLD,
                                color=palette.text_primary,
                            ),
                        ],
                    ),
                )
            )

        if hourly_cards:
            hourly_cards.extend(ft.Container(expand=True) for _ in range(4 - len(hourly_cards)))
            today_preview = ft.Row(spacing=10, controls=hourly_cards)
        else:
            today_preview = ft.Text(
                "See the precipitation forecast below."
                if chance is not None else "No upcoming hourly forecasts for today.",
                size=13,
                color=palette.text_secondary,
            )

        # Weather details 2x2 grid
        details_section = ft.Column(
            spacing=10,
            controls=[
                ft.Text(
                    "Weather details",
                    size=18,
                    weight=ft.FontWeight.BOLD,
                    color=palette.text_primary,
                ),
                ft.Row(
                    spacing=10,
                    controls=[
                        weather_detail_card(
                            palette,
                            ft.Icons.WB_SUNNY_OUTLINED,
                            palette.sun,
                            "UV index",
                            ("0" if uv == 0 else uv_category(uv)) if uv is not None else "—",
                            interval_caption if uv is not None else None,
                        ),
                        weather_detail_card(
                            palette,
                            ft.Icons.WATER_DROP_ROUNDED,
                            palette.cloud,
                            "Precipitation chance",
                            f"{chance:.0f}%" if chance is not None else "—",
                            interval_caption if chance is not None else None,
                        ),
                    ],
                ),
                ft.Row(
                    spacing=10,
                    controls=[
                        weather_detail_card(
                            palette,
                            ft.Icons.WATER_DROP_OUTLINED,
                            palette.cloud,
                            "Humidity",
                            f"{cur.humidity}%",
                        ),
                        weather_detail_card(
                            palette,
                            ft.Icons.AIR_ROUNDED,
                            palette.cloud,
                            "Wind",
                            f"{round(cur.wind_speed_kmh)} km/h",
                        ),
                    ],
                ),
            ],
        )

        body_controls.extend(
            [
                hero_card,
                today_header,
                today_preview,
                details_section,
                ft.Container(
                    padding=ft.Padding.only(top=4, bottom=12),
                    alignment=ft.Alignment.CENTER,
                    content=ft.Text(
                        "Powered by Open-Meteo",
                        size=12,
                        color=palette.text_secondary,
                    ),
                ),
            ]
        )

    scroll_list = ft.ListView(
        expand=True,
        spacing=16,
        padding=ft.Padding.symmetric(horizontal=16, vertical=16),
        controls=body_controls,
    )

    return ft.RefreshIndicator(
        expand=True,
        color=palette.accent,
        bgcolor=palette.card_bg,
        on_refresh=on_refresh,
        content=scroll_list,
    )
