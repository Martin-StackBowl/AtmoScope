"""Settings screen for AtmoScope."""

from __future__ import annotations

from typing import Callable

import flet as ft

from models import AppSettings
from ui.theme import ThemePalette
from ui.widgets import app_logo, segmented_control


def build_settings_view(
    *,
    palette: ThemePalette,
    settings: AppSettings,
    on_change_appearance: Callable[[str], None],
    on_change_unit: Callable[[str], None],
    on_back: Callable[[], None],
) -> ft.Control:
    """Build the full-page Settings screen."""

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
                        "Settings",
                        size=18,
                        weight=ft.FontWeight.BOLD,
                        color=palette.text_primary,
                    ),
                ],
            ),
        ],
    )

    # ── Appearance ────────────────────────────────────────────────────────────
    appearance_section = ft.Container(
        padding=ft.Padding.all(20),
        border_radius=20,
        bgcolor=palette.card_bg,
        border=ft.Border.all(1, palette.card_border),
        content=ft.Column(
            spacing=12,
            controls=[
                ft.Text(
                    "APPEARANCE",
                    size=11,
                    weight=ft.FontWeight.BOLD,
                    color=palette.accent,
                ),
                segmented_control(
                    options=[
                        ("light", "Light"),
                        ("dark", "Dark"),
                        ("system", "System"),
                    ],
                    selected_value=settings.appearance,
                    on_select=on_change_appearance,
                    palette=palette,
                    height=44,
                ),
            ],
        ),
    )

    # ── Units ─────────────────────────────────────────────────────────────────
    units_section = ft.Container(
        padding=ft.Padding.all(20),
        border_radius=20,
        bgcolor=palette.card_bg,
        border=ft.Border.all(1, palette.card_border),
        content=ft.Column(
            spacing=12,
            controls=[
                ft.Text(
                    "UNITS",
                    size=11,
                    weight=ft.FontWeight.BOLD,
                    color=palette.accent,
                ),
                ft.Text(
                    "Temperature",
                    size=14,
                    weight=ft.FontWeight.W_500,
                    color=palette.text_primary,
                ),
                segmented_control(
                    options=[("C", "°C"), ("F", "°F")],
                    selected_value=settings.unit,
                    on_select=on_change_unit,
                    palette=palette,
                    height=44,
                ),
            ],
        ),
    )

    # ── About ─────────────────────────────────────────────────────────────────
    about_section = ft.Container(
        padding=ft.Padding.all(20),
        border_radius=20,
        bgcolor=palette.card_bg,
        border=ft.Border.all(1, palette.card_border),
        content=ft.Column(
            spacing=0,
            controls=[
                ft.Text(
                    "ABOUT",
                    size=11,
                    weight=ft.FontWeight.BOLD,
                    color=palette.accent,
                ),
                ft.Container(height=16),
                ft.Row(
                    spacing=14,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        app_logo(palette, size=52),
                        ft.Column(
                            spacing=3,
                            controls=[
                                ft.Text(
                                    "AtmoScope",
                                    size=20,
                                    weight=ft.FontWeight.BOLD,
                                    color=palette.text_primary,
                                ),
                                ft.Text(
                                    "A closer look at the sky",
                                    size=13,
                                    color=palette.text_secondary,
                                ),
                            ],
                        ),
                    ],
                ),
                ft.Container(height=16),
                ft.Divider(height=1, color=palette.divider),
                ft.Container(height=14),
                ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    controls=[
                        ft.Text(
                            "Version",
                            size=14,
                            color=palette.text_secondary,
                        ),
                        ft.Text(
                            "1.0.0",
                            size=14,
                            weight=ft.FontWeight.W_600,
                            color=palette.text_primary,
                        ),
                    ],
                ),
                ft.Container(height=10),
                ft.Row(
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    controls=[
                        ft.Text(
                            "Weather data",
                            size=14,
                            color=palette.text_secondary,
                        ),
                        ft.Text(
                            "Open-Meteo",
                            size=14,
                            weight=ft.FontWeight.W_600,
                            color=palette.accent,
                        ),
                    ],
                ),
            ],
        ),
    )

    scroll_list = ft.ListView(
        expand=True,
        spacing=16,
        padding=ft.Padding.symmetric(horizontal=20, vertical=16),
        controls=[
            top_bar,
            ft.Column(
                spacing=2,
                controls=[
                    ft.Text(
                        "Preferences",
                        size=26,
                        weight=ft.FontWeight.BOLD,
                        color=palette.text_primary,
                    ),
                    ft.Text(
                        "Customise your AtmoScope experience.",
                        size=14,
                        color=palette.text_secondary,
                    ),
                ],
            ),
            appearance_section,
            units_section,
            about_section,
        ],
    )

    return ft.Container(
        expand=True,
        gradient=ft.LinearGradient(
            begin=ft.Alignment.TOP_CENTER,
            end=ft.Alignment.BOTTOM_CENTER,
            colors=[palette.bg_top, palette.bg_bottom],
        ),
        content=scroll_list,
    )
