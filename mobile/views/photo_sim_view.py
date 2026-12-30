"""
views/photo_sim_view.py
───────────────────────
Halaman Simulasi Foto Pemasangan Gorden (Mobile, Flet 0.86+):
  - Pratinjau foto ruangan & layer offline (Gorden, Vitrase, Batangan, Aksesoris)
  - Animasi buka-tutup gorden real-time + ekspor GIF
  - Katalog visual grid 2-kolom dengan 4 tab kategori, pencarian, filter & urutkan
  - Kontrol layer lengkap (urutan, warna alami, posisi X/Y, ukuran W/H, lipatan, bukaan, opasitas, bayangan)
  - Paket Prompt Gemini Web gratis (salin clipboard + simpan folder + buka Gemini)
  - Impor Hasil AI & Render API opsional
  - Simpan Gambar & Tautkan ke Pesanan (tampil di Riwayat Transaksi)
"""

import asyncio
import copy
from datetime import datetime
import io
import math
import os
import threading
import flet as ft
from PIL import Image
from database.db import (
    ambil_ai_settings,
    ambil_semua_barang_lengkap,
    ambil_semua_pesanan,
    simpan_foto_pesanan,
)
from utils.ai_photo_service import (
    GEMINI_WEB_URL,
    export_gemini_prompt_bundle,
    render_with_gemini_ai,
)
from utils.curtain_renderer import compose_simulation, export_curtain_animation_gif
from utils.theme import (
    ASSETS_DIR,
    asset_src,
    card_container,
    get_file_picker,
    get_tokens,
    surface_app_bar,
)

CATEGORIES = ["Gorden", "Vitrase", "Batangan", "Aksesoris"]

SORT_OPTIONS = [
    ("Nama (A–Z)", "name_asc"),
    ("Nama (Z–A)", "name_desc"),
    ("Harga Termurah", "price_asc"),
    ("Harga Termahal", "price_desc"),
    ("Terbaru", "newest"),
]

NATURAL_SWATCHES = [
    ("Putih Tulang", "#F3F1EA"),
    ("Krem Linen", "#D8CEBE"),
    ("Abu Muda", "#B9BDB8"),
    ("Abu Tua", "#5A5F5C"),
    ("Hijau Sage", "#6C8074"),
    ("Coklat Kayu", "#6E5A4B"),
]


def _pil_to_jpeg_bytes(img: Image.Image, max_size: int = 860, quality: int = 84) -> bytes:
    work = img.convert("RGB").copy()
    work.thumbnail((max_size, max_size), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    work.save(buf, format="JPEG", quality=quality)
    return buf.getvalue()


def photo_sim_view(page: ft.Page) -> ft.View:
    """Membuat dan mengembalikan View Simulasi Foto Mobile."""
    t = get_tokens(page)
    picker = get_file_picker(page)

    state: dict = {
        "room_image": None,
        "ai_image": None,
        "show_ai": False,
        "layers": [],
        "selected_idx": -1,
        "uid_counter": 0,
        "barang_cache": [],
        "active_cat": "Gorden",
        "sort_mode": "name_asc",
        "only_with_photo": False,
        "selected_barang": None,
        "animating": False,
        "anim_snapshot": [],
    }

    def show_snack(msg: str, success: bool = True) -> None:
        page.show_dialog(
            ft.SnackBar(
                content=ft.Text(msg, color=ft.Colors.WHITE),
                bgcolor=t["success"] if success else t["danger"],
                duration=2800,
            )
        )

    def _safe_update():
        try:
            page.update()
        except Exception:
            pass

    # --- Preview Image & Placeholder ---
    # 1x1 transparan fallback supaya ft.Image selalu memiliki src valid saat belum ada foto
    _blank_buf = io.BytesIO()
    Image.new("RGB", (2, 2), (240, 238, 232)).save(_blank_buf, format="JPEG")
    img_preview = ft.Image(
        src=_blank_buf.getvalue(),
        fit=ft.BoxFit.CONTAIN,
        height=240,
        gapless_playback=True,
        visible=False,
        border_radius=10,
    )
    lbl_preview_empty = ft.Text(
        "Belum ada foto ruangan.\nKetuk 'Buka Foto' untuk memulai simulasi.",
        size=13,
        color=t["text_muted"],
        text_align=ft.TextAlign.CENTER,
    )

    btn_view_editor = ft.Container(border_radius=8, padding=ft.Padding.symmetric(vertical=7), expand=True, ink=True)
    btn_view_ai = ft.Container(border_radius=8, padding=ft.Padding.symmetric(vertical=7), expand=True, ink=True)
    btn_animasi_text = ft.Text("Animasi Buka / Tutup", size=12, color=t["text"], weight=ft.FontWeight.W_500)
    lbl_ai_status = ft.Text("", size=11, color=t["text_secondary"])

    def _refresh_view_toggle():
        show_ai = state["show_ai"] and state["ai_image"] is not None
        btn_view_editor.bgcolor = t["bg_surface"] if not show_ai else ft.Colors.TRANSPARENT
        btn_view_editor.border = ft.Border.all(1, t["border"]) if not show_ai else None
        btn_view_editor.content = ft.Text(
            "Tampilan Editor",
            size=12,
            weight=ft.FontWeight.W_600,
            color=t["accent_text"] if not show_ai else t["text_secondary"],
            text_align=ft.TextAlign.CENTER,
        )
        btn_view_ai.bgcolor = t["bg_surface"] if show_ai else ft.Colors.TRANSPARENT
        btn_view_ai.border = ft.Border.all(1, t["border"]) if show_ai else None
        btn_view_ai.content = ft.Text(
            "Hasil Render AI",
            size=12,
            weight=ft.FontWeight.W_600,
            color=(t["accent_text"] if show_ai else t["text_secondary"])
            if state["ai_image"] is not None
            else t["text_muted"],
            text_align=ft.TextAlign.CENTER,
        )

    def _switch_preview(show_ai: bool):
        if show_ai and state["ai_image"] is None:
            return
        state["show_ai"] = show_ai
        _refresh_view_toggle()
        _refresh_canvas()

    btn_view_editor.on_click = lambda e: _switch_preview(False)
    btn_view_ai.on_click = lambda e: _switch_preview(True)

    def _export_composite_pil(force_manual: bool = False) -> Image.Image:
        if not force_manual and state["show_ai"] and state["ai_image"] is not None:
            return state["ai_image"].copy()
        if state["room_image"] is None:
            raise ValueError("Belum ada foto ruangan yang dibuka.")
        return compose_simulation(state["room_image"], state["layers"])

    def _refresh_canvas(max_preview_size: int = 860):
        active_img: Image.Image | None = None
        if state["show_ai"] and state["ai_image"] is not None:
            active_img = state["ai_image"]
        elif state["room_image"] is not None:
            base = state["room_image"].copy()
            base.thumbnail((max_preview_size, max_preview_size), Image.Resampling.LANCZOS)
            if state["layers"]:
                active_img = compose_simulation(base, state["layers"])
            else:
                active_img = base

        if active_img is None:
            img_preview.visible = False
            lbl_preview_empty.visible = True
        else:
            img_preview.src = _pil_to_jpeg_bytes(active_img, max_size=max_preview_size, quality=82)
            img_preview.visible = True
            lbl_preview_empty.visible = False
        _safe_update()

    # --- Buka Foto & Impor Hasil AI ---
    async def on_buka_foto(e=None):
        files = await picker.pick_files(
            dialog_title="Pilih Foto Ruangan / Jendela",
            file_type=ft.FilePickerFileType.IMAGE,
        )
        if not files or not files[0].path:
            return
        try:
            with Image.open(files[0].path) as im:
                rgb = im.convert("RGB")
                rgb.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
                state["room_image"] = rgb
            state["ai_image"] = None
            state["show_ai"] = False
            lbl_ai_status.value = ""
            _refresh_view_toggle()
            _refresh_canvas()
        except Exception as ex:
            show_snack(f"Gagal membuka foto: {ex}", success=False)

    async def on_impor_ai(e=None):
        files = await picker.pick_files(
            dialog_title="Pilih Gambar Hasil Render Gemini",
            file_type=ft.FilePickerFileType.IMAGE,
        )
        if not files or not files[0].path:
            return
        try:
            _stop_animation(restore=True)
            with Image.open(files[0].path) as im:
                rgb = im.convert("RGB")
                rgb.thumbnail((1920, 1920), Image.Resampling.LANCZOS)
                state["ai_image"] = rgb
            state["show_ai"] = True
            lbl_ai_status.value = "Hasil AI berhasil dimuat. Siap disimpan atau ditautkan."
            _refresh_view_toggle()
            _refresh_canvas()
        except Exception as ex:
            show_snack(f"Gagal memuat hasil AI: {ex}", success=False)

    # --- Animasi Buka-Tutup Gorden ---
    def _has_gorden_layer() -> bool:
        return any(str(l.get("kategori", "")).strip().capitalize() == "Gorden" for l in state["layers"])

    def _stop_animation(restore: bool = True):
        was_on = state["animating"]
        state["animating"] = False
        if restore and state["anim_snapshot"]:
            for idx, orig_split, orig_pleat in state["anim_snapshot"]:
                if 0 <= idx < len(state["layers"]):
                    state["layers"][idx]["split_open"] = orig_split
                    state["layers"][idx]["pleat_count"] = orig_pleat
            state["anim_snapshot"] = []
        btn_animasi_text.value = "Animasi Buka / Tutup"
        if was_on:
            _sync_layer_controls()
            _refresh_canvas()

    async def _run_animation_loop(single_cycle: bool = False):
        total = 24
        step = 0
        while state["animating"]:
            if single_cycle and step > total:
                _stop_animation(restore=True)
                return
            phase = (step % total) / float(total) * 2.0 * math.pi
            ease = 0.5 - 0.5 * math.cos(phase)
            split_val = round(0.68 * ease, 2)
            for idx, _orig_split, orig_pleat in state["anim_snapshot"]:
                if 0 <= idx < len(state["layers"]):
                    state["layers"][idx]["split_open"] = split_val
                    state["layers"][idx]["pleat_count"] = max(4, int(round(orig_pleat + ease * 3)))
            _refresh_canvas(max_preview_size=520)
            step += 1
            await asyncio.sleep(0.08)

    def _start_animation(single_cycle: bool = False) -> bool:
        if state["room_image"] is None or not _has_gorden_layer():
            if not single_cycle:
                show_snack("Buka foto & pasang minimal 1 layer Gorden terlebih dahulu.", success=False)
            return False
        _stop_animation(restore=True)
        state["show_ai"] = False
        _refresh_view_toggle()
        state["anim_snapshot"] = [
            (i, float(l.get("split_open", 0.0)), int(l.get("pleat_count", 8)))
            for i, l in enumerate(state["layers"])
            if str(l.get("kategori", "")).strip().capitalize() == "Gorden"
        ]
        state["animating"] = True
        btn_animasi_text.value = "Hentikan Animasi"
        _safe_update()
        page.run_task(_run_animation_loop, single_cycle)
        return True

    def on_toggle_animasi(e=None):
        if state["animating"]:
            _stop_animation(restore=True)
        else:
            _start_animation(single_cycle=False)

    # --- Simpan Gambar, GIF & Tautkan ke Pesanan ---
    async def on_simpan_gambar(e=None):
        if state["room_image"] is None and state["ai_image"] is None:
            show_snack("Buka foto ruangan terlebih dahulu.", success=False)
            return
        _stop_animation(restore=True)
        try:
            img = _export_composite_pil()
            sim_dir = os.path.join(ASSETS_DIR, "simulasi")
            os.makedirs(sim_dir, exist_ok=True)
            fname = f"simulasi_gorden_{datetime.now().strftime('%Y%m%d_%H%M%S')}.jpg"
            dest = os.path.join(sim_dir, fname)
            img.save(dest, format="JPEG", quality=92)
            show_snack(f"Tersimpan: assets/simulasi/{fname}", success=True)
            if _has_gorden_layer() and not state["show_ai"]:
                _start_animation(single_cycle=True)
        except Exception as ex:
            show_snack(f"Gagal menyimpan gambar: {ex}", success=False)

    def on_simpan_gif(e=None):
        if state["room_image"] is None or not _has_gorden_layer():
            show_snack("Buka foto & pasang minimal 1 layer Gorden terlebih dahulu.", success=False)
            return
        _stop_animation(restore=True)
        sim_dir = os.path.join(ASSETS_DIR, "simulasi")
        os.makedirs(sim_dir, exist_ok=True)
        fname = f"animasi_gorden_{datetime.now().strftime('%Y%m%d_%H%M%S')}.gif"
        dest = os.path.join(sim_dir, fname)
        room_cp = state["room_image"].copy()
        layers_cp = copy.deepcopy(state["layers"])
        show_snack("Membuat animasi GIF, mohon tunggu...", success=True)

        async def _done(ok: bool, msg: str):
            show_snack(msg, success=ok)
            if ok:
                _start_animation(single_cycle=True)

        def _bg():
            try:
                export_curtain_animation_gif(room_cp, layers_cp, dest)
                page.run_task(_done, True, f"GIF tersimpan: assets/simulasi/{fname}")
            except Exception as ex:
                page.run_task(_done, False, f"Gagal membuat GIF: {ex}")

        threading.Thread(target=_bg, daemon=True).start()

    def on_tautkan_pesanan(e=None):
        if state["room_image"] is None and state["ai_image"] is None:
            show_snack("Buka foto ruangan terlebih dahulu.", success=False)
            return
        rows = ambil_semua_pesanan("")
        if not rows:
            show_snack("Buat pesanan terlebih dahulu di menu Pesanan Baru.", success=False)
            return
        _stop_animation(restore=True)

        opts = [
            ft.dropdown.Option(key=str(r[0]), text=f"#{r[0]} — {r[2] or '-'} ({str(r[1] or '')[:10]})")
            for r in rows
        ]
        dd_pesanan = ft.Dropdown(
            label="Pilih Pesanan",
            options=opts,
            value=str(rows[0][0]),
            border_radius=10,
            border_color=t["border_strong"],
            focused_border_color=t["accent"],
            filled=True,
            fill_color=t["bg_input"],
        )
        txt_judul = ft.TextField(
            label="Judul Lampiran",
            value="Simulasi Ruang Tamu",
            border_radius=10,
            border_color=t["border_strong"],
            focused_border_color=t["accent"],
            filled=True,
            fill_color=t["bg_input"],
        )

        def do_link(ev):
            try:
                pid = int(dd_pesanan.value)
                sim_dir = os.path.join(ASSETS_DIR, "simulasi")
                os.makedirs(sim_dir, exist_ok=True)
                stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                rel_path = f"assets/simulasi/sim_{pid}_{stamp}.jpg"
                dest = os.path.join(sim_dir, f"sim_{pid}_{stamp}.jpg")
                img = _export_composite_pil()
                img.save(dest, format="JPEG", quality=90)
                mode = "ai" if state["show_ai"] else "manual"
                simpan_foto_pesanan(pid, txt_judul.value or "Simulasi Pemasangan", rel_path, mode=mode)
                page.pop_dialog()
                show_snack(f"Ditautkan ke pesanan #{pid}.", success=True)
                if _has_gorden_layer() and not state["show_ai"]:
                    _start_animation(single_cycle=True)
            except Exception as ex:
                show_snack(f"Gagal menautkan: {ex}", success=False)

        bs = ft.BottomSheet(
            bgcolor=t["bg_surface"],
            content=ft.Container(
                content=ft.Column(
                    controls=[
                        ft.Text("Tautkan ke Pesanan", size=16, weight=ft.FontWeight.W_700, color=t["text"]),
                        ft.Divider(height=1, color=t["border"]),
                        dd_pesanan,
                        txt_judul,
                        ft.Row(
                            controls=[
                                ft.ElevatedButton(
                                    content=ft.Text("Simpan & Tautkan", color=ft.Colors.WHITE, weight=ft.FontWeight.W_600),
                                    style=ft.ButtonStyle(
                                        bgcolor={ft.ControlState.DEFAULT: t["accent"]},
                                        shape=ft.RoundedRectangleBorder(radius=10),
                                        elevation=0,
                                        padding=ft.Padding.symmetric(vertical=14),
                                    ),
                                    expand=True,
                                    on_click=do_link,
                                )
                            ]
                        ),
                        ft.Container(height=8),
                    ],
                    spacing=12,
                    tight=True,
                ),
                padding=ft.Padding.symmetric(horizontal=20, vertical=16),
            ),
            draggable=True,
            show_drag_handle=True,
        )
        page.show_dialog(bs)

    # --- Katalog 2-Kolom Visual ---
    row_cat_tabs = ft.Row(spacing=6)
    grid_col = ft.Column(spacing=10)
    txt_cari = ft.TextField(
        hint_text="Pencarian barang...",
        prefix_icon=ft.Icons.SEARCH_ROUNDED,
        border_radius=10,
        border_color=t["border_strong"],
        focused_border_color=t["accent"],
        filled=True,
        fill_color=t["bg_input"],
        text_style=ft.TextStyle(color=t["text"], size=13),
        hint_style=ft.TextStyle(color=t["text_muted"], size=13),
        height=42,
        content_padding=ft.Padding.symmetric(horizontal=10, vertical=6),
        expand=True,
    )
    btn_filter_label = ft.Text("Filter", size=12, color=t["text"], weight=ft.FontWeight.W_500)

    def _refresh_filter_label():
        custom = state["sort_mode"] != "name_asc" or state["only_with_photo"]
        btn_filter_label.value = "Filter •" if custom else "Filter"

    def _filtered_items() -> list[dict]:
        kat_f = state["active_cat"].lower()
        q = (txt_cari.value or "").strip().lower()
        out = []
        for bid, nama, kat, harga, foto_abs in state["barang_cache"]:
            if str(kat or "").strip().lower() != kat_f:
                continue
            nama_s = str(nama or "").strip()
            if q and q not in nama_s.lower():
                continue
            has_foto = bool(foto_abs and os.path.exists(foto_abs))
            if state["only_with_photo"] and not has_foto:
                continue
            try:
                harga_i = int(harga)
            except (ValueError, TypeError):
                harga_i = 0
            out.append({
                "id": int(bid),
                "nama": nama_s,
                "kategori": str(kat or "").strip().capitalize(),
                "harga": harga_i,
                "foto_path": foto_abs if has_foto else "",
            })
        sm = state["sort_mode"]
        if sm == "name_desc":
            out.sort(key=lambda d: d["nama"].lower(), reverse=True)
        elif sm == "price_asc":
            out.sort(key=lambda d: (d["harga"], d["nama"].lower()))
        elif sm == "price_desc":
            out.sort(key=lambda d: (-d["harga"], d["nama"].lower()))
        elif sm == "newest":
            out.sort(key=lambda d: d["id"], reverse=True)
        else:
            out.sort(key=lambda d: d["nama"].lower())
        return out

    def _rebuild_cat_tabs():
        row_cat_tabs.controls.clear()
        for kat in CATEGORIES:
            active = kat == state["active_cat"]
            row_cat_tabs.controls.append(
                ft.Container(
                    content=ft.Text(
                        kat,
                        size=11,
                        weight=ft.FontWeight.W_600,
                        color=t["accent_text"] if active else t["text_secondary"],
                        text_align=ft.TextAlign.CENTER,
                    ),
                    bgcolor=t["accent_soft"] if active else t["bg_subtle"],
                    border=ft.Border.all(1.5 if active else 1, t["accent"] if active else t["border"]),
                    border_radius=8,
                    padding=ft.Padding.symmetric(vertical=7),
                    expand=True,
                    on_click=lambda e, k=kat: _select_cat(k),
                    ink=True,
                )
            )

    def _select_cat(kat: str):
        state["active_cat"] = kat
        _rebuild_cat_tabs()
        _rebuild_grid()
        _safe_update()

    def _build_product_card(item: dict) -> ft.Container:
        selected = state["selected_barang"] is not None and state["selected_barang"]["id"] == item["id"]
        harga_fmt = f"Rp {item['harga']:,}".replace(",", ".")
        thumb: ft.Control
        if item["foto_path"]:
            thumb = ft.Image(
                src=asset_src(item["foto_path"]),
                height=86,
                fit=ft.BoxFit.CONTAIN,
                border_radius=8,
            )
        else:
            thumb = ft.Container(
                content=ft.Text(item["kategori"][0], size=20, color=t["accent_text"], weight=ft.FontWeight.W_700),
                height=86,
                bgcolor=t["accent_soft"],
                border_radius=8,
                alignment=ft.Alignment.CENTER,
            )

        return ft.Container(
            content=ft.Column(
                controls=[
                    ft.Container(
                        content=thumb,
                        height=88,
                        bgcolor=t["bg_surface"],
                        border_radius=8,
                        alignment=ft.Alignment.CENTER,
                        clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
                    ),
                    ft.Text(
                        item["nama"],
                        size=11,
                        weight=ft.FontWeight.W_600,
                        color=t["text"],
                        max_lines=2,
                        text_align=ft.TextAlign.CENTER,
                    ),
                    ft.Text(
                        harga_fmt,
                        size=11,
                        color=t["text_muted"],
                        text_align=ft.TextAlign.CENTER,
                    ),
                ],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=5,
            ),
            bgcolor=t["accent_soft"] if selected else t["bg_input"],
            border=ft.Border.all(2 if selected else 1, t["accent"] if selected else t["border"]),
            border_radius=12,
            padding=8,
            expand=True,
            on_click=lambda e, d=item: _on_select_card(d),
            ink=True,
        )

    def _on_select_card(item: dict):
        state["selected_barang"] = item
        _rebuild_grid()
        _safe_update()

    def _rebuild_grid():
        grid_col.controls.clear()
        items = _filtered_items()
        if not items:
            state["selected_barang"] = None
            grid_col.controls.append(
                ft.Container(
                    content=ft.Text("Tidak ada barang yang cocok.", size=12, color=t["text_muted"]),
                    alignment=ft.Alignment.CENTER,
                    padding=24,
                )
            )
            return
        if state["selected_barang"] is None or all(i["id"] != state["selected_barang"]["id"] for i in items):
            state["selected_barang"] = items[0]
        for i in range(0, len(items), 2):
            left_card = _build_product_card(items[i])
            if i + 1 < len(items):
                right_card = _build_product_card(items[i + 1])
            else:
                right_card = ft.Container(expand=True)
            grid_col.controls.append(ft.Row(controls=[left_card, right_card], spacing=10))

    def _open_filter_sheet(e=None):
        rg = ft.RadioGroup(
            value=state["sort_mode"],
            content=ft.Column(
                controls=[ft.Radio(value=key, label=label) for label, key in SORT_OPTIONS],
                spacing=4,
            ),
        )
        sw_photo = ft.Switch(
            label="Hanya yang punya foto",
            value=state["only_with_photo"],
            active_color=t["accent"],
        )

        def apply_filter(ev):
            state["sort_mode"] = rg.value or "name_asc"
            state["only_with_photo"] = bool(sw_photo.value)
            _refresh_filter_label()
            _rebuild_grid()
            page.pop_dialog()
            _safe_update()

        bs = ft.BottomSheet(
            bgcolor=t["bg_surface"],
            content=ft.Container(
                content=ft.Column(
                    controls=[
                        ft.Text("Urutkan & Filter", size=16, weight=ft.FontWeight.W_700, color=t["text"]),
                        ft.Divider(height=1, color=t["border"]),
                        rg,
                        sw_photo,
                        ft.Row(
                            controls=[
                                ft.ElevatedButton(
                                    content=ft.Text("Terapkan", color=ft.Colors.WHITE, weight=ft.FontWeight.W_600),
                                    style=ft.ButtonStyle(
                                        bgcolor={ft.ControlState.DEFAULT: t["accent"]},
                                        shape=ft.RoundedRectangleBorder(radius=10),
                                        elevation=0,
                                        padding=ft.Padding.symmetric(vertical=12),
                                    ),
                                    expand=True,
                                    on_click=apply_filter,
                                )
                            ]
                        ),
                        ft.Container(height=8),
                    ],
                    spacing=10,
                    tight=True,
                ),
                padding=ft.Padding.symmetric(horizontal=20, vertical=16),
            ),
            draggable=True,
            show_drag_handle=True,
        )
        page.show_dialog(bs)

    txt_cari.on_change = lambda e: (_rebuild_grid(), _safe_update())

    # --- Layer Terpasang & Kontrol Aktif ---
    layers_list_col = ft.Column(spacing=6)
    lbl_layer_hint = ft.Text("Pilih layer untuk mengatur posisi, ukuran, warna, dan lipatan.", size=11, color=t["text_muted"])

    sld_x = ft.Slider(min=-0.1, max=0.85, value=0.16, divisions=95, active_color=t["accent"])
    sld_y = ft.Slider(min=-0.1, max=0.85, value=0.17, divisions=95, active_color=t["accent"])
    sld_w = ft.Slider(min=0.10, max=1.0, value=0.68, divisions=90, active_color=t["accent"])
    sld_h = ft.Slider(min=0.04, max=1.0, value=0.70, divisions=96, active_color=t["accent"])
    sld_pleat = ft.Slider(min=4, max=16, value=8, divisions=12, active_color=t["accent"])
    sld_split = ft.Slider(min=0, max=70, value=25, divisions=70, active_color=t["accent"])
    sld_opacity = ft.Slider(min=20, max=100, value=96, divisions=80, active_color=t["accent"])
    sw_shadow = ft.Switch(label="Bayangan halus", value=True, active_color=t["accent"])

    lbl_pos_x = ft.Text("16%", size=11, color=t["text_muted"])
    lbl_pos_y = ft.Text("17%", size=11, color=t["text_muted"])
    lbl_size_w = ft.Text("68%", size=11, color=t["text_muted"])
    lbl_size_h = ft.Text("70%", size=11, color=t["text_muted"])
    lbl_pleat = ft.Text("8", size=11, color=t["text_muted"])
    lbl_split = ft.Text("25%", size=11, color=t["text_muted"])
    lbl_opacity = ft.Text("96%", size=11, color=t["text_muted"])

    def _active_layer() -> dict | None:
        idx = state["selected_idx"]
        if 0 <= idx < len(state["layers"]):
            return state["layers"][idx]
        return None

    def _rebuild_layers_list():
        layers_list_col.controls.clear()
        if not state["layers"]:
            layers_list_col.controls.append(
                ft.Text("Belum ada layer terpasang.", size=12, color=t["text_muted"])
            )
            return
        for idx in range(len(state["layers"]) - 1, -1, -1):
            l = state["layers"][idx]
            active = idx == state["selected_idx"]
            layers_list_col.controls.append(
                ft.Container(
                    content=ft.Text(
                        f"{l['kategori']}: {l['nama']}",
                        size=12,
                        weight=ft.FontWeight.W_600 if active else ft.FontWeight.W_400,
                        color=t["accent_text"] if active else t["text"],
                    ),
                    bgcolor=t["accent_soft"] if active else t["bg_input"],
                    border=ft.Border.all(1, t["accent"] if active else t["border"]),
                    border_radius=8,
                    padding=ft.Padding.symmetric(horizontal=10, vertical=8),
                    on_click=lambda e, i=idx: _select_layer(i),
                    ink=True,
                )
            )

    def _sync_layer_controls():
        l = _active_layer()
        enabled = l is not None
        for ctl in (sld_x, sld_y, sld_w, sld_h, sld_pleat, sld_split, sld_opacity, sw_shadow):
            ctl.disabled = not enabled
        if l is None:
            return
        sld_x.value = float(l["x"])
        sld_y.value = float(l["y"])
        sld_w.value = float(l["w"])
        sld_h.value = float(l["h"])
        sld_pleat.value = int(l["pleat_count"])
        sld_split.value = int(round(float(l["split_open"]) * 100))
        sld_opacity.value = int(round(float(l["opacity"]) * 100))
        sw_shadow.value = bool(l["has_shadow"])

        lbl_pos_x.value = f"{int(round(sld_x.value * 100))}%"
        lbl_pos_y.value = f"{int(round(sld_y.value * 100))}%"
        lbl_size_w.value = f"{int(round(sld_w.value * 100))}%"
        lbl_size_h.value = f"{int(round(sld_h.value * 100))}%"
        lbl_pleat.value = str(int(sld_pleat.value))
        lbl_split.value = f"{int(sld_split.value)}%"
        lbl_opacity.value = f"{int(sld_opacity.value)}%"

    def _select_layer(idx: int):
        state["selected_idx"] = idx
        _rebuild_layers_list()
        _sync_layer_controls()
        _safe_update()

    def _on_layer_slider_change(e=None):
        l = _active_layer()
        if l is None:
            return
        l["x"] = round(float(sld_x.value), 2)
        l["y"] = round(float(sld_y.value), 2)
        l["w"] = round(float(sld_w.value), 2)
        l["h"] = round(float(sld_h.value), 2)
        l["pleat_count"] = int(round(float(sld_pleat.value)))
        l["split_open"] = float(sld_split.value) / 100.0
        l["opacity"] = float(sld_opacity.value) / 100.0
        l["has_shadow"] = bool(sw_shadow.value)

        lbl_pos_x.value = f"{int(round(l['x'] * 100))}%"
        lbl_pos_y.value = f"{int(round(l['y'] * 100))}%"
        lbl_size_w.value = f"{int(round(l['w'] * 100))}%"
        lbl_size_h.value = f"{int(round(l['h'] * 100))}%"
        lbl_pleat.value = str(l["pleat_count"])
        lbl_split.value = f"{int(round(l['split_open'] * 100))}%"
        lbl_opacity.value = f"{int(round(l['opacity'] * 100))}%"
        _refresh_canvas(max_preview_size=640)

    for sld in (sld_x, sld_y, sld_w, sld_h, sld_pleat, sld_split, sld_opacity):
        sld.on_change = _on_layer_slider_change
    sw_shadow.on_change = _on_layer_slider_change

    def _apply_swatch(hex_c: str):
        l = _active_layer()
        if l is None:
            return
        l["color_hex"] = hex_c
        _refresh_canvas()

    def _move_layer(delta: int):
        idx = state["selected_idx"]
        new_idx = idx + delta
        if not (0 <= idx < len(state["layers"]) and 0 <= new_idx < len(state["layers"])):
            return
        state["layers"][idx], state["layers"][new_idx] = state["layers"][new_idx], state["layers"][idx]
        state["selected_idx"] = new_idx
        _rebuild_layers_list()
        _refresh_canvas()

    def _delete_layer():
        idx = state["selected_idx"]
        if not (0 <= idx < len(state["layers"])):
            return
        state["layers"].pop(idx)
        state["selected_idx"] = min(idx, len(state["layers"]) - 1)
        _rebuild_layers_list()
        _sync_layer_controls()
        _refresh_canvas()

    def on_pasang_barang(e=None):
        if state["room_image"] is None:
            show_snack("Buka foto ruangan terlebih dahulu.", success=False)
            return
        item = state["selected_barang"]
        if not item:
            show_snack("Pilih barang dari katalog terlebih dahulu.", success=False)
            return
        kat = item["kategori"]
        state["uid_counter"] += 1
        if kat == "Batangan":
            rect, col, op, sp = (0.14, 0.14, 0.72, 0.055), "#5A5F5C", 0.98, 0.0
        elif kat == "Vitrase":
            rect, col, op, sp = (0.18, 0.17, 0.64, 0.68), "#F3F1EA", 0.58, 0.0
        elif kat == "Aksesoris":
            rect, col, op, sp = (0.16, 0.16, 0.68, 0.13), "#6E5A4B", 0.96, 0.0
        else:
            rect, col, op, sp = (0.16, 0.17, 0.68, 0.70), "#6C8074", 0.96, 0.25

        state["layers"].append({
            "uid": state["uid_counter"],
            "nama": item["nama"],
            "kategori": kat,
            "foto_path": item["foto_path"],
            "color_hex": col,
            "pleat_count": 8,
            "split_open": sp,
            "opacity": op,
            "has_shadow": True,
            "x": rect[0],
            "y": rect[1],
            "w": rect[2],
            "h": rect[3],
        })
        state["selected_idx"] = len(state["layers"]) - 1
        state["show_ai"] = False
        _refresh_view_toggle()
        _rebuild_layers_list()
        _sync_layer_controls()
        _refresh_canvas()

    # --- Gemini Web Prompt Bundle & Render API ---
    txt_catatan_ai = ft.TextField(
        hint_text="Catatan tambahan opsional, misal: cahaya pagi hangat...",
        multiline=True,
        min_lines=2,
        max_lines=3,
        border_radius=10,
        border_color=t["border_strong"],
        focused_border_color=t["accent"],
        filled=True,
        fill_color=t["bg_input"],
        text_style=ft.TextStyle(color=t["text"], size=13),
        hint_style=ft.TextStyle(color=t["text_muted"], size=12),
    )

    def _collect_summaries() -> list[dict]:
        return [
            {
                "nama": l.get("nama", ""),
                "kategori": l.get("kategori", ""),
                "color_hex": l.get("color_hex", ""),
                "pleat_count": l.get("pleat_count", 8),
                "split_open": l.get("split_open", 0.0),
                "opacity": l.get("opacity", 0.96),
                "foto_path": l.get("foto_path", ""),
            }
            for l in state["layers"]
        ]

    async def on_buat_prompt_gemini(e=None):
        if state["room_image"] is None:
            show_snack("Buka foto ruangan terlebih dahulu.", success=False)
            return
        if not state["layers"]:
            show_snack("Pasang minimal 1 barang dari katalog terlebih dahulu.", success=False)
            return
        _stop_animation(restore=True)
        try:
            draft_img = _export_composite_pil(force_manual=True)
            bundle_root = os.path.join(ASSETS_DIR, "gemini_paket")
            bundle = export_gemini_prompt_bundle(
                room_image=state["room_image"].copy(),
                draft_image=draft_img,
                layer_summaries=_collect_summaries(),
                extra_notes=txt_catatan_ai.value or "",
                output_root=bundle_root,
            )
        except Exception as ex:
            show_snack(f"Gagal menyiapkan paket prompt: {ex}", success=False)
            return

        try:
            await page.clipboard.set(bundle["prompt"])
        except Exception:
            pass

        lbl_ai_status.value = f"Paket siap ({len(bundle['image_files'])} foto) dan disalin ke clipboard."
        _safe_update()

        txt_prompt = ft.TextField(
            value=bundle["prompt"],
            multiline=True,
            min_lines=5,
            max_lines=10,
            border_radius=10,
            border_color=t["border_strong"],
            focused_border_color=t["accent"],
            filled=True,
            fill_color=t["bg_input"],
            text_style=ft.TextStyle(color=t["text"], size=12),
        )
        manifest_text = "\n".join(f"• {fn} — {role}" for fn, role in bundle["manifest"])

        async def _copy_only(ev):
            try:
                await page.clipboard.set(txt_prompt.value or "")
                show_snack("Prompt disalin ke clipboard.", success=True)
            except Exception as ex:
                show_snack(f"Gagal menyalin: {ex}", success=False)

        def _open_folder(ev=None):
            folder = bundle["folder"]
            try:
                if hasattr(os, "startfile"):
                    os.startfile(folder)
                else:
                    page.launch_url(f"file://{folder}")
            except Exception as ex:
                show_snack(f"Lokasi folder: {folder} ({ex})", success=False)

        async def _open_both(ev):
            await _copy_only(ev)
            _open_folder()
            try:
                page.launch_url(GEMINI_WEB_URL)
            except Exception as ex:
                show_snack(f"Buka manual: {GEMINI_WEB_URL} ({ex})", success=False)

        bs = ft.BottomSheet(
            bgcolor=t["bg_surface"],
            content=ft.Container(
                content=ft.Column(
                    controls=[
                        ft.Row(
                            controls=[
                                ft.Text("Prompt & Paket Gemini Web", size=15, weight=ft.FontWeight.W_700, color=t["text"], expand=True),
                                ft.IconButton(
                                    icon=ft.Icons.CLOSE_ROUNDED,
                                    icon_color=t["text_secondary"],
                                    on_click=lambda ev: page.pop_dialog(),
                                ),
                            ]
                        ),
                        ft.Text(
                            "1. Buka Folder & Gemini Web.\n2. Tarik (drag/upload) file gambar dari folder ke chat Gemini.\n3. Tempel (Paste) prompt lalu kirim.",
                            size=11,
                            color=t["text_secondary"],
                        ),
                        ft.Container(
                            content=ft.Column(
                                controls=[
                                    ft.Text(f"Folder: {bundle['folder']}", size=11, color=t["text"], weight=ft.FontWeight.W_600),
                                    ft.Text(manifest_text, size=11, color=t["text_muted"]),
                                ],
                                spacing=4,
                            ),
                            bgcolor=t["bg_subtle"],
                            border_radius=10,
                            padding=10,
                        ),
                        txt_prompt,
                        ft.Row(
                            controls=[
                                ft.OutlinedButton(
                                    content=ft.Text("Salin Prompt", color=t["text"], size=12),
                                    style=ft.ButtonStyle(
                                        side=ft.BorderSide(1, t["border_strong"]),
                                        shape=ft.RoundedRectangleBorder(radius=10),
                                    ),
                                    expand=True,
                                    on_click=lambda ev: page.run_task(_copy_only, ev),
                                ),
                                ft.OutlinedButton(
                                    content=ft.Text("Buka Folder", color=t["text"], size=12),
                                    style=ft.ButtonStyle(
                                        side=ft.BorderSide(1, t["border_strong"]),
                                        shape=ft.RoundedRectangleBorder(radius=10),
                                    ),
                                    expand=True,
                                    on_click=_open_folder,
                                ),
                            ],
                            spacing=8,
                        ),
                        ft.Row(
                            controls=[
                                ft.ElevatedButton(
                                    content=ft.Text("Buka Folder & Gemini Web", color=ft.Colors.WHITE, size=13, weight=ft.FontWeight.W_600),
                                    style=ft.ButtonStyle(
                                        bgcolor={ft.ControlState.DEFAULT: t["accent"]},
                                        shape=ft.RoundedRectangleBorder(radius=10),
                                        elevation=0,
                                        padding=ft.Padding.symmetric(vertical=13),
                                    ),
                                    expand=True,
                                    on_click=lambda ev: page.run_task(_open_both, ev),
                                )
                            ]
                        ),
                    ],
                    spacing=10,
                    tight=True,
                    scroll=ft.ScrollMode.AUTO,
                ),
                padding=ft.Padding.symmetric(horizontal=18, vertical=16),
            ),
            draggable=True,
            show_drag_handle=True,
        )
        page.show_dialog(bs)

    def on_render_api(e=None):
        if state["room_image"] is None:
            show_snack("Buka foto ruangan terlebih dahulu.", success=False)
            return
        cfg = ambil_ai_settings()
        if not cfg["api_key"]:
            show_snack("Isi Gemini API Key di Pengaturan terlebih dahulu.", success=False)
            return
        _stop_animation(restore=True)
        draft_img = _export_composite_pil(force_manual=True)
        room_cp = state["room_image"].copy()
        sums = _collect_summaries()
        notes = txt_catatan_ai.value or ""
        lbl_ai_status.value = "Merender dengan Gemini API, mohon tunggu..."
        _safe_update()

        async def _done(ok: bool, res):
            if ok:
                state["ai_image"] = res
                state["show_ai"] = True
                lbl_ai_status.value = "Render API selesai."
                _refresh_view_toggle()
                _refresh_canvas()
            else:
                lbl_ai_status.value = ""
                show_snack(str(res), success=False)
                _safe_update()

        def _bg():
            try:
                out_img = render_with_gemini_ai(
                    room_image=room_cp,
                    draft_image=draft_img,
                    layer_summaries=sums,
                    extra_notes=notes,
                    api_key=cfg["api_key"],
                    model=cfg["model"],
                )
                page.run_task(_done, True, out_img)
            except Exception as ex:
                page.run_task(_done, False, str(ex))

        threading.Thread(target=_bg, daemon=True).start()

    # Load katalog barang
    try:
        state["barang_cache"] = ambil_semua_barang_lengkap("Semua")
    except Exception as ex:
        print(f"[PhotoSim] load barang error: {ex}")
        state["barang_cache"] = []

    _refresh_view_toggle()
    _rebuild_cat_tabs()
    _rebuild_grid()
    _rebuild_layers_list()
    _sync_layer_controls()

    def _slider_row(label: str, sld: ft.Slider, val_lbl: ft.Text) -> ft.Column:
        return ft.Column(
            controls=[
                ft.Row(
                    controls=[
                        ft.Text(label, size=12, color=t["text_secondary"], expand=True),
                        val_lbl,
                    ]
                ),
                sld,
            ],
            spacing=0,
        )

    swatch_row = ft.Row(
        controls=[
            ft.Container(
                width=28,
                height=28,
                border_radius=6,
                bgcolor=hex_c,
                border=ft.Border.all(1, t["border_strong"]),
                tooltip=name,
                on_click=lambda e, hx=hex_c: _apply_swatch(hx),
                ink=True,
            )
            for name, hex_c in NATURAL_SWATCHES
        ],
        spacing=8,
    )

    app_bar = surface_app_bar(
        title="Simulasi Foto",
        tokens=t,
        leading=ft.IconButton(
            icon=ft.Icons.ARROW_BACK_ROUNDED,
            icon_color=t["text"],
            on_click=lambda e: (_stop_animation(restore=False), page.run_task(page.push_route, "/dashboard")),
        ),
        actions=[
            ft.IconButton(
                icon=ft.Icons.ADD_PHOTO_ALTERNATE_OUTLINED,
                icon_color=t["accent"],
                tooltip="Buka Foto Ruangan",
                on_click=lambda e: page.run_task(on_buka_foto, e),
            ),
        ],
    )

    preview_card = card_container(
        content=ft.Column(
            controls=[
                ft.Container(
                    content=ft.Stack(
                        controls=[
                            ft.Container(content=lbl_preview_empty, alignment=ft.Alignment.CENTER),
                            ft.Container(content=img_preview, alignment=ft.Alignment.CENTER),
                        ]
                    ),
                    height=244,
                    bgcolor=t["bg_subtle"],
                    border_radius=10,
                    alignment=ft.Alignment.CENTER,
                ),
                ft.Container(
                    content=ft.Row(controls=[btn_view_editor, btn_view_ai], spacing=4),
                    bgcolor=t["bg_subtle"],
                    border_radius=10,
                    padding=3,
                ),
                ft.Row(
                    controls=[
                        ft.OutlinedButton(
                            content=ft.Text("Buka Foto", color=t["text"], size=12),
                            style=ft.ButtonStyle(side=ft.BorderSide(1, t["border_strong"]), shape=ft.RoundedRectangleBorder(radius=10)),
                            expand=True,
                            on_click=lambda e: page.run_task(on_buka_foto, e),
                        ),
                        ft.OutlinedButton(
                            content=btn_animasi_text,
                            style=ft.ButtonStyle(side=ft.BorderSide(1, t["border_strong"]), shape=ft.RoundedRectangleBorder(radius=10)),
                            expand=True,
                            on_click=on_toggle_animasi,
                        ),
                    ],
                    spacing=8,
                ),
                ft.Row(
                    controls=[
                        ft.OutlinedButton(
                            content=ft.Text("Simpan Gambar", color=t["text"], size=12),
                            style=ft.ButtonStyle(side=ft.BorderSide(1, t["border_strong"]), shape=ft.RoundedRectangleBorder(radius=10)),
                            expand=True,
                            on_click=lambda e: page.run_task(on_simpan_gambar, e),
                        ),
                        ft.OutlinedButton(
                            content=ft.Text("Simpan GIF", color=t["text"], size=12),
                            style=ft.ButtonStyle(side=ft.BorderSide(1, t["border_strong"]), shape=ft.RoundedRectangleBorder(radius=10)),
                            expand=True,
                            on_click=on_simpan_gif,
                        ),
                    ],
                    spacing=8,
                ),
                ft.Row(
                    controls=[
                        ft.ElevatedButton(
                            content=ft.Text("Tautkan ke Pesanan", color=ft.Colors.WHITE, size=13, weight=ft.FontWeight.W_600),
                            style=ft.ButtonStyle(
                                bgcolor={ft.ControlState.DEFAULT: t["accent"]},
                                shape=ft.RoundedRectangleBorder(radius=10),
                                elevation=0,
                                padding=ft.Padding.symmetric(vertical=12),
                            ),
                            expand=True,
                            on_click=on_tautkan_pesanan,
                        ),
                    ]
                ),
            ],
            spacing=8,
        ),
        tokens=t,
        padding=12,
        radius=14,
    )

    catalog_card = card_container(
        content=ft.Column(
            controls=[
                ft.Text("Pasang dari Data Barang", size=14, weight=ft.FontWeight.W_600, color=t["text"]),
                ft.Divider(height=1, color=t["border"]),
                row_cat_tabs,
                ft.Row(
                    controls=[
                        txt_cari,
                        ft.OutlinedButton(
                            content=btn_filter_label,
                            style=ft.ButtonStyle(
                                side=ft.BorderSide(1, t["border_strong"]),
                                shape=ft.RoundedRectangleBorder(radius=10),
                                padding=ft.Padding.symmetric(horizontal=12, vertical=10),
                            ),
                            on_click=_open_filter_sheet,
                        ),
                    ],
                    spacing=8,
                ),
                grid_col,
                ft.Row(
                    controls=[
                        ft.ElevatedButton(
                            content=ft.Text("Pasang ke Foto", color=ft.Colors.WHITE, size=13, weight=ft.FontWeight.W_600),
                            style=ft.ButtonStyle(
                                bgcolor={ft.ControlState.DEFAULT: t["accent"]},
                                shape=ft.RoundedRectangleBorder(radius=10),
                                elevation=0,
                                padding=ft.Padding.symmetric(vertical=12),
                            ),
                            expand=True,
                            on_click=on_pasang_barang,
                        )
                    ]
                ),
            ],
            spacing=10,
        ),
        tokens=t,
        padding=14,
        radius=14,
    )

    layer_card = card_container(
        content=ft.Column(
            controls=[
                ft.Text("Layer Terpasang", size=14, weight=ft.FontWeight.W_600, color=t["text"]),
                ft.Divider(height=1, color=t["border"]),
                layers_list_col,
                ft.Row(
                    controls=[
                        ft.OutlinedButton(
                            content=ft.Text("Naik", color=t["text"], size=12),
                            style=ft.ButtonStyle(side=ft.BorderSide(1, t["border_strong"]), shape=ft.RoundedRectangleBorder(radius=8)),
                            expand=True,
                            on_click=lambda e: _move_layer(1),
                        ),
                        ft.OutlinedButton(
                            content=ft.Text("Turun", color=t["text"], size=12),
                            style=ft.ButtonStyle(side=ft.BorderSide(1, t["border_strong"]), shape=ft.RoundedRectangleBorder(radius=8)),
                            expand=True,
                            on_click=lambda e: _move_layer(-1),
                        ),
                        ft.OutlinedButton(
                            content=ft.Text("Hapus", color=t["danger"], size=12),
                            style=ft.ButtonStyle(
                                bgcolor={ft.ControlState.DEFAULT: t["danger_soft"]},
                                side=ft.BorderSide(1, t["danger"]),
                                shape=ft.RoundedRectangleBorder(radius=8),
                            ),
                            expand=True,
                            on_click=lambda e: _delete_layer(),
                        ),
                    ],
                    spacing=8,
                ),
                ft.Divider(height=1, color=t["border"]),
                ft.Text("Atur Layer Aktif", size=13, weight=ft.FontWeight.W_600, color=t["text"]),
                lbl_layer_hint,
                ft.Text("Warna Kain / Rel", size=12, color=t["text_secondary"]),
                swatch_row,
                _slider_row("Posisi X", sld_x, lbl_pos_x),
                _slider_row("Posisi Y", sld_y, lbl_pos_y),
                _slider_row("Lebar", sld_w, lbl_size_w),
                _slider_row("Tinggi", sld_h, lbl_size_h),
                _slider_row("Jumlah Lipatan", sld_pleat, lbl_pleat),
                _slider_row("Bukaan Tengah (%)", sld_split, lbl_split),
                _slider_row("Opasitas (%)", sld_opacity, lbl_opacity),
                sw_shadow,
            ],
            spacing=8,
        ),
        tokens=t,
        padding=14,
        radius=14,
    )

    ai_card = card_container(
        content=ft.Column(
            controls=[
                ft.Text("Gemini AI", size=14, weight=ft.FontWeight.W_600, color=t["text"]),
                ft.Divider(height=1, color=t["border"]),
                ft.Text(
                    "Buat prompt & paket foto gratis untuk Gemini Web, atau render langsung via API Key.",
                    size=12,
                    color=t["text_secondary"],
                ),
                txt_catatan_ai,
                ft.Row(
                    controls=[
                        ft.ElevatedButton(
                            content=ft.Text("Buat Prompt Gemini", color=ft.Colors.WHITE, size=13, weight=ft.FontWeight.W_600),
                            style=ft.ButtonStyle(
                                bgcolor={ft.ControlState.DEFAULT: t["accent"]},
                                shape=ft.RoundedRectangleBorder(radius=10),
                                elevation=0,
                                padding=ft.Padding.symmetric(vertical=12),
                            ),
                            expand=True,
                            on_click=lambda e: page.run_task(on_buat_prompt_gemini, e),
                        )
                    ]
                ),
                ft.Row(
                    controls=[
                        ft.OutlinedButton(
                            content=ft.Text("Impor Hasil AI", color=t["text"], size=12),
                            style=ft.ButtonStyle(side=ft.BorderSide(1, t["border_strong"]), shape=ft.RoundedRectangleBorder(radius=10)),
                            expand=True,
                            on_click=lambda e: page.run_task(on_impor_ai, e),
                        ),
                        ft.OutlinedButton(
                            content=ft.Text("Render API", color=t["text"], size=12),
                            style=ft.ButtonStyle(side=ft.BorderSide(1, t["border_strong"]), shape=ft.RoundedRectangleBorder(radius=10)),
                            expand=True,
                            on_click=on_render_api,
                        ),
                    ],
                    spacing=8,
                ),
                lbl_ai_status,
            ],
            spacing=8,
        ),
        tokens=t,
        padding=14,
        radius=14,
    )

    body = ft.ListView(
        controls=[
            ft.Divider(height=1, thickness=1, color=t["border"]),
            ft.Container(
                content=ft.Column(
                    controls=[
                        preview_card,
                        catalog_card,
                        layer_card,
                        ai_card,
                        ft.Container(height=20),
                    ],
                    spacing=12,
                ),
                padding=ft.Padding.symmetric(horizontal=16, vertical=12),
            ),
        ],
        expand=True,
    )

    return ft.View(
        route="/photo_sim",
        controls=[app_bar, body],
        bgcolor=t["bg_app"],
        padding=0,
    )
