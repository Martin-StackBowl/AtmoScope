"""Reusable UI components for AtmoScope."""

from __future__ import annotations

from typing import Callable, Optional

import flet as ft

from models import Location
from ui.theme import ThemePalette


def weather_hero_card(
    palette: ThemePalette,
    *,
    icon_key: str,
    temperature: str,
    condition: str,
    feels_like: str,
    header: ft.Control | None = None,
    low_temperature: str | None = None,
) -> ft.Container:
    temperature_size = 62 if low_temperature is None else 32
    primary_temperature = ft.Text(
        temperature,
        size=temperature_size,
        weight=ft.FontWeight.BOLD,
        color=palette.text_primary,
    )
    temperatures: ft.Control = primary_temperature
    if low_temperature is not None:
        temperatures = ft.Semantics(
            label=f"High {temperature}, low {low_temperature}",
            exclude_semantics=True,
            content=ft.Row(
                spacing=8,
                wrap=True,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    primary_temperature,
                    ft.Text(low_temperature, size=temperature_size, color=palette.text_secondary),
                ],
            ),
        )
    return ft.Container(
        padding=20,
        border_radius=24,
        gradient=ft.LinearGradient(
            begin=ft.Alignment.TOP_LEFT,
            end=ft.Alignment.BOTTOM_RIGHT,
            colors=[palette.hero_card_top, palette.hero_card_bottom],
        ),
        border=ft.Border.all(1, palette.card_border),
        content=ft.Column(
            spacing=14,
            controls=[
                ft.Row(
                    alignment=ft.MainAxisAlignment.END,
                    vertical_alignment=ft.CrossAxisAlignment.START,
                    controls=[
                        *([ft.Container(expand=True, content=header)] if header is not None else []),
                        ft.Container(
                            width=68,
                            height=68,
                            content=weather_icon(icon_key, palette, size=56),
                        ),
                    ],
                ),
                ft.Row(
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=0,
                    controls=[
                        ft.Container(
                            expand=True,
                            alignment=ft.Alignment.CENTER_LEFT,
                            padding=ft.Padding.only(right=18),
                            content=temperatures,
                        ),
                        ft.Container(width=1, height=44, bgcolor=palette.hero_divider),
                        ft.Container(
                            expand=True,
                            padding=ft.Padding.only(left=18),
                            content=ft.Column(
                                spacing=2,
                                tight=True,
                                controls=[
                                    ft.Text(
                                        condition,
                                        size=18,
                                        weight=ft.FontWeight.BOLD,
                                        color=palette.text_primary,
                                        max_lines=2,
                                        overflow=ft.TextOverflow.ELLIPSIS,
                                    ),
                                    ft.Text(
                                        feels_like,
                                        size=13,
                                        weight=ft.FontWeight.W_500,
                                        color=palette.text_secondary,
                                    ),
                                ],
                            ),
                        ),
                    ],
                ),
            ],
        ),
    )


def weather_detail_card(
    palette: ThemePalette,
    icon: ft.IconData,
    icon_color: str,
    label: str,
    value: str,
    caption: str | None = None,
) -> ft.Container:
    details = [
        ft.Text(label, size=11, weight=ft.FontWeight.W_500, color=palette.text_secondary),
        ft.Text(value, size=14, weight=ft.FontWeight.BOLD, color=palette.text_primary),
    ]
    if caption is not None:
        details.append(ft.Text(caption, size=11, color=palette.text_secondary))

    return ft.Container(
        expand=True,
        padding=ft.Padding.symmetric(horizontal=14, vertical=12),
        border_radius=18,
        bgcolor=palette.card_bg,
        border=ft.Border.all(1, palette.card_border),
        content=ft.Row(
            spacing=10,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Icon(icon, color=icon_color, size=22),
                ft.Column(spacing=1, expand=True, controls=details),
            ],
        ),
    )


def weather_icon(icon_key: str, palette: ThemePalette, size: float = 36) -> ft.Control:
    """Render a weather icon — M3 glyphs for single-colour conditions,
    SVG assets for multi-colour composites."""
    mode = "darkmode" if palette.is_dark else "lightmode"

    def _svg(name: str) -> ft.Control:
        return ft.Image(
            src=f"weather_icons/{mode}/{name}_{mode}.svg",
            width=size * 1.2,
            height=size * 1.2,
            fit=ft.BoxFit.CONTAIN,
        )

    if icon_key == "clear_day":
        return ft.Image(
            src=f"weather_icons/{mode}/clear_day_{mode}.svg",
            width=size * 1.1,
            height=size * 1.1,
            fit=ft.BoxFit.CONTAIN,
        )

    if icon_key == "clear_night":
        return ft.Icon(ft.Icons.NIGHTLIGHT_ROUND, color=palette.sun, size=size * 0.9)

    if icon_key == "partly_cloudy":
        return _svg("partly_cloudy_day")

    if icon_key == "partly_cloudy_night":
        return ft.Image(
            src=f"weather_icons/{mode}/partly_cloudy_night_{mode}.svg",
            width=size * 1.0,
            height=size * 1.0,
            fit=ft.BoxFit.CONTAIN,
        )

    if icon_key == "cloudy":
        return ft.Icon(ft.Icons.CLOUD_ROUNDED, color=palette.cloud, size=size)

    if icon_key == "fog":
        return ft.Icon(ft.Icons.FOGGY, color=palette.cloud, size=size)

    if icon_key == "rain_light":
        return _svg("rainy_light")

    if icon_key == "rain":
        return _svg("rainy")

    if icon_key == "rain_heavy":
        return _svg("rainy_heavy")

    if icon_key == "freezing_rain_light":
        return _svg("freezing_rain_light")

    if icon_key == "freezing_rain":
        return _svg("freezing_rain")

    if icon_key == "drizzle_light":
        return _svg("drizzle_light")

    if icon_key == "drizzle":
        return _svg("drizzle")

    if icon_key == "drizzle_heavy":
        return _svg("drizzle_heavy")

    if icon_key == "freezing_drizzle_light":
        return _svg("freezing_drizzle_light")

    if icon_key == "freezing_drizzle":
        return _svg("freezing_drizzle")

    if icon_key == "snow":
        return ft.Icon(ft.Icons.SNOWING, color=palette.cloud, size=size)

    if icon_key == "snow_showers":
        return ft.Icon(ft.Icons.CLOUDY_SNOWING, color=palette.cloud, size=size)

    if icon_key == "thunder":
        return _svg("thunderstorm")

    if icon_key == "thunder_hail_light":
        return _svg("thunderstorm_hail_light")

    if icon_key == "thunder_hail":
        return _svg("thunderstorm_hail")

    # fallback
    return ft.Icon(ft.Icons.HELP_OUTLINE, color=palette.cloud, size=size)


def app_logo(palette: ThemePalette, size: float = 44) -> ft.Control:
    """AtmoScope brand icon — rendered directly (transparent PNG, no clipping needed)."""
    return ft.Image(
        src="icon.png",
        width=size,
        height=size,
        fit=ft.BoxFit.CONTAIN,
    )


def navigation_top_bar(
    title: str,
    palette: ThemePalette,
    on_back: Callable[[], None],
    *,
    back_tooltip: str,
    bottom_padding: int = 0,
    title_size: int = 20,
    title_weight: ft.FontWeight = ft.FontWeight.BOLD,
    title_max_lines: int = 1,
) -> ft.Container:
    return ft.Container(
        padding=ft.Padding.only(top=16, right=16, bottom=bottom_padding),
        bgcolor=palette.bg_top,
        content=ft.Row(
            spacing=8,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.IconButton(
                    icon=ft.Icons.ARROW_BACK_ROUNDED,
                    icon_color=palette.text_primary,
                    icon_size=24,
                    width=48,
                    height=48,
                    alignment=ft.Alignment.CENTER_LEFT,
                    # The icon glyph has 3 dp of space inside its left edge.
                    padding=ft.Padding.only(left=13),
                    tooltip=back_tooltip,
                    on_click=lambda _: on_back(),
                ),
                ft.Text(
                    title,
                    expand=True,
                    size=title_size,
                    weight=title_weight,
                    color=palette.text_primary,
                    max_lines=title_max_lines,
                    overflow=ft.TextOverflow.ELLIPSIS,
                ),
            ],
        ),
    )


def scroll_edge_divider(scroll_list: ft.ListView, palette: ThemePalette) -> ft.Container:
    """Show the header edge once the list has scrolled past its top padding."""
    divider = ft.Container(height=1, bgcolor=palette.divider, opacity=0)

    async def update_divider(event: ft.OnScrollEvent) -> None:
        opacity = 1 if event.pixels - event.min_scroll_extent >= 16 else 0
        if divider.opacity != opacity:
            divider.opacity = opacity
            divider.update()

    scroll_list.on_scroll = update_divider
    return divider


def segmented_control(
    options: list[tuple[str, str]],
    selected_value: str,
    on_select: Callable[[str], None],
    palette: ThemePalette,
    height: float = 46,
    *,
    bgcolor: str | None = None,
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
        bgcolor=palette.segment_bg if bgcolor is None else bgcolor,
        border=ft.Border.all(1, palette.card_border),
        content=ft.Row(controls=items, spacing=4),
    )
