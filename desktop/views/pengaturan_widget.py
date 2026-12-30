import os
import shutil
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QFormLayout,
    QFrame,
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
    ambil_ai_settings,
    ambil_toko_settings,
    get_db_path,
    init_database,
    simpan_ai_settings,
    simpan_toko_settings,
)
from utils.ai_photo_service import test_ai_connection
from utils.theme import repolish, theme_manager


class _AITestWorker(QThread):
    done = pyqtSignal(bool, str)

    def __init__(self, api_key: str, model: str):
        super().__init__()
        self.api_key = api_key
        self.model = model

    def run(self):
        ok, msg = test_ai_connection(self.api_key, self.model)
        self.done.emit(ok, msg)


class PengaturanWidget(QWidget):
    """Halaman pengaturan tampilan, profil toko, login, dan database."""

    pengaturan_disimpan = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.logo_path_temp = None
        self.logo_path_saved = ""
        self._ai_test_worker: _AITestWorker | None = None

        outer_layout = QVBoxLayout(self)
        outer_layout.setContentsMargins(0, 0, 0, 0)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)

        scroll_body = QWidget()
        body_row = QHBoxLayout(scroll_body)
        body_row.setContentsMargins(28, 24, 28, 28)

        content = QWidget()
        content.setMaximumWidth(860)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)

        # Header
        hdr = QVBoxLayout()
        hdr.setSpacing(3)
        title = QLabel("Pengaturan")
        title.setProperty("role", "pageTitle")
        subtitle = QLabel("Atur tampilan aplikasi, identitas toko, keamanan login, dan cadangan data.")
        subtitle.setProperty("role", "pageSubtitle")
        hdr.addWidget(title)
        hdr.addWidget(subtitle)
        layout.addLayout(hdr)

        def _make_card(heading: str, desc: str = "") -> tuple[QFrame, QVBoxLayout]:
            card = QFrame()
            card.setProperty("card", "true")
            v = QVBoxLayout(card)
            v.setContentsMargins(20, 18, 20, 18)
            v.setSpacing(12)
            lbl_h = QLabel(heading)
            lbl_h.setProperty("role", "sectionTitle")
            v.addWidget(lbl_h)
            if desc:
                lbl_d = QLabel(desc)
                lbl_d.setProperty("role", "muted")
                v.addWidget(lbl_d)
            sep = QFrame()
            sep.setObjectName("hairline")
            v.addWidget(sep)
            return card, v

        # --- Kartu 1: Tampilan ---
        card_tema, lay_tema = _make_card("Tampilan", "Pilih tema antarmuka yang nyaman untuk kondisi cahaya ruang kasir.")
        row_tema = QHBoxLayout()
        lbl_mode = QLabel("Mode Warna")
        lbl_mode.setProperty("role", "fieldLabel")

        seg_box = QFrame()
        seg_box.setObjectName("segContainer")
        seg_layout = QHBoxLayout(seg_box)
        seg_layout.setContentsMargins(3, 3, 3, 3)
        seg_layout.setSpacing(2)

        self.btn_mode_light = QPushButton("Mode Terang")
        self.btn_mode_dark = QPushButton("Mode Gelap")
        for b, mode_name in ((self.btn_mode_light, "light"), (self.btn_mode_dark, "dark")):
            b.setProperty("seg", "true")
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setMinimumWidth(118)
            b.clicked.connect(lambda _checked, m=mode_name: theme_manager.set_theme(m))
            seg_layout.addWidget(b)

        row_tema.addWidget(lbl_mode)
        row_tema.addStretch()
        row_tema.addWidget(seg_box)
        lay_tema.addLayout(row_tema)
        layout.addWidget(card_tema)

        # --- Kartu 2: Profil Toko & Nota ---
        card_toko, lay_toko = _make_card("Profil Toko & Nota", "Informasi ini ditampilkan pada header dan footer nota detail pesanan.")
        row_toko = QHBoxLayout()
        row_toko.setSpacing(20)

        form_toko = QFormLayout()
        form_toko.setHorizontalSpacing(18)
        form_toko.setVerticalSpacing(12)
        form_toko.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)

        self.input_nama_toko = QLineEdit()
        self.input_nama_toko.setPlaceholderText("Contoh: Berkah Gorden")
        self.input_nama_toko.setMinimumHeight(36)

        self.input_alamat = QLineEdit()
        self.input_alamat.setPlaceholderText("Jl. Raya No. 123, Kota")
        self.input_alamat.setMinimumHeight(36)

        self.input_kontak = QLineEdit()
        self.input_kontak.setPlaceholderText("081234567xxx")
        self.input_kontak.setMinimumHeight(36)

        self.input_footer_nota = QTextEdit()
        self.input_footer_nota.setPlaceholderText("Contoh: Barang yang sudah dipesan tidak dapat dibatalkan.")
        self.input_footer_nota.setFixedHeight(78)

        for label_text, field in (
            ("Nama Toko", self.input_nama_toko),
            ("Alamat", self.input_alamat),
            ("No. HP / WA", self.input_kontak),
            ("Catatan Kaki Nota", self.input_footer_nota),
        ):
            lbl = QLabel(label_text)
            lbl.setProperty("role", "fieldLabel")
            form_toko.addRow(lbl, field)

        row_toko.addLayout(form_toko, 1)

        col_logo = QVBoxLayout()
        col_logo.setSpacing(8)
        col_logo.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignHCenter)

        self.lbl_preview_logo = QLabel("Tanpa Logo")
        self.lbl_preview_logo.setObjectName("logoPreview")
        self.lbl_preview_logo.setFixedSize(92, 92)
        self.lbl_preview_logo.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.btn_pilih_logo = QPushButton("Pilih Logo")
        self.btn_pilih_logo.setProperty("variant", "secondary")
        self.btn_pilih_logo.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_pilih_logo.clicked.connect(self.pilih_gambar_logo)

        col_logo.addWidget(self.lbl_preview_logo)
        col_logo.addWidget(self.btn_pilih_logo)
        row_toko.addLayout(col_logo)

        lay_toko.addLayout(row_toko)
        layout.addWidget(card_toko)

        # --- Kartu 3: Keamanan Login ---
        card_login, lay_login = _make_card("Keamanan Login", "Password disimpan terenkripsi dengan PBKDF2-HMAC-SHA256.")
        self.chk_enable_login = QCheckBox("Aktifkan login saat aplikasi dibuka")
        self.chk_enable_login.toggled.connect(self._toggle_login_inputs)
        lay_login.addWidget(self.chk_enable_login)

        form_login = QFormLayout()
        form_login.setHorizontalSpacing(18)
        form_login.setVerticalSpacing(12)

        self.input_username = QLineEdit()
        self.input_username.setPlaceholderText("Username admin")
        self.input_username.setMinimumHeight(36)

        self.input_password = QLineEdit()
        self.input_password.setPlaceholderText("Kosongkan jika tidak ingin mengubah password")
        self.input_password.setEchoMode(QLineEdit.EchoMode.Password)
        self.input_password.setMinimumHeight(36)

        lbl_u = QLabel("Username Login")
        lbl_u.setProperty("role", "fieldLabel")
        lbl_p = QLabel("Password Baru")
        lbl_p.setProperty("role", "fieldLabel")
        form_login.addRow(lbl_u, self.input_username)
        form_login.addRow(lbl_p, self.input_password)
        lay_login.addLayout(form_login)
        layout.addWidget(card_login)

        # --- Kartu 4: Integrasi AI (Opsional) ---
        card_ai, lay_ai = _make_card(
            "Integrasi AI (Opsional)",
            "Isi Gemini API Key untuk mengaktifkan tombol Render AI di menu Simulasi Foto.",
        )
        form_ai = QFormLayout()
        form_ai.setHorizontalSpacing(18)
        form_ai.setVerticalSpacing(12)

        self.input_gemini_key = QLineEdit()
        self.input_gemini_key.setPlaceholderText("Kosongkan jika hanya memakai editor offline")
        self.input_gemini_key.setEchoMode(QLineEdit.EchoMode.Password)
        self.input_gemini_key.setMinimumHeight(36)

        self.input_gemini_model = QLineEdit()
        self.input_gemini_model.setPlaceholderText("gemini-2.5-flash-image")
        self.input_gemini_model.setMinimumHeight(36)

        lbl_gk = QLabel("Gemini API Key")
        lbl_gk.setProperty("role", "fieldLabel")
        lbl_gm = QLabel("Model Gambar")
        lbl_gm.setProperty("role", "fieldLabel")
        form_ai.addRow(lbl_gk, self.input_gemini_key)
        form_ai.addRow(lbl_gm, self.input_gemini_model)
        lay_ai.addLayout(form_ai)

        row_ai_test = QHBoxLayout()
        self.btn_test_ai = QPushButton("Cek Koneksi AI")
        self.btn_test_ai.setProperty("variant", "secondary")
        self.btn_test_ai.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_test_ai.setMinimumHeight(34)
        self.btn_test_ai.clicked.connect(self.proses_cek_koneksi_ai)
        self.lbl_ai_test_status = QLabel("API Key disimpan lokal (tidak masuk ke Git).")
        self.lbl_ai_test_status.setProperty("role", "muted")
        self.lbl_ai_test_status.setWordWrap(True)
        row_ai_test.addWidget(self.btn_test_ai)
        row_ai_test.addSpacing(8)
        row_ai_test.addWidget(self.lbl_ai_test_status, 1)
        lay_ai.addLayout(row_ai_test)
        layout.addWidget(card_ai)

        # --- Kartu 5: Database ---
        card_db, lay_db = _make_card("Cadangan Database", "Simpan atau pulihkan file database transaksi secara berkala.")
        row_db = QHBoxLayout()
        row_db.setSpacing(10)

        self.btn_backup = QPushButton("Backup Database")
        self.btn_backup.setProperty("variant", "secondary")
        self.btn_backup.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_backup.setMinimumHeight(36)
        self.btn_backup.clicked.connect(self.proses_backup)

        self.btn_restore = QPushButton("Restore Database")
        self.btn_restore.setProperty("variant", "secondary")
        self.btn_restore.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_restore.setMinimumHeight(36)
        self.btn_restore.clicked.connect(self.proses_restore)

        row_db.addWidget(self.btn_backup)
        row_db.addWidget(self.btn_restore)
        row_db.addStretch()
        lay_db.addLayout(row_db)
        layout.addWidget(card_db)

        # --- Tombol Simpan ---
        row_save = QHBoxLayout()
        row_save.addStretch()
        self.btn_simpan_config = QPushButton("Simpan Pengaturan")
        self.btn_simpan_config.setProperty("variant", "primary")
        self.btn_simpan_config.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_simpan_config.setMinimumHeight(40)
        self.btn_simpan_config.setMinimumWidth(180)
        self.btn_simpan_config.clicked.connect(self.simpan_pengaturan)
        row_save.addWidget(self.btn_simpan_config)
        layout.addLayout(row_save)

        layout.addStretch()

        body_row.addWidget(content, 1)
        body_row.addStretch()
        scroll.setWidget(scroll_body)
        outer_layout.addWidget(scroll)

        theme_manager.theme_changed.connect(self._sync_theme_buttons)
        self._sync_theme_buttons(theme_manager.mode)
        self.load_pengaturan()

    def _sync_theme_buttons(self, mode: str) -> None:
        self.btn_mode_light.setProperty("active", "true" if mode == "light" else "false")
        self.btn_mode_dark.setProperty("active", "true" if mode == "dark" else "false")
        repolish(self.btn_mode_light)
        repolish(self.btn_mode_dark)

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
        self.lbl_preview_logo.setText("Tanpa Logo")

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

            ai_cfg = ambil_ai_settings()
            self.input_gemini_key.setText(ai_cfg["api_key"])
            self.input_gemini_model.setText(ai_cfg["model"])

            self._sync_theme_buttons(theme_manager.mode)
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
            simpan_ai_settings(
                self.input_gemini_key.text(),
                self.input_gemini_model.text(),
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
            self.pengaturan_disimpan.emit()
            QMessageBox.information(
                self,
                "Berhasil",
                f"Profil toko dan pengaturan nota tersimpan.\n{msg}",
            )
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Gagal menyimpan pengaturan: {str(e)}")

    def proses_cek_koneksi_ai(self):
        api_key = self.input_gemini_key.text().strip()
        model = self.input_gemini_model.text().strip() or "gemini-2.5-flash-image"
        if not api_key:
            QMessageBox.information(self, "API Key Kosong", "Masukkan Gemini API Key terlebih dahulu.")
            return
        self.btn_test_ai.setEnabled(False)
        self.lbl_ai_test_status.setText("Memeriksa koneksi & kuota Gemini AI...")
        self._ai_test_worker = _AITestWorker(api_key, model)
        self._ai_test_worker.done.connect(self._on_test_ai_done)
        self._ai_test_worker.start()

    def _on_test_ai_done(self, ok: bool, msg: str):
        self.btn_test_ai.setEnabled(True)
        self.lbl_ai_test_status.setText("Koneksi AI aktif." if ok else "Koneksi AI belum siap.")
        if ok:
            QMessageBox.information(self, "Cek Koneksi AI", msg)
        else:
            QMessageBox.warning(self, "Cek Koneksi AI", msg)

    def proses_backup(self):
        try:
            db_asal = get_db_path()
            if not os.path.exists(db_asal):
                QMessageBox.warning(self, "Gagal", "Database utama tidak ditemukan.")
                return
            folder_tujuan = QFileDialog.getExistingDirectory(self, "Pilih Folder Simpan Backup")
            if folder_tujuan:
                shutil.copy2(db_asal, os.path.join(folder_tujuan, "backup_kasir_gorden.db"))
                QMessageBox.information(self, "Backup Sukses", "Salinan database berhasil disimpan.")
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
                    theme_manager.load_from_db()
                    theme_manager.set_theme(theme_manager.mode, persist=False)
                    self.load_pengaturan()
                    self.pengaturan_disimpan.emit()
                    QMessageBox.information(
                        self,
                        "Restore Sukses",
                        "Database berhasil dikembalikan dan dimigrasi.",
                    )
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Gagal restore: {str(e)}")

    def closeEvent(self, event):
        try:
            theme_manager.theme_changed.disconnect(self._sync_theme_buttons)
        except TypeError:
            pass
        super().closeEvent(event)
