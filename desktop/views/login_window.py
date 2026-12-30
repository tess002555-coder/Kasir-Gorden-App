import os
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QIcon, QPalette, QPixmap
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)
from controllers.auth_controller import AuthController
from database.db import ambil_toko_settings, resolve_asset_path
from utils.theme import theme_manager


class LoginWindow(QWidget):
    """Halaman login bersih dengan dukungan Mode Terang dan Gelap."""

    def __init__(self, switch_to_main):
        super().__init__()
        self.switch_to_main = switch_to_main
        self.setObjectName("loginRoot")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setWindowTitle("Masuk — Kasir Gorden")
        ico_path = resolve_asset_path("assets/app_logo.ico")
        if ico_path and os.path.exists(ico_path):
            self.setWindowIcon(QIcon(ico_path))
        self.setFixedSize(440, 520)

        root_layout = QVBoxLayout(self)
        root_layout.setContentsMargins(24, 18, 24, 24)
        root_layout.setSpacing(0)

        # Baris atas: toggle tema minimalis
        top_bar = QHBoxLayout()
        top_bar.addStretch()
        self.btn_toggle_theme = QPushButton()
        self.btn_toggle_theme.setProperty("variant", "ghost")
        self.btn_toggle_theme.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_toggle_theme.clicked.connect(theme_manager.toggle)
        top_bar.addWidget(self.btn_toggle_theme)
        root_layout.addLayout(top_bar)

        root_layout.addStretch()

        # Kartu login
        self.login_box = QFrame()
        self.login_box.setProperty("card", "true")
        self.login_box.setFixedWidth(360)

        box_layout = QVBoxLayout(self.login_box)
        box_layout.setContentsMargins(32, 34, 32, 32)
        box_layout.setSpacing(0)

        store_name = ""
        try:
            store_name = ambil_toko_settings().get("nama_toko", "").strip()
        except Exception:
            pass

        header_row = QHBoxLayout()
        header_row.setContentsMargins(0, 0, 0, 0)
        header_row.setSpacing(12)

        self.lbl_login_logo = QLabel()
        self.lbl_login_logo.setFixedSize(44, 44)
        self.lbl_login_logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo_path = resolve_asset_path("assets/app_logo.png")
        if logo_path and os.path.exists(logo_path):
            pm = QPixmap(logo_path)
            if not pm.isNull():
                self.lbl_login_logo.setPixmap(
                    pm.scaled(
                        44,
                        44,
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                )

        title_col = QVBoxLayout()
        title_col.setContentsMargins(0, 0, 0, 0)
        title_col.setSpacing(2)

        title = QLabel(store_name or "Kasir Gorden")
        title.setProperty("role", "pageTitle")
        subtitle = QLabel("Masuk ke akun kasir untuk melanjutkan.")
        subtitle.setProperty("role", "pageSubtitle")
        subtitle.setWordWrap(True)

        title_col.addWidget(title)
        title_col.addWidget(subtitle)

        header_row.addWidget(self.lbl_login_logo, alignment=Qt.AlignmentFlag.AlignVCenter)
        header_row.addLayout(title_col, 1)
        box_layout.addLayout(header_row)

        box_layout.addSpacing(22)
        divider = QFrame()
        divider.setObjectName("hairline")
        box_layout.addWidget(divider)
        box_layout.addSpacing(20)

        lbl_user = QLabel("Username")
        lbl_user.setProperty("role", "fieldLabel")
        box_layout.addWidget(lbl_user)
        box_layout.addSpacing(6)

        self.user = QLineEdit()
        self.user.setPlaceholderText("Masukkan username")
        self.user.setMinimumHeight(38)
        self.user.returnPressed.connect(lambda: self.pw.setFocus())
        box_layout.addWidget(self.user)

        box_layout.addSpacing(14)

        lbl_pw = QLabel("Password")
        lbl_pw.setProperty("role", "fieldLabel")
        box_layout.addWidget(lbl_pw)
        box_layout.addSpacing(6)

        self.pw = QLineEdit()
        self.pw.setPlaceholderText("Masukkan password")
        self.pw.setEchoMode(QLineEdit.EchoMode.Password)
        self.pw.setMinimumHeight(38)
        self.pw.returnPressed.connect(self.process_login)
        box_layout.addWidget(self.pw)

        box_layout.addSpacing(22)

        self.btn = QPushButton("Masuk")
        self.btn.setProperty("variant", "primary")
        self.btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn.setMinimumHeight(40)
        self.btn.clicked.connect(self.process_login)
        box_layout.addWidget(self.btn)

        root_layout.addWidget(self.login_box, alignment=Qt.AlignmentFlag.AlignCenter)
        root_layout.addStretch()

        footer = QLabel("Kasir Gorden · Aplikasi Desktop")
        footer.setProperty("role", "muted")
        footer.setAlignment(Qt.AlignmentFlag.AlignCenter)
        root_layout.addWidget(footer)

        theme_manager.theme_changed.connect(self._on_theme_changed)
        self._on_theme_changed(theme_manager.mode)

    def _on_theme_changed(self, mode: str) -> None:
        self.btn_toggle_theme.setText("Mode Terang" if mode == "dark" else "Mode Gelap")
        placeholder_color = QColor(theme_manager.tokens()["text_muted"])
        for field in (self.user, self.pw):
            pal = field.palette()
            pal.setColor(QPalette.ColorRole.PlaceholderText, placeholder_color)
            field.setPalette(pal)

    def closeEvent(self, event):
        try:
            theme_manager.theme_changed.disconnect(self._on_theme_changed)
        except TypeError:
            pass
        super().closeEvent(event)

    def process_login(self):
        username_input = self.user.text().strip()
        password_input = self.pw.text().strip()

        success, message = AuthController.login(username_input, password_input)
        if success:
            self.switch_to_main()
        else:
            QMessageBox.warning(self, "Login Gagal", message)
