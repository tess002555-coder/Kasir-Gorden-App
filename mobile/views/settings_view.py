"""
views/settings_view.py
──────────────────────
Halaman Pengaturan — KasirGorden Mobile (Flet 0.86+)
Fitur:
  - Ubah Password Admin (tersimpan di SQLite dengan SHA-256)
  - Profil Admin & Profil Toko (toko_settings)
  - Backup Database ke mobile/backups/backup_YYYYMMDD_HHMMSS.db
  - Tentang Aplikasi
  - Logout dengan konfirmasi
"""

import os
import shutil
from datetime import datetime
import flet as ft
from controllers.auth_controller import AuthController
from database.db import ambil_toko_settings, get_db_path, simpan_toko_settings

PRIMARY    = "#1A6EBD"
SURFACE    = "#F6F8FB"
ON_SURFACE = "#1C1B1F"
TEXT_2ND   = "#49454F"
SUCCESS    = "#2E7D32"
ERROR_C    = "#B3261E"
OUTLINE    = "#79747E"


def settings_view(page: ft.Page) -> ft.View:
    """Membuat dan mengembalikan View Pengaturan."""

    admin_username = AuthController.get_admin_username()
    lbl_admin_sub = ft.Text(admin_username, size=12, color=TEXT_2ND)

    def show_snack(message: str, success: bool = True) -> None:
        page.show_dialog(
            ft.SnackBar(
                content=ft.Text(message, color=ft.Colors.WHITE),
                bgcolor=SUCCESS if success else ERROR_C,
                duration=3000,
            )
        )

    def open_change_password_sheet(e=None) -> None:
        txt_old = ft.TextField(
            label="Password Lama *",
            password=True,
            can_reveal_password=True,
            border_radius=12,
            filled=True,
            fill_color=ft.Colors.with_opacity(0.04, PRIMARY),
        )
        txt_new = ft.TextField(
            label="Password Baru *",
            password=True,
            can_reveal_password=True,
            border_radius=12,
            filled=True,
            fill_color=ft.Colors.with_opacity(0.04, PRIMARY),
        )
        txt_confirm = ft.TextField(
            label="Konfirmasi Password Baru *",
            password=True,
            can_reveal_password=True,
            border_radius=12,
            filled=True,
            fill_color=ft.Colors.with_opacity(0.04, PRIMARY),
        )
        lbl_err = ft.Text("", color=ERROR_C, size=12, visible=False)

        def on_submit_pw(ev):
            old_v = txt_old.value or ""
            new_v = txt_new.value or ""
            conf_v = txt_confirm.value or ""
            if new_v != conf_v:
                lbl_err.value = "Konfirmasi password baru tidak cocok."
                lbl_err.visible = True
                page.update()
                return
            ok, msg = AuthController.change_password(old_v, new_v)
            if not ok:
                lbl_err.value = msg
                lbl_err.visible = True
                page.update()
                return
            page.pop_dialog()
            show_snack(msg, success=True)

        bs = ft.BottomSheet(
            content=ft.Container(
                content=ft.Column(
                    controls=[
                        ft.Row(
                            controls=[
                                ft.Text(
                                    "Ubah Password",
                                    size=16,
                                    weight=ft.FontWeight.W_700,
                                    color=ON_SURFACE,
                                    expand=True,
                                ),
                                ft.IconButton(
                                    icon=ft.Icons.CLOSE_ROUNDED,
                                    icon_color=TEXT_2ND,
                                    on_click=lambda ev: page.pop_dialog(),
                                ),
                            ]
                        ),
                        ft.Divider(height=1, color=ft.Colors.with_opacity(0.15, OUTLINE)),
                        txt_old,
                        txt_new,
                        txt_confirm,
                        lbl_err,
                        ft.Row(
                            controls=[
                                ft.ElevatedButton(
                                    content=ft.Text(
                                        "Simpan Password",
                                        color=ft.Colors.WHITE,
                                        weight=ft.FontWeight.W_700,
                                    ),
                                    style=ft.ButtonStyle(
                                        bgcolor={ft.ControlState.DEFAULT: PRIMARY},
                                        shape=ft.RoundedRectangleBorder(radius=12),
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

        txt_nama_toko = ft.TextField(
            label="Nama Toko",
            value=settings["nama_toko"],
            border_radius=12,
            filled=True,
            fill_color=ft.Colors.with_opacity(0.04, PRIMARY),
        )
        txt_alamat = ft.TextField(
            label="Alamat Toko",
            value=settings["alamat"],
            border_radius=12,
            filled=True,
            fill_color=ft.Colors.with_opacity(0.04, PRIMARY),
        )
        txt_kontak = ft.TextField(
            label="No. HP / WhatsApp",
            value=settings["kontak"],
            keyboard_type=ft.KeyboardType.PHONE,
            border_radius=12,
            filled=True,
            fill_color=ft.Colors.with_opacity(0.04, PRIMARY),
        )
        txt_footer = ft.TextField(
            label="Catatan Kaki Nota (Footer)",
            value=settings["footer_nota"],
            multiline=True,
            min_lines=2,
            max_lines=3,
            border_radius=12,
            filled=True,
            fill_color=ft.Colors.with_opacity(0.04, PRIMARY),
        )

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
            except Exception as ex:
                show_snack(f"Gagal menyimpan profil toko: {ex}", success=False)

        bs = ft.BottomSheet(
            content=ft.Container(
                content=ft.Column(
                    controls=[
                        ft.Row(
                            controls=[
                                ft.Text(
                                    "Profil Toko & Admin",
                                    size=16,
                                    weight=ft.FontWeight.W_700,
                                    color=ON_SURFACE,
                                    expand=True,
                                ),
                                ft.IconButton(
                                    icon=ft.Icons.CLOSE_ROUNDED,
                                    icon_color=TEXT_2ND,
                                    on_click=lambda ev: page.pop_dialog(),
                                ),
                            ]
                        ),
                        ft.Divider(height=1, color=ft.Colors.with_opacity(0.15, OUTLINE)),
                        ft.Container(
                            content=ft.Row(
                                controls=[
                                    ft.Icon(ft.Icons.ADMIN_PANEL_SETTINGS_ROUNDED, color=PRIMARY, size=20),
                                    ft.Text(f"Admin aktif: {current_admin}", size=13, color=ON_SURFACE, weight=ft.FontWeight.W_600),
                                ],
                                spacing=8,
                            ),
                            bgcolor=ft.Colors.with_opacity(0.08, PRIMARY),
                            border_radius=10,
                            padding=ft.Padding.symmetric(horizontal=12, vertical=10),
                        ),
                        txt_nama_toko,
                        txt_alamat,
                        txt_kontak,
                        txt_footer,
                        ft.Row(
                            controls=[
                                ft.ElevatedButton(
                                    content=ft.Text(
                                        "Simpan Profil Toko",
                                        color=ft.Colors.WHITE,
                                        weight=ft.FontWeight.W_700,
                                    ),
                                    style=ft.ButtonStyle(
                                        bgcolor={ft.ControlState.DEFAULT: PRIMARY},
                                        shape=ft.RoundedRectangleBorder(radius=12),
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
            title=ft.Text("Tentang KasirGorden Mobile", weight=ft.FontWeight.W_700),
            content=ft.Text(
                "Kasir Gorden Mobile v1.0.0\n"
                "Dibangun dengan Flet dan SQLite.\n"
                "Mendukung manajemen barang, transaksi multi-ruangan, riwayat pesanan, dan pengaturan toko."
            ),
            actions=[
                ft.TextButton("Tutup", on_click=lambda ev: page.pop_dialog()),
            ],
            actions_alignment=ft.MainAxisAlignment.END,
        )
        page.show_dialog(dlg)

    def confirm_logout(e=None) -> None:
        def do_logout(ev):
            page.pop_dialog()
            page.run_task(page.push_route, "/login")

        dlg = ft.AlertDialog(
            modal=True,
            title=ft.Text("Logout?", weight=ft.FontWeight.W_700),
            content=ft.Text("Apakah Anda yakin ingin keluar ke halaman login?"),
            actions=[
                ft.TextButton("Batal", on_click=lambda ev: page.pop_dialog()),
                ft.TextButton(
                    "Logout",
                    style=ft.ButtonStyle(color=ERROR_C),
                    on_click=do_logout,
                ),
            ],
            actions_alignment=ft.MainAxisAlignment.END,
        )
        page.show_dialog(dlg)

    app_bar = ft.AppBar(
        leading=ft.IconButton(
            icon=ft.Icons.ARROW_BACK_ROUNDED,
            icon_color=ft.Colors.WHITE,
            on_click=lambda e: page.run_task(page.push_route, "/dashboard"),
        ),
        title=ft.Text("Pengaturan", color=ft.Colors.WHITE, weight=ft.FontWeight.W_700, size=17),
        bgcolor=PRIMARY,
        automatically_imply_leading=False,
    )

    info_card = ft.Container(
        content=ft.Column(
            controls=[
                ft.Row(
                    controls=[
                        ft.Icon(ft.Icons.STOREFRONT, color=PRIMARY, size=32),
                        ft.Column(
                            controls=[
                                ft.Text("Kasir Gorden Mobile", size=16, weight=ft.FontWeight.W_700, color=ON_SURFACE),
                                ft.Text("Versi 1.0.0", size=12, color=TEXT_2ND),
                            ],
                            spacing=2,
                        ),
                    ],
                    spacing=14,
                )
            ]
        ),
        bgcolor=ft.Colors.WHITE,
        border_radius=16,
        padding=20,
        shadow=ft.BoxShadow(
            blur_radius=8,
            color=ft.Colors.with_opacity(0.08, ft.Colors.BLACK),
            offset=ft.Offset(0, 2),
        ),
    )

    def setting_row(icon, label, subtitle_widget, on_tap=None) -> ft.Container:
        sub = (
            subtitle_widget
            if isinstance(subtitle_widget, ft.Control)
            else (ft.Text(subtitle_widget, size=12, color=TEXT_2ND) if subtitle_widget else ft.Container())
        )
        return ft.Container(
            content=ft.Row(
                controls=[
                    ft.Container(
                        content=ft.Icon(icon, color=PRIMARY, size=20),
                        width=40,
                        height=40,
                        border_radius=10,
                        bgcolor=ft.Colors.with_opacity(0.1, PRIMARY),
                        alignment=ft.Alignment.CENTER,
                    ),
                    ft.Column(
                        controls=[
                            ft.Text(label, size=14, weight=ft.FontWeight.W_600, color=ON_SURFACE),
                            sub,
                        ],
                        spacing=2,
                        expand=True,
                    ),
                    ft.Icon(ft.Icons.CHEVRON_RIGHT_ROUNDED, color=OUTLINE, size=20),
                ],
                spacing=12,
            ),
            bgcolor=ft.Colors.WHITE,
            border_radius=14,
            padding=ft.Padding.symmetric(horizontal=16, vertical=14),
            on_click=on_tap,
            ink=True,
            shadow=ft.BoxShadow(
                blur_radius=6,
                color=ft.Colors.with_opacity(0.06, ft.Colors.BLACK),
                offset=ft.Offset(0, 1),
            ),
        )

    body = ft.ListView(
        controls=[
            ft.Container(
                content=ft.Column(
                    controls=[
                        info_card,
                        ft.Container(height=20),
                        ft.Text("Akun & Toko", size=13, color=TEXT_2ND, weight=ft.FontWeight.W_600),
                        ft.Container(height=6),
                        setting_row(
                            ft.Icons.LOCK_OUTLINE_ROUNDED,
                            "Ubah Password",
                            "Ganti password login admin",
                            on_tap=open_change_password_sheet,
                        ),
                        ft.Container(height=8),
                        setting_row(
                            ft.Icons.PERSON_OUTLINE_ROUNDED,
                            "Profil Toko & Admin",
                            lbl_admin_sub,
                            on_tap=open_profile_toko_sheet,
                        ),
                        ft.Container(height=20),
                        ft.Text("Aplikasi", size=13, color=TEXT_2ND, weight=ft.FontWeight.W_600),
                        ft.Container(height=6),
                        setting_row(
                            ft.Icons.BACKUP_ROUNDED,
                            "Backup Database",
                            "Simpan salinan ke mobile/backups/",
                            on_tap=do_backup,
                        ),
                        ft.Container(height=8),
                        setting_row(
                            ft.Icons.INFO_OUTLINE_ROUNDED,
                            "Tentang Aplikasi",
                            "KasirGorden v1.0.0",
                            on_tap=open_about_dialog,
                        ),
                        ft.Container(height=24),
                        ft.Row(
                            controls=[
                                ft.ElevatedButton(
                                    content=ft.Row(
                                        controls=[
                                            ft.Icon(ft.Icons.LOGOUT_ROUNDED, color=ft.Colors.WHITE, size=18),
                                            ft.Text("Logout", color=ft.Colors.WHITE, weight=ft.FontWeight.W_700),
                                        ],
                                        alignment=ft.MainAxisAlignment.CENTER,
                                        spacing=8,
                                    ),
                                    style=ft.ButtonStyle(
                                        bgcolor={ft.ControlState.DEFAULT: ERROR_C},
                                        shape=ft.RoundedRectangleBorder(radius=14),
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
            )
        ],
        expand=True,
    )

    return ft.View(
        route="/settings",
        controls=[app_bar, body],
        bgcolor=SURFACE,
        padding=0,
    )
