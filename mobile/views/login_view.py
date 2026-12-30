"""
views/login_view.py
───────────────────
Halaman Login Pine-and-Stone (Terang & Gelap) — Kasir Gorden Mobile (Flet 0.86+)
"""

import asyncio
import threading
import flet as ft
from controllers.auth_controller import AuthController
from database.db import ambil_toko_settings
from utils.theme import get_tokens, is_dark, toggle_theme


def login_view(page: ft.Page) -> ft.View:
    """Membuat dan mengembalikan objek ft.View halaman Login."""
    t = get_tokens(page)
    dark = is_dark(page)
    is_loading = False

    store_name = ""
    try:
        store_name = ambil_toko_settings().get("nama_toko", "").strip()
    except Exception:
        pass

    def show_snack(message: str, success: bool = True) -> None:
        page.show_dialog(
            ft.SnackBar(
                content=ft.Text(message, color=ft.Colors.WHITE, size=14),
                bgcolor=t["success"] if success else t["danger"],
                duration=2800,
            )
        )

    def set_loading(loading: bool) -> None:
        nonlocal is_loading
        is_loading = loading
        btn_login.disabled = loading
        txt_username.disabled = loading
        txt_password.disabled = loading
        btn_login.content = (
            ft.Row(
                controls=[
                    ft.ProgressRing(width=18, height=18, stroke_width=2, color=ft.Colors.WHITE),
                    ft.Text("Memverifikasi...", color=ft.Colors.WHITE, size=14, weight=ft.FontWeight.W_600),
                ],
                alignment=ft.MainAxisAlignment.CENTER,
                spacing=10,
            )
            if loading
            else ft.Text("Masuk", color=ft.Colors.WHITE, size=14, weight=ft.FontWeight.W_600)
        )
        page.update()

    def validate_fields() -> bool:
        valid = True
        if not txt_username.value or not txt_username.value.strip():
            txt_username.error = "Username tidak boleh kosong"
            valid = False
        else:
            txt_username.error = None

        if not txt_password.value or not txt_password.value.strip():
            txt_password.error = "Password tidak boleh kosong"
            valid = False
        else:
            txt_password.error = None

        page.update()
        return valid

    def _do_login_thread(username: str, password: str) -> None:
        try:
            success, message = AuthController.login(username, password)
            if success:
                page.run_task(_navigate_after_login)
            else:
                page.run_task(_show_login_error, message)
        except Exception as ex:
            page.run_task(_show_login_error, f"Terjadi kesalahan: {ex}")

    async def _navigate_after_login() -> None:
        set_loading(False)
        show_snack("Login berhasil.", success=True)
        await asyncio.sleep(0.35)
        await page.push_route("/dashboard")

    async def _show_login_error(message: str) -> None:
        set_loading(False)
        lbl_error.value = message
        lbl_error.visible = True
        page.update()

    def btn_login_click(e) -> None:
        if is_loading:
            return
        lbl_error.visible = False
        lbl_error.value = ""
        page.update()
        if not validate_fields():
            return
        set_loading(True)
        threading.Thread(
            target=_do_login_thread,
            args=(txt_username.value.strip(), txt_password.value.strip()),
            daemon=True,
        ).start()

    def _clear_field_error(field: ft.TextField) -> None:
        if field.error:
            field.error = None
            page.update()

    header_row = ft.Row(
        controls=[
            ft.Image(
                src="app_logo.png",
                width=52,
                height=52,
                fit=ft.BoxFit.CONTAIN,
                border_radius=12,
            ),
            ft.Column(
                controls=[
                    ft.Text(
                        store_name or "Kasir Gorden",
                        size=20,
                        weight=ft.FontWeight.W_700,
                        color=t["text"],
                    ),
                    ft.Text(
                        "Masuk ke akun kasir untuk melanjutkan.",
                        size=12,
                        color=t["text_secondary"],
                    ),
                ],
                spacing=2,
                expand=True,
            ),
        ],
        spacing=14,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )

    txt_username = ft.TextField(
        label="Username",
        hint_text="Masukkan username",
        border_radius=10,
        border_color=t["border_strong"],
        focused_border_color=t["accent"],
        focused_border_width=1.5,
        filled=True,
        fill_color=t["bg_input"],
        label_style=ft.TextStyle(color=t["text_secondary"], size=13),
        text_style=ft.TextStyle(color=t["text"], size=14),
        hint_style=ft.TextStyle(color=t["text_muted"], size=13),
        cursor_color=t["accent"],
        on_change=lambda e: _clear_field_error(txt_username),
    )

    txt_password = ft.TextField(
        label="Password",
        hint_text="Masukkan password",
        password=True,
        can_reveal_password=True,
        border_radius=10,
        border_color=t["border_strong"],
        focused_border_color=t["accent"],
        focused_border_width=1.5,
        filled=True,
        fill_color=t["bg_input"],
        label_style=ft.TextStyle(color=t["text_secondary"], size=13),
        text_style=ft.TextStyle(color=t["text"], size=14),
        hint_style=ft.TextStyle(color=t["text_muted"], size=13),
        cursor_color=t["accent"],
        on_submit=btn_login_click,
        on_change=lambda e: _clear_field_error(txt_password),
    )

    lbl_error = ft.Text(
        value="",
        color=t["danger"],
        size=12,
        weight=ft.FontWeight.W_500,
        visible=False,
        text_align=ft.TextAlign.CENTER,
    )

    btn_login = ft.ElevatedButton(
        content=ft.Text("Masuk", color=ft.Colors.WHITE, size=14, weight=ft.FontWeight.W_600),
        style=ft.ButtonStyle(
            bgcolor={
                ft.ControlState.DEFAULT: t["accent"],
                ft.ControlState.HOVERED: t["accent_hover"],
                ft.ControlState.DISABLED: t["border_strong"],
            },
            shape=ft.RoundedRectangleBorder(radius=10),
            elevation=0,
            padding=ft.Padding.symmetric(vertical=15),
        ),
        expand=True,
        on_click=btn_login_click,
    )

    form_card = ft.Container(
        content=ft.Column(
            controls=[
                header_row,
                ft.Divider(height=20, thickness=1, color=t["border"]),
                txt_username,
                txt_password,
                lbl_error,
                ft.Container(height=4),
                ft.Row(controls=[btn_login]),
            ],
            spacing=12,
        ),
        bgcolor=t["bg_surface"],
        border=ft.Border.all(1, t["border"]),
        border_radius=16,
        padding=ft.Padding.symmetric(horizontal=24, vertical=28),
        width=min((page.window.width - 40) if page.window.width else 350, 380),
    )

    top_bar = ft.Row(
        controls=[
            ft.TextButton(
                content=ft.Row(
                    controls=[
                        ft.Icon(
                            ft.Icons.LIGHT_MODE_OUTLINED if dark else ft.Icons.DARK_MODE_OUTLINED,
                            size=16,
                            color=t["text_secondary"],
                        ),
                        ft.Text(
                            "Mode Terang" if dark else "Mode Gelap",
                            size=12,
                            color=t["text_secondary"],
                            weight=ft.FontWeight.W_500,
                        ),
                    ],
                    spacing=6,
                ),
                on_click=lambda e: toggle_theme(page),
            )
        ],
        alignment=ft.MainAxisAlignment.END,
    )

    footer = ft.Text(
        "Kasir Gorden · Aplikasi Mobile",
        size=11,
        color=t["text_muted"],
        text_align=ft.TextAlign.CENTER,
    )

    body = ft.Container(
        content=ft.Column(
            controls=[
                top_bar,
                ft.Container(expand=True),
                ft.Container(content=form_card, alignment=ft.Alignment.CENTER),
                ft.Container(expand=True),
                ft.Container(content=footer, alignment=ft.Alignment.CENTER, padding=ft.Padding.only(bottom=8)),
            ],
            expand=True,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        ),
        expand=True,
        bgcolor=t["bg_app"],
        padding=ft.Padding.symmetric(horizontal=20, vertical=16),
    )

    return ft.View(
        route="/login",
        controls=[body],
        padding=0,
        bgcolor=t["bg_app"],
        scroll=ft.ScrollMode.AUTO,
    )
