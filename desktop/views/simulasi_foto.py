"""
simulasi_foto.py
────────────────
Halaman Simulasi Foto Pemasangan Gorden (Hybrid):
  - Katalog visual grid 2-kolom dengan 4 tab kategori, pencarian, filter & urutkan
  - Editor offline drag/resize dengan foto barang dari Data Barang & template lipatan 3D
  - Opsional Render AI (Gemini API) jika API Key diisi di halaman Pengaturan
  - Simpan JPG/PNG siap kirim WA & tautkan ke pesanan di Riwayat Transaksi
"""

import copy
from datetime import datetime
import math
import os
from PyQt6.QtCore import Qt, QThread, QTimer, QUrl, pyqtSignal
from PyQt6.QtGui import QAction, QActionGroup, QDesktopServices, QPixmap
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMenu,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSlider,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)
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
from utils.curtain_renderer import export_curtain_animation_gif, render_curtain_layer
from utils.theme import repolish, theme_manager
from views.photo_canvas import PhotoEditorCanvas, _pil_to_qpixmap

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


class _ProductCard(QFrame):
    """Kartu kotak produk bergambar untuk katalog grid 2-kolom."""

    clicked = pyqtSignal(dict)
    double_clicked = pyqtSignal(dict)

    def __init__(self, item_data: dict, thumbnail: QPixmap, parent=None):
        super().__init__(parent)
        self.item_data = item_data
        self.setProperty("productCard", "true")
        self.setProperty("selected", "false")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(158)

        try:
            harga_fmt = f"Rp {int(item_data['harga']):,}".replace(",", ".")
        except (ValueError, TypeError):
            harga_fmt = f"Rp {item_data['harga']}"
        self.setToolTip(f"{item_data['nama']}\nKategori: {item_data['kategori']} · Harga: {harga_fmt}")

        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.setSpacing(4)

        lbl_img = QLabel()
        lbl_img.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_img.setFixedHeight(78)
        lbl_img.setPixmap(thumbnail)
        lbl_img.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        lay.addWidget(lbl_img)

        lbl_name = QLabel(item_data["nama"])
        lbl_name.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_name.setWordWrap(True)
        lbl_name.setStyleSheet("font-size: 11px; font-weight: 600;")
        lbl_name.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        lay.addWidget(lbl_name)

        lbl_price = QLabel(harga_fmt)
        lbl_price.setProperty("role", "muted")
        lbl_price.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl_price.setStyleSheet("font-size: 11px;")
        lbl_price.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        lay.addWidget(lbl_price)

    def set_selected(self, selected: bool) -> None:
        self.setProperty("selected", "true" if selected else "false")
        repolish(self)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self.item_data)
        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.double_clicked.emit(self.item_data)
        super().mouseDoubleClickEvent(event)


class _AIRenderWorker(QThread):
    finished_ok = pyqtSignal(object)
    failed = pyqtSignal(str)

    def __init__(self, room_img, draft_img, layer_summaries, extra_notes, api_key, model):
        super().__init__()
        self.room_img = room_img
        self.draft_img = draft_img
        self.layer_summaries = layer_summaries
        self.extra_notes = extra_notes
        self.api_key = api_key
        self.model = model

    def run(self):
        try:
            result = render_with_gemini_ai(
                room_image=self.room_img,
                draft_image=self.draft_img,
                layer_summaries=self.layer_summaries,
                extra_notes=self.extra_notes,
                api_key=self.api_key,
                model=self.model,
            )
            self.finished_ok.emit(result)
        except Exception as ex:
            self.failed.emit(str(ex))


class _GifExportWorker(QThread):
    finished_ok = pyqtSignal(str)
    failed = pyqtSignal(str)

    def __init__(self, room_img, layers_copy, dest_path):
        super().__init__()
        self.room_img = room_img
        self.layers_copy = layers_copy
        self.dest_path = dest_path

    def run(self):
        try:
            out = export_curtain_animation_gif(
                room_image=self.room_img,
                layers=self.layers_copy,
                dest_path=self.dest_path,
            )
            self.finished_ok.emit(out)
        except Exception as ex:
            self.failed.emit(str(ex))


class _GeminiPromptDialog(QDialog):
    """Dialog pratinjau prompt Gemini Web beserta paket file gambar siap unggah."""

    def __init__(self, bundle: dict, parent=None):
        super().__init__(parent)
        self.bundle = bundle
        self.setWindowTitle("Prompt & Paket Gemini Web")
        self.setMinimumSize(580, 480)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(10)

        lbl_title = QLabel("Prompt & Paket Gemini Web")
        lbl_title.setProperty("role", "sectionTitle")
        layout.addWidget(lbl_title)

        lbl_guide = QLabel(
            "1. Klik Buka Folder & Gemini Web di bawah.\n"
            "2. Tarik (drag & drop) file gambar dari folder yang terbuka ke chat Gemini.\n"
            "3. Tekan Ctrl+V lalu kirim. Setelah hasil jadi, unduh gambarnya lalu klik Impor Hasil AI di aplikasi."
        )
        lbl_guide.setProperty("role", "muted")
        lbl_guide.setWordWrap(True)
        layout.addWidget(lbl_guide)

        # Ringkasan file yang disiapkan
        card_files = QFrame()
        card_files.setProperty("card", "true")
        files_lay = QVBoxLayout(card_files)
        files_lay.setContentsMargins(12, 10, 12, 10)
        files_lay.setSpacing(4)

        folder_path = bundle.get("folder", "")
        lbl_folder = QLabel(f"Folder paket: {folder_path}")
        lbl_folder.setProperty("role", "fieldLabel")
        lbl_folder.setWordWrap(True)
        lbl_folder.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        files_lay.addWidget(lbl_folder)

        manifest = bundle.get("manifest") or []
        bullet_lines = "\n".join(f"• {fname} — {role}" for fname, role in manifest)
        lbl_manifest = QLabel(bullet_lines or "Tidak ada file gambar.")
        lbl_manifest.setProperty("role", "muted")
        lbl_manifest.setWordWrap(True)
        files_lay.addWidget(lbl_manifest)
        layout.addWidget(card_files)

        lbl_prompt = QLabel("Prompt (dapat diedit sebelum disalin)")
        lbl_prompt.setProperty("role", "fieldLabel")
        layout.addWidget(lbl_prompt)

        self.txt_prompt = QTextEdit()
        self.txt_prompt.setPlainText(bundle.get("prompt", ""))
        layout.addWidget(self.txt_prompt, 1)

        self.lbl_copy_status = QLabel("Prompt sudah otomatis disalin ke clipboard (siap Ctrl+V).")
        self.lbl_copy_status.setProperty("role", "muted")
        layout.addWidget(self.lbl_copy_status)

        row_btn = QHBoxLayout()
        row_btn.setSpacing(8)

        self.btn_salin = QPushButton("Salin Prompt")
        self.btn_salin.setProperty("variant", "secondary")
        self.btn_salin.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_salin.clicked.connect(self._salin_prompt)

        self.btn_buka_folder = QPushButton("Buka Folder")
        self.btn_buka_folder.setProperty("variant", "secondary")
        self.btn_buka_folder.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_buka_folder.clicked.connect(self._buka_folder)

        self.btn_buka_keduanya = QPushButton("Buka Folder && Gemini Web")
        self.btn_buka_keduanya.setProperty("variant", "primary")
        self.btn_buka_keduanya.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_buka_keduanya.clicked.connect(self._buka_folder_dan_gemini)

        self.btn_tutup = QPushButton("Tutup")
        self.btn_tutup.setProperty("variant", "secondary")
        self.btn_tutup.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_tutup.clicked.connect(self.accept)

        row_btn.addWidget(self.btn_salin)
        row_btn.addWidget(self.btn_buka_folder)
        row_btn.addStretch()
        row_btn.addWidget(self.btn_buka_keduanya)
        row_btn.addWidget(self.btn_tutup)
        layout.addLayout(row_btn)

    def _salin_prompt(self) -> None:
        QApplication.clipboard().setText(self.txt_prompt.toPlainText())
        self.lbl_copy_status.setText("Prompt berhasil disalin ke clipboard (siap Ctrl+V).")

    def _buka_folder(self) -> None:
        folder = self.bundle.get("folder", "")
        if folder:
            QDesktopServices.openUrl(QUrl.fromLocalFile(folder))

    def _buka_folder_dan_gemini(self) -> None:
        self._salin_prompt()
        self._buka_folder()
        QDesktopServices.openUrl(QUrl(GEMINI_WEB_URL))


class _TautkanPesananDialog(QDialog):
    """Dialog memilih pesanan untuk menautkan gambar simulasi."""

    def __init__(self, pesanan_rows: list[tuple], default_judul: str = "", parent=None):
        super().__init__(parent)
        self.setWindowTitle("Tautkan ke Pesanan")
        self.setMinimumWidth(420)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(12)

        lbl_title = QLabel("Tautkan Hasil ke Pesanan")
        lbl_title.setProperty("role", "sectionTitle")
        layout.addWidget(lbl_title)

        form = QFormLayout()
        form.setVerticalSpacing(10)

        self.combo_pesanan = QComboBox()
        for row in pesanan_rows:
            pid, tgl, nama = row[0], str(row[1] or "")[:10], str(row[2] or "-")
            self.combo_pesanan.addItem(f"#{pid} — {nama} ({tgl})", pid)

        self.input_judul = QLineEdit(default_judul or "Simulasi Ruang Tamu")
        self.input_judul.setPlaceholderText("Misal: Ruang Tamu, Kamar Utama")

        lbl_p = QLabel("Pilih Pesanan")
        lbl_p.setProperty("role", "fieldLabel")
        lbl_j = QLabel("Judul Lampiran")
        lbl_j.setProperty("role", "fieldLabel")
        form.addRow(lbl_p, self.combo_pesanan)
        form.addRow(lbl_j, self.input_judul)
        layout.addLayout(form)

        row_btn = QHBoxLayout()
        row_btn.addStretch()
        btn_batal = QPushButton("Batal")
        btn_batal.setProperty("variant", "secondary")
        btn_batal.clicked.connect(self.reject)
        btn_simpan = QPushButton("Simpan & Tautkan")
        btn_simpan.setProperty("variant", "primary")
        btn_simpan.clicked.connect(self.accept)
        row_btn.addWidget(btn_batal)
        row_btn.addWidget(btn_simpan)
        layout.addLayout(row_btn)

    def get_selection(self) -> tuple[int, str]:
        return int(self.combo_pesanan.currentData()), self.input_judul.text().strip()


class SimulasiFotoWidget(QWidget):
    """Halaman editor simulasi pemasangan gorden pada foto jendela klien."""

    def __init__(self):
        super().__init__()
        self._layer_uid_counter = 0
        self._barang_cache: list[tuple] = []
        self._thumb_cache: dict[tuple, QPixmap] = {}
        self._product_cards: list[_ProductCard] = []
        self._selected_barang: dict | None = None
        self._active_category: str = "Gorden"
        self._sort_mode: str = "name_asc"
        self._only_with_photo: bool = False
        self._updating_controls = False
        self._ai_worker: _AIRenderWorker | None = None
        self._gif_worker: _GifExportWorker | None = None

        # State animasi buka-tutup gorden real-time
        self._anim_timer = QTimer(self)
        self._anim_timer.setInterval(45)
        self._anim_timer.timeout.connect(self._on_anim_tick)
        self._anim_step = 0
        self._anim_cycle_steps = 44  # ~2 detik per siklus buka -> tutup
        self._anim_single_cycle = False
        self._anim_snapshot: list[tuple[int, float, int]] = []

        root = QVBoxLayout(self)
        root.setContentsMargins(28, 22, 28, 20)
        root.setSpacing(14)

        # --- Header ---
        hdr_row = QHBoxLayout()
        hdr_row.setSpacing(10)

        hdr_text = QVBoxLayout()
        hdr_text.setSpacing(2)
        lbl_title = QLabel("Simulasi Foto")
        lbl_title.setProperty("role", "pageTitle")
        lbl_sub = QLabel("Pratinjau pemasangan gorden dari daftar barang pada foto jendela klien.")
        lbl_sub.setProperty("role", "pageSubtitle")
        hdr_text.addWidget(lbl_title)
        hdr_text.addWidget(lbl_sub)

        self.btn_buka_foto = QPushButton("Buka Foto")
        self.btn_buka_foto.setProperty("variant", "secondary")
        self.btn_buka_foto.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_buka_foto.setMinimumHeight(36)
        self.btn_buka_foto.clicked.connect(self.buka_foto_ruangan)

        self.btn_simpan_gambar = QPushButton("Simpan Gambar")
        self.btn_simpan_gambar.setProperty("variant", "secondary")
        self.btn_simpan_gambar.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_simpan_gambar.setMinimumHeight(36)
        self.btn_simpan_gambar.clicked.connect(self.simpan_gambar)

        self.btn_tautkan = QPushButton("Tautkan ke Pesanan")
        self.btn_tautkan.setProperty("variant", "primary")
        self.btn_tautkan.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_tautkan.setMinimumHeight(36)
        self.btn_tautkan.clicked.connect(self.tautkan_ke_pesanan)

        hdr_row.addLayout(hdr_text)
        hdr_row.addStretch()
        hdr_row.addWidget(self.btn_buka_foto, alignment=Qt.AlignmentFlag.AlignBottom)
        hdr_row.addWidget(self.btn_simpan_gambar, alignment=Qt.AlignmentFlag.AlignBottom)
        hdr_row.addWidget(self.btn_tautkan, alignment=Qt.AlignmentFlag.AlignBottom)
        root.addLayout(hdr_row)

        # --- Area Utama 2 Kolom ---
        body_row = QHBoxLayout()
        body_row.setSpacing(14)

        # Kolom Kiri: Canvas + Switcher Mode Tampilan
        left_card = QFrame()
        left_card.setProperty("card", "true")
        left_lay = QVBoxLayout(left_card)
        left_lay.setContentsMargins(10, 10, 10, 10)
        left_lay.setSpacing(8)

        self.canvas = PhotoEditorCanvas()
        self.canvas.layer_selected.connect(self._on_canvas_layer_selected)
        self.canvas.layers_changed.connect(self._on_layers_changed)
        left_lay.addWidget(self.canvas, 1)

        view_bar = QHBoxLayout()
        self.seg_view = QFrame()
        self.seg_view.setObjectName("segContainer")
        seg_lay = QHBoxLayout(self.seg_view)
        seg_lay.setContentsMargins(3, 3, 3, 3)
        seg_lay.setSpacing(2)

        self.btn_view_editor = QPushButton("Tampilan Editor")
        self.btn_view_ai = QPushButton("Hasil Render AI")
        self.btn_view_ai.setEnabled(False)
        for b, is_ai in ((self.btn_view_editor, False), (self.btn_view_ai, True)):
            b.setProperty("seg", "true")
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _c, flag=is_ai: self._switch_preview_mode(flag))
            seg_lay.addWidget(b)

        self.btn_animasi = QPushButton("Animasi Buka / Tutup")
        self.btn_animasi.setProperty("variant", "secondary")
        self.btn_animasi.setProperty("compact", "true")
        self.btn_animasi.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_animasi.clicked.connect(self.toggle_animasi_gorden)

        self.btn_simpan_gif = QPushButton("Simpan GIF")
        self.btn_simpan_gif.setProperty("variant", "secondary")
        self.btn_simpan_gif.setProperty("compact", "true")
        self.btn_simpan_gif.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_simpan_gif.clicked.connect(self.simpan_animasi_gif)

        view_bar.addWidget(self.seg_view)
        view_bar.addStretch()
        view_bar.addWidget(self.btn_animasi)
        view_bar.addWidget(self.btn_simpan_gif)
        left_lay.addLayout(view_bar)

        self.lbl_canvas_hint = QLabel("Geser untuk pindah, tarik tepi untuk ubah ukuran. Animasi buka-tutup otomatis diputar setelah simpan.")
        self.lbl_canvas_hint.setProperty("role", "muted")
        self.lbl_canvas_hint.setWordWrap(True)
        left_lay.addWidget(self.lbl_canvas_hint)

        body_row.addWidget(left_card, 1)

        # Kolom Kanan: Panel Kontrol Scrollable
        right_scroll = QScrollArea()
        right_scroll.setWidgetResizable(True)
        right_scroll.setFixedWidth(368)

        right_body = QWidget()
        right_lay = QVBoxLayout(right_body)
        right_lay.setContentsMargins(0, 0, 4, 0)
        right_lay.setSpacing(12)

        def _panel_card(heading: str) -> tuple[QFrame, QVBoxLayout]:
            card = QFrame()
            card.setProperty("card", "true")
            v = QVBoxLayout(card)
            v.setContentsMargins(14, 12, 14, 12)
            v.setSpacing(8)
            lbl = QLabel(heading)
            lbl.setProperty("role", "sectionTitle")
            v.addWidget(lbl)
            sep = QFrame()
            sep.setObjectName("hairline")
            v.addWidget(sep)
            return card, v

        # 1. Kartu Pasang dari Data Barang (Tab Kategori + Pencarian + Filter/Urutkan + Grid 2-Kolom)
        card_add, lay_add = _panel_card("Pasang dari Data Barang")

        # Baris 1: 4 tab kategori sejajar
        row_cats = QHBoxLayout()
        row_cats.setSpacing(6)
        self._cat_buttons: dict[str, QPushButton] = {}
        for kat in CATEGORIES:
            btn_cat = QPushButton(kat)
            btn_cat.setProperty("catTab", "true")
            btn_cat.setProperty("active", "true" if kat == self._active_category else "false")
            btn_cat.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_cat.clicked.connect(lambda _c, k=kat: self.pilih_kategori_sim(k))
            self._cat_buttons[kat] = btn_cat
            row_cats.addWidget(btn_cat, 1)
        lay_add.addLayout(row_cats)

        # Baris 2: Pencarian + tombol Filter/Urutkan
        row_search = QHBoxLayout()
        row_search.setSpacing(6)

        self.input_cari_sim = QLineEdit()
        self.input_cari_sim.setPlaceholderText("Pencarian...")
        self.input_cari_sim.setMinimumHeight(34)
        self.input_cari_sim.textChanged.connect(lambda _t: self._isi_grid_barang())

        self.btn_filter_sort = QPushButton("Filter")
        self.btn_filter_sort.setProperty("variant", "secondary")
        self.btn_filter_sort.setProperty("compact", "true")
        self.btn_filter_sort.setMinimumHeight(34)
        self.btn_filter_sort.setMinimumWidth(72)
        self.btn_filter_sort.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_filter_sort.clicked.connect(self._open_filter_sort_menu)

        row_search.addWidget(self.input_cari_sim, 1)
        row_search.addWidget(self.btn_filter_sort)
        lay_add.addLayout(row_search)

        # Area Grid 2-Kolom scrollable
        self.scroll_grid = QScrollArea()
        self.scroll_grid.setWidgetResizable(True)
        self.scroll_grid.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll_grid.setMinimumHeight(318)
        self.scroll_grid.setMaximumHeight(350)

        self.grid_container = QWidget()
        self.grid_layout = QGridLayout(self.grid_container)
        self.grid_layout.setContentsMargins(2, 2, 4, 2)
        self.grid_layout.setHorizontalSpacing(10)
        self.grid_layout.setVerticalSpacing(10)
        self.grid_layout.setColumnStretch(0, 1)
        self.grid_layout.setColumnStretch(1, 1)
        self.scroll_grid.setWidget(self.grid_container)
        lay_add.addWidget(self.scroll_grid)

        lbl_tbl_hint = QLabel("Klik 2x kartu barang untuk langsung memasang ke foto.")
        lbl_tbl_hint.setProperty("role", "muted")
        lbl_tbl_hint.setWordWrap(True)
        lay_add.addWidget(lbl_tbl_hint)

        self.btn_pasang_layer = QPushButton("Pasang ke Foto")
        self.btn_pasang_layer.setProperty("variant", "primary")
        self.btn_pasang_layer.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_pasang_layer.setMinimumHeight(34)
        self.btn_pasang_layer.clicked.connect(self.pasang_barang_ke_foto)
        lay_add.addWidget(self.btn_pasang_layer)
        right_lay.addWidget(card_add)

        # 2. Kartu Layer Terpasang
        card_layers, lay_layers = _panel_card("Layer Terpasang")
        self.list_layers = QListWidget()
        self.list_layers.setMinimumHeight(96)
        self.list_layers.setMaximumHeight(130)
        self.list_layers.currentRowChanged.connect(self._on_list_row_changed)
        lay_layers.addWidget(self.list_layers)

        row_layer_act = QHBoxLayout()
        row_layer_act.setSpacing(6)
        self.btn_layer_up = QPushButton("Naik")
        self.btn_layer_up.setProperty("variant", "secondary")
        self.btn_layer_up.clicked.connect(lambda: self._move_layer(1))
        self.btn_layer_down = QPushButton("Turun")
        self.btn_layer_down.setProperty("variant", "secondary")
        self.btn_layer_down.clicked.connect(lambda: self._move_layer(-1))
        self.btn_layer_del = QPushButton("Hapus")
        self.btn_layer_del.setProperty("variant", "dangerSoft")
        self.btn_layer_del.clicked.connect(self._delete_selected_layer)
        row_layer_act.addWidget(self.btn_layer_up)
        row_layer_act.addWidget(self.btn_layer_down)
        row_layer_act.addWidget(self.btn_layer_del)
        lay_layers.addLayout(row_layer_act)
        right_lay.addWidget(card_layers)

        # 3. Kartu Atur Layer Aktif
        card_props, lay_props = _panel_card("Atur Layer Aktif")

        lbl_sw = QLabel("Warna Kain / Rel")
        lbl_sw.setProperty("role", "fieldLabel")
        lay_props.addWidget(lbl_sw)

        row_sw = QHBoxLayout()
        row_sw.setSpacing(6)
        self._swatch_buttons: list[QPushButton] = []
        for label_w, hex_c in NATURAL_SWATCHES:
            sb = QPushButton()
            sb.setFixedSize(26, 26)
            sb.setToolTip(label_w)
            sb.setCursor(Qt.CursorShape.PointingHandCursor)
            sb.setProperty("color_hex", hex_c)
            sb.clicked.connect(lambda _c, hx=hex_c: self._apply_layer_color(hx))
            self._swatch_buttons.append(sb)
            row_sw.addWidget(sb)

        self.btn_warna_lain = QPushButton("Lain")
        self.btn_warna_lain.setProperty("variant", "secondary")
        self.btn_warna_lain.setProperty("compact", "true")
        self.btn_warna_lain.setFixedHeight(26)
        self.btn_warna_lain.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_warna_lain.clicked.connect(self._pick_custom_color)
        row_sw.addWidget(self.btn_warna_lain)
        row_sw.addStretch()
        lay_props.addLayout(row_sw)

        def _slider_row(caption: str, min_v: int, max_v: int, init_v: int) -> tuple[QLabel, QSlider]:
            r = QHBoxLayout()
            l1 = QLabel(caption)
            l1.setProperty("role", "fieldLabel")
            lv = QLabel(str(init_v))
            lv.setProperty("role", "muted")
            r.addWidget(l1)
            r.addStretch()
            r.addWidget(lv)
            lay_props.addLayout(r)
            s = QSlider(Qt.Orientation.Horizontal)
            s.setRange(min_v, max_v)
            s.setValue(init_v)
            lay_props.addWidget(s)
            return lv, s

        self.lbl_val_pleat, self.sld_pleat = _slider_row("Jumlah Lipatan", 4, 16, 8)
        self.lbl_val_split, self.sld_split = _slider_row("Bukaan Tengah (%)", 0, 70, 0)
        self.lbl_val_opacity, self.sld_opacity = _slider_row("Opasitas (%)", 20, 100, 96)

        self.sld_pleat.valueChanged.connect(self._on_prop_slider_changed)
        self.sld_split.valueChanged.connect(self._on_prop_slider_changed)
        self.sld_opacity.valueChanged.connect(self._on_prop_slider_changed)

        self.chk_shadow = QCheckBox("Bayangan halus")
        self.chk_shadow.setChecked(True)
        self.chk_shadow.toggled.connect(self._on_prop_slider_changed)
        lay_props.addWidget(self.chk_shadow)
        right_lay.addWidget(card_props)

        # 4. Kartu Gemini AI (Gratis via Gemini Web atau Render API Opsional)
        card_ai, lay_ai = _panel_card("Gemini AI")
        lbl_ai_info = QLabel("Buat prompt & paket foto gratis untuk Gemini Web, atau render langsung via API Key.")
        lbl_ai_info.setProperty("role", "muted")
        lbl_ai_info.setWordWrap(True)
        lay_ai.addWidget(lbl_ai_info)

        self.input_catatan_ai = QTextEdit()
        self.input_catatan_ai.setPlaceholderText("Catatan tambahan opsional, misal: pencahayaan pagi hangat...")
        self.input_catatan_ai.setFixedHeight(58)
        lay_ai.addWidget(self.input_catatan_ai)

        self.btn_buat_prompt_gemini = QPushButton("Buat Prompt Gemini")
        self.btn_buat_prompt_gemini.setProperty("variant", "primary")
        self.btn_buat_prompt_gemini.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_buat_prompt_gemini.setMinimumHeight(34)
        self.btn_buat_prompt_gemini.clicked.connect(self.buat_prompt_gemini)
        lay_ai.addWidget(self.btn_buat_prompt_gemini)

        row_ai_secondary = QHBoxLayout()
        row_ai_secondary.setSpacing(6)

        self.btn_impor_ai = QPushButton("Impor Hasil AI")
        self.btn_impor_ai.setProperty("variant", "secondary")
        self.btn_impor_ai.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_impor_ai.setMinimumHeight(34)
        self.btn_impor_ai.clicked.connect(self.impor_hasil_ai)

        self.btn_render_ai = QPushButton("Render API")
        self.btn_render_ai.setProperty("variant", "secondary")
        self.btn_render_ai.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_render_ai.setMinimumHeight(34)
        self.btn_render_ai.clicked.connect(self.jalankan_render_ai)

        row_ai_secondary.addWidget(self.btn_impor_ai)
        row_ai_secondary.addWidget(self.btn_render_ai)
        lay_ai.addLayout(row_ai_secondary)

        self.lbl_ai_status = QLabel("")
        self.lbl_ai_status.setProperty("role", "muted")
        self.lbl_ai_status.setWordWrap(True)
        lay_ai.addWidget(self.lbl_ai_status)
        right_lay.addWidget(card_ai)

        right_lay.addStretch()
        right_scroll.setWidget(right_body)
        body_row.addWidget(right_scroll)

        root.addLayout(body_row, 1)

        theme_manager.theme_changed.connect(self._refresh_swatch_styles)
        self._refresh_swatch_styles()
        self._switch_preview_mode(False)
        self._sync_layer_controls_enabled()
        self.muat_daftar_barang()

    def _refresh_swatch_styles(self, _mode: str = "") -> None:
        t = theme_manager.tokens()
        for sb in self._swatch_buttons:
            hx = sb.property("color_hex")
            sb.setStyleSheet(
                f"QPushButton {{ background-color: {hx}; border: 1px solid {t['border_strong']}; "
                f"border-radius: 5px; padding: 0; }}"
                f"QPushButton:hover {{ border: 2px solid {t['accent']}; }}"
            )

    def _refresh_filter_button_label(self) -> None:
        is_custom = self._sort_mode != "name_asc" or self._only_with_photo
        self.btn_filter_sort.setText("Filter •" if is_custom else "Filter")

    def _open_filter_sort_menu(self) -> None:
        menu = QMenu(self)
        grp = QActionGroup(menu)
        grp.setExclusive(True)

        header = QAction("Urutkan", menu)
        header.setEnabled(False)
        menu.addAction(header)

        for label, key in SORT_OPTIONS:
            act = QAction(label, menu)
            act.setCheckable(True)
            act.setChecked(self._sort_mode == key)
            act.triggered.connect(lambda _c, k=key: self.set_sort_mode(k))
            grp.addAction(act)
            menu.addAction(act)

        menu.addSeparator()

        act_photo = QAction("Hanya yang punya foto", menu)
        act_photo.setCheckable(True)
        act_photo.setChecked(self._only_with_photo)
        act_photo.triggered.connect(lambda checked: self.set_only_with_photo(checked))
        menu.addAction(act_photo)

        pos = self.btn_filter_sort.mapToGlobal(self.btn_filter_sort.rect().bottomLeft())
        menu.exec(pos)

    def pilih_kategori_sim(self, kategori: str) -> None:
        if kategori not in CATEGORIES:
            return
        self._active_category = kategori
        for kat, btn in self._cat_buttons.items():
            btn.setProperty("active", "true" if kat == kategori else "false")
            repolish(btn)
        self._isi_grid_barang()

    def set_sort_mode(self, mode: str) -> None:
        self._sort_mode = mode
        self._refresh_filter_button_label()
        self._isi_grid_barang()

    def set_only_with_photo(self, flag: bool) -> None:
        self._only_with_photo = bool(flag)
        self._refresh_filter_button_label()
        self._isi_grid_barang()

    def _switch_preview_mode(self, show_ai: bool) -> None:
        if show_ai and self.canvas.ai_pixmap is None:
            return
        self.canvas.set_show_ai(show_ai)
        self.btn_view_editor.setProperty("active", "false" if show_ai else "true")
        self.btn_view_ai.setProperty("active", "true" if show_ai else "false")
        repolish(self.btn_view_editor)
        repolish(self.btn_view_ai)

    def muat_daftar_barang(self) -> None:
        try:
            self._barang_cache = ambil_semua_barang_lengkap("Semua")
        except Exception as e:
            print(f"[Simulasi] Gagal memuat daftar barang: {e}")
            self._barang_cache = []
        self._thumb_cache.clear()
        self._isi_grid_barang()

    def _get_barang_thumbnail(self, kategori: str, foto_path: str) -> QPixmap:
        """Membuat atau mengambil cache thumbnail 124x86 untuk kartu katalog."""
        kat_norm = (kategori or "Gorden").strip().capitalize()
        valid_foto = foto_path if (foto_path and os.path.exists(foto_path)) else ""
        key = (kat_norm, valid_foto)
        cached = self._thumb_cache.get(key)
        if cached is not None:
            return cached

        tw, th = 120, 76
        if valid_foto:
            pm = QPixmap(valid_foto)
            if not pm.isNull():
                scaled = pm.scaled(
                    tw,
                    th,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
                self._thumb_cache[key] = scaled
                return scaled

        color_map = {
            "Gorden": "#6C8074",
            "Vitrase": "#E8E5DC",
            "Batangan": "#5A5F5C",
            "Aksesoris": "#6E5A4B",
        }
        if kat_norm == "Batangan":
            pil_img = render_curtain_layer(tw, 36, "Batangan", "", color_map["Batangan"], 4, 0.0, 1.0, True)
        elif kat_norm == "Vitrase":
            pil_img = render_curtain_layer(96, th, "Vitrase", "", color_map["Vitrase"], 6, 0.0, 0.90, True)
        elif kat_norm == "Aksesoris":
            pil_img = render_curtain_layer(108, 48, "Aksesoris", "", color_map["Aksesoris"], 6, 0.0, 1.0, True)
        else:
            pil_img = render_curtain_layer(102, th, "Gorden", "", color_map["Gorden"], 6, 0.28, 1.0, True)

        scaled = _pil_to_qpixmap(pil_img)
        self._thumb_cache[key] = scaled
        return scaled

    def _filtered_sorted_items(self) -> list[dict]:
        kat_filter = self._active_category.lower()
        search = (self.input_cari_sim.text() or "").strip().lower()

        items = []
        for bid, nama, kat, harga, foto_path in self._barang_cache:
            kat_str = str(kat or "").strip()
            nama_str = str(nama or "").strip()
            foto_str = str(foto_path or "").strip()
            has_valid_foto = bool(foto_str and os.path.exists(foto_str))

            if kat_str.lower() != kat_filter:
                continue
            if search and search not in nama_str.lower():
                continue
            if self._only_with_photo and not has_valid_foto:
                continue

            try:
                harga_int = int(harga)
            except (ValueError, TypeError):
                harga_int = 0

            items.append({
                "id": int(bid),
                "nama": nama_str,
                "kategori": kat_str,
                "harga": harga_int,
                "foto_path": foto_str if has_valid_foto else "",
            })

        if self._sort_mode == "name_desc":
            items.sort(key=lambda d: d["nama"].lower(), reverse=True)
        elif self._sort_mode == "price_asc":
            items.sort(key=lambda d: (d["harga"], d["nama"].lower()))
        elif self._sort_mode == "price_desc":
            items.sort(key=lambda d: (-d["harga"], d["nama"].lower()))
        elif self._sort_mode == "newest":
            items.sort(key=lambda d: d["id"], reverse=True)
        else:  # name_asc
            items.sort(key=lambda d: d["nama"].lower())

        return items

    def _isi_grid_barang(self) -> None:
        while self.grid_layout.count():
            item = self.grid_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        self._product_cards.clear()
        self._selected_barang = None

        items = self._filtered_sorted_items()
        if not items:
            lbl_empty = QLabel("Tidak ada barang yang cocok.")
            lbl_empty.setProperty("role", "muted")
            lbl_empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl_empty.setMinimumHeight(140)
            self.grid_layout.addWidget(lbl_empty, 0, 0, 1, 2)
            return

        for idx, data in enumerate(items):
            thumb = self._get_barang_thumbnail(data["kategori"], data["foto_path"])
            card = _ProductCard(data, thumb)
            card.clicked.connect(self._on_card_clicked)
            card.double_clicked.connect(self._on_card_double_clicked)
            self._product_cards.append(card)
            self.grid_layout.addWidget(card, idx // 2, idx % 2)

        # Spacer bawah agar kartu tetap menempel rapi ke atas bila hanya 1 baris
        last_row = (len(items) - 1) // 2 + 1
        self.grid_layout.setRowStretch(last_row, 1)

        # Pilih kartu pertama otomatis
        self.select_barang_index(0)

    def select_barang_index(self, idx: int) -> None:
        if not (0 <= idx < len(self._product_cards)):
            return
        self._selected_barang = self._product_cards[idx].item_data
        for i, card in enumerate(self._product_cards):
            card.set_selected(i == idx)

    def _on_card_clicked(self, item_data: dict) -> None:
        self._selected_barang = item_data
        for card in self._product_cards:
            card.set_selected(card.item_data["id"] == item_data["id"])

    def _on_card_double_clicked(self, item_data: dict) -> None:
        self._on_card_clicked(item_data)
        self.pasang_barang_ke_foto()

    def buka_foto_ruangan(self) -> None:
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Pilih Foto Ruangan / Jendela Klien",
            "",
            "Image Files (*.png *.jpg *.jpeg *.webp)",
        )
        if not file_path:
            return
        try:
            img = Image.open(file_path).convert("RGB")
            img.thumbnail((1920, 1920), Image.Resampling.LANCZOS)
            self.canvas.set_room_image(img)
            self.btn_view_ai.setEnabled(False)
            self._switch_preview_mode(False)
            self.lbl_ai_status.setText("")
        except Exception as e:
            QMessageBox.critical(self, "Gagal Membuka Foto", f"Tidak dapat membuka file gambar:\n{e}")

    def pasang_barang_ke_foto(self) -> None:
        if self.canvas.room_image is None:
            QMessageBox.information(self, "Belum Ada Foto", "Buka foto ruangan klien terlebih dahulu.")
            return
        item_data = self._selected_barang
        if not item_data:
            QMessageBox.information(self, "Pilih Barang", "Belum ada barang yang dipilih.")
            return

        kat = str(item_data["kategori"]).strip().capitalize()
        self._layer_uid_counter += 1

        if kat == "Batangan":
            rect = (0.14, 0.14, 0.72, 0.055)
            default_color = "#5A5F5C"
            default_opacity = 0.98
            default_split = 0.0
        elif kat == "Vitrase":
            rect = (0.18, 0.17, 0.64, 0.68)
            default_color = "#F3F1EA"
            default_opacity = 0.58
            default_split = 0.0
        elif kat == "Aksesoris":
            rect = (0.16, 0.16, 0.68, 0.13)
            default_color = "#6E5A4B"
            default_opacity = 0.96
            default_split = 0.0
        else:  # Gorden
            rect = (0.16, 0.17, 0.68, 0.70)
            default_color = "#6C8074"
            default_opacity = 0.96
            default_split = 0.25

        layer = {
            "uid": self._layer_uid_counter,
            "nama": item_data["nama"],
            "kategori": kat,
            "foto_path": item_data.get("foto_path", ""),
            "color_hex": default_color,
            "pleat_count": 8,
            "split_open": default_split,
            "opacity": default_opacity,
            "has_shadow": True,
            "x": rect[0],
            "y": rect[1],
            "w": rect[2],
            "h": rect[3],
        }
        self.canvas.layers.append(layer)
        self.canvas.selected_index = len(self.canvas.layers) - 1
        self._switch_preview_mode(False)
        self._rebuild_layer_list()
        self._sync_layer_controls_enabled()
        self.canvas.update()

    def _rebuild_layer_list(self) -> None:
        self._updating_controls = True
        self.list_layers.clear()
        for idx in range(len(self.canvas.layers) - 1, -1, -1):
            l = self.canvas.layers[idx]
            self.list_layers.addItem(f"{l['kategori']}: {l['nama']}")
        if 0 <= self.canvas.selected_index < len(self.canvas.layers):
            row = len(self.canvas.layers) - 1 - self.canvas.selected_index
            self.list_layers.setCurrentRow(row)
        self._updating_controls = False

    def _on_list_row_changed(self, row: int) -> None:
        if self._updating_controls or row < 0 or row >= len(self.canvas.layers):
            return
        self.canvas.selected_index = len(self.canvas.layers) - 1 - row
        self._sync_layer_controls_enabled()
        self.canvas.update()

    def _on_canvas_layer_selected(self, idx: int) -> None:
        self._updating_controls = True
        if 0 <= idx < len(self.canvas.layers):
            self.list_layers.setCurrentRow(len(self.canvas.layers) - 1 - idx)
        else:
            self.list_layers.clearSelection()
        self._updating_controls = False
        self._sync_layer_controls_enabled()

    def _on_layers_changed(self) -> None:
        self._sync_layer_controls_enabled()

    def _selected_layer(self) -> dict | None:
        idx = self.canvas.selected_index
        if 0 <= idx < len(self.canvas.layers):
            return self.canvas.layers[idx]
        return None

    def _sync_layer_controls_enabled(self) -> None:
        layer = self._selected_layer()
        enabled = layer is not None
        for w in (
            self.btn_layer_up,
            self.btn_layer_down,
            self.btn_layer_del,
            self.btn_warna_lain,
            self.sld_pleat,
            self.sld_split,
            self.sld_opacity,
            self.chk_shadow,
            *self._swatch_buttons,
        ):
            w.setEnabled(enabled)

        if layer is None:
            return
        self._updating_controls = True
        self.sld_pleat.setValue(int(layer.get("pleat_count", 8)))
        self.lbl_val_pleat.setText(str(self.sld_pleat.value()))
        split_pct = int(round(float(layer.get("split_open", 0.0)) * 100))
        self.sld_split.setValue(split_pct)
        self.lbl_val_split.setText(f"{split_pct}%")
        op_pct = int(round(float(layer.get("opacity", 0.96)) * 100))
        self.sld_opacity.setValue(op_pct)
        self.lbl_val_opacity.setText(f"{op_pct}%")
        self.chk_shadow.setChecked(bool(layer.get("has_shadow", True)))
        self._updating_controls = False

    def _apply_layer_color(self, hex_color: str) -> None:
        layer = self._selected_layer()
        if layer is None:
            return
        layer["color_hex"] = hex_color
        self.canvas.invalidate_cache()

    def _pick_custom_color(self) -> None:
        layer = self._selected_layer()
        if layer is None:
            return
        chosen = QColorDialog.getColor(parent=self, title="Pilih Warna Kain / Rel")
        if chosen.isValid():
            self._apply_layer_color(chosen.name())

    def _on_prop_slider_changed(self) -> None:
        if self._updating_controls:
            return
        layer = self._selected_layer()
        if layer is None:
            return
        layer["pleat_count"] = int(self.sld_pleat.value())
        layer["split_open"] = float(self.sld_split.value()) / 100.0
        layer["opacity"] = float(self.sld_opacity.value()) / 100.0
        layer["has_shadow"] = bool(self.chk_shadow.isChecked())
        self.lbl_val_pleat.setText(str(self.sld_pleat.value()))
        self.lbl_val_split.setText(f"{self.sld_split.value()}%")
        self.lbl_val_opacity.setText(f"{self.sld_opacity.value()}%")
        self.canvas.invalidate_cache()

    def _move_layer(self, delta: int) -> None:
        idx = self.canvas.selected_index
        new_idx = idx + delta
        if not (0 <= idx < len(self.canvas.layers) and 0 <= new_idx < len(self.canvas.layers)):
            return
        self.canvas.layers[idx], self.canvas.layers[new_idx] = (
            self.canvas.layers[new_idx],
            self.canvas.layers[idx],
        )
        self.canvas.selected_index = new_idx
        self._rebuild_layer_list()
        self.canvas.update()

    def _delete_selected_layer(self) -> None:
        idx = self.canvas.selected_index
        if not (0 <= idx < len(self.canvas.layers)):
            return
        self.canvas.layers.pop(idx)
        self.canvas.selected_index = min(idx, len(self.canvas.layers) - 1)
        self._rebuild_layer_list()
        self._sync_layer_controls_enabled()
        self.canvas.update()

    def _has_gorden_layer(self) -> bool:
        return any(str(l.get("kategori", "")).strip().capitalize() == "Gorden" for l in self.canvas.layers)

    def toggle_animasi_gorden(self) -> None:
        if self._anim_timer.isActive():
            self.hentikan_animasi_gorden()
        else:
            self.mulai_animasi_gorden(single_cycle=False)

    def mulai_animasi_gorden(self, single_cycle: bool = False) -> bool:
        if self.canvas.room_image is None or not self._has_gorden_layer():
            if not single_cycle:
                QMessageBox.information(
                    self,
                    "Belum Ada Layer Gorden",
                    "Buka foto ruangan dan pasang minimal 1 layer kategori Gorden terlebih dahulu.",
                )
            return False

        self.hentikan_animasi_gorden(restore=True)
        self._switch_preview_mode(False)
        self._anim_snapshot = [
            (idx, float(l.get("split_open", 0.0)), int(l.get("pleat_count", 8)))
            for idx, l in enumerate(self.canvas.layers)
            if str(l.get("kategori", "")).strip().capitalize() == "Gorden"
        ]
        self._anim_step = 0
        self._anim_single_cycle = bool(single_cycle)
        self.canvas.is_animating = True
        self.btn_animasi.setText("Hentikan Animasi")
        self._on_anim_tick()
        self._anim_timer.start()
        return True

    def hentikan_animasi_gorden(self, restore: bool = True) -> None:
        was_active = self._anim_timer.isActive() or self.canvas.is_animating
        self._anim_timer.stop()
        if restore and self._anim_snapshot:
            for idx, orig_split, orig_pleat in self._anim_snapshot:
                if 0 <= idx < len(self.canvas.layers):
                    self.canvas.layers[idx]["split_open"] = orig_split
                    self.canvas.layers[idx]["pleat_count"] = orig_pleat
            self._anim_snapshot = []
        self.canvas.is_animating = False
        self.btn_animasi.setText("Animasi Buka / Tutup")
        if was_active:
            self._sync_layer_controls_enabled()
            self.canvas.update()

    def _on_anim_tick(self) -> None:
        if not self._anim_snapshot:
            self.hentikan_animasi_gorden(restore=False)
            return
        total = max(12, self._anim_cycle_steps)
        if self._anim_single_cycle and self._anim_step > total:
            self.hentikan_animasi_gorden(restore=True)
            return

        phase = (self._anim_step % total) / float(total) * 2.0 * math.pi
        ease = 0.5 - 0.5 * math.cos(phase)
        split_val = round(0.68 * ease, 2)

        for idx, _orig_split, orig_pleat in self._anim_snapshot:
            if 0 <= idx < len(self.canvas.layers):
                self.canvas.layers[idx]["split_open"] = split_val
                self.canvas.layers[idx]["pleat_count"] = max(4, int(round(orig_pleat + ease * 3)))

        self._anim_step += 1
        self.canvas.update()

    def simpan_animasi_gif(self) -> None:
        if self.canvas.room_image is None or not self._has_gorden_layer():
            QMessageBox.information(
                self,
                "Belum Ada Layer Gorden",
                "Buka foto ruangan dan pasang minimal 1 layer kategori Gorden terlebih dahulu.",
            )
            return
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Simpan Animasi Buka-Tutup Gorden (GIF)",
            f"animasi_gorden_{datetime.now().strftime('%Y%m%d_%H%M%S')}.gif",
            "GIF Animation (*.gif)",
        )
        if not file_path:
            return
        if not file_path.lower().endswith(".gif"):
            file_path += ".gif"

        self.hentikan_animasi_gorden(restore=True)
        self.btn_simpan_gif.setEnabled(False)
        self.btn_simpan_gif.setText("Membuat GIF...")

        self._gif_worker = _GifExportWorker(
            room_img=self.canvas.room_image.copy(),
            layers_copy=copy.deepcopy(self.canvas.layers),
            dest_path=file_path,
        )
        self._gif_worker.finished_ok.connect(self._on_gif_saved)
        self._gif_worker.failed.connect(self._on_gif_failed)
        self._gif_worker.start()

    def _on_gif_saved(self, out_path: str) -> None:
        self.btn_simpan_gif.setEnabled(True)
        self.btn_simpan_gif.setText("Simpan GIF")
        QMessageBox.information(self, "GIF Tersimpan", f"Animasi buka-tutup gorden berhasil disimpan:\n{out_path}")
        self.mulai_animasi_gorden(single_cycle=True)

    def _on_gif_failed(self, err_msg: str) -> None:
        self.btn_simpan_gif.setEnabled(True)
        self.btn_simpan_gif.setText("Simpan GIF")
        QMessageBox.warning(self, "Gagal Menyimpan GIF", err_msg)

    def simpan_gambar(self) -> None:
        if self.canvas.room_image is None and self.canvas.ai_image is None:
            QMessageBox.information(self, "Belum Ada Foto", "Buka foto ruangan terlebih dahulu.")
            return
        self.hentikan_animasi_gorden(restore=True)
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Simpan Hasil Simulasi Foto",
            f"simulasi_gorden_{datetime.now().strftime('%Y%m%d_%H%M%S')}.jpg",
            "JPEG Image (*.jpg);;PNG Image (*.png)",
        )
        if not file_path:
            return
        try:
            img = self.canvas.export_composite_pil()
            if file_path.lower().endswith(".png"):
                img.save(file_path, format="PNG")
            else:
                img.save(file_path, format="JPEG", quality=92)
            QMessageBox.information(self, "Tersimpan", f"Gambar simulasi berhasil disimpan:\n{file_path}")
            if self._has_gorden_layer() and not self.canvas.show_ai_result:
                self.mulai_animasi_gorden(single_cycle=True)
        except Exception as e:
            QMessageBox.critical(self, "Gagal Menyimpan", f"Tidak dapat menyimpan gambar:\n{e}")

    def _simulasi_assets_dir(self) -> str:
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        return os.path.join(base_dir, "assets", "simulasi")

    def _gemini_bundle_root(self) -> str:
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        return os.path.join(base_dir, "assets", "gemini_paket")

    def _collect_layer_summaries(self) -> list[dict]:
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
            for l in self.canvas.layers
        ]

    def tautkan_ke_pesanan(self) -> None:
        if self.canvas.room_image is None and self.canvas.ai_image is None:
            QMessageBox.information(self, "Belum Ada Foto", "Buka foto ruangan terlebih dahulu.")
            return
        pesanan_rows = ambil_semua_pesanan("")
        if not pesanan_rows:
            QMessageBox.information(self, "Belum Ada Pesanan", "Buat pesanan terlebih dahulu di menu Pesanan Baru.")
            return
        self.hentikan_animasi_gorden(restore=True)
        dlg = _TautkanPesananDialog(pesanan_rows, parent=self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        id_pesanan, judul = dlg.get_selection()
        try:
            sim_dir = self._simulasi_assets_dir()
            os.makedirs(sim_dir, exist_ok=True)
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            dest = os.path.join(sim_dir, f"sim_{id_pesanan}_{stamp}.jpg")
            img = self.canvas.export_composite_pil()
            img.save(dest, format="JPEG", quality=90)
            mode = "ai" if self.canvas.show_ai_result else "manual"
            simpan_foto_pesanan(id_pesanan, judul, dest, mode=mode)
            QMessageBox.information(
                self,
                "Berhasil Ditautkan",
                f"Gambar simulasi tersimpan dan ditautkan ke pesanan #{id_pesanan}.",
            )
            if self._has_gorden_layer() and not self.canvas.show_ai_result:
                self.mulai_animasi_gorden(single_cycle=True)
        except Exception as e:
            QMessageBox.critical(self, "Gagal Menautkan", f"Tidak dapat menautkan foto ke pesanan:\n{e}")

    def buat_prompt_gemini(self) -> dict | None:
        if self.canvas.room_image is None:
            QMessageBox.information(self, "Belum Ada Foto", "Buka foto ruangan terlebih dahulu.")
            return None
        if not self.canvas.layers:
            QMessageBox.information(
                self,
                "Belum Ada Barang Dipilih",
                "Pasang minimal 1 barang dari katalog ke foto ruangan terlebih dahulu.",
            )
            return None

        self.hentikan_animasi_gorden(restore=True)
        try:
            draft_img = self.canvas.export_composite_pil(force_manual=True)
            bundle = export_gemini_prompt_bundle(
                room_image=self.canvas.room_image.copy(),
                draft_image=draft_img,
                layer_summaries=self._collect_layer_summaries(),
                extra_notes=self.input_catatan_ai.toPlainText(),
                output_root=self._gemini_bundle_root(),
            )
        except Exception as e:
            QMessageBox.critical(self, "Gagal Menyiapkan Paket", f"Tidak dapat membuat paket prompt Gemini:\n{e}")
            return None

        QApplication.clipboard().setText(bundle["prompt"])
        self.lbl_ai_status.setText(
            f"Paket prompt siap ({len(bundle['image_files'])} foto) dan disalin ke clipboard."
        )
        dlg = _GeminiPromptDialog(bundle, parent=self)
        dlg.exec()
        return bundle

    def impor_hasil_ai(self) -> None:
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Pilih Gambar Hasil Render Gemini",
            "",
            "Image Files (*.png *.jpg *.jpeg *.webp)",
        )
        if not file_path:
            return
        try:
            img = Image.open(file_path).convert("RGB")
            img.thumbnail((1920, 1920), Image.Resampling.LANCZOS)
            self.hentikan_animasi_gorden(restore=True)
            self.canvas.set_ai_image(img)
            self.btn_view_ai.setEnabled(True)
            self._switch_preview_mode(True)
            self.lbl_ai_status.setText("Hasil AI berhasil dimuat. Siap disimpan atau ditautkan ke pesanan.")
        except Exception as e:
            QMessageBox.critical(self, "Gagal Memuat Gambar", f"Tidak dapat membuka gambar hasil AI:\n{e}")

    def jalankan_render_ai(self) -> None:
        if self.canvas.room_image is None:
            QMessageBox.information(self, "Belum Ada Foto", "Buka foto ruangan terlebih dahulu.")
            return
        ai_cfg = ambil_ai_settings()
        if not ai_cfg["api_key"]:
            QMessageBox.information(
                self,
                "API Key Belum Diatur",
                "Isi Gemini API Key terlebih dahulu di menu Pengaturan → Integrasi AI (Opsional).",
            )
            return

        draft_img = self.canvas.export_composite_pil(force_manual=True)
        summaries = self._collect_layer_summaries()
        self.btn_render_ai.setEnabled(False)
        self.lbl_ai_status.setText("Merender dengan Gemini AI, mohon tunggu...")

        self._ai_worker = _AIRenderWorker(
            room_img=self.canvas.room_image.copy(),
            draft_img=draft_img,
            layer_summaries=summaries,
            extra_notes=self.input_catatan_ai.toPlainText(),
            api_key=ai_cfg["api_key"],
            model=ai_cfg["model"],
        )
        self._ai_worker.finished_ok.connect(self._on_ai_success)
        self._ai_worker.failed.connect(self._on_ai_failed)
        self._ai_worker.start()

    def _on_ai_success(self, result_img: Image.Image) -> None:
        self.btn_render_ai.setEnabled(True)
        self.lbl_ai_status.setText("Render AI selesai.")
        self.canvas.set_ai_image(result_img)
        self.btn_view_ai.setEnabled(True)
        self._switch_preview_mode(True)

    def _on_ai_failed(self, err_msg: str) -> None:
        self.btn_render_ai.setEnabled(True)
        self.lbl_ai_status.setText("")
        QMessageBox.warning(self, "Render AI Gagal", err_msg)

    def closeEvent(self, event):
        self._anim_timer.stop()
        try:
            theme_manager.theme_changed.disconnect(self._refresh_swatch_styles)
        except TypeError:
            pass
        super().closeEvent(event)
