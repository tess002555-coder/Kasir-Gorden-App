"""
views/settings_view.py
──────────────────────
Halaman Pengaturan Pine-and-Stone — Kasir Gorden Mobile (Flet 0.86+)
Fitur:
  - Tema Terang / Gelap tersimpan di SQLite
  - Ubah Password Admin (PBKDF2-HMAC-SHA256)
  - Profil Toko & Admin (toko_settings)
  - Integrasi AI (Opsional) + Cek Koneksi AI (ai_config.json lokal)
  - Backup Database ke mobile/backups/backup_YYYYMMDD_HHMMSS.db
  - Tentang Aplikasi & Logout
"""

from datetime import datetime
import os
import shutil
import threading
import flet as ft
from controllers.auth_controller import AuthController
from database.db import (
    ambil_ai_settings,
    ambil_toko_settings,
    get_db_path,
    simpan_ai_settings,
    simpan_toko_settings,
)
from utils.ai_photo_service import test_ai_connection
from utils.theme import apply_theme, card_container, get_tokens, is_dark, surface_app_bar


def settings_view(page: ft.Page) -> ft.View:
    """Membuat dan mengembalikan View Pengaturan."""
    t = get_tokens(page)
    dark = is_dark(page)
    admin_username = AuthController.get_admin_username()
    lbl_admin_sub = ft.Text(admin_username, size=12, color=t["text_muted"])

    def show_snack(message: str, success: bool = True) -> None:
        page.show_dialog(
            ft.SnackBar(
                content=ft.Text(message, color=ft.Colors.WHITE),
                bgcolor=t["success"] if success else t["danger"],
                duration=3000,
            )
        )

    def _set_theme(mode: str) -> None:
        apply_theme(page, mode, persist=True)
        if isinstance(page.data, dict):
            rebuild = page.data.get("rebuild_route")
            if callable(rebuild):
                rebuild()

    def _tf(label: str, value: str = "", **kwargs) -> ft.TextField:
        return ft.TextField(
            label=label,
            value=value,
            border_radius=10,
            border_color=t["border_strong"],
            focused_border_color=t["accent"],
            filled=True,
            fill_color=t["bg_input"],
            text_style=ft.TextStyle(color=t["text"], size=14),
            label_style=ft.TextStyle(color=t["text_secondary"], size=12),
            **kwargs,
        )

    def open_change_password_sheet(e=None) -> None:
        txt_old = _tf("Password Lama *", password=True, can_reveal_password=True)
        txt_new = _tf("Password Baru *", password=True, can_reveal_password=True)
        txt_confirm = _tf("Konfirmasi Password Baru *", password=True, can_reveal_password=True)
        lbl_err = ft.Text("", color=t["danger"], size=12, visible=False)

        def on_submit_pw(ev):
            if (txt_new.value or "") != (txt_confirm.value or ""):
                lbl_err.value = "Konfirmasi password baru tidak cocok."
                lbl_err.visible = True
                page.update()
                return
            ok, msg = AuthController.change_password(txt_old.value or "", txt_new.value or "")
            if not ok:
                lbl_err.value = msg
                lbl_err.visible = True
                page.update()
                return
            page.pop_dialog()
            show_snack(msg, success=True)

        bs = ft.BottomSheet(
            bgcolor=t["bg_surface"],
            content=ft.Container(
                content=ft.Column(
                    controls=[
                        ft.Row(
                            controls=[
                                ft.Text("Ubah Password", size=16, weight=ft.FontWeight.W_700, color=t["text"], expand=True),
                                ft.IconButton(
                                    icon=ft.Icons.CLOSE_ROUNDED,
                                    icon_color=t["text_secondary"],
                                    on_click=lambda ev: page.pop_dialog(),
                                ),
                            ]
                        ),
                        ft.Divider(height=1, color=t["border"]),
                        txt_old,
                        txt_new,
                        txt_confirm,
                        lbl_err,
                        ft.Row(
                            controls=[
                                ft.ElevatedButton(
                                    content=ft.Text("Simpan Password", color=ft.Colors.WHITE, weight=ft.FontWeight.W_600),
                                    style=ft.ButtonStyle(
                                        bgcolor={ft.ControlState.DEFAULT: t["accent"]},
                                        shape=ft.RoundedRectangleBorder(radius=10),
                                        elevation=0,
                                        padding=ft.Padding.symmetric(vertical=14),
                                    ),
                                    expand=True,
                                    on_click=on_submit_pw,
                                )
                            ]
                        ),
                        ft.Container(height=8),
                    ],
                    spacing=12,
                    tight=True,
                    scroll=ft.ScrollMode.AUTO,
                ),
                padding=ft.Padding.symmetric(horizontal=20, vertical=16),
            ),
            draggable=True,
            show_drag_handle=True,
        )
        page.show_dialog(bs)

    def open_profile_toko_sheet(e=None) -> None:
        settings = ambil_toko_settings()
        current_admin = AuthController.get_admin_username()

        txt_nama_toko = _tf("Nama Toko", settings["nama_toko"])
        txt_alamat = _tf("Alamat Toko", settings["alamat"])
        txt_kontak = _tf("No. HP / WhatsApp", settings["kontak"], keyboard_type=ft.KeyboardType.PHONE)
        txt_footer = _tf("Catatan Kaki Nota (Footer)", settings["footer_nota"], multiline=True, min_lines=2, max_lines=3)

        def on_save_profile(ev):
            try:
                simpan_toko_settings(
                    txt_nama_toko.value or "",
                    txt_alamat.value or "",
                    txt_kontak.value or "",
                    settings["logo_path"],
                    txt_footer.value or "",
                )
                page.pop_dialog()
                show_snack("Profil toko berhasil disimpan.", success=True)
                if isinstance(page.data, dict):
                    rebuild = page.data.get("rebuild_route")
                    if callable(rebuild):
                        rebuild()
            except Exception as ex:
                show_snack(f"Gagal menyimpan profil toko: {ex}", success=False)

        bs = ft.BottomSheet(
            bgcolor=t["bg_surface"],
            content=ft.Container(
                content=ft.Column(
                    controls=[
                        ft.Row(
                            controls=[
                                ft.Text("Profil Toko & Admin", size=16, weight=ft.FontWeight.W_700, color=t["text"], expand=True),
                                ft.IconButton(
                                    icon=ft.Icons.CLOSE_ROUNDED,
                                    icon_color=t["text_secondary"],
                                    on_click=lambda ev: page.pop_dialog(),
                                ),
                            ]
                        ),
                        ft.Divider(height=1, color=t["border"]),
                        ft.Container(
                            content=ft.Row(
                                controls=[
                                    ft.Icon(ft.Icons.ADMIN_PANEL_SETTINGS_OUTLINED, color=t["accent"], size=18),
                                    ft.Text(f"Admin aktif: {current_admin}", size=13, color=t["accent_text"], weight=ft.FontWeight.W_600),
                                ],
                                spacing=8,
                            ),
                            bgcolor=t["accent_soft"],
                            border_radius=10,
                            padding=ft.Padding.symmetric(horizontal=12, vertical=9),
                        ),
                        txt_nama_toko,
                        txt_alamat,
                        txt_kontak,
                        txt_footer,
                        ft.Row(
                            controls=[
                                ft.ElevatedButton(
                                    content=ft.Text("Simpan Profil Toko", color=ft.Colors.WHITE, weight=ft.FontWeight.W_600),
                                    style=ft.ButtonStyle(
                                        bgcolor={ft.ControlState.DEFAULT: t["accent"]},
                                        shape=ft.RoundedRectangleBorder(radius=10),
                                        elevation=0,
                                        padding=ft.Padding.symmetric(vertical=14),
                                    ),
                                    expand=True,
                                    on_click=on_save_profile,
                                )
                            ]
                        ),
                        ft.Container(height=8),
                    ],
                    spacing=12,
                    tight=True,
                    scroll=ft.ScrollMode.AUTO,
                ),
                padding=ft.Padding.symmetric(horizontal=20, vertical=16),
            ),
            draggable=True,
            show_drag_handle=True,
        )
        page.show_dialog(bs)

    def open_ai_settings_sheet(e=None) -> None:
        cfg = ambil_ai_settings()
        txt_key = _tf("Gemini API Key (Opsional)", cfg["api_key"], password=True, can_reveal_password=True)
        txt_model = _tf("Model Gambar Gemini", cfg["model"])
        lbl_status = ft.Text(
            "API key disimpan lokal di mobile/database/ai_config.json (diabaikan Git).",
            size=11,
            color=t["text_muted"],
        )
        btn_cek = ft.OutlinedButton(
            content=ft.Text("Cek Koneksi AI", color=t["text"], size=13),
            style=ft.ButtonStyle(
                side=ft.BorderSide(1, t["border_strong"]),
                shape=ft.RoundedRectangleBorder(radius=10),
                padding=ft.Padding.symmetric(vertical=12),
            ),
            expand=True,
        )

        async def _apply_test(ok: bool, msg: str):
            btn_cek.disabled = False
            lbl_status.value = msg
            lbl_status.color = t["success"] if ok else t["danger"]
            try:
                page.update()
            except Exception:
                pass

        def on_test_ai(ev):
            btn_cek.disabled = True
            lbl_status.value = "Menguji koneksi ke server Google..."
            lbl_status.color = t["text_secondary"]
            page.update()

            key_v = txt_key.value or ""
            model_v = txt_model.value or "gemini-2.5-flash-image"

            def _bg():
                ok, msg = test_ai_connection(key_v, model_v)
                try:
                    page.run_task(_apply_test, ok, msg)
                except Exception:
                    pass

            threading.Thread(target=_bg, daemon=True).start()

        btn_cek.on_click = on_test_ai

        def on_save_ai(ev):
            try:
                simpan_ai_settings(txt_key.value or "", txt_model.value or "gemini-2.5-flash-image")
                page.pop_dialog()
                show_snack("Pengaturan AI disimpan.", success=True)
            except Exception as ex:
                show_snack(f"Gagal menyimpan pengaturan AI: {ex}", success=False)

        bs = ft.BottomSheet(
            bgcolor=t["bg_surface"],
            content=ft.Container(
                content=ft.Column(
                    controls=[
                        ft.Row(
                            controls=[
                                ft.Text("Integrasi AI (Opsional)", size=16, weight=ft.FontWeight.W_700, color=t["text"], expand=True),
                                ft.IconButton(
                                    icon=ft.Icons.CLOSE_ROUNDED,
                                    icon_color=t["text_secondary"],
                                    on_click=lambda ev: page.pop_dialog(),
                                ),
                            ]
                        ),
                        ft.Divider(height=1, color=t["border"]),
                        txt_key,
                        txt_model,
                        lbl_status,
                        ft.Row(
                            controls=[
                                btn_cek,
                                ft.ElevatedButton(
                                    content=ft.Text("Simpan", color=ft.Colors.WHITE, weight=ft.FontWeight.W_600),
                                    style=ft.ButtonStyle(
                                        bgcolor={ft.ControlState.DEFAULT: t["accent"]},
                                        shape=ft.RoundedRectangleBorder(radius=10),
                                        elevation=0,
                                        padding=ft.Padding.symmetric(vertical=12),
                                    ),
                                    expand=True,
                                    on_click=on_save_ai,
                                ),
                            ],
                            spacing=10,
                        ),
                        ft.Container(height=8),
                    ],
                    spacing=12,
                    tight=True,
                    scroll=ft.ScrollMode.AUTO,
                ),
                padding=ft.Padding.symmetric(horizontal=20, vertical=16),
            ),
            draggable=True,
            show_drag_handle=True,
        )
        page.show_dialog(bs)

    def do_backup(e=None) -> None:
        try:
            db_path = get_db_path()
            if not os.path.exists(db_path):
                show_snack("Database tidak ditemukan.", success=False)
                return
            root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            backup_dir = os.path.join(root_dir, "backups")
            os.makedirs(backup_dir, exist_ok=True)
            filename = f"backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
            dest_path = os.path.join(backup_dir, filename)
            shutil.copy2(db_path, dest_path)
            show_snack(f"Backup berhasil: backups/{filename}", success=True)
        except Exception as ex:
            show_snack(f"Gagal backup: {ex}", success=False)

    def open_about_dialog(e=None) -> None:
        dlg = ft.AlertDialog(
            modal=True,
            bgcolor=t["bg_surface"],
            title=ft.Text("Tentang Kasir Gorden", weight=ft.FontWeight.W_700, color=t["text"]),
            content=ft.Text(
                "Kasir Gorden Mobile\n"
                "Dibangun dengan Flet dan SQLite.\n"
                "Selaras dengan versi Desktop: tema Terang & Gelap, katalog foto barang, "
                "transaksi multi-ruangan, serta Simulasi Foto & Prompt Gemini Web.",
                color=t["text_secondary"],
            ),
            actions=[ft.TextButton("Tutup", on_click=lambda ev: page.pop_dialog())],
            actions_alignment=ft.MainAxisAlignment.END,
        )
        page.show_dialog(dlg)

    def confirm_logout(e=None) -> None:
        def do_logout(ev):
            page.pop_dialog()
            page.run_task(page.push_route, "/login")

        dlg = ft.AlertDialog(
            modal=True,
            bgcolor=t["bg_surface"],
            title=ft.Text("Keluar?", weight=ft.FontWeight.W_700, color=t["text"]),
            content=ft.Text("Apakah Anda yakin ingin keluar ke halaman login?", color=t["text_secondary"]),
            actions=[
                ft.TextButton("Batal", on_click=lambda ev: page.pop_dialog()),
                ft.TextButton("Keluar", style=ft.ButtonStyle(color=t["danger"]), on_click=do_logout),
            ],
            actions_alignment=ft.MainAxisAlignment.END,
        )
        page.show_dialog(dlg)

    app_bar = surface_app_bar(
        title="Pengaturan",
        tokens=t,
        leading=ft.IconButton(
            icon=ft.Icons.ARROW_BACK_ROUNDED,
            icon_color=t["text"],
            on_click=lambda e: page.run_task(page.push_route, "/dashboard"),
        ),
    )

    info_card = card_container(
        content=ft.Row(
            controls=[
                ft.Image(
                    src="app_logo.png",
                    width=44,
                    height=44,
                    fit=ft.BoxFit.CONTAIN,
                    border_radius=10,
                ),
                ft.Column(
                    controls=[
                        ft.Text("Kasir Gorden Mobile", size=16, weight=ft.FontWeight.W_700, color=t["text"]),
                        ft.Text("Sistem Kasir & Simulasi Pemasangan", size=12, color=t["text_secondary"]),
                    ],
                    spacing=2,
                    expand=True,
                ),
            ],
            spacing=14,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        tokens=t,
        padding=16,
        radius=14,
    )

    def _seg_btn(label: str, active: bool, mode: str) -> ft.Container:
        return ft.Container(
            content=ft.Text(
                label,
                size=13,
                weight=ft.FontWeight.W_600,
                color=t["accent_text"] if active else t["text_secondary"],
                text_align=ft.TextAlign.CENTER,
            ),
            bgcolor=t["bg_surface"] if active else ft.Colors.TRANSPARENT,
            border=ft.Border.all(1, t["border"]) if active else None,
            border_radius=8,
            padding=ft.Padding.symmetric(vertical=9),
            expand=True,
            on_click=lambda e, m=mode: _set_theme(m),
            ink=True,
        )

    theme_card = card_container(
        content=ft.Column(
            controls=[
                ft.Text("Tampilan", size=14, weight=ft.FontWeight.W_600, color=t["text"]),
                ft.Container(
                    content=ft.Row(
                        controls=[
                            _seg_btn("Terang", not dark, "light"),
                            _seg_btn("Gelap", dark, "dark"),
                        ],
                        spacing=4,
                    ),
                    bgcolor=t["bg_subtle"],
                    border_radius=10,
                    padding=4,
                ),
            ],
            spacing=10,
        ),
        tokens=t,
        padding=14,
        radius=14,
    )

    def setting_row(icon, label: str, subtitle_widget, on_tap=None) -> ft.Container:
        sub = (
            subtitle_widget
            if isinstance(subtitle_widget, ft.Control)
            else ft.Text(subtitle_widget, size=12, color=t["text_muted"])
        )
        return card_container(
            content=ft.Row(
                controls=[
                    ft.Container(
                        content=ft.Icon(icon, color=t["accent"], size=20),
                        width=40,
                        height=40,
                        border_radius=10,
                        bgcolor=t["accent_soft"],
                        alignment=ft.Alignment.CENTER,
                    ),
                    ft.Column(
                        controls=[
                            ft.Text(label, size=14, weight=ft.FontWeight.W_600, color=t["text"]),
                            sub,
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
            radius=12,
            on_click=on_tap,
        )

    body = ft.ListView(
        controls=[
            ft.Divider(height=1, thickness=1, color=t["border"]),
            ft.Container(
                content=ft.Column(
                    controls=[
                        info_card,
                        ft.Container(height=14),
                        theme_card,
                        ft.Container(height=18),
                        ft.Text("Akun & Toko", size=12, color=t["text_secondary"], weight=ft.FontWeight.W_600),
                        ft.Container(height=6),
                        setting_row(ft.Icons.LOCK_OUTLINE_ROUNDED, "Ubah Password", "Ganti password login admin", on_tap=open_change_password_sheet),
                        ft.Container(height=8),
                        setting_row(ft.Icons.PERSON_OUTLINE_ROUNDED, "Profil Toko & Admin", lbl_admin_sub, on_tap=open_profile_toko_sheet),
                        ft.Container(height=18),
                        ft.Text("Simulasi & Data", size=12, color=t["text_secondary"], weight=ft.FontWeight.W_600),
                        ft.Container(height=6),
                        setting_row(ft.Icons.AUTO_AWESOME_OUTLINED, "Integrasi AI (Opsional)", "Gemini API Key & model gambar", on_tap=open_ai_settings_sheet),
                        ft.Container(height=8),
                        setting_row(ft.Icons.BACKUP_OUTLINED, "Backup Database", "Simpan salinan ke mobile/backups/", on_tap=do_backup),
                        ft.Container(height=8),
                        setting_row(ft.Icons.INFO_OUTLINE_ROUNDED, "Tentang Aplikasi", "Kasir Gorden Mobile", on_tap=open_about_dialog),
                        ft.Container(height=22),
                        ft.Row(
                            controls=[
                                ft.OutlinedButton(
                                    content=ft.Row(
                                        controls=[
                                            ft.Icon(ft.Icons.LOGOUT_ROUNDED, color=t["danger"], size=18),
                                            ft.Text("Keluar", color=t["danger"], weight=ft.FontWeight.W_600),
                                        ],
                                        alignment=ft.MainAxisAlignment.CENTER,
                                        spacing=8,
                                    ),
                                    style=ft.ButtonStyle(
                                        bgcolor={ft.ControlState.DEFAULT: t["danger_soft"]},
                                        side=ft.BorderSide(1, t["danger"]),
                                        shape=ft.RoundedRectangleBorder(radius=10),
                                        padding=ft.Padding.symmetric(vertical=14),
                                    ),
                                    expand=True,
                                    on_click=confirm_logout,
                                )
                            ]
                        ),
                    ],
                    spacing=0,
                ),
                padding=ft.Padding.symmetric(horizontal=16, vertical=16),
            ),
        ],
        expand=True,
    )

    return ft.View(
        route="/settings",
        controls=[app_bar, body],
        bgcolor=t["bg_app"],
        padding=0,
    )
