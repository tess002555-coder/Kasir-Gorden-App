import sys
from PyQt6.QtWidgets import (
    QApplication,
    QWidget,
    QHBoxLayout,
    QVBoxLayout,
    QPushButton,
    QStackedWidget,
    QFrame,
    QLabel,
    QMessageBox,
)
from controllers.auth_controller import AuthController
from database.db import init_database
from views.dashboard_input import DashboardInput
from views.data_barang import DataBarang
from views.login_window import LoginWindow
from views.pengaturan_widget import PengaturanWidget
from views.riwayat_transaksi import RiwayatTransaksi


class MainWindow(QWidget):
    def __init__(self, logout_callback=None):
        super().__init__()
        self.logout_callback = logout_callback
        self.setWindowTitle("KasirGordenApp")
        self.resize(1100, 750)

        main_layout = QHBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # --- SIDEBAR KIRI ---
        self.sidebar_frame = QFrame()
        self.sidebar_frame.setFixedWidth(240)
        self.sidebar_frame.setStyleSheet("""
            QFrame {
                background-color: #0f172a;
                border-right: 1px solid #1e293b;
            }
        """)

        sidebar_layout = QVBoxLayout(self.sidebar_frame)
        sidebar_layout.setContentsMargins(15, 30, 15, 25)
        sidebar_layout.setSpacing(12)

        lbl_app_name = QLabel("✨ KasirGorden")
        lbl_app_name.setStyleSheet("""
            font-size: 20px;
            font-weight: 900;
            color: #38bdf8;
            border: none;
            margin-bottom: 20px;
        """)
        sidebar_layout.addWidget(lbl_app_name)

        self.btn_dashboard = QPushButton("🏠  Dashboard")
        self.btn_data_barang = QPushButton("📦  Data Barang")
        self.btn_riwayat = QPushButton("📜  Riwayat Transaksi")
        self.btn_pengaturan = QPushButton("⚙️  Pengaturan")
        self.btn_logout = QPushButton("🚪  Logout")

        nav_buttons = [
            self.btn_dashboard,
            self.btn_data_barang,
            self.btn_riwayat,
            self.btn_pengaturan,
        ]
        for btn in nav_buttons:
            btn.setStyleSheet("""
                QPushButton {
                    background-color: transparent;
                    color: #94a3b8;
                    padding: 12px 15px;
                    border-radius: 8px;
                    text-align: left;
                    font-size: 14px;
                    font-weight: bold;
                    border: none;
                }
                QPushButton:hover {
                    background-color: #1e293b;
                    color: #ffffff;
                    border-left: 4px solid #38bdf8;
                    border-top-left-radius: 4px;
                    border-bottom-left-radius: 4px;
                }
            """)
            sidebar_layout.addWidget(btn)

        sidebar_layout.addStretch()

        self.btn_logout.setStyleSheet("""
            QPushButton {
                background-color: #1e293b;
                color: #ef4444;
                padding: 12px 15px;
                border-radius: 8px;
                text-align: left;
                font-size: 14px;
                font-weight: bold;
                border: 1px solid transparent;
            }
            QPushButton:hover {
                background-color: #ef4444;
                color: #ffffff;
            }
        """)
        sidebar_layout.addWidget(self.btn_logout)

        # --- KONTEN KANAN ---
        self.pages = QStackedWidget()
        self.pages.setStyleSheet("background-color: #111827;")

        self.halaman_input = DashboardInput()
        self.halaman_riwayat = RiwayatTransaksi()
        self.halaman_barang = DataBarang()
        self.halaman_pengaturan = PengaturanWidget()

        self.halaman_input.transaksi_disimpan.connect(self.halaman_riwayat.muat_data_ke_tabel)

        self.pages.addWidget(self.halaman_input)
        self.pages.addWidget(self.halaman_riwayat)
        self.pages.addWidget(self.halaman_barang)
        self.pages.addWidget(self.halaman_pengaturan)

        self.btn_dashboard.clicked.connect(self.buka_halaman_dashboard)
        self.btn_data_barang.clicked.connect(self.buka_halaman_data_barang)
        self.btn_riwayat.clicked.connect(self.buka_halaman_riwayat)
        self.btn_pengaturan.clicked.connect(self.buka_halaman_pengaturan)
        self.btn_logout.clicked.connect(self.proses_logout)

        main_layout.addWidget(self.sidebar_frame)
        main_layout.addWidget(self.pages)

        self.buka_halaman_dashboard()

    def buka_halaman_dashboard(self):
        """Menampilkan dashboard dan merefresh otomatis pilihan dropdown barang."""
        self.pages.setCurrentIndex(0)
        self.halaman_input.muat_pilihan_barang()

    def buka_halaman_riwayat(self):
        self.pages.setCurrentIndex(1)
        self.halaman_riwayat.muat_data_ke_tabel()

    def buka_halaman_data_barang(self):
        self.pages.setCurrentIndex(2)
        self.halaman_barang.load_data()

    def buka_halaman_pengaturan(self):
        self.pages.setCurrentIndex(3)
        self.halaman_pengaturan.load_pengaturan()

    def proses_logout(self):
        if AuthController.is_login_required():
            konfirmasi = QMessageBox.question(
                self,
                "Konfirmasi Logout",
                "Apakah Anda yakin ingin logout?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if konfirmasi == QMessageBox.StandardButton.Yes and self.logout_callback:
                self.logout_callback()
        else:
            QMessageBox.information(
                self,
                "Informasi",
                "Username dan Password login belum diatur di Pengaturan. Fitur login tidak aktif.",
            )


class AppController:
    def __init__(self):
        self.login_win = None
        self.main_win = None

    def start(self):
        try:
            init_database()
        except Exception as e:
            print(f"Gagal menginisialisasi database: {e}")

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
    app = QApplication(sys.argv)
    controller = AppController()
    controller.start()
    sys.exit(app.exec())
