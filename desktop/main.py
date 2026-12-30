import ctypes
import os
import sys
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QIcon, QPixmap
from PyQt6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)
from controllers.auth_controller import AuthController
from database.db import ambil_toko_settings, init_database, resolve_asset_path


def get_app_icon() -> QIcon:
    """Mengambil ikon aplikasi multi-resolusi (fallback ke PNG)."""
    for rel in ("assets/app_logo.ico", "assets/app_logo.png"):
        path = resolve_asset_path(rel)
        if path and os.path.exists(path):
            return QIcon(path)
    return QIcon()


def get_logo_pixmap(size: int) -> QPixmap:
    """Mengambil QPixmap logo aplikasi dengan smoothing tajam."""
    path = resolve_asset_path("assets/app_logo.png")
    if not path or not os.path.exists(path):
        return QPixmap()
    pm = QPixmap(path)
    if pm.isNull():
        return QPixmap()
    return pm.scaled(
        size,
        size,
        Qt.AspectRatioMode.KeepAspectRatio,
        Qt.TransformationMode.SmoothTransformation,
    )
from utils.theme import repolish, theme_manager
from views.dashboard_input import DashboardInput
from views.data_barang import DataBarang
from views.login_window import LoginWindow
from views.pengaturan_widget import PengaturanWidget
from views.riwayat_transaksi import RiwayatTransaksi
from views.simulasi_foto import SimulasiFotoWidget


class MainWindow(QWidget):
    def __init__(self, logout_callback=None):
        super().__init__()
        self.logout_callback = logout_callback
        self.setObjectName("rootWindow")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setWindowTitle("Kasir Gorden App")
        self.setWindowIcon(get_app_icon())
        self.resize(1200, 780)
        self.setMinimumSize(980, 640)

        main_layout = QHBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # --- Sidebar Kiri ---
        self.sidebar_frame = QFrame()
        self.sidebar_frame.setObjectName("sidebarFrame")
        self.sidebar_frame.setFixedWidth(224)

        sidebar_layout = QVBoxLayout(self.sidebar_frame)
        sidebar_layout.setContentsMargins(14, 24, 14, 18)
        sidebar_layout.setSpacing(4)

        # Identitas brand
        brand_box = QHBoxLayout()
        brand_box.setContentsMargins(8, 0, 8, 14)
        brand_box.setSpacing(10)

        self.lbl_app_logo = QLabel()
        self.lbl_app_logo.setFixedSize(36, 36)
        self.lbl_app_logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo_pm = get_logo_pixmap(36)
        if not logo_pm.isNull():
            self.lbl_app_logo.setPixmap(logo_pm)

        brand_text = QVBoxLayout()
        brand_text.setContentsMargins(0, 0, 0, 0)
        brand_text.setSpacing(1)

        lbl_app_name = QLabel("Kasir Gorden App")
        lbl_app_name.setProperty("role", "brandTitle")
        self.lbl_store_sub = QLabel("Sistem Kasir")
        self.lbl_store_sub.setProperty("role", "brandSub")
        self.lbl_store_sub.setWordWrap(True)

        brand_text.addWidget(lbl_app_name)
        brand_text.addWidget(self.lbl_store_sub)

        brand_box.addWidget(self.lbl_app_logo, alignment=Qt.AlignmentFlag.AlignVCenter)
        brand_box.addLayout(brand_text, 1)
        sidebar_layout.addLayout(brand_box)

        top_line = QFrame()
        top_line.setObjectName("hairline")
        sidebar_layout.addWidget(top_line)
        sidebar_layout.addSpacing(12)

        # Navigasi utama (tanpa emoji)
        self.btn_dashboard = QPushButton("Pesanan Baru")
        self.btn_data_barang = QPushButton("Data Barang")
        self.btn_riwayat = QPushButton("Riwayat Transaksi")
        self.btn_simulasi = QPushButton("Simulasi Foto")
        self.btn_pengaturan = QPushButton("Pengaturan")

        self.nav_buttons = [
            self.btn_dashboard,
            self.btn_data_barang,
            self.btn_riwayat,
            self.btn_simulasi,
            self.btn_pengaturan,
        ]
        for btn in self.nav_buttons:
            btn.setProperty("nav", "true")
            btn.setProperty("active", "false")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.setMinimumHeight(38)
            sidebar_layout.addWidget(btn)

        sidebar_layout.addStretch()

        bottom_line = QFrame()
        bottom_line.setObjectName("hairline")
        sidebar_layout.addWidget(bottom_line)
        sidebar_layout.addSpacing(12)

        # Segmented switcher tema Terang / Gelap
        lbl_tema = QLabel("Tampilan")
        lbl_tema.setProperty("role", "fieldLabel")
        lbl_tema.setContentsMargins(4, 0, 0, 4)
        sidebar_layout.addWidget(lbl_tema)

        seg_box = QFrame()
        seg_box.setObjectName("segContainer")
        seg_layout = QHBoxLayout(seg_box)
        seg_layout.setContentsMargins(3, 3, 3, 3)
        seg_layout.setSpacing(2)

        self.btn_theme_light = QPushButton("Terang")
        self.btn_theme_dark = QPushButton("Gelap")
        for b, mode_name in ((self.btn_theme_light, "light"), (self.btn_theme_dark, "dark")):
            b.setProperty("seg", "true")
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _checked, m=mode_name: theme_manager.set_theme(m))
            seg_layout.addWidget(b)
        sidebar_layout.addWidget(seg_box)

        sidebar_layout.addSpacing(10)

        # Tombol keluar
        self.btn_logout = QPushButton("Keluar")
        self.btn_logout.setProperty("variant", "dangerSoft")
        self.btn_logout.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_logout.setMinimumHeight(36)
        sidebar_layout.addWidget(self.btn_logout)

        # --- Konten Kanan ---
        self.pages = QStackedWidget()
        self.pages.setObjectName("pageRoot")

        self.halaman_input = DashboardInput()
        self.halaman_riwayat = RiwayatTransaksi()
        self.halaman_barang = DataBarang()
        self.halaman_pengaturan = PengaturanWidget()
        self.halaman_simulasi = SimulasiFotoWidget()

        self.halaman_input.transaksi_disimpan.connect(self.halaman_riwayat.muat_data_ke_tabel)
        self.halaman_pengaturan.pengaturan_disimpan.connect(self.refresh_brand_subtitle)

        self.pages.addWidget(self.halaman_input)       # 0
        self.pages.addWidget(self.halaman_riwayat)     # 1
        self.pages.addWidget(self.halaman_barang)      # 2
        self.pages.addWidget(self.halaman_pengaturan)  # 3
        self.pages.addWidget(self.halaman_simulasi)    # 4

        self.btn_dashboard.clicked.connect(self.buka_halaman_dashboard)
        self.btn_data_barang.clicked.connect(self.buka_halaman_data_barang)
        self.btn_riwayat.clicked.connect(self.buka_halaman_riwayat)
        self.btn_simulasi.clicked.connect(self.buka_halaman_simulasi)
        self.btn_pengaturan.clicked.connect(self.buka_halaman_pengaturan)
        self.btn_logout.clicked.connect(self.proses_logout)

        main_layout.addWidget(self.sidebar_frame)
        main_layout.addWidget(self.pages, 1)

        theme_manager.theme_changed.connect(self._sync_theme_buttons)
        self._sync_theme_buttons(theme_manager.mode)
        self.refresh_brand_subtitle()
        self.buka_halaman_dashboard()

    def _sync_theme_buttons(self, mode: str) -> None:
        self.btn_theme_light.setProperty("active", "true" if mode == "light" else "false")
        self.btn_theme_dark.setProperty("active", "true" if mode == "dark" else "false")
        repolish(self.btn_theme_light)
        repolish(self.btn_theme_dark)

    def _set_active_nav(self, active_btn: QPushButton) -> None:
        for btn in self.nav_buttons:
            btn.setProperty("active", "true" if btn is active_btn else "false")
            repolish(btn)

    def refresh_brand_subtitle(self) -> None:
        try:
            nama_toko = ambil_toko_settings().get("nama_toko", "").strip()
            self.lbl_store_sub.setText(nama_toko if nama_toko else "Sistem Kasir")
        except Exception:
            self.lbl_store_sub.setText("Sistem Kasir")

    def buka_halaman_dashboard(self):
        self.pages.setCurrentIndex(0)
        self._set_active_nav(self.btn_dashboard)
        self.halaman_input.muat_pilihan_barang()

    def buka_halaman_riwayat(self):
        self.pages.setCurrentIndex(1)
        self._set_active_nav(self.btn_riwayat)
        self.halaman_riwayat.muat_data_ke_tabel()

    def buka_halaman_data_barang(self):
        self.pages.setCurrentIndex(2)
        self._set_active_nav(self.btn_data_barang)
        self.halaman_barang.load_data()

    def buka_halaman_simulasi(self):
        self.pages.setCurrentIndex(4)
        self._set_active_nav(self.btn_simulasi)
        self.halaman_simulasi.muat_daftar_barang()

    def buka_halaman_pengaturan(self):
        self.pages.setCurrentIndex(3)
        self._set_active_nav(self.btn_pengaturan)
        self.halaman_pengaturan.load_pengaturan()

    def proses_logout(self):
        if AuthController.is_login_required():
            konfirmasi = QMessageBox.question(
                self,
                "Konfirmasi Keluar",
                "Apakah Anda yakin ingin keluar ke halaman login?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if konfirmasi == QMessageBox.StandardButton.Yes and self.logout_callback:
                self.logout_callback()
        else:
            QMessageBox.information(
                self,
                "Informasi",
                "Login belum diaktifkan di menu Pengaturan.",
            )

    def closeEvent(self, event):
        try:
            theme_manager.theme_changed.disconnect(self._sync_theme_buttons)
        except TypeError:
            pass
        super().closeEvent(event)


class AppController:
    def __init__(self):
        self.login_win = None
        self.main_win = None

    def start(self):
        try:
            init_database()
        except Exception as e:
            print(f"Gagal menginisialisasi database: {e}")

        theme_manager.load_from_db()
        theme_manager.set_theme(theme_manager.mode, persist=False)

        if AuthController.is_login_required():
            self.show_login()
        else:
            self.show_main()

    def show_login(self):
        self.login_win = LoginWindow(self.handle_login_success)
        self.login_win.show()
        if self.main_win:
            self.main_win.close()
            self.main_win = None

    def handle_login_success(self):
        self.show_main()
        if self.login_win:
            self.login_win.close()
            self.login_win = None

    def show_main(self):
        self.main_win = MainWindow(self.show_login)
        self.main_win.show()


if __name__ == "__main__":
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("KasirGorden.Desktop.App")
    except Exception:
        pass
    app = QApplication(sys.argv)
    app.setWindowIcon(get_app_icon())
    controller = AppController()
    controller.start()
    sys.exit(app.exec())
