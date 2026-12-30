from datetime import datetime
import os
from PyQt6.QtCore import QPoint, Qt
from PyQt6.QtGui import QAction, QPixmap
from PyQt6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMenu,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)
import pandas as pd
from PIL import Image
from database.db import get_connection, resolve_asset_path


class DataBarang(QWidget):
    """Halaman manajemen master barang dengan upload foto, pencarian, dan filter kategori."""

    def __init__(self):
        super().__init__()
        self.id_barang_diedit = None
        self.foto_path_temp = None
        self.foto_path_existing = ""

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(16)

        # --- Header ---
        header_row = QHBoxLayout()
        header_text = QVBoxLayout()
        header_text.setSpacing(3)
        title = QLabel("Data Barang")
        title.setProperty("role", "pageTitle")
        subtitle = QLabel("Kelola master harga dan foto kain, vitrase, batangan, serta aksesoris.")
        subtitle.setProperty("role", "pageSubtitle")
        header_text.addWidget(title)
        header_text.addWidget(subtitle)

        self.btn_import = QPushButton("Import Excel (.xlsx)")
        self.btn_import.setProperty("variant", "secondary")
        self.btn_import.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_import.setMinimumHeight(36)
        self.btn_import.clicked.connect(self.import_excel)

        header_row.addLayout(header_text)
        header_row.addStretch()
        header_row.addWidget(self.btn_import, alignment=Qt.AlignmentFlag.AlignBottom)
        layout.addLayout(header_row)

        # --- Kartu Form Tambah / Edit ---
        card_form = QFrame()
        card_form.setProperty("card", "true")
        form_outer = QVBoxLayout(card_form)
        form_outer.setContentsMargins(16, 14, 16, 14)
        form_outer.setSpacing(10)

        row_fields = QHBoxLayout()
        row_fields.setSpacing(12)

        def _col(label: str, widget: QWidget) -> QVBoxLayout:
            v = QVBoxLayout()
            v.setSpacing(5)
            lbl = QLabel(label)
            lbl.setProperty("role", "fieldLabel")
            v.addWidget(lbl)
            v.addWidget(widget)
            return v

        self.input_nama = QLineEdit()
        self.input_nama.setPlaceholderText("Contoh: Kain Blackout Import")
        self.input_nama.setMinimumHeight(36)

        self.combo_kategori = QComboBox()
        self.combo_kategori.addItems(["Gorden", "Vitrase", "Batangan", "Aksesoris"])
        self.combo_kategori.setMinimumHeight(36)

        self.input_harga = QLineEdit()
        self.input_harga.setPlaceholderText("Angka saja, misal: 85000")
        self.input_harga.setMinimumHeight(36)

        self.btn_tambah = QPushButton("Tambah")
        self.btn_tambah.setProperty("variant", "primary")
        self.btn_tambah.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_tambah.setMinimumHeight(36)
        self.btn_tambah.setMinimumWidth(104)
        self.btn_tambah.clicked.connect(self.proses_simpan_barang)

        self.btn_batal = QPushButton("Batal")
        self.btn_batal.setProperty("variant", "secondary")
        self.btn_batal.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_batal.setMinimumHeight(36)
        self.btn_batal.clicked.connect(self.reset_ke_mode_tambah)
        self.btn_batal.hide()

        row_fields.addLayout(_col("Nama Barang", self.input_nama), 3)
        row_fields.addLayout(_col("Kategori", self.combo_kategori), 1)
        row_fields.addLayout(_col("Harga (Rp)", self.input_harga), 2)

        col_btn = QVBoxLayout()
        col_btn.addStretch()
        row_btn = QHBoxLayout()
        row_btn.setSpacing(8)
        row_btn.addWidget(self.btn_tambah)
        row_btn.addWidget(self.btn_batal)
        col_btn.addLayout(row_btn)
        row_fields.addLayout(col_btn)
        form_outer.addLayout(row_fields)

        # Baris unggah foto opsional
        row_foto = QHBoxLayout()
        row_foto.setSpacing(8)

        lbl_foto_hdr = QLabel("Foto Kain / Produk (Opsional):")
        lbl_foto_hdr.setProperty("role", "fieldLabel")

        self.btn_pilih_foto = QPushButton("Pilih Foto")
        self.btn_pilih_foto.setProperty("variant", "secondary")
        self.btn_pilih_foto.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_pilih_foto.setMinimumHeight(30)
        self.btn_pilih_foto.clicked.connect(self.pilih_foto_barang)

        self.lbl_foto_status = QLabel("Belum ada foto")
        self.lbl_foto_status.setProperty("role", "muted")

        self.btn_hapus_foto = QPushButton("Hapus Foto")
        self.btn_hapus_foto.setProperty("variant", "dangerSoft")
        self.btn_hapus_foto.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_hapus_foto.setMinimumHeight(30)
        self.btn_hapus_foto.clicked.connect(self.hapus_foto_pilihan)
        self.btn_hapus_foto.hide()

        row_foto.addWidget(lbl_foto_hdr)
        row_foto.addWidget(self.btn_pilih_foto)
        row_foto.addWidget(self.lbl_foto_status)
        row_foto.addWidget(self.btn_hapus_foto)
        row_foto.addStretch()
        form_outer.addLayout(row_foto)

        layout.addWidget(card_form)

        # --- Toolbar Pencarian & Filter ---
        toolbar = QHBoxLayout()
        toolbar.setSpacing(10)

        self.input_cari = QLineEdit()
        self.input_cari.setPlaceholderText("Cari nama barang...")
        self.input_cari.setMinimumHeight(34)
        self.input_cari.setMaximumWidth(300)
        self.input_cari.textChanged.connect(self.load_data)

        self.combo_filter_kategori = QComboBox()
        self.combo_filter_kategori.addItems(["Semua Kategori", "Gorden", "Vitrase", "Batangan", "Aksesoris"])
        self.combo_filter_kategori.setMinimumHeight(34)
        self.combo_filter_kategori.setMinimumWidth(160)
        self.combo_filter_kategori.currentTextChanged.connect(self.load_data)

        self.lbl_jumlah_barang = QLabel("0 barang")
        self.lbl_jumlah_barang.setProperty("role", "muted")

        toolbar.addWidget(self.input_cari)
        toolbar.addWidget(self.combo_filter_kategori)
        toolbar.addStretch()
        toolbar.addWidget(self.lbl_jumlah_barang)
        layout.addLayout(toolbar)

        # --- Tabel Data Barang ---
        self.tabel = QTableWidget()
        self.tabel.setColumnCount(4)
        self.tabel.setHorizontalHeaderLabels(["Nama Barang", "Kategori", "Foto", "Harga (Rp)"])
        self.tabel.setAlternatingRowColors(True)
        self.tabel.setShowGrid(False)
        self.tabel.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.tabel.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.tabel.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.tabel.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.tabel.verticalHeader().setDefaultSectionSize(38)
        self.tabel.verticalHeader().setDefaultAlignment(Qt.AlignmentFlag.AlignCenter)
        self.tabel.verticalHeader().setFixedWidth(44)

        self.tabel.setCornerButtonEnabled(False)
        self.lbl_corner = QLabel("No", self.tabel)
        self.lbl_corner.setObjectName("tableCorner")
        self.lbl_corner.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.tabel.horizontalHeader().geometriesChanged.connect(self.sinkronisasi_posisi_no)
        self.tabel.verticalHeader().geometriesChanged.connect(self.sinkronisasi_posisi_no)

        self.tabel.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tabel.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.tabel.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tabel.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.tabel.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tabel.customContextMenuRequested.connect(self.buka_menu_klik_kanan)

        layout.addWidget(self.tabel, 1)

        hint = QLabel("Klik kanan baris untuk mengubah atau menghapus barang.")
        hint.setProperty("role", "muted")
        layout.addWidget(hint)

        self.load_data()

    def _barang_assets_dir(self) -> str:
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        return os.path.join(base_dir, "assets", "barang")

    def _save_barang_photo_copy(self, source_path: str) -> str:
        """Menyalin & mengompres ringan foto barang (maks 1200px, pertahankan PNG bila transparan)."""
        assets_dir = self._barang_assets_dir()
        os.makedirs(assets_dir, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")

        img = Image.open(source_path)
        has_alpha = img.mode in ("RGBA", "LA") or "transparency" in img.info
        img.thumbnail((1200, 1200), Image.Resampling.LANCZOS)

        if has_alpha:
            filename = f"barang_{stamp}.png"
            dest = os.path.join(assets_dir, filename)
            img.convert("RGBA").save(dest, format="PNG", optimize=True)
        else:
            filename = f"barang_{stamp}.jpg"
            dest = os.path.join(assets_dir, filename)
            img.convert("RGB").save(dest, format="JPEG", quality=88)
        return f"assets/barang/{filename}"

    def _refresh_foto_ui(self):
        active_path = self.foto_path_temp or self.foto_path_existing
        if active_path:
            self.lbl_foto_status.setText(os.path.basename(active_path))
            self.btn_hapus_foto.show()
        else:
            self.lbl_foto_status.setText("Belum ada foto")
            self.btn_hapus_foto.hide()

    def pilih_foto_barang(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Pilih Foto Kain atau Produk Gorden",
            "",
            "Image Files (*.png *.jpg *.jpeg *.webp)",
        )
        if file_path:
            self.foto_path_temp = file_path
            self._refresh_foto_ui()

    def hapus_foto_pilihan(self):
        self.foto_path_temp = None
        self.foto_path_existing = ""
        self._refresh_foto_ui()

    def sinkronisasi_posisi_no(self):
        w = self.tabel.verticalHeader().width()
        h = self.tabel.horizontalHeader().height()
        self.lbl_corner.setGeometry(0, 0, w, h)

    def load_data(self):
        conn = None
        try:
            conn = get_connection()
            cursor = conn.cursor()

            query = "SELECT id, nama_barang, kategori, harga, COALESCE(foto_path, '') FROM barang"
            clauses = []
            params = []

            search = self.input_cari.text().strip() if hasattr(self, "input_cari") else ""
            if search:
                clauses.append("LOWER(nama_barang) LIKE ?")
                params.append(f"%{search.lower()}%")

            kat = (
                self.combo_filter_kategori.currentText()
                if hasattr(self, "combo_filter_kategori")
                else "Semua Kategori"
            )
            if kat and kat != "Semua Kategori":
                clauses.append("kategori = ?")
                params.append(kat)

            if clauses:
                query += " WHERE " + " AND ".join(clauses)
            query += " ORDER BY id DESC"

            cursor.execute(query, params)
            data = cursor.fetchall()

            self.tabel.setRowCount(0)
            for row_idx, (id_barang, nama, kategori, harga, foto_path) in enumerate(data):
                self.tabel.insertRow(row_idx)
                self.tabel.setVerticalHeaderItem(row_idx, QTableWidgetItem(str(row_idx + 1)))

                item_nama = QTableWidgetItem(nama)
                item_nama.setData(Qt.ItemDataRole.UserRole, id_barang)
                item_kategori = QTableWidgetItem(kategori)
                item_kategori.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

                foto_abs = resolve_asset_path(foto_path)
                foto_valid = bool(foto_abs and os.path.exists(foto_abs))
                item_foto = QTableWidgetItem("" if foto_valid else "-")
                item_foto.setData(Qt.ItemDataRole.UserRole, foto_path or "")
                item_foto.setTextAlignment(Qt.AlignmentFlag.AlignCenter)

                try:
                    harga_formatted = f"Rp {int(harga):,}".replace(",", ".")
                except (ValueError, TypeError):
                    harga_formatted = f"Rp {harga}"
                item_harga = QTableWidgetItem(harga_formatted)
                item_harga.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)

                for item in (item_nama, item_kategori, item_foto, item_harga):
                    item.setFlags(Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsEnabled)

                self.tabel.setItem(row_idx, 0, item_nama)
                self.tabel.setItem(row_idx, 1, item_kategori)
                self.tabel.setItem(row_idx, 2, item_foto)
                self.tabel.setItem(row_idx, 3, item_harga)

                if foto_valid:
                    pm = QPixmap(foto_abs)
                    if not pm.isNull():
                        lbl_thumb = QLabel()
                        lbl_thumb.setAlignment(Qt.AlignmentFlag.AlignCenter)
                        lbl_thumb.setStyleSheet("background: transparent; padding: 2px;")
                        lbl_thumb.setPixmap(
                            pm.scaled(
                                32,
                                32,
                                Qt.AspectRatioMode.KeepAspectRatio,
                                Qt.TransformationMode.SmoothTransformation,
                            )
                        )
                        self.tabel.setCellWidget(row_idx, 2, lbl_thumb)

            self.lbl_jumlah_barang.setText(f"{len(data)} barang")
        except Exception as e:
            print(f"Error load data: {str(e)}")
        finally:
            if conn:
                conn.close()

    def proses_simpan_barang(self):
        nama = self.input_nama.text().strip()
        kategori = self.combo_kategori.currentText()
        harga_raw = self.input_harga.text().strip()

        if not nama or not harga_raw:
            QMessageBox.warning(self, "Input Kosong", "Kolom nama dan harga wajib diisi.")
            return

        try:
            harga_clean = harga_raw.replace("Rp", "").replace(".", "").replace(",", "").strip()
            harga = int(harga_clean)
        except ValueError:
            QMessageBox.warning(self, "Salah Input", "Harga harus berupa angka murni.")
            return

        if harga <= 0:
            QMessageBox.warning(self, "Salah Input", "Harga harus lebih dari 0.")
            return

        final_foto_path = self.foto_path_existing
        if self.foto_path_temp:
            try:
                final_foto_path = self._save_barang_photo_copy(self.foto_path_temp)
            except Exception as e:
                QMessageBox.critical(self, "Gagal Foto", f"Tidak dapat memproses foto barang:\n{e}")
                return

        conn = None
        try:
            conn = get_connection()
            cursor = conn.cursor()

            if self.id_barang_diedit is None:
                cursor.execute(
                    "INSERT INTO barang (nama_barang, kategori, harga, foto_path) VALUES (?, ?, ?, ?)",
                    (nama, kategori, harga, final_foto_path),
                )
                QMessageBox.information(self, "Berhasil", "Data barang baru berhasil ditambahkan.")
            else:
                cursor.execute(
                    "UPDATE barang SET nama_barang=?, kategori=?, harga=?, foto_path=? WHERE id=?",
                    (nama, kategori, harga, final_foto_path, self.id_barang_diedit),
                )
                QMessageBox.information(self, "Berhasil", "Perubahan data barang berhasil disimpan.")

            conn.commit()
            self.reset_ke_mode_tambah()
            self.load_data()
        except Exception as e:
            if conn:
                conn.rollback()
            QMessageBox.critical(self, "Gagal", f"Gagal menyimpan data: {str(e)}")
        finally:
            if conn:
                conn.close()

    def reset_ke_mode_tambah(self):
        self.id_barang_diedit = None
        self.foto_path_temp = None
        self.foto_path_existing = ""
        self.input_nama.clear()
        self.input_harga.clear()
        self.combo_kategori.setCurrentIndex(0)
        self.btn_tambah.setText("Tambah")
        self.btn_batal.hide()
        self._refresh_foto_ui()

    def import_excel(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Pilih File Excel Data Barang", "", "Excel Files (*.xlsx *.xls)"
        )
        if not file_path:
            return

        try:
            df = pd.read_excel(file_path)
            df.columns = df.columns.str.strip().str.lower()

            kolom_wajib = ["nama barang", "kategori", "harga"]
            for col in kolom_wajib:
                if col not in df.columns:
                    QMessageBox.critical(
                        self,
                        "Format Salah",
                        "Format Excel belum sesuai.\nPastikan baris pertama memiliki kolom:\n"
                        "- Nama Barang\n- Kategori\n- Harga",
                    )
                    return

            conn = get_connection()
            cursor = conn.cursor()

            jumlah_sukses = 0
            try:
                for _, row in df.iterrows():
                    raw_nama = row["nama barang"]
                    raw_kat = row["kategori"]
                    raw_harga_cell = row["harga"]
                    if pd.isna(raw_nama) or pd.isna(raw_kat) or pd.isna(raw_harga_cell):
                        continue

                    nama = str(raw_nama).strip()
                    kategori = str(raw_kat).strip()
                    harga_raw = str(raw_harga_cell).split(".")[0]
                    harga_clean = "".join(filter(str.isdigit, harga_raw))

                    if nama and kategori and harga_clean and int(harga_clean) > 0:
                        cursor.execute(
                            "INSERT INTO barang (nama_barang, kategori, harga, foto_path) VALUES (?, ?, ?, '')",
                            (nama, kategori, int(harga_clean)),
                        )
                        jumlah_sukses += 1

                conn.commit()
            finally:
                conn.close()

            self.load_data()
            QMessageBox.information(
                self, "Berhasil", f"Berhasil mengimport {jumlah_sukses} data barang dari Excel."
            )
        except Exception as e:
            QMessageBox.critical(self, "Error Import", f"Gagal membaca file Excel:\n{str(e)}")

    def buka_menu_klik_kanan(self, posisi: QPoint):
        index_tabel = self.tabel.indexAt(posisi)
        if not index_tabel.isValid():
            return

        row = index_tabel.row()
        menu = QMenu(self)

        aksi_edit = QAction("Ubah Barang", self)
        aksi_edit.triggered.connect(lambda: self.siapkan_edit_form(row))

        aksi_hapus = QAction("Hapus Barang", self)
        aksi_hapus.triggered.connect(lambda: self.hapus_barang_proses(row))

        menu.addAction(aksi_edit)
        menu.addSeparator()
        menu.addAction(aksi_hapus)
        menu.exec(self.tabel.viewport().mapToGlobal(posisi))

    def siapkan_edit_form(self, row):
        item_nama = self.tabel.item(row, 0)
        item_kategori = self.tabel.item(row, 1)
        item_foto = self.tabel.item(row, 2)
        item_harga = self.tabel.item(row, 3)

        self.id_barang_diedit = item_nama.data(Qt.ItemDataRole.UserRole)
        self.input_nama.setText(item_nama.text())
        index_kategori = self.combo_kategori.findText(item_kategori.text())
        if index_kategori >= 0:
            self.combo_kategori.setCurrentIndex(index_kategori)

        self.foto_path_temp = None
        self.foto_path_existing = str(item_foto.data(Qt.ItemDataRole.UserRole) or "")
        self._refresh_foto_ui()

        harga_clean = item_harga.text().replace("Rp", "").replace(".", "").replace(",", "").strip()
        self.input_harga.setText(harga_clean)

        self.btn_tambah.setText("Simpan")
        self.btn_batal.show()

    def hapus_barang_proses(self, row):
        item_nama = self.tabel.item(row, 0)
        id_barang = item_nama.data(Qt.ItemDataRole.UserRole)
        nama_produk = item_nama.text()

        konfirmasi = QMessageBox.question(
            self,
            "Hapus Barang",
            f"Yakin ingin menghapus barang '{nama_produk}'?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if konfirmasi == QMessageBox.StandardButton.Yes:
            conn = None
            try:
                conn = get_connection()
                cursor = conn.cursor()
                cursor.execute("DELETE FROM barang WHERE id = ?", (id_barang,))
                conn.commit()
                self.load_data()
                if self.id_barang_diedit == id_barang:
                    self.reset_ke_mode_tambah()
            except Exception as e:
                if conn:
                    conn.rollback()
                QMessageBox.critical(self, "Error", f"Gagal menghapus: {str(e)}")
            finally:
                if conn:
                    conn.close()
