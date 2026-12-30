"""
views/order_new_view.py
───────────────────────
Halaman Input Pesanan Baru Pine-and-Stone — Kasir Gorden Mobile (Flet 0.86+)
"""

import copy
from datetime import datetime
import threading
import flet as ft
from database.db import get_connection
from utils.theme import card_container, get_tokens, surface_app_bar

NONE_VAL = "-- Pilih Barang --"


def _to_float(val) -> float:
    try:
        text = str(val).strip().replace(",", ".")
        return float(text) if text else 0.0
    except (ValueError, TypeError):
        return 0.0


def _load_master_barang() -> tuple[dict, dict]:
    """Ambil data master barang dari DB. Return: (master_dict, harga_map)."""
    master = {"Gorden": [], "Vitrase": [], "Batangan": [], "Aksesoris": []}
    harga = {}
    conn = None
    try:
        conn = get_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT nama_barang, kategori, harga FROM barang ORDER BY nama_barang")
        for nama, kat, harga_val in cursor.fetchall():
            kat_c = str(kat).strip().capitalize()
            if kat_c not in master:
                kat_c = "Aksesoris"
            if nama not in master[kat_c]:
                master[kat_c].append(nama)
            try:
                harga[nama] = int(harga_val)
            except (ValueError, TypeError):
                harga[nama] = 0
    except Exception as ex:
        print(f"[OrderNew] load barang error: {ex}")
    finally:
        if conn:
            conn.close()
    return master, harga


def _hitung_total(list_ruangan: list, harga_map: dict) -> int:
    """Hitung total harga seluruh ruangan."""
    total = 0
    for r in list_ruangan:
        g_l = _to_float(r.get("g_l"))
        g_t = _to_float(r.get("g_t"))
        v_l = _to_float(r.get("v_l"))
        v_t = _to_float(r.get("v_t"))

        if r.get("g_tipe") and r["g_tipe"] != NONE_VAL:
            total += int(g_l * g_t * harga_map.get(r["g_tipe"], 0))

        if r.get("v_tipe") and r["v_tipe"] != NONE_VAL and v_l > 0 and v_t > 0:
            total += int(v_l * v_t * harga_map.get(r["v_tipe"], 0))

        if r.get("a_batang") and r["a_batang"] != NONE_VAL and g_l > 0:
            total += int((g_l + 0.2) * harga_map.get(r["a_batang"], 0))

        if r.get("a_batang_v") and r["a_batang_v"] != NONE_VAL and v_l > 0:
            total += int((v_l + 0.2) * harga_map.get(r["a_batang_v"], 0))

        if r.get("a_renda") and r["a_renda"] != NONE_VAL:
            total += int(g_l * harga_map.get(r["a_renda"], 0))

        if r.get("a_ring") and r["a_ring"] != NONE_VAL:
            total += int(g_l * 8 * harga_map.get(r["a_ring"], 0))

        if r.get("a_tali") and r["a_tali"] != NONE_VAL:
            total += int(2 * harga_map.get(r["a_tali"], 0))

        if r.get("a_hook") and r["a_hook"] != NONE_VAL:
            total += int(2 * harga_map.get(r["a_hook"], 0))

    return total


def order_new_view(page: ft.Page) -> ft.View:
    """Membuat dan mengembalikan View Input Pesanan Baru."""
    t = get_tokens(page)

    list_ruangan: list[dict] = []
    harga_map: dict = {}
    master_barang: dict = {"Gorden": [], "Vitrase": [], "Batangan": [], "Aksesoris": []}
    idx_aktif: list[int] = [0]

    def show_snack(message: str, success: bool = True) -> None:
        page.show_dialog(
            ft.SnackBar(
                content=ft.Text(message, color=ft.Colors.WHITE),
                bgcolor=t["success"] if success else t["danger"],
                duration=3000,
            )
        )

    def new_room_data(n: int) -> dict:
        return {
            "nama_ruang": f"Ruangan {n}",
            "g_l": "", "g_t": "", "g_tipe": NONE_VAL,
            "v_l": "", "v_t": "", "v_tipe": NONE_VAL,
            "a_batang": NONE_VAL, "a_batang_v": NONE_VAL,
            "a_renda": NONE_VAL, "a_ring": NONE_VAL,
            "a_tali": NONE_VAL, "a_hook": NONE_VAL,
        }

    list_ruangan.append(new_room_data(1))

    def _tf(label: str, hint: str = "", **kwargs) -> ft.TextField:
        return ft.TextField(
            label=label,
            hint_text=hint or None,
            border_radius=10,
            border_color=t["border_strong"],
            focused_border_color=t["accent"],
            filled=True,
            fill_color=t["bg_input"],
            label_style=ft.TextStyle(color=t["text_secondary"], size=12),
            text_style=ft.TextStyle(color=t["text"], size=14),
            hint_style=ft.TextStyle(color=t["text_muted"], size=13),
            cursor_color=t["accent"],
            **kwargs,
        )

    txt_nama = _tf("Nama Pembeli *", "Nama lengkap pelanggan")
    txt_hp = _tf("No. HP / WA", "08xxxxxxxxxx", keyboard_type=ft.KeyboardType.PHONE)
    txt_alamat = _tf("Alamat Pengiriman", "Alamat lengkap pemasangan", multiline=True, min_lines=1, max_lines=3)
    txt_nama_ruang = _tf("Nama Ruangan", "Contoh: Kamar Utama")

    txt_g_l = _tf("Lebar Gorden (m)", "0,0", keyboard_type=ft.KeyboardType.NUMBER, expand=True)
    txt_g_t = _tf("Tinggi Gorden (m)", "0,0", keyboard_type=ft.KeyboardType.NUMBER, expand=True)
    txt_v_l = _tf("Lebar Vitrase (m)", "0,0", keyboard_type=ft.KeyboardType.NUMBER, expand=True)
    txt_v_t = _tf("Tinggi Vitrase (m)", "0,0", keyboard_type=ft.KeyboardType.NUMBER, expand=True)

    def make_dd(label: str, options: list[str]) -> ft.Dropdown:
        return ft.Dropdown(
            label=label,
            options=[ft.dropdown.Option(NONE_VAL)] + [ft.dropdown.Option(o) for o in options],
            value=NONE_VAL,
            border_radius=10,
            border_color=t["border_strong"],
            focused_border_color=t["accent"],
            filled=True,
            fill_color=t["bg_input"],
            label_style=ft.TextStyle(color=t["text_secondary"], size=12),
            text_style=ft.TextStyle(color=t["text"], size=13),
        )

    dd_g_tipe = make_dd("Jenis Kain Gorden", master_barang["Gorden"])
    dd_v_tipe = make_dd("Jenis Kain Vitrase", master_barang["Vitrase"])
    dd_a_batang = make_dd("Rel / Batang Gorden", master_barang["Batangan"])
    dd_a_batang_v = make_dd("Rel / Batang Vitrase", master_barang["Batangan"])
    dd_a_renda = make_dd("Renda / Poni Gorden", master_barang["Aksesoris"])
    dd_a_ring = make_dd("Ring Gorden (8 pcs/m)", master_barang["Aksesoris"])
    dd_a_tali = make_dd("Tali Gorden", master_barang["Aksesoris"])
    dd_a_hook = make_dd("Hook / Kaitan", master_barang["Aksesoris"])

    lbl_total = ft.Text("Rp 0", size=20, weight=ft.FontWeight.W_700, color=t["accent_text"])
    row_tabs = ft.Row(scroll=ft.ScrollMode.AUTO, spacing=8)

    def rebuild_tabs():
        row_tabs.controls.clear()
        for i, r in enumerate(list_ruangan):
            active = i == idx_aktif[0]
            chip = ft.Container(
                content=ft.Text(
                    r["nama_ruang"],
                    size=12,
                    color=ft.Colors.WHITE if active else t["text_secondary"],
                    weight=ft.FontWeight.W_600,
                ),
                bgcolor=t["accent"] if active else t["bg_subtle"],
                border=ft.Border.all(1, t["accent"] if active else t["border_strong"]),
                border_radius=20,
                padding=ft.Padding.symmetric(horizontal=14, vertical=7),
                on_click=lambda e, idx=i: switch_room(idx),
                ink=True,
            )
            row_tabs.controls.append(chip)
        row_tabs.controls.append(
            ft.IconButton(
                icon=ft.Icons.ADD_CIRCLE_OUTLINE_ROUNDED,
                icon_color=t["accent"],
                tooltip="Tambah Ruangan",
                on_click=lambda e: tambah_ruangan(),
            )
        )

    def save_current_to_memory():
        idx = idx_aktif[0]
        if idx >= len(list_ruangan):
            return
        r = list_ruangan[idx]
        r["nama_ruang"] = txt_nama_ruang.value or f"Ruangan {idx + 1}"
        r["g_l"] = txt_g_l.value or ""
        r["g_t"] = txt_g_t.value or ""
        r["g_tipe"] = dd_g_tipe.value or NONE_VAL
        r["v_l"] = txt_v_l.value or ""
        r["v_t"] = txt_v_t.value or ""
        r["v_tipe"] = dd_v_tipe.value or NONE_VAL
        r["a_batang"] = dd_a_batang.value or NONE_VAL
        r["a_batang_v"] = dd_a_batang_v.value or NONE_VAL
        r["a_renda"] = dd_a_renda.value or NONE_VAL
        r["a_ring"] = dd_a_ring.value or NONE_VAL
        r["a_tali"] = dd_a_tali.value or NONE_VAL
        r["a_hook"] = dd_a_hook.value or NONE_VAL

    def load_room_to_form(idx: int):
        r = list_ruangan[idx]
        txt_nama_ruang.value = r["nama_ruang"]
        txt_g_l.value = r["g_l"]
        txt_g_t.value = r["g_t"]
        dd_g_tipe.value = r["g_tipe"]
        txt_v_l.value = r["v_l"]
        txt_v_t.value = r["v_t"]
        dd_v_tipe.value = r["v_tipe"]
        dd_a_batang.value = r["a_batang"]
        dd_a_batang_v.value = r["a_batang_v"]
        dd_a_renda.value = r["a_renda"]
        dd_a_ring.value = r["a_ring"]
        dd_a_tali.value = r["a_tali"]
        dd_a_hook.value = r["a_hook"]
        update_total()

    def update_total(e=None):
        save_current_to_memory()
        total = _hitung_total(list_ruangan, harga_map)
        lbl_total.value = f"Rp {total:,}".replace(",", ".")
        try:
            page.update()
        except Exception:
            pass

    def switch_room(idx: int):
        save_current_to_memory()
        idx_aktif[0] = idx
        load_room_to_form(idx)
        rebuild_tabs()
        page.update()

    def tambah_ruangan():
        save_current_to_memory()
        n = len(list_ruangan) + 1
        list_ruangan.append(new_room_data(n))
        idx_aktif[0] = n - 1
        load_room_to_form(idx_aktif[0])
        rebuild_tabs()
        page.update()

    def hapus_ruangan(e=None):
        if len(list_ruangan) <= 1:
            show_snack("Minimal harus ada 1 ruangan.", success=False)
            return
        list_ruangan.pop(idx_aktif[0])
        idx_aktif[0] = max(0, idx_aktif[0] - 1)
        load_room_to_form(idx_aktif[0])
        rebuild_tabs()
        update_total()

    for wdg in [txt_g_l, txt_g_t, txt_v_l, txt_v_t]:
        wdg.on_change = update_total
    for dd in [
        dd_g_tipe, dd_v_tipe, dd_a_batang, dd_a_batang_v,
        dd_a_renda, dd_a_ring, dd_a_tali, dd_a_hook,
    ]:
        dd.on_select = update_total

    def on_nama_ruang_change(e):
        list_ruangan[idx_aktif[0]]["nama_ruang"] = txt_nama_ruang.value or f"Ruangan {idx_aktif[0] + 1}"
        rebuild_tabs()
        page.update()

    txt_nama_ruang.on_change = on_nama_ruang_change

    btn_simpan = ft.ElevatedButton(
        content=ft.Text("Simpan Pesanan", color=ft.Colors.WHITE, size=14, weight=ft.FontWeight.W_600),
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
    )

    def _do_save(nama_pembeli: str, no_hp: str, alamat: str, snapshot_ruangan: list[dict], total_bayar: int):
        conn = None
        try:
            conn = get_connection()
            cursor = conn.cursor()
            waktu_lokal = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            cursor.execute(
                "INSERT INTO pesanan (nama_pembeli, no_hp, alamat, total_bayar, tanggal) VALUES (?, ?, ?, ?, ?)",
                (nama_pembeli, no_hp, alamat, total_bayar, waktu_lokal),
            )
            id_pesanan = cursor.lastrowid

            for r in snapshot_ruangan:
                batang_str = f"Gorden: {r['a_batang']} | Vitrase: {r['a_batang_v']}"
                tali_str = f"Tali: {r['a_tali']} | Hook: {r['a_hook']}"
                cursor.execute(
                    """
                    INSERT INTO pesanan_detail (
                        id_pesanan, nama_ruangan,
                        gorden_lebar, gorden_tinggi, gorden_tipe,
                        vitrase_lebar, vitrase_tinggi, vitrase_tipe,
                        aksesoris_batangan, aksesoris_renda, aksesoris_ring, aksesoris_tali_hook
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        id_pesanan,
                        r["nama_ruang"],
                        _to_float(r["g_l"]),
                        _to_float(r["g_t"]),
                        r["g_tipe"],
                        _to_float(r["v_l"]),
                        _to_float(r["v_t"]),
                        r["v_tipe"],
                        batang_str,
                        r["a_renda"],
                        r["a_ring"],
                        tali_str,
                    ),
                )

            conn.commit()
            page.run_task(_on_save_success, nama_pembeli)
        except Exception as ex:
            if conn:
                conn.rollback()
            page.run_task(_show_error_snack, f"Gagal simpan: {ex}")
        finally:
            if conn:
                conn.close()

    def _refresh_dropdowns():
        opts_g = [ft.dropdown.Option(NONE_VAL)] + [ft.dropdown.Option(o) for o in master_barang["Gorden"]]
        opts_v = [ft.dropdown.Option(NONE_VAL)] + [ft.dropdown.Option(o) for o in master_barang["Vitrase"]]
        opts_b = [ft.dropdown.Option(NONE_VAL)] + [ft.dropdown.Option(o) for o in master_barang["Batangan"]]
        opts_a = [ft.dropdown.Option(NONE_VAL)] + [ft.dropdown.Option(o) for o in master_barang["Aksesoris"]]
        dd_g_tipe.options = opts_g
        dd_v_tipe.options = opts_v
        dd_a_batang.options = opts_b
        dd_a_batang_v.options = opts_b
        dd_a_renda.options = opts_a
        dd_a_ring.options = opts_a
        dd_a_tali.options = opts_a
        dd_a_hook.options = opts_a

    async def _on_save_success(nama: str):
        btn_simpan.disabled = False
        txt_nama.value = ""
        txt_hp.value = ""
        txt_alamat.value = ""
        list_ruangan.clear()
        list_ruangan.append(new_room_data(1))
        idx_aktif[0] = 0
        _refresh_dropdowns()
        load_room_to_form(0)
        rebuild_tabs()
        lbl_total.value = "Rp 0"
        show_snack(f"Pesanan '{nama}' berhasil disimpan.", success=True)
        page.update()

    async def _show_error_snack(msg: str):
        btn_simpan.disabled = False
        show_snack(msg, success=False)
        page.update()

    def _mulai_simpan(nama_pembeli: str, no_hp: str, alamat: str, snapshot_ruangan: list[dict], total_bayar: int):
        btn_simpan.disabled = True
        page.update()
        threading.Thread(
            target=_do_save,
            args=(nama_pembeli, no_hp, alamat, snapshot_ruangan, total_bayar),
            daemon=True,
        ).start()

    def on_simpan_click(e):
        nama_pembeli = txt_nama.value.strip() if txt_nama.value else ""
        if not nama_pembeli:
            show_snack("Nama pembeli wajib diisi.", success=False)
            return

        save_current_to_memory()
        snapshot_ruangan = copy.deepcopy(list_ruangan)
        no_hp = (txt_hp.value or "").strip()
        alamat = (txt_alamat.value or "").strip()
        total_bayar = _hitung_total(snapshot_ruangan, harga_map)

        if total_bayar <= 0:
            def _lanjut(ev):
                page.pop_dialog()
                _mulai_simpan(nama_pembeli, no_hp, alamat, snapshot_ruangan, total_bayar)

            dlg = ft.AlertDialog(
                modal=True,
                bgcolor=t["bg_surface"],
                title=ft.Text("Konfirmasi Total Rp 0", weight=ft.FontWeight.W_700, color=t["text"]),
                content=ft.Text(
                    "Total harga masih Rp 0. Yakin ingin tetap menyimpan pesanan ini?",
                    color=t["text_secondary"],
                ),
                actions=[
                    ft.TextButton("Batal", on_click=lambda ev: page.pop_dialog()),
                    ft.TextButton("Tetap Simpan", on_click=_lanjut),
                ],
                actions_alignment=ft.MainAxisAlignment.END,
            )
            page.show_dialog(dlg)
            return

        _mulai_simpan(nama_pembeli, no_hp, alamat, snapshot_ruangan, total_bayar)

    btn_simpan.on_click = on_simpan_click

    async def _apply_master_barang(mb: dict, hm: dict) -> None:
        nonlocal harga_map
        master_barang["Gorden"] = mb["Gorden"]
        master_barang["Vitrase"] = mb["Vitrase"]
        master_barang["Batangan"] = mb["Batangan"]
        master_barang["Aksesoris"] = mb["Aksesoris"]
        harga_map = hm
        _refresh_dropdowns()
        try:
            page.update()
        except Exception:
            pass

    def _bg_load_barang():
        mb, hm = _load_master_barang()
        try:
            page.run_task(_apply_master_barang, mb, hm)
        except Exception:
            pass

    threading.Thread(target=_bg_load_barang, daemon=True).start()

    rebuild_tabs()
    load_room_to_form(0)

    def section_card(title: str, content: list) -> ft.Container:
        return card_container(
            content=ft.Column(
                controls=[
                    ft.Text(title, size=14, weight=ft.FontWeight.W_600, color=t["text"]),
                    ft.Divider(height=1, thickness=1, color=t["border"]),
                    *content,
                ],
                spacing=12,
            ),
            tokens=t,
            padding=16,
            radius=14,
        )

    app_bar = surface_app_bar(
        title="Pesanan Baru",
        tokens=t,
        leading=ft.IconButton(
            icon=ft.Icons.ARROW_BACK_ROUNDED,
            icon_color=t["text"],
            on_click=lambda e: page.run_task(page.push_route, "/dashboard"),
        ),
    )

    body = ft.ListView(
        controls=[
            section_card("Data Pelanggan", [txt_nama, txt_hp, txt_alamat]),
            ft.Container(height=12),
            card_container(
                content=ft.Column(
                    controls=[
                        ft.Row(
                            controls=[
                                ft.Text("Ruangan", size=14, weight=ft.FontWeight.W_600, color=t["text"], expand=True),
                                ft.TextButton(
                                    content=ft.Text("Hapus Ruangan", size=12, color=t["danger"]),
                                    on_click=hapus_ruangan,
                                ),
                            ]
                        ),
                        row_tabs,
                    ],
                    spacing=8,
                ),
                tokens=t,
                padding=16,
                radius=14,
            ),
            ft.Container(height=12),
            section_card("Identitas Ruangan", [txt_nama_ruang]),
            ft.Container(height=12),
            section_card("Gorden", [
                ft.Row(controls=[txt_g_l, txt_g_t], spacing=10),
                dd_g_tipe,
                dd_a_batang,
            ]),
            ft.Container(height=12),
            section_card("Vitrase", [
                ft.Row(controls=[txt_v_l, txt_v_t], spacing=10),
                dd_v_tipe,
                dd_a_batang_v,
            ]),
            ft.Container(height=12),
            section_card("Aksesoris & Kelengkapan", [
                dd_a_renda,
                dd_a_ring,
                dd_a_tali,
                dd_a_hook,
            ]),
            ft.Container(height=16),
            card_container(
                content=ft.Column(
                    controls=[
                        ft.Row(
                            controls=[
                                ft.Text("Total Estimasi", size=13, color=t["text_secondary"], expand=True),
                                lbl_total,
                            ]
                        ),
                        ft.Container(height=8),
                        ft.Row(controls=[btn_simpan]),
                    ],
                    spacing=4,
                ),
                tokens=t,
                padding=16,
                radius=14,
            ),
            ft.Container(height=24),
        ],
        padding=ft.Padding.symmetric(horizontal=16, vertical=12),
        spacing=0,
        expand=True,
    )

    return ft.View(
        route="/order_new",
        controls=[
            app_bar,
            ft.Divider(height=1, thickness=1, color=t["border"]),
            body,
        ],
        bgcolor=t["bg_app"],
        padding=0,
    )
