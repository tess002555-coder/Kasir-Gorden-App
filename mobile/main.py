"""
main.py
───────
Pusat Navigasi (Router) — KasirGorden Mobile (Flet 0.86+)

Route Map:
  /              → redirect ke /login
  /login         → Halaman Login
  /dashboard     → Dashboard utama
  /order_new     → Input pesanan baru (multi-ruangan)
  /order_history → Riwayat & detail pesanan
  /inventory     → Master data barang (Gorden/Vitrase/Batangan/Aksesoris)
  /settings      → Pengaturan akun, profil toko & backup DB

Cara Menjalankan:
  py main.py
  flet run main.py
"""

import os
import sys
import flet as ft

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from database.db import init_database
from views.dashboard_view import dashboard_view
from views.inventory_view import inventory_view
from views.login_view import login_view
from views.order_history_view import order_history_view
from views.order_new_view import order_new_view
from views.settings_view import settings_view

PRIMARY = "#1A6EBD"
BG_TOP = "#0D1B2A"


def init_app_database() -> None:
    """Inisialisasi dan migrasi database SQLite saat startup aplikasi."""
    try:
        init_database()
        print("[DB] OK - Database berhasil diinisialisasi.")
    except Exception as e:
        print(f"[DB] ERROR - Gagal inisialisasi database: {e}")


def main(page: ft.Page) -> None:
    """Fungsi utama Flet dengan View-based Routing."""
    page.title = "Kasir Gorden Mobile"
    page.theme_mode = ft.ThemeMode.LIGHT
    page.theme = ft.Theme(
        color_scheme_seed=PRIMARY,
        use_material3=True,
        visual_density=ft.VisualDensity.COMFORTABLE,
    )

    page.window.width = 390
    page.window.height = 844
    page.window.resizable = False
    page.padding = 0
    page.bgcolor = BG_TOP

    def route_change(e: ft.RouteChangeEvent) -> None:
        route = page.route

        sub_routes = {
            "/order_new": lambda: order_new_view(page),
            "/order_history": lambda: order_history_view(page),
            "/inventory": lambda: inventory_view(page),
            "/settings": lambda: settings_view(page),
        }

        if route in ("/", "", "/login"):
            page.views.clear()
            page.views.append(login_view(page))
        elif route == "/dashboard":
            page.views.clear()
            page.views.append(dashboard_view(page))
        elif route in sub_routes:
            if page.views and page.views[0].route == "/dashboard":
                del page.views[1:]
            else:
                page.views.clear()
                page.views.append(dashboard_view(page))
            page.views.append(sub_routes[route]())
        else:
            print(f"[Router] Route tidak dikenal: '{route}' - redirect /login")
            page.views.clear()
            page.views.append(login_view(page))

        page.update()

    def view_pop(e: ft.ViewPopEvent) -> None:
        if len(page.views) > 1:
            page.views.pop()
            top_view = page.views[-1]
            page.run_task(page.push_route, top_view.route)

    page.on_route_change = route_change
    page.on_view_pop = view_pop

    start_route = page.route if (page.route and page.route not in ("/", "")) else "/login"
    page.run_task(page.push_route, start_route)


if __name__ == "__main__":
    init_app_database()
    ft.run(main)
