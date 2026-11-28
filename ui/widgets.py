"""Reusable UI components for AtmoScope."""

from __future__ import annotations

from typing import Callable

import flet as ft

from ui.theme import ThemePalette


def weather_icon(icon_key: str, palette: ThemePalette, size: float = 36) -> ft.Control:
    """Render a clean weather icon matching the AtmoScope visual style."""
    if icon_key == "clear_day":
        return ft.Icon(ft.Icons.WB_SUNNY_ROUNDED, color=palette.sun, size=size)

    if icon_key == "clear_night":
        return ft.Icon(ft.Icons.NIGHTLIGHT_ROUND, color=palette.sun, size=size * 0.9)

    if icon_key in ("partly_cloudy", "partly_cloudy_night"):
        sun_size = size * 0.44
        cloud_size = size * 0.85
        return ft.Container(
            width=size,
            height=size,
            content=ft.Stack(
                controls=[
                    ft.Container(
                        left=size * 0.1,
                        top=size * 0.04,
                        width=sun_size,
                        height=sun_size,
                        border_radius=sun_size / 2,
                        bgcolor=palette.sun,
                    )
                    if icon_key == "partly_cloudy"
                    else ft.Container(
                        left=size * 0.08,
                        top=size * 0.02,
                        content=ft.Icon(
                            ft.Icons.NIGHTLIGHT_ROUND,
                            color=palette.sun,
                            size=sun_size,
                        ),
                    ),
                    ft.Container(
                        left=size * 0.12,
                        top=size * 0.14,
                        content=ft.Icon(
                            ft.Icons.CLOUD_ROUNDED,
                            color=palette.cloud,
                            size=cloud_size,
                        ),
                    ),
                ]
            ),
        )

    if icon_key == "cloudy":
        return ft.Icon(ft.Icons.CLOUD_ROUNDED, color=palette.cloud, size=size)

    if icon_key == "fog":
        return ft.Icon(
            ft.Icons.CLOUD_QUEUE_ROUNDED, color=palette.text_secondary, size=size
        )

    if icon_key == "rain":
        cloud_size = size * 0.72
        drop_size = size * 0.28
        return ft.Container(
            width=size,
            height=size,
            content=ft.Stack(
                controls=[
                    ft.Container(
                        left=(size - cloud_size) / 2,
                        top=0,
                        content=ft.Icon(
                            ft.Icons.CLOUD_ROUNDED,
                            color=palette.cloud,
                            size=cloud_size,
                        ),
                    ),
                    ft.Container(
                        left=size * 0.22,
                        top=size * 0.66,
                        content=ft.Icon(
                            ft.Icons.WATER_DROP_ROUNDED,
                            color=palette.cloud,
                            size=drop_size,
                        ),
                    ),
                    ft.Container(
                        left=size * 0.48,
                        top=size * 0.66,
                        content=ft.Icon(
                            ft.Icons.WATER_DROP_ROUNDED,
                            color=palette.cloud,
                            size=drop_size,
                        ),
                    ),
                ]
            ),
        )

    if icon_key == "snow":
        return ft.Icon(ft.Icons.AC_UNIT_ROUNDED, color=palette.accent, size=size)

    if icon_key == "thunder":
        return ft.Icon(ft.Icons.THUNDERSTORM_ROUNDED, color=palette.sun, size=size)

    return ft.Icon(ft.Icons.CLOUD_ROUNDED, color=palette.cloud, size=size)


def app_logo(palette: ThemePalette, size: float = 44) -> ft.Control:
    """Circular AtmoScope brand badge."""
    return ft.Container(
        width=size,
        height=size,
        border_radius=size / 2,
        bgcolor=palette.hero_card_top,
        alignment=ft.Alignment.CENTER,
        content=weather_icon("partly_cloudy", palette, size=size * 0.62),
    )


def segmented_control(
    options: list[tuple[str, str]],
    selected_value: str,
    on_select: Callable[[str], None],
    palette: ThemePalette,
    height: float = 46,
) -> ft.Control:
    """Pill-shaped segmented toggle matching Forecast and Settings mockups."""
    items: list[ft.Control] = []
    for value, label in options:
        is_selected = value == selected_value
        items.append(
            ft.Container(
                expand=True,
                height=height - 8,
                border_radius=(height - 8) / 2,
                bgcolor=palette.pill_selected_bg if is_selected else ft.Colors.TRANSPARENT,
                alignment=ft.Alignment.CENTER,
                on_click=lambda _, v=value: on_select(v),
                content=ft.Text(
                    label,
                    size=14,
                    weight=ft.FontWeight.W_600 if is_selected else ft.FontWeight.W_500,
                    color=(
                        palette.pill_selected_text
                        if is_selected
                        else palette.text_primary
                    ),
                ),
            )
        )

    return ft.Container(
        height=height,
        padding=ft.Padding.all(4),
        border_radius=height / 2,
        bgcolor=palette.segment_bg,
        border=ft.Border.all(1, palette.card_border),
        content=ft.Row(controls=items, spacing=4),
    )
