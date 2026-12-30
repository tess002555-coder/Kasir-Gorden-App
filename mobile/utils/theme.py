"""
utils/theme.py
──────────────
Tema Pine-and-Stone (Terang & Gelap) untuk Kasir Gorden Mobile (Flet 0.86+).
Selaras dengan aplikasi Desktop: tenang, bersih, tanpa warna neon & tanpa emoji.
"""

import os
import flet as ft
from database.db import resolve_asset_path, simpan_theme_mode

MOBILE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS_DIR = os.path.join(MOBILE_DIR, "assets")

LIGHT_TOKENS: dict[str, str] = {
    "bg_app": "#F4F3EE",
    "bg_surface": "#FFFFFF",
    "bg_subtle": "#EFECE4",
    "bg_input": "#FAF9F6",
    "border": "#E2DFD5",
    "border_strong": "#CEC9BC",
    "text": "#1B1E1C",
    "text_secondary": "#545B56",
    "text_muted": "#7A827C",
    "accent": "#2A5C48",
    "accent_hover": "#214A3A",
    "accent_soft": "#E4EFEA",
    "accent_text": "#1E4636",
    "danger": "#A83834",
    "danger_soft": "#F9EAEA",
    "success": "#2A5C48",
    "appbar_bg": "#FFFFFF",
    "appbar_fg": "#1B1E1C",
}

DARK_TOKENS: dict[str, str] = {
    "bg_app": "#141715",
    "bg_surface": "#1C201E",
    "bg_subtle": "#232825",
    "bg_input": "#171A18",
    "border": "#2B312E",
    "border_strong": "#3B433F",
    "text": "#ECEEEB",
    "text_secondary": "#AEB5B0",
    "text_muted": "#7C847E",
    "accent": "#4E8A72",
    "accent_hover": "#5B9B81",
    "accent_soft": "#20322B",
    "accent_text": "#9BC7B5",
    "danger": "#D96B66",
    "danger_soft": "#342020",
    "success": "#63A689",
    "appbar_bg": "#1C201E",
    "appbar_fg": "#ECEEEB",
}


def is_dark(page: ft.Page) -> bool:
    return page.theme_mode == ft.ThemeMode.DARK


def get_tokens(page: ft.Page) -> dict[str, str]:
    return DARK_TOKENS if is_dark(page) else LIGHT_TOKENS


def apply_theme(page: ft.Page, mode: str, persist: bool = True) -> dict[str, str]:
    """Menerapkan tema Terang atau Gelap Pine-and-Stone ke halaman Flet."""
    normalized = "dark" if str(mode or "").strip().lower() == "dark" else "light"
    tokens = DARK_TOKENS if normalized == "dark" else LIGHT_TOKENS

    page.theme = ft.Theme(
        color_scheme_seed=LIGHT_TOKENS["accent"],
        use_material3=True,
        visual_density=ft.VisualDensity.COMFORTABLE,
    )
    page.dark_theme = ft.Theme(
        color_scheme_seed=DARK_TOKENS["accent"],
        use_material3=True,
        visual_density=ft.VisualDensity.COMFORTABLE,
    )
    page.theme_mode = ft.ThemeMode.DARK if normalized == "dark" else ft.ThemeMode.LIGHT
    page.bgcolor = tokens["bg_app"]

    if persist:
        try:
            simpan_theme_mode(normalized)
        except Exception as ex:
            print(f"[Theme] Gagal menyimpan preferensi tema: {ex}")

    return tokens


def toggle_theme(page: ft.Page) -> str:
    """Mengganti mode Terang <-> Gelap, menyimpan ke DB, lalu membangun ulang route aktif."""
    new_mode = "light" if is_dark(page) else "dark"
    apply_theme(page, new_mode, persist=True)
    if isinstance(page.data, dict):
        rebuild = page.data.get("rebuild_route")
        if callable(rebuild):
            rebuild()
    return new_mode


def asset_src(raw_path: str) -> str:
    """Konversi path file gambar ke src Flet (relatif terhadap assets_dir bila di dalam mobile/assets/)."""
    abs_path = resolve_asset_path(raw_path)
    if not abs_path:
        return ""
    norm_assets = os.path.normcase(os.path.abspath(ASSETS_DIR))
    norm_target = os.path.normcase(os.path.abspath(abs_path))
    if norm_target.startswith(norm_assets + os.sep):
        rel = os.path.relpath(abs_path, ASSETS_DIR)
        return rel.replace("\\", "/")
    return abs_path


def get_file_picker(page: ft.Page) -> ft.FilePicker:
    """Mengembalikan instance ft.FilePicker tunggal yang terdaftar di page.services."""
    if not isinstance(page.data, dict):
        page.data = {}
    picker = page.data.get("file_picker")
    if picker is None:
        picker = ft.FilePicker()
        if picker not in page.services:
            page.services.append(picker)
        page.data["file_picker"] = picker
    return picker


def card_container(
    content: ft.Control,
    tokens: dict[str, str],
    padding=16,
    radius: int = 14,
    on_click=None,
    expand: bool = False,
) -> ft.Container:
    """Kartu standar Pine-and-Stone dengan border tipis tanpa shadow neon."""
    return ft.Container(
        content=content,
        bgcolor=tokens["bg_surface"],
        border=ft.Border.all(1, tokens["border"]),
        border_radius=radius,
        padding=padding,
        on_click=on_click,
        ink=on_click is not None,
        expand=expand,
    )


def surface_app_bar(
    title: str,
    tokens: dict[str, str],
    leading=None,
    actions=None,
) -> ft.AppBar:
    """AppBar bersih selaras dengan surface Light/Dark."""
    return ft.AppBar(
        leading=leading,
        title=ft.Text(
            title,
            color=tokens["appbar_fg"],
            weight=ft.FontWeight.W_700,
            size=17,
        ),
        bgcolor=tokens["appbar_bg"],
        elevation=0,
        automatically_imply_leading=False,
        actions=actions or [],
    )
