"""
views/order_history_view.py
───────────────────────────
Halaman Riwayat Pesanan & Lampiran Simulasi Foto — Kasir Gorden Mobile (Flet 0.86+)
"""

import os
import threading
import flet as ft
from database.db import (
    ambil_detail_ruangan,
    ambil_foto_pesanan,
    ambil_semua_pesanan,
    hapus_pesanan_by_id,
    resolve_asset_path,
)
from utils.theme import asset_src, card_container, get_tokens, surface_app_bar


def _parse_pair(raw: str, first_key: str, second_key: str) -> tuple[str, str]:
    """Memisahkan teks gabungan seperti 'Gorden: X | Vitrase: Y' menjadi (X, Y)."""
    text = (raw or "").strip()
    if not text:
        return "-", "-"
    if "|" not in text:
        return text, "-"
    parts = [p.strip() for p in text.split("|", 1)]
    first = parts[0].split(":", 1)[1].strip() if parts[0].startswith(f"{first_key}:") else parts[0]
    second = parts[1].split(":", 1)[1].strip() if parts[1].startswith(f"{second_key}:") else parts[1]
    return first or "-", second or "-"


def _fetch_all_orders(search: str = "") -> list[tuple]:
    try:
        return ambil_semua_pesanan(search)
    except Exception as ex:
        print(f"[History] fetch error: {ex}")
        return []


def _fetch_detail_rooms(id_pesanan: int) -> list[tuple]:
    try:
        return ambil_detail_ruangan(id_pesanan)
    except Exception as ex:
        print(f"[History] detail error: {ex}")
        return []


def _fetch_order_photos(id_pesanan: int) -> list[tuple]:
    try:
        return ambil_foto_pesanan(id_pesanan)
    except Exception as ex:
        print(f"[History] photos error: {ex}")
        return []


def order_history_view(page: ft.Page) -> ft.View:
    """Membuat dan mengembalikan View Riwayat Pesanan."""
    t = get_tokens(page)

    req_seq: list[int] = [0]
    list_cards = ft.Column(spacing=10)
    lbl_empty = ft.Text("Belum ada pesanan.", size=13, color=t["text_secondary"], text_align=ft.TextAlign.CENTER)
    lbl_loading = ft.Text("Memuat data...", size=13, color=t["text_secondary"], text_align=ft.TextAlign.CENTER)

    txt_search = ft.TextField(
        hint_text="Cari nama pembeli...",
        prefix_icon=ft.Icons.SEARCH_ROUNDED,
        border_radius=10,
        border_color=t["border_strong"],
        focused_border_color=t["accent"],
        filled=True,
        fill_color=t["bg_surface"],
        text_style=ft.TextStyle(color=t["text"], size=13),
        hint_style=ft.TextStyle(color=t["text_muted"], size=13),
        height=44,
        content_padding=ft.Padding.symmetric(horizontal=12, vertical=8),
    )

    def show_snack(message: str, success: bool = True) -> None:
        page.show_dialog(
            ft.SnackBar(
                content=ft.Text(message, color=ft.Colors.WHITE),
                bgcolor=t["success"] if success else t["danger"],
                duration=2500,
            )
        )

    def show_detail_sheet(id_pesanan: int, nama: str, tanggal: str, total: int):
        rooms = _fetch_detail_rooms(id_pesanan)
        photos = _fetch_order_photos(id_pesanan)
        total_fmt = f"Rp {total:,}".replace(",", ".")

        def room_card(r: tuple) -> ft.Container:
            nama_r = r[0] or "Ruangan"
            g_l, g_t, g_tipe = r[1], r[2], r[3] or "-"
            v_l, v_t, v_tipe = r[4], r[5], r[6] or "-"
            batang_g, batang_v = _parse_pair(r[7] or "-", "Gorden", "Vitrase")
            renda = r[8] or "-"
            ring = r[9] or "-"
            tali, hook = _parse_pair(r[10] or "-", "Tali", "Hook")

            def row_info(label: str, val: str) -> ft.Row:
                return ft.Row(
                    controls=[
                        ft.Text(label, size=12, color=t["text_secondary"], width=108),
                        ft.Text(str(val), size=12, color=t["text"], weight=ft.FontWeight.W_500, expand=True),
                    ]
                )

            ukuran_g = f"{g_l}m x {g_t}m" if (g_l or g_t) else "-"
            ukuran_v = f"{v_l}m x {v_t}m" if (v_l or v_t) else "-"

            return ft.Container(
                content=ft.Column(
                    controls=[
                        ft.Container(
                            content=ft.Text(
                                nama_r,
                                size=13,
                                weight=ft.FontWeight.W_600,
                                color=t["accent_text"],
                            ),
                            bgcolor=t["accent_soft"],
                            border_radius=ft.BorderRadius.only(top_left=12, top_right=12),
                            padding=ft.Padding.symmetric(horizontal=14, vertical=9),
                        ),
                        ft.Container(
                            content=ft.Column(
                                controls=[
                                    row_info("Gorden", ukuran_g),
                                    row_info("Jenis Kain", g_tipe),
                                    row_info("Batang Gorden", batang_g),
                                    ft.Divider(height=1, color=t["border"]),
                                    row_info("Vitrase", ukuran_v),
                                    row_info("Jenis Vitrase", v_tipe),
                                    row_info("Batang Vitrase", batang_v),
                                    ft.Divider(height=1, color=t["border"]),
                                    row_info("Renda", renda),
                                    row_info("Ring", ring),
                                    row_info("Tali", tali),
                                    row_info("Hook", hook),
                                ],
                                spacing=6,
                            ),
                            padding=ft.Padding.symmetric(horizontal=14, vertical=10),
                        ),
                    ],
                    spacing=0,
                ),
                bgcolor=t["bg_input"],
                border=ft.Border.all(1, t["border"]),
                border_radius=12,
            )

        content_controls = [
            ft.Column(
                controls=[
                    ft.Text(nama, size=16, weight=ft.FontWeight.W_700, color=t["text"]),
                    ft.Text(tanggal, size=12, color=t["text_muted"]),
                    ft.Row(
                        controls=[
                            ft.Text("Total Nota:", size=13, color=t["text_secondary"]),
                            ft.Text(total_fmt, size=16, weight=ft.FontWeight.W_700, color=t["accent_text"]),
                        ],
                        spacing=8,
                    ),
                ],
                spacing=3,
            ),
            ft.Divider(height=16, color=t["border"]),
            ft.Text(
                f"Detail Ruangan ({len(rooms)})",
                size=13,
                weight=ft.FontWeight.W_600,
                color=t["text"],
            ),
            ft.Container(height=6),
        ]

        if rooms:
            for r in rooms:
                content_controls.append(room_card(r))
                content_controls.append(ft.Container(height=8))
        else:
            content_controls.append(ft.Text("Tidak ada data ruangan.", size=12, color=t["text_muted"]))

        if photos:
            content_controls.append(ft.Divider(height=16, color=t["border"]))
            content_controls.append(
                ft.Text(
                    f"Lampiran Simulasi Foto ({len(photos)})",
                    size=13,
                    weight=ft.FontWeight.W_600,
                    color=t["text"],
                )
            )
            content_controls.append(ft.Container(height=6))
            for _fid, judul, fpath, mode, ftgl in photos:
                abs_p = resolve_asset_path(fpath)
                badge_label = "Render AI" if mode == "ai" else "Editor Manual"
                img_widget: ft.Control
                if abs_p and os.path.exists(abs_p):
                    img_widget = ft.Image(
                        src=asset_src(abs_p),
                        fit=ft.BoxFit.CONTAIN,
                        height=190,
                        border_radius=8,
                    )
                else:
                    img_widget = ft.Text("File gambar tidak ditemukan.", size=12, color=t["text_muted"])

                content_controls.append(
                    ft.Container(
                        content=ft.Column(
                            controls=[
                                ft.Row(
                                    controls=[
                                        ft.Text(
                                            judul or "Simulasi Pemasangan",
                                            size=12,
                                            weight=ft.FontWeight.W_600,
                                            color=t["text"],
                                            expand=True,
                                        ),
                                        ft.Container(
                                            content=ft.Text(
                                                badge_label,
                                                size=10,
                                                color=t["accent_text"],
                                                weight=ft.FontWeight.W_600,
                                            ),
                                            bgcolor=t["accent_soft"],
                                            border_radius=6,
                                            padding=ft.Padding.symmetric(horizontal=6, vertical=2),
                                        ),
                                    ]
                                ),
                                img_widget,
                                ft.Text(str(ftgl or "")[:16], size=11, color=t["text_muted"]),
                            ],
                            spacing=6,
                        ),
                        bgcolor=t["bg_input"],
                        border=ft.Border.all(1, t["border"]),
                        border_radius=12,
                        padding=10,
                    )
                )
                content_controls.append(ft.Container(height=8))

        bs = ft.BottomSheet(
            bgcolor=t["bg_surface"],
            content=ft.Container(
                content=ft.Column(
                    controls=[
                        ft.Row(
                            controls=[
                                ft.Text(
                                    f"Detail Pesanan #{id_pesanan}",
                                    size=16,
                                    weight=ft.FontWeight.W_700,
                                    color=t["text"],
                                    expand=True,
                                ),
                                ft.IconButton(
                                    icon=ft.Icons.CLOSE_ROUNDED,
                                    icon_color=t["text_secondary"],
                                    on_click=lambda e: page.pop_dialog(),
                                ),
                            ]
                        ),
                        ft.Divider(height=1, color=t["border"]),
                        ft.Column(
                            controls=content_controls,
                            scroll=ft.ScrollMode.AUTO,
                            expand=True,
                        ),
                    ],
                    spacing=10,
                ),
                padding=ft.Padding.symmetric(horizontal=20, vertical=16),
                height=page.window.height * 0.78 if page.window.height else 620,
            ),
            draggable=True,
            show_drag_handle=True,
        )
        page.show_dialog(bs)

    def build_order_card(row: tuple) -> ft.Container:
        pid, tanggal, nama, hp, alamat, total_bayar = row
        try:
            total_val = int(total_bayar) if total_bayar is not None else 0
        except (ValueError, TypeError):
            total_val = 0
        total_fmt = f"Rp {total_val:,}".replace(",", ".")
        tgl_str = str(tanggal)[:16] if tanggal else "-"

        def on_tap(e):
            show_detail_sheet(pid, nama or "-", tgl_str, total_val)

        def on_hapus(e):
            def confirm_hapus(ev=None):
                page.pop_dialog()
                ok = hapus_pesanan_by_id(pid)
                show_snack(
                    "Pesanan berhasil dihapus." if ok else "Gagal menghapus pesanan.",
                    success=ok,
                )
                load_data()

            dlg = ft.AlertDialog(
                modal=True,
                bgcolor=t["bg_surface"],
                title=ft.Text("Hapus Pesanan?", weight=ft.FontWeight.W_700, color=t["text"]),
                content=ft.Text(
                    f"Pesanan #{pid} atas nama '{nama}' akan dihapus permanen.",
                    color=t["text_secondary"],
                ),
                actions=[
                    ft.TextButton("Batal", on_click=lambda ev: page.pop_dialog()),
                    ft.TextButton("Hapus", style=ft.ButtonStyle(color=t["danger"]), on_click=confirm_hapus),
                ],
                actions_alignment=ft.MainAxisAlignment.END,
            )
            page.show_dialog(dlg)

        return card_container(
            content=ft.Column(
                controls=[
                    ft.Row(
                        controls=[
                            ft.Container(
                                content=ft.Text(
                                    f"#{pid}",
                                    size=11,
                                    color=t["accent_text"],
                                    weight=ft.FontWeight.W_600,
                                ),
                                bgcolor=t["accent_soft"],
                                border_radius=6,
                                padding=ft.Padding.symmetric(horizontal=8, vertical=3),
                            ),
                            ft.Text(tgl_str, size=11, color=t["text_muted"], expand=True),
                            ft.IconButton(
                                icon=ft.Icons.DELETE_OUTLINE_ROUNDED,
                                icon_color=t["danger"],
                                icon_size=18,
                                tooltip="Hapus",
                                on_click=on_hapus,
                            ),
                        ],
                        spacing=8,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    ft.Text(nama or "-", size=15, weight=ft.FontWeight.W_600, color=t["text"]),
                    ft.Row(
                        controls=[
                            ft.Icon(ft.Icons.PHONE_OUTLINED, size=13, color=t["text_muted"]),
                            ft.Text(hp or "-", size=12, color=t["text_secondary"]),
                        ],
                        spacing=5,
                    ),
                    ft.Row(
                        controls=[
                            ft.Icon(ft.Icons.LOCATION_ON_OUTLINED, size=13, color=t["text_muted"]),
                            ft.Text(alamat or "-", size=12, color=t["text_secondary"], expand=True),
                        ],
                        spacing=5,
                    ),
                    ft.Divider(height=1, color=t["border"]),
                    ft.Row(
                        controls=[
                            ft.Text("Total Nota", size=12, color=t["text_secondary"], expand=True),
                            ft.Text(total_fmt, size=14, weight=ft.FontWeight.W_700, color=t["accent_text"]),
                        ]
                    ),
                ],
                spacing=6,
            ),
            tokens=t,
            padding=14,
            radius=14,
            on_click=on_tap,
        )

    async def _render_orders(seq: int, search: str, rows: list[tuple]) -> None:
        if seq != req_seq[0]:
            return
        list_cards.controls.clear()
        if rows:
            for row in rows:
                list_cards.controls.append(build_order_card(row))
        else:
            lbl_empty.value = "Tidak ada pesanan ditemukan." if search else "Belum ada pesanan."
            list_cards.controls.append(
                ft.Container(content=lbl_empty, alignment=ft.Alignment.CENTER, padding=40)
            )
        try:
            page.update()
        except Exception:
            pass

    def load_data(e=None):
        req_seq[0] += 1
        seq = req_seq[0]
        search = txt_search.value.strip() if txt_search.value else ""

        list_cards.controls.clear()
        list_cards.controls.append(
            ft.Container(content=lbl_loading, alignment=ft.Alignment.CENTER, padding=40)
        )
        try:
            page.update()
        except Exception:
            pass

        def _bg():
            rows = _fetch_all_orders(search)
            try:
                page.run_task(_render_orders, seq, search, rows)
            except Exception:
                pass

        threading.Thread(target=_bg, daemon=True).start()

    txt_search.on_submit = load_data
    txt_search.on_change = load_data

    app_bar = surface_app_bar(
        title="Riwayat Transaksi",
        tokens=t,
        leading=ft.IconButton(
            icon=ft.Icons.ARROW_BACK_ROUNDED,
            icon_color=t["text"],
            on_click=lambda e: page.run_task(page.push_route, "/dashboard"),
        ),
        actions=[
            ft.IconButton(
                icon=ft.Icons.REFRESH_ROUNDED,
                icon_color=t["text_secondary"],
                tooltip="Muat Ulang",
                on_click=load_data,
            )
        ],
    )

    body = ft.Column(
        controls=[
            ft.Divider(height=1, thickness=1, color=t["border"]),
            ft.Container(content=txt_search, padding=ft.Padding.symmetric(horizontal=16, vertical=12)),
            ft.Container(
                content=ft.ListView(
                    controls=[list_cards],
                    padding=ft.Padding.only(left=16, right=16, bottom=24),
                    spacing=0,
                    expand=True,
                ),
                expand=True,
            ),
        ],
        expand=True,
        spacing=0,
    )

    load_data()

    return ft.View(
        route="/order_history",
        controls=[app_bar, body],
        bgcolor=t["bg_app"],
        padding=0,
    )
