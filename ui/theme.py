"""Color palettes and theme helpers for AtmoScope."""

from __future__ import annotations

from dataclasses import dataclass

import flet as ft


@dataclass(frozen=True)
class ThemePalette:
    """Color tokens for light and dark appearance modes."""

    is_dark: bool
    bg_top: str
    bg_bottom: str
    text_primary: str
    text_secondary: str
    accent: str
    header_button_bg: str
    pill_selected_bg: str
    pill_selected_text: str
    card_bg: str
    card_border: str
    hero_card_top: str
    hero_card_bottom: str
    hero_divider: str
    highlight_row_bg: str
    segment_bg: str
    divider: str
    sun: str
    cloud: str
    error_bg: str
    error_text: str


LIGHT_PALETTE = ThemePalette(
    is_dark=False,
    bg_top="#EDF4FB",
    bg_bottom="#F7FAFD",
    text_primary="#0B3553",
    text_secondary="#485C70",
    accent="#0E6A8C",
    header_button_bg="#CADCEB",
    pill_selected_bg="#0B3553",
    pill_selected_text="#FFFFFF",
    card_bg="#FFFFFF",
    card_border="#D6E2ED",
    hero_card_top="#E4EFF9",
    hero_card_bottom="#DCEAF7",
    hero_divider="#90A8BE",
    highlight_row_bg="#EAF3FA",
    segment_bg="#EDF4FB",
    divider="#D8E5F0",
    sun="#F59E0B",
    cloud="#0E7C9B",
    error_bg="#FEE2E2",
    error_text="#991B1B",
)

DARK_PALETTE = ThemePalette(
    is_dark=True,
    bg_top="#0B1928",
    bg_bottom="#102235",
    text_primary="#F0F6FC",
    text_secondary="#9BB0C5",
    accent="#38BDF8",
    header_button_bg="#193754",
    pill_selected_bg="#1B567D",
    pill_selected_text="#FFFFFF",
    card_bg="#152B42",
    card_border="#1F3B58",
    hero_card_top="#193754",
    hero_card_bottom="#132B42",
    hero_divider="#49657E",
    highlight_row_bg="#1D3D5C",
    segment_bg="#102235",
    divider="#244360",
    sun="#FBBF24",
    cloud="#38BDF8",
    error_bg="#451A1A",
    error_text="#FCA5A5",
)


def resolve_palette(appearance: str, page: ft.Page) -> ThemePalette:
    """Resolve active ThemePalette from user appearance setting and system brightness."""
    if appearance == "dark":
        return DARK_PALETTE
    if appearance == "light":
        return LIGHT_PALETTE
    # "system"
    if page.platform_brightness == ft.Brightness.DARK:
        return DARK_PALETTE
    return LIGHT_PALETTE
