"""
views/dashboard_view.py
───────────────────────
Halaman Dashboard Utama Pine-and-Stone — Kasir Gorden Mobile (Flet 0.86+)
"""

from datetime import datetime
import threading
import flet as ft
from database.db import ambil_toko_settings, get_connection
from utils.theme import card_container, get_tokens, is_dark, surface_app_bar, toggle_theme


def _fetch_stats() -> dict:
    """Query ringkasan statistik dari database (dijalankan di thread)."""
    stats = {"total_pesanan": 0, "total_omzet": 0, "pesanan_hari_ini": 0}
    conn = None
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*), COALESCE(SUM(total_bayar), 0) FROM pesanan")
        row = cursor.fetchone()
        stats["total_pesanan"] = row[0] or 0
        stats["total_omzet"] = row[1] or 0

        hari_ini = datetime.now().strftime("%Y-%m-%d")
        cursor.execute(
            "SELECT COUNT(*) FROM pesanan WHERE tanggal LIKE ?",
            (f"{hari_ini}%",),
        )
        stats["pesanan_hari_ini"] = cursor.fetchone()[0] or 0
    except Exception as ex:
        print(f"[Dashboard] Stats error: {ex}")
    finally:
        if conn:
            conn.close()
    return stats


def dashboard_view(page: ft.Page) -> ft.View:
    """Membangun dan mengembalikan View Dashboard."""
    t = get_tokens(page)
    dark = is_dark(page)

    store_name = ""
    try:
        store_name = ambil_toko_settings().get("nama_toko", "").strip()
    except Exception:
        pass

    lbl_total_pesanan = ft.Text("...", size=24, weight=ft.FontWeight.W_700, color=t["text"])
    lbl_omzet = ft.Text("...", size=22, weight=ft.FontWeight.W_700, color=t["accent_text"])
    lbl_hari_ini = ft.Text("...", size=24, weight=ft.FontWeight.W_700, color=t["text"])

    async def _apply_stats(stats: dict) -> None:
        omzet_fmt = f"Rp {stats['total_omzet']:,}".replace(",", ".")
        lbl_total_pesanan.value = str(stats["total_pesanan"])
        lbl_omzet.value = omzet_fmt
        lbl_hari_ini.value = str(stats["pesanan_hari_ini"])
        try:
            page.update()
        except Exception:
            pass

    def _load_stats() -> None:
        stats = _fetch_stats()
        try:
            page.run_task(_apply_stats, stats)
        except Exception:
            pass

    threading.Thread(target=_load_stats, daemon=True).start()

    def do_logout(e):
        page.run_task(page.push_route, "/login")

    app_bar = surface_app_bar(
        title=store_name or "Kasir Gorden App",
        tokens=t,
        leading=ft.Container(
            content=ft.Image(
                src="app_logo.png",
                width=28,
                height=28,
                fit=ft.BoxFit.CONTAIN,
                border_radius=6,
            ),
            alignment=ft.Alignment.CENTER,
            padding=ft.Padding.only(left=8),
        ),
        actions=[
            ft.IconButton(
                icon=ft.Icons.LIGHT_MODE_OUTLINED if dark else ft.Icons.DARK_MODE_OUTLINED,
                icon_color=t["text_secondary"],
                tooltip="Ganti Tema",
                on_click=lambda e: toggle_theme(page),
            ),
            ft.IconButton(
                icon=ft.Icons.LOGOUT_ROUNDED,
                icon_color=t["danger"],
                tooltip="Keluar",
                on_click=do_logout,
            ),
        ],
    )

    def stat_card(label: str, value_widget: ft.Text, icon) -> ft.Container:
        return card_container(
            content=ft.Column(
                controls=[
                    ft.Row(
                        controls=[
                            ft.Text(label, size=12, color=t["text_secondary"], weight=ft.FontWeight.W_500, expand=True),
                            ft.Icon(icon, size=16, color=t["accent"]),
                        ],
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    value_widget,
                ],
                spacing=6,
            ),
            tokens=t,
            padding=14,
            radius=14,
            expand=True,
        )

    stats_row = ft.Row(
        controls=[
            stat_card("Total Pesanan", lbl_total_pesanan, ft.Icons.RECEIPT_LONG_OUTLINED),
            stat_card("Hari Ini", lbl_hari_ini, ft.Icons.TODAY_OUTLINED),
        ],
        spacing=10,
    )

    omzet_card = card_container(
        content=ft.Row(
            controls=[
                ft.Container(
                    content=ft.Icon(ft.Icons.PAYMENTS_OUTLINED, color=t["accent"], size=22),
                    width=44,
                    height=44,
                    border_radius=12,
                    bgcolor=t["accent_soft"],
                    alignment=ft.Alignment.CENTER,
                ),
                ft.Column(
                    controls=[
                        ft.Text("Total Omzet", size=12, color=t["text_secondary"]),
                        lbl_omzet,
                    ],
                    spacing=2,
                    expand=True,
                ),
            ],
            spacing=14,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        tokens=t,
        padding=ft.Padding.symmetric(horizontal=16, vertical=14),
        radius=14,
    )

    def menu_tile(label: str, subtitle: str, icon, route: str) -> ft.Container:
        return card_container(
            content=ft.Column(
                controls=[
                    ft.Container(
                        content=ft.Icon(icon, color=t["accent"], size=22),
                        width=44,
                        height=44,
                        border_radius=12,
                        bgcolor=t["accent_soft"],
                        alignment=ft.Alignment.CENTER,
                    ),
                    ft.Column(
                        controls=[
                            ft.Text(
                                label,
                                size=13,
                                weight=ft.FontWeight.W_600,
                                color=t["text"],
                            ),
                            ft.Text(
                                subtitle,
                                size=11,
                                color=t["text_muted"],
                            ),
                        ],
                        spacing=1,
                    ),
                ],
                spacing=10,
            ),
            tokens=t,
            padding=14,
            radius=14,
            expand=True,
            on_click=lambda e, r=route: page.run_task(page.push_route, r),
        )

    def menu_row_full(label: str, subtitle: str, icon, route: str) -> ft.Container:
        return card_container(
            content=ft.Row(
                controls=[
                    ft.Container(
                        content=ft.Icon(icon, color=t["accent"], size=22),
                        width=44,
                        height=44,
                        border_radius=12,
                        bgcolor=t["accent_soft"],
                        alignment=ft.Alignment.CENTER,
                    ),
                    ft.Column(
                        controls=[
                            ft.Text(label, size=14, weight=ft.FontWeight.W_600, color=t["text"]),
                            ft.Text(subtitle, size=11, color=t["text_muted"]),
                        ],
                        spacing=2,
                        expand=True,
                    ),
                    ft.Icon(ft.Icons.CHEVRON_RIGHT_ROUNDED, color=t["text_muted"], size=20),
                ],
                spacing=12,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            tokens=t,
            padding=ft.Padding.symmetric(horizontal=14, vertical=12),
            radius=14,
            on_click=lambda e, r=route: page.run_task(page.push_route, r),
        )

    menu_section = ft.Column(
        controls=[
            ft.Row(
                controls=[
                    menu_tile("Pesanan Baru", "Input multi-ruang", ft.Icons.ADD_SHOPPING_CART_ROUNDED, "/order_new"),
                    menu_tile("Simulasi Foto", "Pratinjau & Gemini", ft.Icons.AUTO_FIX_HIGH_OUTLINED, "/photo_sim"),
                ],
                spacing=10,
            ),
            ft.Row(
                controls=[
                    menu_tile("Data Barang", "Katalog & harga", ft.Icons.INVENTORY_2_OUTLINED, "/inventory"),
                    menu_tile("Riwayat", "Nota & lampiran", ft.Icons.HISTORY_ROUNDED, "/order_history"),
                ],
                spacing=10,
            ),
            menu_row_full(
                "Pengaturan",
                "Tema, profil toko, integrasi AI, password & backup",
                ft.Icons.SETTINGS_OUTLINED,
                "/settings",
            ),
        ],
        spacing=10,
    )

    jam = datetime.now().hour
    if jam < 11:
        kata_salam = "Selamat Pagi"
    elif jam < 15:
        kata_salam = "Selamat Siang"
    elif jam < 18:
        kata_salam = "Selamat Sore"
    else:
        kata_salam = "Selamat Malam"

    body = ft.ListView(
        controls=[
            ft.Container(
                content=ft.Column(
                    controls=[
                        ft.Text(kata_salam, size=12, color=t["text_secondary"]),
                        ft.Text("Ringkasan Kasir", size=20, weight=ft.FontWeight.W_700, color=t["text"]),
                    ],
                    spacing=2,
                ),
                margin=ft.Margin.only(bottom=14),
            ),
            stats_row,
            ft.Container(height=10),
            omzet_card,
            ft.Container(height=20),
            ft.Text("Menu Utama", size=14, weight=ft.FontWeight.W_600, color=t["text"]),
            ft.Container(height=10),
            menu_section,
            ft.Container(height=20),
        ],
        padding=ft.Padding.symmetric(horizontal=16, vertical=16),
        expand=True,
        spacing=0,
    )

    return ft.View(
        route="/dashboard",
        controls=[
            app_bar,
            ft.Divider(height=1, thickness=1, color=t["border"]),
            body,
        ],
        bgcolor=t["bg_app"],
        padding=0,
    )
