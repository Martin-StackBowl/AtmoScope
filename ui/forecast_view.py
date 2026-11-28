"""Forecast screen UI (Hourly and 7-day views) for AtmoScope."""

from __future__ import annotations

from typing import Awaitable, Callable

import flet as ft

from models import AppSettings, WeatherData
from services.storage import format_temp
from ui.theme import ThemePalette
from ui.widgets import segmented_control, weather_icon


def build_forecast_view(
    *,
    palette: ThemePalette,
    settings: AppSettings,
    weather: WeatherData,
    selected_tab: str,
    on_tab_change: Callable[[str], None],
    on_back: Callable[[], None],
    on_refresh: Callable[[], Awaitable[None]],
) -> ft.Control:
    """Build the scrollable, pull-to-refresh Forecast screen."""
    unit = settings.unit

    top_bar = ft.Row(
        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        controls=[
            ft.Row(
                spacing=6,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.IconButton(
                        icon=ft.Icons.ARROW_BACK_IOS_NEW_ROUNDED,
                        icon_color=palette.text_primary,
                        icon_size=18,
                        tooltip="Back to Home",
                        on_click=lambda _: on_back(),
                    ),
                    ft.Text(
                        "Weather forecast",
                        size=18,
                        weight=ft.FontWeight.BOLD,
                        color=palette.text_primary,
                    ),
                ],
            ),
            ft.Row(
                spacing=4,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Icon(
                        ft.Icons.LOCATION_ON_OUTLINED,
                        color=palette.accent,
                        size=16,
                    ),
                    ft.Text(
                        weather.location.name,
                        size=13,
                        weight=ft.FontWeight.W_600,
                        color=palette.accent,
                    ),
                ],
            ),
        ],
    )

    heading = ft.Column(
        spacing=2,
        controls=[
            ft.Text(
                "Your forecast",
                size=26,
                weight=ft.FontWeight.BOLD,
                color=palette.text_primary,
            ),
            ft.Text(
                "Understand how the weather will change.",
                size=14,
                color=palette.text_secondary,
            ),
        ],
    )

    tab_toggle = segmented_control(
        options=[("hourly", "Hourly"), ("daily", "7 days")],
        selected_value=selected_tab,
        on_select=on_tab_change,
        palette=palette,
    )

    rows: list[ft.Control] = []
    if selected_tab == "hourly":
        section_header = ft.Text(
            "Hourly forecast",
            size=17,
            weight=ft.FontWeight.BOLD,
            color=palette.text_primary,
        )
        hourly_list = weather.hourly[:12]
        for idx, item in enumerate(hourly_list):
            time_display = (
                f"{item.time_iso.split('T')[-1][:5]} · Now"
                if item.hour_label == "Now" and "T" in item.time_iso
                else item.hour_label
            )
            rows.append(
                ft.Container(
                    padding=ft.Padding.symmetric(horizontal=18, vertical=14),
                    content=ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            ft.Column(
                                spacing=2,
                                controls=[
                                    ft.Text(
                                        time_display,
                                        size=15,
                                        weight=ft.FontWeight.BOLD,
                                        color=palette.text_primary,
                                    ),
                                    ft.Text(
                                        item.condition,
                                        size=12,
                                        color=palette.text_secondary,
                                    ),
                                ],
                            ),
                            ft.Row(
                                spacing=16,
                                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                controls=[
                                    ft.Container(
                                        width=28,
                                        height=28,
                                        alignment=ft.Alignment.CENTER,
                                        content=weather_icon(item.icon_key, palette, size=28),
                                    ),
                                    ft.Container(
                                        width=46,
                                        alignment=ft.Alignment.CENTER_RIGHT,
                                        content=ft.Text(
                                            format_temp(item.temperature_c, unit),
                                            size=19,
                                            weight=ft.FontWeight.BOLD,
                                            color=palette.text_primary,
                                        ),
                                    ),
                                ],
                            ),
                        ],
                    ),
                )
            )
            if idx < len(hourly_list) - 1:
                rows.append(
                    ft.Container(
                        padding=ft.Padding.symmetric(horizontal=18),
                        content=ft.Divider(height=1, color=palette.divider),
                    )
                )
    else:
        section_header = ft.Row(
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Text(
                    "7-day forecast",
                    size=17,
                    weight=ft.FontWeight.BOLD,
                    color=palette.text_primary,
                ),
                ft.Text(
                    "High / Low",
                    size=12,
                    color=palette.text_secondary,
                ),
            ],
        )
        for idx, item in enumerate(weather.daily):
            is_today = idx == 0
            rows.append(
                ft.Container(
                    padding=ft.Padding.symmetric(horizontal=18, vertical=14),
                    border_radius=18 if is_today else 0,
                    bgcolor=palette.highlight_row_bg if is_today else ft.Colors.TRANSPARENT,
                    content=ft.Row(
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            ft.Column(
                                spacing=2,
                                controls=[
                                    ft.Text(
                                        item.day_label,
                                        size=15,
                                        weight=ft.FontWeight.BOLD,
                                        color=palette.text_primary,
                                    ),
                                    ft.Text(
                                        item.condition,
                                        size=12,
                                        color=palette.text_secondary,
                                    ),
                                ],
                            ),
                            ft.Row(
                                spacing=16,
                                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                controls=[
                                    ft.Container(
                                        width=28,
                                        height=28,
                                        alignment=ft.Alignment.CENTER,
                                        content=weather_icon(item.icon_key, palette, size=28),
                                    ),
                                    ft.Row(
                                        spacing=8,
                                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                                        controls=[
                                            ft.Text(
                                                format_temp(item.temp_max_c, unit),
                                                size=17,
                                                weight=ft.FontWeight.BOLD,
                                                color=palette.text_primary,
                                            ),
                                            ft.Text(
                                                format_temp(item.temp_min_c, unit),
                                                size=15,
                                                color=palette.text_secondary,
                                            ),
                                        ],
                                    ),
                                ],
                            ),
                        ],
                    ),
                )
            )
            if idx < len(weather.daily) - 1 and not is_today:
                rows.append(
                    ft.Container(
                        padding=ft.Padding.symmetric(horizontal=18),
                        content=ft.Divider(height=1, color=palette.divider),
                    )
                )

    forecast_card = ft.Container(
        padding=ft.Padding.all(6),
        border_radius=24,
        bgcolor=palette.card_bg,
        border=ft.Border.all(1, palette.card_border),
        content=ft.Column(spacing=0, controls=rows),
    )

    scroll_list = ft.ListView(
        expand=True,
        spacing=16,
        padding=ft.Padding.symmetric(horizontal=16, vertical=16),
        controls=[
            top_bar,
            heading,
            tab_toggle,
            section_header,
            forecast_card,
            ft.Container(
                padding=ft.Padding.only(top=4, bottom=12),
                alignment=ft.Alignment.CENTER,
                content=ft.Text(
                    "Powered by Open-Meteo",
                    size=12,
                    color=palette.text_secondary,
                ),
            ),
        ],
    )

    return ft.RefreshIndicator(
        expand=True,
        color=palette.accent,
        bgcolor=palette.card_bg,
        on_refresh=on_refresh,
        content=scroll_list,
    )
