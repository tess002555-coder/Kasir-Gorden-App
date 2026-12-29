"""
simulasi_foto.py
────────────────
Halaman Simulasi Foto Pemasangan Gorden (Hybrid):
  - Editor offline drag/resize dengan foto barang dari Data Barang & template lipatan 3D
  - Opsional Render AI (Gemini API) jika API Key diisi di halaman Pengaturan
  - Simpan JPG/PNG siap kirim WA & tautkan ke pesanan di Riwayat Transaksi
"""

from datetime import datetime
import os
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import (
    QCheckBox,
    QColorDialog,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSlider,
    QTableWidget,
    QTableWidgetItem,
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
from utils.ai_photo_service import render_with_gemini_ai
from utils.curtain_renderer import render_curtain_layer
from utils.theme import repolish, theme_manager
from views.photo_canvas import PhotoEditorCanvas, _pil_to_qpixmap

NATURAL_SWATCHES = [
    ("Putih Tulang", "#F3F1EA"),
    ("Krem Linen", "#D8CEBE"),
    ("Abu Muda", "#B9BDB8"),
    ("Abu Tua", "#5A5F5C"),
    ("Hijau Sage", "#6C8074"),
    ("Coklat Kayu", "#6E5A4B"),
]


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
        self._updating_controls = False
        self._ai_worker: _AIRenderWorker | None = None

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

        self.lbl_canvas_hint = QLabel("Geser untuk pindah, tarik tepi untuk ubah ukuran.")
        self.lbl_canvas_hint.setProperty("role", "muted")
        self.lbl_canvas_hint.setWordWrap(True)

        view_bar.addWidget(self.seg_view)
        view_bar.addSpacing(8)
        view_bar.addWidget(self.lbl_canvas_hint, 1)
        left_lay.addLayout(view_bar)

        body_row.addWidget(left_card, 1)

        # Kolom Kanan: Panel Kontrol Scrollable
        right_scroll = QScrollArea()
        right_scroll.setWidgetResizable(True)
        right_scroll.setFixedWidth(348)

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

        # 1. Kartu Pasang dari Data Barang (Tabel Gambar + Nama)
        card_add, lay_add = _panel_card("Pasang dari Data Barang")

        row_filter = QHBoxLayout()
        row_filter.setSpacing(6)
        self.combo_kat_sim = QComboBox()
        self.combo_kat_sim.addItems(["Semua", "Gorden", "Vitrase", "Batangan", "Aksesoris"])
        self.combo_kat_sim.setFixedWidth(104)
        self.combo_kat_sim.currentTextChanged.connect(lambda _t: self._isi_tabel_barang())

        self.input_cari_sim = QLineEdit()
        self.input_cari_sim.setPlaceholderText("Cari barang...")
        self.input_cari_sim.textChanged.connect(lambda _t: self._isi_tabel_barang())

        row_filter.addWidget(self.combo_kat_sim)
        row_filter.addWidget(self.input_cari_sim, 1)
        lay_add.addLayout(row_filter)

        self.tabel_barang_sim = QTableWidget()
        self.tabel_barang_sim.setColumnCount(2)
        self.tabel_barang_sim.setHorizontalHeaderLabels(["Gambar", "Nama Barang"])
        self.tabel_barang_sim.setAlternatingRowColors(True)
        self.tabel_barang_sim.setShowGrid(False)
        self.tabel_barang_sim.verticalHeader().setVisible(False)
        self.tabel_barang_sim.verticalHeader().setDefaultSectionSize(52)
        self.tabel_barang_sim.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.tabel_barang_sim.setColumnWidth(0, 62)
        self.tabel_barang_sim.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.tabel_barang_sim.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tabel_barang_sim.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.tabel_barang_sim.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabel_barang_sim.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.tabel_barang_sim.setMinimumHeight(196)
        self.tabel_barang_sim.setMaximumHeight(248)
        self.tabel_barang_sim.cellDoubleClicked.connect(lambda r, _c: self.pasang_barang_dari_baris(r))
        lay_add.addWidget(self.tabel_barang_sim)

        lbl_tbl_hint = QLabel("Klik 2x pada barang untuk langsung memasang ke foto.")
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

        # 4. Kartu Render AI (Opsional)
        card_ai, lay_ai = _panel_card("Render AI (Opsional)")
        lbl_ai_info = QLabel("Gunakan Gemini API Key di Pengaturan untuk hasil fotorealistis.")
        lbl_ai_info.setProperty("role", "muted")
        lbl_ai_info.setWordWrap(True)
        lay_ai.addWidget(lbl_ai_info)

        self.input_catatan_ai = QTextEdit()
        self.input_catatan_ai.setPlaceholderText("Catatan tambahan opsional, misal: pencahayaan pagi hangat...")
        self.input_catatan_ai.setFixedHeight(58)
        lay_ai.addWidget(self.input_catatan_ai)

        self.btn_render_ai = QPushButton("Render AI")
        self.btn_render_ai.setProperty("variant", "secondary")
        self.btn_render_ai.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_render_ai.setMinimumHeight(34)
        self.btn_render_ai.clicked.connect(self.jalankan_render_ai)
        lay_ai.addWidget(self.btn_render_ai)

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
        self._isi_tabel_barang()

    def _get_barang_thumbnail(self, kategori: str, foto_path: str) -> QPixmap:
        """Membuat atau mengambil cache thumbnail 44x44 untuk baris tabel barang."""
        kat_norm = (kategori or "Gorden").strip().capitalize()
        valid_foto = foto_path if (foto_path and os.path.exists(foto_path)) else ""
        key = (kat_norm, valid_foto)
        cached = self._thumb_cache.get(key)
        if cached is not None:
            return cached

        if valid_foto:
            pm = QPixmap(valid_foto)
            if not pm.isNull():
                scaled = pm.scaled(
                    44,
                    44,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
                self._thumb_cache[key] = scaled
                return scaled

        # Fallback thumbnail prosedural agar setiap baris tetap punya pratinjau visual
        color_map = {
            "Gorden": "#6C8074",
            "Vitrase": "#E8E5DC",
            "Batangan": "#5A5F5C",
            "Aksesoris": "#6E5A4B",
        }
        if kat_norm == "Batangan":
            pil_img = render_curtain_layer(44, 22, "Batangan", "", color_map["Batangan"], 4, 0.0, 1.0, False)
        elif kat_norm == "Vitrase":
            pil_img = render_curtain_layer(44, 44, "Vitrase", "", color_map["Vitrase"], 6, 0.0, 0.85, False)
        elif kat_norm == "Aksesoris":
            pil_img = render_curtain_layer(44, 30, "Aksesoris", "", color_map["Aksesoris"], 6, 0.0, 1.0, False)
        else:
            pil_img = render_curtain_layer(44, 44, "Gorden", "", color_map["Gorden"], 6, 0.25, 1.0, False)

        scaled = _pil_to_qpixmap(pil_img)
        self._thumb_cache[key] = scaled
        return scaled

    def _isi_tabel_barang(self) -> None:
        self.tabel_barang_sim.setRowCount(0)
        kat_filter = (self.combo_kat_sim.currentText() or "Semua").strip().lower()
        search = (self.input_cari_sim.text() or "").strip().lower()

        row_idx = 0
        for bid, nama, kat, harga, foto_path in self._barang_cache:
            kat_str = str(kat or "").strip()
            nama_str = str(nama or "").strip()
            if kat_filter != "semua" and kat_str.lower() != kat_filter:
                continue
            if search and search not in nama_str.lower():
                continue

            self.tabel_barang_sim.insertRow(row_idx)
            item_img = QTableWidgetItem()
            item_img.setFlags(Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled)
            self.tabel_barang_sim.setItem(row_idx, 0, item_img)

            lbl_thumb = QLabel()
            lbl_thumb.setAlignment(Qt.AlignmentFlag.AlignCenter)
            lbl_thumb.setPixmap(self._get_barang_thumbnail(kat_str, foto_path or ""))
            lbl_thumb.setStyleSheet("background: transparent; padding: 3px;")
            self.tabel_barang_sim.setCellWidget(row_idx, 0, lbl_thumb)

            try:
                harga_fmt = f"Rp {int(harga):,}".replace(",", ".")
            except (ValueError, TypeError):
                harga_fmt = f"Rp {harga}"

            item_nama = QTableWidgetItem(nama_str)
            item_nama.setFlags(Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled)
            item_nama.setData(
                Qt.ItemDataRole.UserRole,
                {
                    "id": bid,
                    "nama": nama_str,
                    "kategori": kat_str,
                    "harga": harga,
                    "foto_path": foto_path or "",
                },
            )
            item_nama.setToolTip(f"{nama_str}\nKategori: {kat_str} · Harga: {harga_fmt}")
            self.tabel_barang_sim.setItem(row_idx, 1, item_nama)
            row_idx += 1

        if row_idx > 0:
            self.tabel_barang_sim.selectRow(0)

    def pasang_barang_dari_baris(self, row: int) -> None:
        if row < 0 or row >= self.tabel_barang_sim.rowCount():
            return
        self.tabel_barang_sim.selectRow(row)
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
        row = self.tabel_barang_sim.currentRow()
        if row < 0 and self.tabel_barang_sim.rowCount() > 0:
            row = 0
            self.tabel_barang_sim.selectRow(0)
        if row < 0:
            QMessageBox.information(self, "Pilih Barang", "Belum ada barang pada daftar ini.")
            return
        item_nama = self.tabel_barang_sim.item(row, 1)
        item_data = item_nama.data(Qt.ItemDataRole.UserRole) if item_nama else None
        if not item_data:
            QMessageBox.information(self, "Pilih Barang", "Pilih barang yang valid dari tabel.")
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
        # Urutan list dari atas (depan) ke bawah (belakang)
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

    def simpan_gambar(self) -> None:
        if self.canvas.room_image is None:
            QMessageBox.information(self, "Belum Ada Foto", "Buka foto ruangan terlebih dahulu.")
            return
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
        except Exception as e:
            QMessageBox.critical(self, "Gagal Menyimpan", f"Tidak dapat menyimpan gambar:\n{e}")

    def _simulasi_assets_dir(self) -> str:
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        return os.path.join(base_dir, "assets", "simulasi")

    def tautkan_ke_pesanan(self) -> None:
        if self.canvas.room_image is None:
            QMessageBox.information(self, "Belum Ada Foto", "Buka foto ruangan terlebih dahulu.")
            return
        pesanan_rows = ambil_semua_pesanan("")
        if not pesanan_rows:
            QMessageBox.information(self, "Belum Ada Pesanan", "Buat pesanan terlebih dahulu di menu Pesanan Baru.")
            return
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
        except Exception as e:
            QMessageBox.critical(self, "Gagal Menautkan", f"Tidak dapat menautkan foto ke pesanan:\n{e}")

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
        summaries = [
            {
                "nama": l.get("nama", ""),
                "kategori": l.get("kategori", ""),
                "color_hex": l.get("color_hex", ""),
                "split_open": l.get("split_open", 0.0),
                "foto_path": l.get("foto_path", ""),
            }
            for l in self.canvas.layers
        ]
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
        try:
            theme_manager.theme_changed.disconnect(self._refresh_swatch_styles)
        except TypeError:
            pass
        super().closeEvent(event)
