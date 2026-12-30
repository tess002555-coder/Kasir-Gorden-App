"""
main.py
───────
Pusat Navigasi (Router) — Kasir Gorden Mobile (Flet 0.86+)

Route Map:
  /              -> redirect ke /login
  /login         -> Halaman Login
  /dashboard     -> Dashboard utama
  /order_new     -> Input pesanan baru (multi-ruangan)
  /photo_sim     -> Simulasi Foto, Animasi Buka-Tutup & Prompt Gemini Web
  /order_history -> Riwayat, detail pesanan & lampiran simulasi foto
  /inventory     -> Master data barang + foto produk
  /settings      -> Tema, profil toko, integrasi AI opsional, password & backup DB
"""

import os
import sys
import flet as ft

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from database.db import ambil_theme_mode, init_database, resolve_asset_path
from utils.theme import apply_theme, get_file_picker
from views.dashboard_view import dashboard_view
from views.inventory_view import inventory_view
from views.login_view import login_view
from views.order_history_view import order_history_view
from views.order_new_view import order_new_view
from views.photo_sim_view import photo_sim_view
from views.settings_view import settings_view


def init_app_database() -> None:
    """Inisialisasi dan migrasi database SQLite saat startup aplikasi."""
    try:
        init_database()
        print("[DB] OK - Database berhasil diinisialisasi.")
    except Exception as e:
        print(f"[DB] ERROR - Gagal inisialisasi database: {e}")


def main(page: ft.Page) -> None:
    """Fungsi utama Flet dengan View-based Routing dan tema Pine-and-Stone."""
    page.title = "Kasir Gorden App"
    page.padding = 0
    page.data = {}

    saved_mode = "light"
    try:
        saved_mode = ambil_theme_mode()
    except Exception:
        pass
    apply_theme(page, saved_mode, persist=False)

    page.window.width = 400
    page.window.height = 844
    page.window.resizable = True
    try:
        ico_path = resolve_asset_path("assets/app_logo.ico")
        if ico_path and os.path.exists(ico_path):
            page.window.icon = ico_path
    except Exception:
        pass

    # Daftarkan FilePicker tunggal di page.services
    get_file_picker(page)

    def render_route(route: str | None = None) -> None:
        target = route if route is not None else page.route
        sub_routes = {
            "/order_new": lambda: order_new_view(page),
            "/photo_sim": lambda: photo_sim_view(page),
            "/order_history": lambda: order_history_view(page),
            "/inventory": lambda: inventory_view(page),
            "/settings": lambda: settings_view(page),
        }

        if target in ("/", "", "/login"):
            page.views.clear()
            page.views.append(login_view(page))
        elif target == "/dashboard":
            page.views.clear()
            page.views.append(dashboard_view(page))
        elif target in sub_routes:
            if page.views and page.views[0].route == "/dashboard":
                del page.views[1:]
                # Perbarui view dashboard di stack bawah agar tema selalu sinkron
                page.views[0] = dashboard_view(page)
            else:
                page.views.clear()
                page.views.append(dashboard_view(page))
            page.views.append(sub_routes[target]())
        else:
            print(f"[Router] Route tidak dikenal: '{target}' - redirect /login")
            page.views.clear()
            page.views.append(login_view(page))

        page.update()

    page.data["rebuild_route"] = lambda: render_route(page.route)

    def route_change(e: ft.RouteChangeEvent) -> None:
        render_route(page.route)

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
    ft.run(main, assets_dir=os.path.join(ROOT_DIR, "assets"))
