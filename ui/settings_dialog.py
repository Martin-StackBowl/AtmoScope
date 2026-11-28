"""Settings modal dialog for AtmoScope."""

from __future__ import annotations

from typing import Callable

import flet as ft

from models import AppSettings
from ui.theme import ThemePalette
from ui.widgets import segmented_control


def build_settings_dialog(
    *,
    palette: ThemePalette,
    settings: AppSettings,
    on_change_appearance: Callable[[str], None],
    on_change_unit: Callable[[str], None],
    on_close: Callable[[], None],
) -> ft.AlertDialog:
    """Build the Settings modal dialog matching the AtmoScope design."""
    content = ft.Container(
        width=320,
        padding=ft.Padding.only(top=4),
        content=ft.Column(
            tight=True,
            spacing=16,
            controls=[
                ft.Column(
                    spacing=8,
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
                ft.Column(
                    spacing=8,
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
                ft.Column(
                    spacing=4,
                    controls=[
                        ft.Text(
                            "ABOUT",
                            size=11,
                            weight=ft.FontWeight.BOLD,
                            color=palette.accent,
                        ),
                        ft.Text(
                            "AtmoScope",
                            size=15,
                            weight=ft.FontWeight.BOLD,
                            color=palette.text_primary,
                        ),
                        ft.Text(
                            "Version 1.0.0 · Weather data by Open-Meteo",
                            size=12,
                            color=palette.text_secondary,
                        ),
                    ],
                ),
                ft.Container(
                    height=48,
                    border_radius=24,
                    bgcolor=palette.pill_selected_bg,
                    alignment=ft.Alignment.CENTER,
                    on_click=lambda _: on_close(),
                    content=ft.Text(
                        "Close",
                        size=15,
                        weight=ft.FontWeight.W_600,
                        color=palette.pill_selected_text,
                    ),
                ),
            ],
        ),
    )

    return ft.AlertDialog(
        modal=True,
        bgcolor=palette.card_bg,
        shape=ft.RoundedRectangleBorder(radius=24),
        title=ft.Text(
            "Settings",
            size=22,
            weight=ft.FontWeight.BOLD,
            color=palette.text_primary,
        ),
        content=content,
    )
