from datetime import datetime
from PyQt6.QtCore import Qt, QRegularExpression, pyqtSignal
from PyQt6.QtGui import QRegularExpressionValidator
from PyQt6.QtWidgets import (
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)
from database.db import get_connection
from utils.theme import repolish


def _to_float(val) -> float:
    """Konversi aman string angka (mendukung koma/titik desimal) ke float."""
    if val is None:
        return 0.0
    text = str(val).strip().replace(",", ".")
    if not text:
        return 0.0
    try:
        return float(text)
    except ValueError:
        return 0.0


def _field_group(label_text: str, widget: QWidget) -> QVBoxLayout:
    col = QVBoxLayout()
    col.setSpacing(5)
    lbl = QLabel(label_text)
    lbl.setProperty("role", "fieldLabel")
    col.addWidget(lbl)
    col.addWidget(widget)
    return col


class DashboardInput(QWidget):
    """Halaman input pesanan baru multi-ruangan dengan footer total tetap."""

    transaksi_disimpan = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.list_ruangan_input = []
        self.index_ruangan_aktif = 0

        self.master_barang = {}
        self.harga_barang_map = {}
        self.ambil_master_barang_db()

        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # --- Area Konten Scrollable ---
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)

        content_widget = QWidget()
        main_layout = QVBoxLayout(content_widget)
        main_layout.setContentsMargins(28, 20, 28, 18)
        main_layout.setSpacing(12)

        # Header halaman
        header_box = QVBoxLayout()
        header_box.setSpacing(3)
        title = QLabel("Pesanan Baru")
        title.setProperty("role", "pageTitle")
        subtitle = QLabel("Masukkan data pelanggan dan spesifikasi jendela tiap ruangan.")
        subtitle.setProperty("role", "pageSubtitle")
        header_box.addWidget(title)
        header_box.addWidget(subtitle)
        main_layout.addLayout(header_box)

        # --- 1. Kartu Data Pelanggan ---
        card_pelanggan = QFrame()
        card_pelanggan.setProperty("card", "true")
        lay_pel_outer = QVBoxLayout(card_pelanggan)
        lay_pel_outer.setContentsMargins(16, 12, 16, 14)
        lay_pel_outer.setSpacing(10)

        lbl_pel_title = QLabel("Data Pelanggan")
        lbl_pel_title.setProperty("role", "sectionTitle")
        lay_pel_outer.addWidget(lbl_pel_title)

        line_pel = QFrame()
        line_pel.setObjectName("hairline")
        lay_pel_outer.addWidget(line_pel)

        row_pel = QHBoxLayout()
        row_pel.setSpacing(14)

        self.input_nama = QLineEdit()
        self.input_nama.setPlaceholderText("Nama lengkap pembeli")
        self.input_nama.setMinimumHeight(36)

        self.input_hp = QLineEdit()
        self.input_hp.setPlaceholderText("08xxxxxxxxxx")
        self.input_hp.setMinimumHeight(36)

        self.input_alamat = QLineEdit()
        self.input_alamat.setPlaceholderText("Alamat lokasi pemasangan")
        self.input_alamat.setMinimumHeight(36)

        row_pel.addLayout(_field_group("Nama Pembeli", self.input_nama), 2)
        row_pel.addLayout(_field_group("No. HP / WA", self.input_hp), 2)
        row_pel.addLayout(_field_group("Alamat Pengiriman", self.input_alamat), 3)
        lay_pel_outer.addLayout(row_pel)

        main_layout.addWidget(card_pelanggan)

        # --- 2. Area Multi-Ruangan ---
        layout_konten_order = QHBoxLayout()
        layout_konten_order.setSpacing(16)

        # Panel Kiri: Daftar Ruangan
        card_rooms = QFrame()
        card_rooms.setProperty("card", "true")
        card_rooms.setFixedWidth(212)
        lay_rooms = QVBoxLayout(card_rooms)
        lay_rooms.setContentsMargins(14, 14, 14, 14)
        lay_rooms.setSpacing(10)

        row_rooms_hdr = QHBoxLayout()
        lbl_rooms_title = QLabel("Ruangan")
        lbl_rooms_title.setProperty("role", "sectionTitle")
        self.btn_tambah_ruang = QPushButton("+ Tambah")
        self.btn_tambah_ruang.setProperty("variant", "secondary")
        self.btn_tambah_ruang.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_tambah_ruang.clicked.connect(self.tambah_ruangan_baru)
        row_rooms_hdr.addWidget(lbl_rooms_title)
        row_rooms_hdr.addStretch()
        row_rooms_hdr.addWidget(self.btn_tambah_ruang)
        lay_rooms.addLayout(row_rooms_hdr)

        line_rooms = QFrame()
        line_rooms.setObjectName("hairline")
        lay_rooms.addWidget(line_rooms)

        self.scroll_nav = QScrollArea()
        self.scroll_nav.setWidgetResizable(True)
        self.widget_list_ruang = QWidget()
        self.layout_list_tombol_ruang = QVBoxLayout(self.widget_list_ruang)
        self.layout_list_tombol_ruang.setContentsMargins(0, 0, 0, 0)
        self.layout_list_tombol_ruang.setSpacing(4)
        self.layout_list_tombol_ruang.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.scroll_nav.setWidget(self.widget_list_ruang)
        lay_rooms.addWidget(self.scroll_nav, 1)

        layout_konten_order.addWidget(card_rooms)

        # Panel Kanan: Spesifikasi Ruangan Aktif
        self.grup_detail_ruang = QFrame()
        self.grup_detail_ruang.setProperty("card", "true")
        self.layout_detail_ruang = QVBoxLayout(self.grup_detail_ruang)
        self.layout_detail_ruang.setContentsMargins(16, 12, 16, 14)
        self.layout_detail_ruang.setSpacing(10)

        row_room_top = QHBoxLayout()
        row_room_top.setSpacing(12)

        self.input_nama_ruang_detail = QLineEdit()
        self.input_nama_ruang_detail.setPlaceholderText("Contoh: Kamar Utama, Ruang Tamu")
        self.input_nama_ruang_detail.setMinimumHeight(36)
        self.input_nama_ruang_detail.textChanged.connect(self.sinkronisasi_nama_ruangan)

        self.btn_hapus_ruang = QPushButton("Hapus Ruangan")
        self.btn_hapus_ruang.setProperty("variant", "dangerSoft")
        self.btn_hapus_ruang.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_hapus_ruang.setMinimumHeight(36)
        self.btn_hapus_ruang.clicked.connect(self.hapus_ruangan_aktif)

        row_room_top.addLayout(_field_group("Nama Ruangan / Jendela", self.input_nama_ruang_detail), 1)
        col_btn_del = QVBoxLayout()
        col_btn_del.addStretch()
        col_btn_del.addWidget(self.btn_hapus_ruang)
        row_room_top.addLayout(col_btn_del)
        self.layout_detail_ruang.addLayout(row_room_top)

        line_detail = QFrame()
        line_detail.setObjectName("hairline")
        self.layout_detail_ruang.addWidget(line_detail)

        num_validator = QRegularExpressionValidator(QRegularExpression(r"^[0-9]*[.,]?[0-9]{0,2}$"))

        # Dua sub-kartu berdampingan: Gorden & Vitrase
        row_kain = QHBoxLayout()
        row_kain.setSpacing(14)

        # Sub-kartu Gorden
        box_gorden = QFrame()
        box_gorden.setProperty("subcard", "true")
        lay_g = QVBoxLayout(box_gorden)
        lay_g.setContentsMargins(14, 14, 14, 14)
        lay_g.setSpacing(10)

        lbl_g_title = QLabel("Gorden")
        lbl_g_title.setProperty("role", "sectionTitle")
        lay_g.addWidget(lbl_g_title)

        lay_g_dim = QHBoxLayout()
        lay_g_dim.setSpacing(10)
        self.inp_g_l = QLineEdit()
        self.inp_g_l.setPlaceholderText("0,0")
        self.inp_g_l.setValidator(num_validator)
        self.inp_g_t = QLineEdit()
        self.inp_g_t.setPlaceholderText("0,0")
        self.inp_g_t.setValidator(num_validator)
        lay_g_dim.addLayout(_field_group("Lebar (m)", self.inp_g_l))
        lay_g_dim.addLayout(_field_group("Tinggi (m)", self.inp_g_t))
        lay_g.addLayout(lay_g_dim)

        self.cmb_g_tipe = QComboBox()
        self.buat_combo_bisa_dicari(self.cmb_g_tipe)
        lay_g.addLayout(_field_group("Kain Gorden", self.cmb_g_tipe))

        self.cmb_a_batang = QComboBox()
        self.buat_combo_bisa_dicari(self.cmb_a_batang)
        lay_g.addLayout(_field_group("Batangan / Rel Gorden", self.cmb_a_batang))
        row_kain.addWidget(box_gorden, 1)

        # Sub-kartu Vitrase
        box_vitrase = QFrame()
        box_vitrase.setProperty("subcard", "true")
        lay_v = QVBoxLayout(box_vitrase)
        lay_v.setContentsMargins(14, 14, 14, 14)
        lay_v.setSpacing(10)

        lbl_v_title = QLabel("Vitrase")
        lbl_v_title.setProperty("role", "sectionTitle")
        lay_v.addWidget(lbl_v_title)

        lay_v_dim = QHBoxLayout()
        lay_v_dim.setSpacing(10)
        self.inp_v_l = QLineEdit()
        self.inp_v_l.setPlaceholderText("0,0")
        self.inp_v_l.setValidator(num_validator)
        self.inp_v_t = QLineEdit()
        self.inp_v_t.setPlaceholderText("0,0")
        self.inp_v_t.setValidator(num_validator)
        lay_v_dim.addLayout(_field_group("Lebar (m)", self.inp_v_l))
        lay_v_dim.addLayout(_field_group("Tinggi (m)", self.inp_v_t))
        lay_v.addLayout(lay_v_dim)

        self.cmb_v_tipe = QComboBox()
        self.buat_combo_bisa_dicari(self.cmb_v_tipe)
        lay_v.addLayout(_field_group("Kain Vitrase", self.cmb_v_tipe))

        self.cmb_a_batang_vitrase = QComboBox()
        self.buat_combo_bisa_dicari(self.cmb_a_batang_vitrase)
        lay_v.addLayout(_field_group("Batangan / Rel Vitrase", self.cmb_a_batang_vitrase))
        row_kain.addWidget(box_vitrase, 1)

        self.layout_detail_ruang.addLayout(row_kain)

        # Sub-kartu Aksesoris (grid 2x2)
        box_aksesoris = QFrame()
        box_aksesoris.setProperty("subcard", "true")
        lay_a = QVBoxLayout(box_aksesoris)
        lay_a.setContentsMargins(14, 10, 14, 12)
        lay_a.setSpacing(8)

        lbl_a_title = QLabel("Aksesoris & Kelengkapan")
        lbl_a_title.setProperty("role", "sectionTitle")
        lbl_a_sub = QLabel("Volume dihitung otomatis dari ukuran lebar gorden.")
        lbl_a_sub.setProperty("role", "muted")
        row_a_hdr = QHBoxLayout()
        row_a_hdr.addWidget(lbl_a_title)
        row_a_hdr.addSpacing(8)
        row_a_hdr.addWidget(lbl_a_sub)
        row_a_hdr.addStretch()
        lay_a.addLayout(row_a_hdr)

        grid_a = QGridLayout()
        grid_a.setHorizontalSpacing(14)
        grid_a.setVerticalSpacing(10)

        self.cmb_a_renda = QComboBox()
        self.buat_combo_bisa_dicari(self.cmb_a_renda)
        self.cmb_a_ring = QComboBox()
        self.buat_combo_bisa_dicari(self.cmb_a_ring)
        self.cmb_a_tali = QComboBox()
        self.buat_combo_bisa_dicari(self.cmb_a_tali)
        self.cmb_a_hook = QComboBox()
        self.buat_combo_bisa_dicari(self.cmb_a_hook)

        grid_a.addLayout(_field_group("Renda / Poni", self.cmb_a_renda), 0, 0)
        grid_a.addLayout(_field_group("Ring (8 pcs/m)", self.cmb_a_ring), 0, 1)
        grid_a.addLayout(_field_group("Tali Gorden", self.cmb_a_tali), 1, 0)
        grid_a.addLayout(_field_group("Hook / Kaitan", self.cmb_a_hook), 1, 1)
        grid_a.setColumnStretch(0, 1)
        grid_a.setColumnStretch(1, 1)
        lay_a.addLayout(grid_a)

        self.layout_detail_ruang.addWidget(box_aksesoris)
        layout_konten_order.addWidget(self.grup_detail_ruang, 1)
        main_layout.addLayout(layout_konten_order)
        main_layout.addStretch()

        scroll.setWidget(content_widget)
        root_layout.addWidget(scroll, 1)

        # --- Footer Bar Tetap ---
        footer = QFrame()
        footer.setObjectName("orderFooter")
        footer_layout = QHBoxLayout(footer)
        footer_layout.setContentsMargins(28, 14, 28, 14)
        footer_layout.setSpacing(16)

        total_col = QVBoxLayout()
        total_col.setSpacing(1)
        lbl_info_teks = QLabel("Total Estimasi")
        lbl_info_teks.setProperty("role", "fieldLabel")
        self.lbl_total_keseluruhan_rp = QLabel("Rp 0")
        self.lbl_total_keseluruhan_rp.setProperty("role", "money")
        total_col.addWidget(lbl_info_teks)
        total_col.addWidget(self.lbl_total_keseluruhan_rp)

        self.btn_simpan_transaksi = QPushButton("Simpan Transaksi")
        self.btn_simpan_transaksi.setProperty("variant", "primary")
        self.btn_simpan_transaksi.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_simpan_transaksi.setMinimumHeight(42)
        self.btn_simpan_transaksi.setMinimumWidth(190)
        self.btn_simpan_transaksi.clicked.connect(self.simpan_seluruh_transaksi)

        footer_layout.addLayout(total_col)
        footer_layout.addStretch()
        footer_layout.addWidget(self.btn_simpan_transaksi)
        root_layout.addWidget(footer)

        self.hubungkan_sinyal_input_memori()
        self.tambah_ruangan_baru()

    def buat_combo_bisa_dicari(self, combo: QComboBox):
        combo.setEditable(False)
        combo.setPlaceholderText("-- Pilih Barang --")
        combo.setCurrentIndex(-1)

    def muat_pilihan_barang(self):
        self.ambil_master_barang_db()
        self.pindah_halaman_ruangan(self.index_ruangan_aktif)

    def ambil_master_barang_db(self):
        temp_master = {
            "Gorden": ["-- Pilih Barang --"],
            "Vitrase": ["-- Pilih Barang --"],
            "Batangan": ["-- Pilih Barang --"],
            "Aksesoris": ["-- Pilih Barang --"],
        }
        temp_harga = {"-- Pilih Barang --": 0, "": 0}

        conn = None
        try:
            conn = get_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT nama_barang, kategori, harga FROM barang ORDER BY nama_barang")
            for nama, kategori, harga in cursor.fetchall():
                kat_clean = str(kategori).strip().capitalize()
                if kat_clean not in temp_master:
                    kat_clean = "Aksesoris"
                if nama not in temp_master[kat_clean]:
                    temp_master[kat_clean].append(nama)
                try:
                    temp_harga[nama] = int(harga)
                except (ValueError, TypeError):
                    temp_harga[nama] = 0
        except Exception as e:
            print(f"Error DB Dashboard: {str(e)}")
        finally:
            if conn:
                conn.close()

        self.master_barang = temp_master
        self.harga_barang_map = temp_harga

    def isi_dropdown_barang(self):
        self.putus_atau_sambung_sinyal_input(buka=False)

        self.cmb_g_tipe.clear(); self.cmb_g_tipe.addItems(self.master_barang["Gorden"])
        self.cmb_v_tipe.clear(); self.cmb_v_tipe.addItems(self.master_barang["Vitrase"])

        self.cmb_a_batang.clear(); self.cmb_a_batang.addItems(self.master_barang["Batangan"])
        self.cmb_a_batang_vitrase.clear(); self.cmb_a_batang_vitrase.addItems(self.master_barang["Batangan"])
        self.cmb_a_renda.clear(); self.cmb_a_renda.addItems(self.master_barang["Aksesoris"])
        self.cmb_a_ring.clear(); self.cmb_a_ring.addItems(self.master_barang["Aksesoris"])
        self.cmb_a_tali.clear(); self.cmb_a_tali.addItems(self.master_barang["Aksesoris"])
        self.cmb_a_hook.clear(); self.cmb_a_hook.addItems(self.master_barang["Aksesoris"])

        self.putus_atau_sambung_sinyal_input(buka=True)

    def tambah_ruangan_baru(self):
        id_baru = len(self.list_ruangan_input)
        self.list_ruangan_input.append({
            "nama_ruang": f"Ruangan {id_baru + 1}",
            "g_l": "", "g_t": "", "g_tipe": "-- Pilih Barang --",
            "v_l": "", "v_t": "", "v_tipe": "-- Pilih Barang --",
            "a_batang": "-- Pilih Barang --", "a_batang_v": "-- Pilih Barang --",
            "a_renda": "-- Pilih Barang --", "a_ring": "-- Pilih Barang --",
            "a_tali": "-- Pilih Barang --", "a_hook": "-- Pilih Barang --",
        })
        self.render_ulang_navigasi_kiri()
        self.pindah_halaman_ruangan(id_baru)

    def hapus_ruangan_aktif(self):
        if len(self.list_ruangan_input) <= 1:
            return
        self.list_ruangan_input.pop(self.index_ruangan_aktif)
        self.index_ruangan_aktif = max(0, self.index_ruangan_aktif - 1)
        self.render_ulang_navigasi_kiri()
        self.pindah_halaman_ruangan(self.index_ruangan_aktif)

    def render_ulang_navigasi_kiri(self):
        while self.layout_list_tombol_ruang.count():
            item = self.layout_list_tombol_ruang.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        for idx, data in enumerate(self.list_ruangan_input):
            btn = QPushButton(data["nama_ruang"])
            btn.setProperty("roomItem", "true")
            btn.setProperty("active", "true" if idx == self.index_ruangan_aktif else "false")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _checked, target=idx: self.pindah_halaman_ruangan(target))
            self.layout_list_tombol_ruang.addWidget(btn)
            repolish(btn)

    def pindah_halaman_ruangan(self, index_tujuan):
        if index_tujuan >= len(self.list_ruangan_input):
            return
        self.index_ruangan_aktif = index_tujuan
        self.render_ulang_navigasi_kiri()
        data = self.list_ruangan_input[index_tujuan]

        self.putus_atau_sambung_sinyal_input(buka=False)
        self.isi_dropdown_barang()
        self.input_nama_ruang_detail.setText(data["nama_ruang"])
        self.inp_g_l.setText(data["g_l"])
        self.inp_g_t.setText(data["g_t"])
        self.cmb_g_tipe.setCurrentText(data["g_tipe"])
        self.inp_v_l.setText(data["v_l"])
        self.inp_v_t.setText(data["v_t"])
        self.cmb_v_tipe.setCurrentText(data["v_tipe"])

        self.cmb_a_batang.setCurrentText(data["a_batang"])
        self.cmb_a_batang_vitrase.setCurrentText(data.get("a_batang_v", "-- Pilih Barang --"))
        self.cmb_a_renda.setCurrentText(data["a_renda"])
        self.cmb_a_ring.setCurrentText(data["a_ring"])
        self.cmb_a_tali.setCurrentText(data.get("a_tali", "-- Pilih Barang --"))
        self.cmb_a_hook.setCurrentText(data.get("a_hook", "-- Pilih Barang --"))

        self.putus_atau_sambung_sinyal_input(buka=True)
        self.hitung_total_harga_realtime()

    def sinkronisasi_nama_ruangan(self):
        if not self.list_ruangan_input or self.index_ruangan_aktif >= len(self.list_ruangan_input):
            return
        teks = self.input_nama_ruang_detail.text().strip() or f"Ruangan {self.index_ruangan_aktif + 1}"
        self.list_ruangan_input[self.index_ruangan_aktif]["nama_ruang"] = teks
        layout_item = self.layout_list_tombol_ruang.itemAt(self.index_ruangan_aktif)
        if layout_item and layout_item.widget():
            layout_item.widget().setText(teks)

    def simpan_form_ke_memori(self):
        if not self.list_ruangan_input or self.index_ruangan_aktif >= len(self.list_ruangan_input):
            return
        idx = self.index_ruangan_aktif
        self.list_ruangan_input[idx]["g_l"] = self.inp_g_l.text().strip()
        self.list_ruangan_input[idx]["g_t"] = self.inp_g_t.text().strip()
        self.list_ruangan_input[idx]["g_tipe"] = self.cmb_g_tipe.currentText()
        self.list_ruangan_input[idx]["v_l"] = self.inp_v_l.text().strip()
        self.list_ruangan_input[idx]["v_t"] = self.inp_v_t.text().strip()
        self.list_ruangan_input[idx]["v_tipe"] = self.cmb_v_tipe.currentText()

        self.list_ruangan_input[idx]["a_batang"] = self.cmb_a_batang.currentText()
        self.list_ruangan_input[idx]["a_batang_v"] = self.cmb_a_batang_vitrase.currentText()
        self.list_ruangan_input[idx]["a_renda"] = self.cmb_a_renda.currentText()
        self.list_ruangan_input[idx]["a_ring"] = self.cmb_a_ring.currentText()
        self.list_ruangan_input[idx]["a_tali"] = self.cmb_a_tali.currentText()
        self.list_ruangan_input[idx]["a_hook"] = self.cmb_a_hook.currentText()
        self.hitung_total_harga_realtime()

    def hitung_total_harga_realtime(self):
        total_keseluruhan = 0
        for r in self.list_ruangan_input:
            lebar_gorden = _to_float(r.get("g_l"))
            tinggi_gorden = _to_float(r.get("g_t"))
            lebar_vitrase = _to_float(r.get("v_l"))
            tinggi_vitrase = _to_float(r.get("v_t"))

            if r["g_tipe"] and r["g_tipe"] != "-- Pilih Barang --":
                total_keseluruhan += int(lebar_gorden * tinggi_gorden * self.harga_barang_map.get(r["g_tipe"], 0))

            if r["v_tipe"] and r["v_tipe"] != "-- Pilih Barang --" and lebar_vitrase > 0 and tinggi_vitrase > 0:
                total_keseluruhan += int(lebar_vitrase * tinggi_vitrase * self.harga_barang_map.get(r["v_tipe"], 0))

            if r["a_batang"] and r["a_batang"] != "-- Pilih Barang --" and lebar_gorden > 0:
                total_keseluruhan += int((lebar_gorden + 0.2) * self.harga_barang_map.get(r["a_batang"], 0))

            a_batang_v = r.get("a_batang_v", "-- Pilih Barang --")
            if a_batang_v and a_batang_v != "-- Pilih Barang --" and lebar_vitrase > 0:
                total_keseluruhan += int((lebar_vitrase + 0.2) * self.harga_barang_map.get(a_batang_v, 0))

            if r["a_renda"] and r["a_renda"] != "-- Pilih Barang --":
                total_keseluruhan += int(lebar_gorden * self.harga_barang_map.get(r["a_renda"], 0))

            if r["a_ring"] and r["a_ring"] != "-- Pilih Barang --":
                total_keseluruhan += int(lebar_gorden * 8 * self.harga_barang_map.get(r["a_ring"], 0))

            a_tali = r.get("a_tali", "-- Pilih Barang --")
            if a_tali and a_tali != "-- Pilih Barang --":
                total_keseluruhan += int(2 * self.harga_barang_map.get(a_tali, 0))

            a_hook = r.get("a_hook", "-- Pilih Barang --")
            if a_hook and a_hook != "-- Pilih Barang --":
                total_keseluruhan += int(2 * self.harga_barang_map.get(a_hook, 0))

        self.lbl_total_keseluruhan_rp.setText(f"Rp {total_keseluruhan:,}".replace(",", "."))
        return total_keseluruhan

    def hubungkan_sinyal_input_memori(self):
        self.inp_g_l.textChanged.connect(self.simpan_form_ke_memori)
        self.inp_g_t.textChanged.connect(self.simpan_form_ke_memori)
        self.cmb_g_tipe.currentTextChanged.connect(self.simpan_form_ke_memori)
        self.inp_v_l.textChanged.connect(self.simpan_form_ke_memori)
        self.inp_v_t.textChanged.connect(self.simpan_form_ke_memori)
        self.cmb_v_tipe.currentTextChanged.connect(self.simpan_form_ke_memori)

        self.cmb_a_batang.currentTextChanged.connect(self.simpan_form_ke_memori)
        self.cmb_a_batang_vitrase.currentTextChanged.connect(self.simpan_form_ke_memori)
        self.cmb_a_renda.currentTextChanged.connect(self.simpan_form_ke_memori)
        self.cmb_a_ring.currentTextChanged.connect(self.simpan_form_ke_memori)
        self.cmb_a_tali.currentTextChanged.connect(self.simpan_form_ke_memori)
        self.cmb_a_hook.currentTextChanged.connect(self.simpan_form_ke_memori)

    def putus_atau_sambung_sinyal_input(self, buka=True):
        if buka:
            self.hubungkan_sinyal_input_memori()
        else:
            try:
                self.inp_g_l.textChanged.disconnect(self.simpan_form_ke_memori)
                self.inp_g_t.textChanged.disconnect(self.simpan_form_ke_memori)
                self.cmb_g_tipe.currentTextChanged.disconnect(self.simpan_form_ke_memori)
                self.inp_v_l.textChanged.disconnect(self.simpan_form_ke_memori)
                self.inp_v_t.textChanged.disconnect(self.simpan_form_ke_memori)
                self.cmb_v_tipe.currentTextChanged.disconnect(self.simpan_form_ke_memori)

                self.cmb_a_batang.currentTextChanged.disconnect(self.simpan_form_ke_memori)
                self.cmb_a_batang_vitrase.currentTextChanged.disconnect(self.simpan_form_ke_memori)
                self.cmb_a_renda.currentTextChanged.disconnect(self.simpan_form_ke_memori)
                self.cmb_a_ring.currentTextChanged.disconnect(self.simpan_form_ke_memori)
                self.cmb_a_tali.currentTextChanged.disconnect(self.simpan_form_ke_memori)
                self.cmb_a_hook.currentTextChanged.disconnect(self.simpan_form_ke_memori)
            except TypeError:
                pass

    def simpan_seluruh_transaksi(self):
        nama_pembeli = self.input_nama.text().strip()
        if not nama_pembeli:
            QMessageBox.warning(self, "Data Kurang", "Nama pembeli wajib diisi.")
            return

        self.ambil_master_barang_db()
        total_bayar = self.hitung_total_harga_realtime()

        if total_bayar <= 0:
            konfirmasi = QMessageBox.question(
                self,
                "Konfirmasi Total Rp 0",
                "Total harga masih Rp 0. Yakin ingin tetap menyimpan pesanan ini?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if konfirmasi != QMessageBox.StandardButton.Yes:
                return

        conn = None
        try:
            conn = get_connection()
            cursor = conn.cursor()

            waktu_lokal = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            cursor.execute(
                """
                INSERT INTO pesanan (nama_pembeli, no_hp, alamat, total_bayar, tanggal)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    nama_pembeli,
                    self.input_hp.text().strip(),
                    self.input_alamat.text().strip(),
                    total_bayar,
                    waktu_lokal,
                ),
            )
            id_pesanan_baru = cursor.lastrowid

            for r in self.list_ruangan_input:
                g_l = _to_float(r.get("g_l"))
                g_t = _to_float(r.get("g_t"))
                v_l = _to_float(r.get("v_l"))
                v_t = _to_float(r.get("v_t"))

                nama_ruang = r.get("nama_ruang", "Ruangan")
                g_tipe = r.get("g_tipe", "-- Pilih Barang --")
                v_tipe = r.get("v_tipe", "-- Pilih Barang --")
                a_batang = r.get("a_batang", "-- Pilih Barang --")
                a_renda = r.get("a_renda", "-- Pilih Barang --")
                a_ring = r.get("a_ring", "-- Pilih Barang --")

                str_batang = f"Gorden: {a_batang} | Vitrase: {r.get('a_batang_v', '-- Pilih Barang --')}"
                str_tali_hook = f"Tali: {r.get('a_tali', '-- Pilih Barang --')} | Hook: {r.get('a_hook', '-- Pilih Barang --')}"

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
                        id_pesanan_baru,
                        nama_ruang,
                        g_l,
                        g_t,
                        g_tipe,
                        v_l,
                        v_t,
                        v_tipe,
                        str_batang,
                        a_renda,
                        a_ring,
                        str_tali_hook,
                    ),
                )

            conn.commit()

            QMessageBox.information(
                self,
                "Pesanan Tersimpan",
                f"Pesanan untuk {nama_pembeli} berhasil disimpan.",
            )

            self.input_nama.clear()
            self.input_hp.clear()
            self.input_alamat.clear()
            self.list_ruangan_input = []
            self.index_ruangan_aktif = 0
            self.tambah_ruangan_baru()

            self.transaksi_disimpan.emit()

        except Exception as e:
            if conn:
                conn.rollback()
            QMessageBox.critical(
                self,
                "Error Database",
                f"Gagal menyimpan transaksi ke database:\n{str(e)}",
            )
        finally:
            if conn:
                conn.close()
