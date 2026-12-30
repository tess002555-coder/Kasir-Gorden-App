"""
views/inventory_view.py
───────────────────────
Halaman Data Barang / Inventori dengan Foto Produk — Kasir Gorden Mobile (Flet 0.86+)
"""

from datetime import datetime
import os
import threading
import flet as ft
from PIL import Image
from database.db import ambil_semua_barang_lengkap, get_connection, resolve_asset_path
from utils.theme import (
    ASSETS_DIR,
    asset_src,
    card_container,
    get_file_picker,
    get_tokens,
    surface_app_bar,
)

KATEGORI = ["Semua", "Gorden", "Vitrase", "Batangan", "Aksesoris"]
KATEGORI_FORM = ["Gorden", "Vitrase", "Batangan", "Aksesoris"]


def _save_barang_photo_copy(source_path: str) -> str:
    """Menyalin & mengompres ringan foto barang ke mobile/assets/barang/, mengembalikan path relatif."""
    dest_dir = os.path.join(ASSETS_DIR, "barang")
    os.makedirs(dest_dir, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")

    with Image.open(source_path) as img:
        has_alpha = img.mode in ("RGBA", "LA") or "transparency" in img.info
        img.thumbnail((640, 640), Image.Resampling.LANCZOS)
        if has_alpha:
            filename = f"barang_{stamp}.png"
            dest = os.path.join(dest_dir, filename)
            img.convert("RGBA").save(dest, format="PNG", optimize=True)
        else:
            filename = f"barang_{stamp}.jpg"
            dest = os.path.join(dest_dir, filename)
            img.convert("RGB").save(dest, format="JPEG", quality=88, optimize=True)
    return f"assets/barang/{filename}"


def _fetch_barang(kategori: str = "Semua", search: str = "") -> list[tuple]:
    try:
        rows = ambil_semua_barang_lengkap(kategori)
        q = (search or "").strip().lower()
        if q:
            rows = [r for r in rows if q in str(r[1] or "").lower()]
        return rows
    except Exception as ex:
        print(f"[Inventory] fetch error: {ex}")
        return []


def _save_barang(
    nama: str,
    kategori: str,
    harga: int,
    foto_path: str = "",
    barang_id: int | None = None,
) -> bool:
    conn = None
    try:
        conn = get_connection()
        cursor = conn.cursor()
        if barang_id:
            cursor.execute(
                "UPDATE barang SET nama_barang=?, kategori=?, harga=?, foto_path=? WHERE id=?",
                (nama, kategori, int(harga), foto_path, barang_id),
            )
        else:
            cursor.execute(
                "INSERT INTO barang (nama_barang, kategori, harga, foto_path) VALUES (?, ?, ?, ?)",
                (nama, kategori, int(harga), foto_path),
            )
        conn.commit()
        return True
    except Exception as ex:
        if conn:
            conn.rollback()
        print(f"[Inventory] save error: {ex}")
        return False
    finally:
        if conn:
            conn.close()


def _delete_barang(barang_id: int) -> bool:
    conn = None
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM barang WHERE id = ?", (barang_id,))
        conn.commit()
        return True
    except Exception as ex:
        if conn:
            conn.rollback()
        print(f"[Inventory] delete error: {ex}")
        return False
    finally:
        if conn:
            conn.close()


def inventory_view(page: ft.Page) -> ft.View:
    """Membuat dan mengembalikan View Data Barang."""
    t = get_tokens(page)
    picker = get_file_picker(page)

    filter_aktif: list[str] = ["Semua"]
    req_seq: list[int] = [0]
    list_cards = ft.Column(spacing=10)
    row_filter = ft.Row(spacing=8, scroll=ft.ScrollMode.AUTO)
    lbl_count = ft.Text("", size=11, color=t["text_muted"])

    txt_search = ft.TextField(
        hint_text="Cari nama barang...",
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

    def rebuild_filter_chips():
        row_filter.controls.clear()
        for kat in KATEGORI:
            active = kat == filter_aktif[0]
            chip = ft.Container(
                content=ft.Text(
                    kat,
                    size=12,
                    color=ft.Colors.WHITE if active else t["text_secondary"],
                    weight=ft.FontWeight.W_600,
                ),
                bgcolor=t["accent"] if active else t["bg_surface"],
                border=ft.Border.all(1, t["accent"] if active else t["border_strong"]),
                border_radius=20,
                padding=ft.Padding.symmetric(horizontal=14, vertical=7),
                on_click=lambda e, k=kat: set_filter(k),
                ink=True,
            )
            row_filter.controls.append(chip)

    def set_filter(kat: str):
        filter_aktif[0] = kat
        rebuild_filter_chips()
        load_data()

    def _thumbnail_control(nama: str, kat: str, foto_abs: str) -> ft.Container:
        if foto_abs and os.path.exists(foto_abs):
            return ft.Container(
                content=ft.Image(
                    src=asset_src(foto_abs),
                    width=50,
                    height=50,
                    fit=ft.BoxFit.COVER,
                    border_radius=10,
                ),
                width=50,
                height=50,
                border_radius=10,
                border=ft.Border.all(1, t["border"]),
                bgcolor=t["bg_subtle"],
                clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
            )
        return ft.Container(
            content=ft.Text(
                kat[0].upper() if kat else "B",
                size=16,
                color=t["accent_text"],
                weight=ft.FontWeight.W_700,
            ),
            width=50,
            height=50,
            border_radius=10,
            bgcolor=t["accent_soft"],
            border=ft.Border.all(1, t["border"]),
            alignment=ft.Alignment.CENTER,
        )

    def build_barang_card(row: tuple) -> ft.Container:
        bid, nama, kat, harga, foto_abs = row
        try:
            harga_val = int(harga)
        except (ValueError, TypeError):
            harga_val = 0
        harga_fmt = f"Rp {harga_val:,}".replace(",", ".")

        # Konversi kembali ke path relatif jika berada di mobile/assets/
        rel_existing = ""
        if foto_abs:
            norm_assets = os.path.normcase(os.path.abspath(ASSETS_DIR))
            norm_target = os.path.normcase(os.path.abspath(foto_abs))
            if norm_target.startswith(norm_assets + os.sep):
                rel_existing = "assets/" + os.path.relpath(foto_abs, ASSETS_DIR).replace("\\", "/")
            else:
                rel_existing = foto_abs

        def on_edit(e):
            open_form_sheet(bid, nama, kat, harga_val, rel_existing)

        def on_hapus(e):
            def confirm_hapus(ev=None):
                page.pop_dialog()
                ok = _delete_barang(bid)
                show_snack("Barang berhasil dihapus." if ok else "Gagal menghapus.", success=ok)
                load_data()

            dlg = ft.AlertDialog(
                modal=True,
                bgcolor=t["bg_surface"],
                title=ft.Text("Hapus Barang?", weight=ft.FontWeight.W_700, color=t["text"]),
                content=ft.Text(f"'{nama}' akan dihapus dari database.", color=t["text_secondary"]),
                actions=[
                    ft.TextButton("Batal", on_click=lambda ev: page.pop_dialog()),
                    ft.TextButton("Hapus", style=ft.ButtonStyle(color=t["danger"]), on_click=confirm_hapus),
                ],
                actions_alignment=ft.MainAxisAlignment.END,
            )
            page.show_dialog(dlg)

        return card_container(
            content=ft.Row(
                controls=[
                    _thumbnail_control(nama, kat, foto_abs),
                    ft.Column(
                        controls=[
                            ft.Text(nama, size=14, weight=ft.FontWeight.W_600, color=t["text"]),
                            ft.Row(
                                controls=[
                                    ft.Container(
                                        content=ft.Text(
                                            kat,
                                            size=10,
                                            color=t["accent_text"],
                                            weight=ft.FontWeight.W_600,
                                        ),
                                        bgcolor=t["accent_soft"],
                                        border_radius=6,
                                        padding=ft.Padding.symmetric(horizontal=6, vertical=2),
                                    ),
                                    ft.Text(
                                        harga_fmt,
                                        size=12,
                                        color=t["text_secondary"],
                                        weight=ft.FontWeight.W_600,
                                    ),
                                ],
                                spacing=8,
                            ),
                        ],
                        spacing=4,
                        expand=True,
                    ),
                    ft.Row(
                        controls=[
                            ft.IconButton(
                                icon=ft.Icons.EDIT_OUTLINED,
                                icon_color=t["accent"],
                                icon_size=18,
                                tooltip="Edit",
                                on_click=on_edit,
                            ),
                            ft.IconButton(
                                icon=ft.Icons.DELETE_OUTLINE_ROUNDED,
                                icon_color=t["danger"],
                                icon_size=18,
                                tooltip="Hapus",
                                on_click=on_hapus,
                            ),
                        ],
                        spacing=0,
                    ),
                ],
                spacing=12,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
            tokens=t,
            padding=ft.Padding.symmetric(horizontal=12, vertical=10),
            radius=12,
        )

    def open_form_sheet(edit_id=None, init_nama="", init_kat="Gorden", init_harga=0, init_foto=""):
        is_edit = edit_id is not None
        if init_kat not in KATEGORI_FORM:
            init_kat = "Aksesoris"

        foto_state = {"existing": init_foto, "picked": ""}

        txt_f_nama = ft.TextField(
            label="Nama Barang *",
            value=init_nama,
            hint_text="Misal: Kain Blackout Premium",
            border_radius=10,
            border_color=t["border_strong"],
            focused_border_color=t["accent"],
            filled=True,
            fill_color=t["bg_input"],
            text_style=ft.TextStyle(color=t["text"], size=14),
        )
        dd_f_kat = ft.Dropdown(
            label="Kategori *",
            value=init_kat,
            options=[ft.dropdown.Option(k) for k in KATEGORI_FORM],
            border_radius=10,
            border_color=t["border_strong"],
            focused_border_color=t["accent"],
            filled=True,
            fill_color=t["bg_input"],
            text_style=ft.TextStyle(color=t["text"], size=14),
        )
        txt_f_harga = ft.TextField(
            label="Harga per Meter/Pcs (Rp) *",
            value=str(init_harga) if init_harga else "",
            hint_text="Angka saja, misal: 85000",
            keyboard_type=ft.KeyboardType.NUMBER,
            border_radius=10,
            border_color=t["border_strong"],
            focused_border_color=t["accent"],
            filled=True,
            fill_color=t["bg_input"],
            text_style=ft.TextStyle(color=t["text"], size=14),
        )

        lbl_foto = ft.Text(
            os.path.basename(init_foto) if init_foto else "Belum ada foto",
            size=12,
            color=t["text_secondary"],
            expand=True,
        )
        btn_hapus_foto = ft.TextButton(
            "Hapus",
            style=ft.ButtonStyle(color=t["danger"]),
            visible=bool(init_foto),
        )
        lbl_err_form = ft.Text("", color=t["danger"], size=12, visible=False)

        def refresh_foto_label():
            active = foto_state["picked"] or foto_state["existing"]
            lbl_foto.value = os.path.basename(active) if active else "Belum ada foto"
            btn_hapus_foto.visible = bool(active)
            try:
                page.update()
            except Exception:
                pass

        async def on_pick_foto(ev):
            files = await picker.pick_files(
                dialog_title="Pilih Foto Barang",
                file_type=ft.FilePickerFileType.IMAGE,
            )
            if files and files[0].path:
                foto_state["picked"] = files[0].path
                refresh_foto_label()

        def on_remove_foto(ev):
            foto_state["picked"] = ""
            foto_state["existing"] = ""
            refresh_foto_label()

        btn_hapus_foto.on_click = on_remove_foto

        def on_save_form(ev):
            nama_v = txt_f_nama.value.strip() if txt_f_nama.value else ""
            kat_v = dd_f_kat.value or "Gorden"
            harga_s = txt_f_harga.value.strip() if txt_f_harga.value else ""

            if not nama_v:
                lbl_err_form.value = "Nama barang wajib diisi."
                lbl_err_form.visible = True
                page.update()
                return
            try:
                harga_v = int(harga_s.replace("Rp", "").replace(".", "").replace(",", "").strip())
            except ValueError:
                lbl_err_form.value = "Harga harus berupa angka."
                lbl_err_form.visible = True
                page.update()
                return
            if harga_v <= 0:
                lbl_err_form.value = "Harga harus lebih dari 0."
                lbl_err_form.visible = True
                page.update()
                return

            final_foto = foto_state["existing"]
            if foto_state["picked"]:
                try:
                    final_foto = _save_barang_photo_copy(foto_state["picked"])
                except Exception as ex:
                    lbl_err_form.value = f"Gagal memproses foto: {ex}"
                    lbl_err_form.visible = True
                    page.update()
                    return

            lbl_err_form.visible = False
            ok = _save_barang(nama_v, kat_v, harga_v, final_foto, edit_id)
            page.pop_dialog()
            show_snack(
                ("Barang berhasil diperbarui." if is_edit else "Barang berhasil ditambahkan.")
                if ok
                else "Gagal menyimpan barang.",
                success=ok,
            )
            load_data()

        btn_save_form = ft.ElevatedButton(
            content=ft.Text(
                "Simpan Barang" if is_edit else "Tambah Barang",
                color=ft.Colors.WHITE,
                weight=ft.FontWeight.W_600,
            ),
            style=ft.ButtonStyle(
                bgcolor={ft.ControlState.DEFAULT: t["accent"]},
                shape=ft.RoundedRectangleBorder(radius=10),
                elevation=0,
                padding=ft.Padding.symmetric(vertical=14),
            ),
            expand=True,
            on_click=on_save_form,
        )

        bs = ft.BottomSheet(
            bgcolor=t["bg_surface"],
            content=ft.Container(
                content=ft.Column(
                    controls=[
                        ft.Row(
                            controls=[
                                ft.Text(
                                    "Edit Barang" if is_edit else "Tambah Barang Baru",
                                    size=16,
                                    weight=ft.FontWeight.W_700,
                                    color=t["text"],
                                    expand=True,
                                ),
                                ft.IconButton(
                                    icon=ft.Icons.CLOSE_ROUNDED,
                                    icon_color=t["text_secondary"],
                                    on_click=lambda ev: page.pop_dialog(),
                                ),
                            ]
                        ),
                        ft.Divider(height=1, color=t["border"]),
                        txt_f_nama,
                        dd_f_kat,
                        txt_f_harga,
                        ft.Container(
                            content=ft.Row(
                                controls=[
                                    ft.OutlinedButton(
                                        content=ft.Text("Pilih Foto", color=t["text"], size=13),
                                        style=ft.ButtonStyle(
                                            side=ft.BorderSide(1, t["border_strong"]),
                                            shape=ft.RoundedRectangleBorder(radius=10),
                                        ),
                                        on_click=lambda ev: page.run_task(on_pick_foto, ev),
                                    ),
                                    lbl_foto,
                                    btn_hapus_foto,
                                ],
                                spacing=10,
                                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            ),
                            bgcolor=t["bg_subtle"],
                            border_radius=10,
                            padding=ft.Padding.symmetric(horizontal=10, vertical=8),
                        ),
                        lbl_err_form,
                        ft.Row(controls=[btn_save_form]),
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

    lbl_loading = ft.Text("Memuat data...", size=13, color=t["text_secondary"], text_align=ft.TextAlign.CENTER)
    lbl_empty = ft.Text(
        "Belum ada barang yang cocok.",
        size=13,
        color=t["text_secondary"],
        text_align=ft.TextAlign.CENTER,
    )

    async def _render_rows(seq: int, rows: list[tuple]) -> None:
        if seq != req_seq[0]:
            return
        list_cards.controls.clear()
        lbl_count.value = f"{len(rows)} barang"
        if rows:
            for row in rows:
                list_cards.controls.append(build_barang_card(row))
        else:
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
        kat = filter_aktif[0]
        q = txt_search.value.strip() if txt_search.value else ""

        list_cards.controls.clear()
        list_cards.controls.append(
            ft.Container(content=lbl_loading, alignment=ft.Alignment.CENTER, padding=40)
        )
        try:
            page.update()
        except Exception:
            pass

        def _bg():
            rows = _fetch_barang(kat, q)
            try:
                page.run_task(_render_rows, seq, rows)
            except Exception:
                pass

        threading.Thread(target=_bg, daemon=True).start()

    txt_search.on_change = load_data
    txt_search.on_submit = load_data

    app_bar = surface_app_bar(
        title="Data Barang",
        tokens=t,
        leading=ft.IconButton(
            icon=ft.Icons.ARROW_BACK_ROUNDED,
            icon_color=t["text"],
            on_click=lambda e: page.run_task(page.push_route, "/dashboard"),
        ),
        actions=[
            ft.IconButton(
                icon=ft.Icons.ADD_ROUNDED,
                icon_color=t["accent"],
                tooltip="Tambah Barang",
                on_click=lambda e: open_form_sheet(),
            )
        ],
    )

    rebuild_filter_chips()

    body = ft.Column(
        controls=[
            ft.Divider(height=1, thickness=1, color=t["border"]),
            ft.Container(
                content=ft.Column(
                    controls=[
                        txt_search,
                        ft.Row(
                            controls=[
                                ft.Container(content=row_filter, expand=True),
                                lbl_count,
                            ],
                            vertical_alignment=ft.CrossAxisAlignment.CENTER,
                            spacing=8,
                        ),
                    ],
                    spacing=10,
                ),
                padding=ft.Padding.symmetric(horizontal=16, vertical=12),
            ),
            ft.Container(
                content=ft.ListView(
                    controls=[list_cards],
                    padding=ft.Padding.only(left=16, right=16, bottom=84),
                    spacing=0,
                    expand=True,
                ),
                expand=True,
            ),
        ],
        expand=True,
        spacing=0,
    )

    fab = ft.FloatingActionButton(
        icon=ft.Icons.ADD_ROUNDED,
        bgcolor=t["accent"],
        foreground_color=ft.Colors.WHITE,
        tooltip="Tambah Barang",
        on_click=lambda e: open_form_sheet(),
        elevation=2,
    )

    load_data()

    return ft.View(
        route="/inventory",
        controls=[app_bar, body],
        bgcolor=t["bg_app"],
        padding=0,
        floating_action_button=fab,
        floating_action_button_location=ft.FloatingActionButtonLocation.END_FLOAT,
    )
