import os
import shutil
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)
from controllers.auth_controller import AuthController
from database.db import (
    ambil_toko_settings,
    get_db_path,
    init_database,
    simpan_toko_settings,
)


class PengaturanWidget(QWidget):
    def __init__(self):
        super().__init__()
        self.logo_path_temp = None
        self.logo_path_saved = ""

        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; background-color: #111827; }")

        container = QWidget()
        container.setStyleSheet("background-color: #111827;")
        layout = QVBoxLayout(container)
        layout.setContentsMargins(25, 25, 25, 25)
        layout.setSpacing(18)

        title = QLabel("PENGATURAN SISTEM APLIKASI")
        title.setStyleSheet("font-size: 20px; font-weight: bold; color: #a78bfa; letter-spacing: 1px;")
        layout.addWidget(title)

        style_grup = """
            QWidget#Grup {
                background-color: #1f2937;
                border-radius: 8px;
                padding: 15px;
            }
            QLabel { color: #e5e7eb; font-size: 13px; font-weight: bold; background: transparent; }
            QCheckBox { color: #e5e7eb; font-size: 13px; font-weight: bold; background: transparent; }
            QLineEdit, QTextEdit {
                background-color: #111827;
                color: white;
                border: 1px solid #374151;
                padding: 8px;
                border-radius: 6px;
            }
            QLineEdit:focus, QTextEdit:focus { border-color: #a78bfa; }
        """

        # --- KELOMPOK 1: PROFIL & LOGO TOKO ---
        lbl_sec1 = QLabel("🏢 PROFIL & IDENTITAS TOKO")
        lbl_sec1.setStyleSheet("color: #a78bfa; font-weight: bold; font-size: 14px;")
        layout.addWidget(lbl_sec1)

        grup_toko = QWidget()
        grup_toko.setObjectName("Grup")
        grup_toko.setStyleSheet(style_grup)
        layout_toko_horizontal = QHBoxLayout(grup_toko)

        widget_form = QWidget()
        widget_form.setStyleSheet("background: transparent;")
        form_toko = QFormLayout(widget_form)
        form_toko.setContentsMargins(0, 0, 0, 0)

        self.input_nama_toko = QLineEdit()
        self.input_nama_toko.setPlaceholderText("Contoh: Berkah Gorden")

        self.input_alamat = QLineEdit()
        self.input_alamat.setPlaceholderText("Jl. Raya No. 123...")

        self.input_kontak = QLineEdit()
        self.input_kontak.setPlaceholderText("081234567xxx")

        form_toko.addRow("Nama Toko:", self.input_nama_toko)
        form_toko.addRow("Alamat Lengkap:", self.input_alamat)
        form_toko.addRow("No. HP / WhatsApp:", self.input_kontak)
        layout_toko_horizontal.addWidget(widget_form, stretch=3)

        widget_logo = QWidget()
        widget_logo.setStyleSheet("background: transparent;")
        layout_logo = QVBoxLayout(widget_logo)
        layout_logo.setContentsMargins(10, 0, 0, 0)
        layout_logo.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.lbl_preview_logo = QLabel("Belum Ada Logo")
        self.lbl_preview_logo.setFixedSize(90, 90)
        self.lbl_preview_logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.lbl_preview_logo.setStyleSheet(
            "border: 2px dashed #4b5563; border-radius: 8px; color: #9ca3af; "
            "font-size: 11px; background-color: #111827;"
        )

        self.btn_pilih_logo = QPushButton("🖼️ Pilih Logo")
        self.btn_pilih_logo.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_pilih_logo.setStyleSheet(
            "background-color: #4b5563; color: white; padding: 5px 10px; "
            "font-size: 11px; font-weight: bold; border-radius: 4px; border: none;"
        )
        self.btn_pilih_logo.clicked.connect(self.pilih_gambar_logo)

        layout_logo.addWidget(self.lbl_preview_logo)
        layout_logo.addWidget(self.btn_pilih_logo)
        layout_toko_horizontal.addWidget(widget_logo, stretch=1)
        layout.addWidget(grup_toko)

        # --- KELOMPOK 2: KEBIJAKAN NOTA ---
        lbl_sec2 = QLabel("📄 LAYOUT & SYARAT NOTA")
        lbl_sec2.setStyleSheet("color: #a78bfa; font-weight: bold; font-size: 14px;")
        layout.addWidget(lbl_sec2)

        grup_nota = QWidget()
        grup_nota.setObjectName("Grup")
        grup_nota.setStyleSheet(style_grup)
        form_nota = QFormLayout(grup_nota)

        self.input_footer_nota = QTextEdit()
        self.input_footer_nota.setPlaceholderText("Tulis catatan kaki di sini...")
        self.input_footer_nota.setMaximumHeight(80)
        form_nota.addRow("Catatan Kaki Struk (Footer):", self.input_footer_nota)
        layout.addWidget(grup_nota)

        # --- KELOMPOK 3: KEAMANAN & AKSES LOGIN ---
        lbl_sec_login = QLabel("🔑 KEAMANAN & AKSES LOGIN")
        lbl_sec_login.setStyleSheet("color: #a78bfa; font-weight: bold; font-size: 14px;")
        layout.addWidget(lbl_sec_login)

        grup_login = QWidget()
        grup_login.setObjectName("Grup")
        grup_login.setStyleSheet(style_grup)
        form_login = QFormLayout(grup_login)

        self.chk_enable_login = QCheckBox("Aktifkan Login saat Aplikasi Dibuka")
        self.chk_enable_login.toggled.connect(self._toggle_login_inputs)
        form_login.addRow("", self.chk_enable_login)

        self.input_username = QLineEdit()
        self.input_username.setPlaceholderText("Masukkan username admin...")

        self.input_password = QLineEdit()
        self.input_password.setPlaceholderText("Kosongkan jika tidak ingin mengubah password")
        self.input_password.setEchoMode(QLineEdit.EchoMode.Password)

        form_login.addRow("Username Login:", self.input_username)
        form_login.addRow("Password Login:", self.input_password)
        layout.addWidget(grup_login)

        # --- KELOMPOK 4: DATABASE & MAINTENANCE ---
        lbl_sec3 = QLabel("💾 MAINTENANCE DATABASE")
        lbl_sec3.setStyleSheet("color: #a78bfa; font-weight: bold; font-size: 14px;")
        layout.addWidget(lbl_sec3)

        grup_db = QWidget()
        grup_db.setObjectName("Grup")
        grup_db.setStyleSheet(style_grup)
        layout_db = QHBoxLayout(grup_db)

        self.btn_backup = QPushButton("📦 Backup Database")
        self.btn_backup.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_backup.setStyleSheet(
            "background-color: #059669; color: white; padding: 10px; "
            "font-weight: bold; border-radius: 6px; border: none;"
        )
        self.btn_backup.clicked.connect(self.proses_backup)

        self.btn_restore = QPushButton("🔄 Restore Database")
        self.btn_restore.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_restore.setStyleSheet(
            "background-color: #d97706; color: white; padding: 10px; "
            "font-weight: bold; border-radius: 6px; border: none;"
        )
        self.btn_restore.clicked.connect(self.proses_restore)

        layout_db.addWidget(self.btn_backup)
        layout_db.addWidget(self.btn_restore)
        layout.addWidget(grup_db)

        # --- TOMBOL UTAMA SIMPAN ---
        self.btn_simpan_config = QPushButton("💾 Simpan Semua Pengaturan")
        self.btn_simpan_config.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_simpan_config.setStyleSheet("""
            QPushButton {
                background-color: #2563eb;
                color: white;
                padding: 12px;
                font-size: 14px;
                font-weight: bold;
                border-radius: 6px;
                border: none;
                margin-top: 10px;
            }
            QPushButton:hover { background-color: #1d4ed8; }
        """)
        self.btn_simpan_config.clicked.connect(self.simpan_pengaturan)
        layout.addWidget(self.btn_simpan_config)

        layout.addStretch()
        scroll.setWidget(container)
        outer_layout.addWidget(scroll)

        self.load_pengaturan()

    def _toggle_login_inputs(self, enabled: bool):
        self.input_username.setEnabled(enabled)
        self.input_password.setEnabled(enabled)

    def _set_logo_preview(self, file_path: str):
        if file_path and os.path.exists(file_path):
            pixmap = QPixmap(file_path)
            if not pixmap.isNull():
                self.lbl_preview_logo.setPixmap(
                    pixmap.scaled(
                        self.lbl_preview_logo.size(),
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                )
                self.lbl_preview_logo.setText("")
                return
        self.lbl_preview_logo.clear()
        self.lbl_preview_logo.setText("Belum Ada Logo")

    def _assets_dir(self) -> str:
        base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        return os.path.join(base_dir, "assets")

    def pilih_gambar_logo(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Pilih Gambar Logo Toko", "", "Image Files (*.png *.jpg *.jpeg)"
        )
        if file_path:
            self.logo_path_temp = file_path
            self._set_logo_preview(file_path)

    def load_pengaturan(self):
        try:
            settings = ambil_toko_settings()
            self.input_nama_toko.setText(settings["nama_toko"])
            self.input_alamat.setText(settings["alamat"])
            self.input_kontak.setText(settings["kontak"])
            self.input_footer_nota.setPlainText(settings["footer_nota"])
            self.logo_path_saved = settings["logo_path"]
            self.logo_path_temp = None
            self._set_logo_preview(self.logo_path_saved)

            login_aktif = AuthController.is_login_required()
            self.chk_enable_login.setChecked(login_aktif)
            self._toggle_login_inputs(login_aktif)
            self.input_username.setText(AuthController.get_admin_username())
            self.input_password.clear()
        except Exception as e:
            print(f"Gagal memuat pengaturan: {e}")

    def simpan_pengaturan(self):
        try:
            logo_to_save = self.logo_path_saved
            if self.logo_path_temp and os.path.exists(self.logo_path_temp):
                assets_dir = self._assets_dir()
                os.makedirs(assets_dir, exist_ok=True)
                ext = os.path.splitext(self.logo_path_temp)[1].lower() or ".png"
                dest = os.path.join(assets_dir, f"logo{ext}")
                if os.path.abspath(self.logo_path_temp) != os.path.abspath(dest):
                    shutil.copy2(self.logo_path_temp, dest)
                logo_to_save = dest
                self.logo_path_saved = dest
                self.logo_path_temp = None

            simpan_toko_settings(
                self.input_nama_toko.text(),
                self.input_alamat.text(),
                self.input_kontak.text(),
                logo_to_save,
                self.input_footer_nota.toPlainText(),
            )

            enable_login = self.chk_enable_login.isChecked()
            ok, msg = AuthController.update_credentials(
                self.input_username.text(),
                self.input_password.text(),
                enable_login,
            )
            if not ok:
                QMessageBox.warning(self, "Validasi Login", msg)
                return

            self.input_password.clear()
            QMessageBox.information(
                self,
                "Berhasil",
                f"Profil toko & pengaturan nota tersimpan.\n{msg}",
            )
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Gagal menyimpan pengaturan: {str(e)}")

    def proses_backup(self):
        try:
            db_asal = get_db_path()
            if not os.path.exists(db_asal):
                QMessageBox.warning(self, "Gagal", "Database utama tidak ditemukan!")
                return
            folder_tujuan = QFileDialog.getExistingDirectory(self, "Pilih Folder Simpan Backup")
            if folder_tujuan:
                shutil.copy2(db_asal, os.path.join(folder_tujuan, "backup_kasir_gorden.db"))
                QMessageBox.information(self, "Backup Sukses", "Salinan database berhasil disimpan!")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Gagal backup: {str(e)}")

    def proses_restore(self):
        try:
            file_backup, _ = QFileDialog.getOpenFileName(
                self, "Pilih File Backup Database", "", "Database Files (*.db)"
            )
            if file_backup:
                konfirmasi = QMessageBox.question(
                    self,
                    "Konfirmasi Restore",
                    "Proses restore akan menimpa data transaksi saat ini. Lanjutkan?",
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                )
                if konfirmasi == QMessageBox.StandardButton.Yes:
                    shutil.copy2(file_backup, get_db_path())
                    init_database()
                    self.load_pengaturan()
                    QMessageBox.information(
                        self,
                        "Restore Sukses",
                        "Database berhasil dikembalikan dan dimigrasi! Silakan restart aplikasi.",
                    )
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Gagal restore: {str(e)}")
