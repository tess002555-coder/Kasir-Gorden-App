import os
from PyQt6.QtCore import QObject, pyqtSignal
from PyQt6.QtGui import QColor, QPalette
from PyQt6.QtWidgets import QApplication, QWidget
from database.db import ambil_theme_mode, simpan_theme_mode

_ASSETS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")


def _asset_url(filename: str) -> str:
    return os.path.join(_ASSETS_DIR, filename).replace("\\", "/")

THEMES = {
    "light": {
        "bg_canvas": "#F6F6F3",
        "bg_sidebar": "#ECECE8",
        "bg_card": "#FFFFFF",
        "bg_subtle": "#F2F2EE",
        "bg_input": "#FFFFFF",
        "bg_hover": "#E8E8E3",
        "bg_active_nav": "#DFEAE5",
        "border": "#DEDED8",
        "border_strong": "#C7C7C0",
        "text_primary": "#1B1D1C",
        "text_secondary": "#575B58",
        "text_muted": "#828683",
        "accent": "#2C594C",
        "accent_hover": "#22463C",
        "accent_pressed": "#1A372F",
        "accent_text": "#FFFFFF",
        "accent_soft_text": "#21463B",
        "danger": "#A63A34",
        "danger_hover": "#8B2F2A",
        "danger_soft_bg": "#F9EAE9",
        "danger_soft_border": "#E8C6C4",
        "money": "#214D40",
        "table_alt": "#FAFAF8",
        "selection_bg": "#DCE7E2",
        "selection_text": "#172B25",
        "scroll_handle": "#CBCBC4",
        "scroll_handle_hover": "#B2B2AA",
    },
    "dark": {
        "bg_canvas": "#151716",
        "bg_sidebar": "#1A1D1C",
        "bg_card": "#1F2321",
        "bg_subtle": "#262B29",
        "bg_input": "#171A19",
        "bg_hover": "#292F2C",
        "bg_active_nav": "#23332E",
        "border": "#2E3431",
        "border_strong": "#404844",
        "text_primary": "#ECEEEB",
        "text_secondary": "#A1A8A4",
        "text_muted": "#747C77",
        "accent": "#3D6E5F",
        "accent_hover": "#4A8070",
        "accent_pressed": "#325C4F",
        "accent_text": "#FFFFFF",
        "accent_soft_text": "#CFE3DC",
        "danger": "#B84C46",
        "danger_hover": "#9D3D38",
        "danger_soft_bg": "#311F1E",
        "danger_soft_border": "#573532",
        "money": "#86B8A6",
        "table_alt": "#232725",
        "selection_bg": "#283C35",
        "selection_text": "#F0F5F2",
        "scroll_handle": "#39413D",
        "scroll_handle_hover": "#4D5752",
    },
}


def build_stylesheet(mode: str) -> str:
    """Membangun stylesheet QSS bersih untuk mode 'light' atau 'dark'."""
    is_dark = mode == "dark"
    t = THEMES["dark" if is_dark else "light"]
    chevron_url = _asset_url("chevron_dark.svg" if is_dark else "chevron_light.svg")
    check_url = _asset_url("check.svg")
    return f"""
        * {{
            font-family: "Segoe UI", "Inter", sans-serif;
            font-size: 13px;
        }}

        QWidget {{
            color: {t["text_primary"]};
            background-color: transparent;
        }}

        QMainWindow, QDialog, QWidget#rootWindow, QWidget#pageRoot, QWidget#loginRoot {{
            background-color: {t["bg_canvas"]};
            color: {t["text_primary"]};
        }}

        QFrame#sidebarFrame {{
            background-color: {t["bg_sidebar"]};
            border-right: 1px solid {t["border"]};
        }}

        QFrame#orderFooter {{
            background-color: {t["bg_card"]};
            border-top: 1px solid {t["border"]};
        }}

        QFrame[card="true"] {{
            background-color: {t["bg_card"]};
            border: 1px solid {t["border"]};
            border-radius: 8px;
        }}

        QFrame[subcard="true"] {{
            background-color: {t["bg_subtle"]};
            border: 1px solid {t["border"]};
            border-radius: 8px;
        }}

        QFrame#hairline {{
            background-color: {t["border"]};
            border: none;
            max-height: 1px;
            min-height: 1px;
        }}

        /* --- Typography Roles --- */
        QLabel {{
            background-color: transparent;
            border: none;
            color: {t["text_primary"]};
        }}

        QLabel[role="brandTitle"] {{
            font-size: 16px;
            font-weight: 700;
            color: {t["text_primary"]};
        }}

        QLabel[role="brandSub"] {{
            font-size: 12px;
            font-weight: 400;
            color: {t["text_secondary"]};
        }}

        QLabel[role="pageTitle"] {{
            font-size: 20px;
            font-weight: 700;
            color: {t["text_primary"]};
        }}

        QLabel[role="pageSubtitle"] {{
            font-size: 13px;
            font-weight: 400;
            color: {t["text_secondary"]};
        }}

        QLabel[role="sectionTitle"] {{
            font-size: 13px;
            font-weight: 600;
            color: {t["text_primary"]};
        }}

        QLabel[role="fieldLabel"] {{
            font-size: 12px;
            font-weight: 500;
            color: {t["text_secondary"]};
        }}

        QLabel[role="muted"] {{
            font-size: 12px;
            color: {t["text_muted"]};
        }}

        QLabel[role="money"] {{
            font-size: 22px;
            font-weight: 700;
            color: {t["money"]};
        }}

        QLabel[role="statValue"] {{
            font-size: 20px;
            font-weight: 700;
            color: {t["text_primary"]};
        }}

        QLabel[role="statValueMoney"] {{
            font-size: 20px;
            font-weight: 700;
            color: {t["money"]};
        }}

        QLabel[role="statLabel"] {{
            font-size: 12px;
            font-weight: 500;
            color: {t["text_secondary"]};
        }}

        QLabel#logoPreview {{
            background-color: {t["bg_subtle"]};
            border: 1px dashed {t["border_strong"]};
            border-radius: 8px;
            color: {t["text_muted"]};
            font-size: 11px;
        }}

        QLabel#tableCorner {{
            background-color: {t["bg_subtle"]};
            color: {t["text_secondary"]};
            font-size: 12px;
            font-weight: 600;
            border-right: 1px solid {t["border"]};
            border-bottom: 1px solid {t["border"]};
        }}

        /* --- Sidebar Navigation --- */
        QPushButton[nav="true"] {{
            background-color: transparent;
            color: {t["text_secondary"]};
            border: none;
            border-left: 3px solid transparent;
            border-radius: 6px;
            padding: 9px 12px;
            text-align: left;
            font-size: 13px;
            font-weight: 500;
        }}

        QPushButton[nav="true"]:hover {{
            background-color: {t["bg_hover"]};
            color: {t["text_primary"]};
        }}

        QPushButton[nav="true"][active="true"] {{
            background-color: {t["bg_active_nav"]};
            color: {t["accent_soft_text"]};
            border-left: 3px solid {t["accent"]};
            font-weight: 600;
        }}

        /* --- Room List Items --- */
        QPushButton[roomItem="true"] {{
            background-color: transparent;
            color: {t["text_secondary"]};
            border: 1px solid transparent;
            border-left: 3px solid transparent;
            border-radius: 6px;
            padding: 8px 10px;
            text-align: left;
            font-size: 13px;
            font-weight: 500;
        }}

        QPushButton[roomItem="true"]:hover {{
            background-color: {t["bg_hover"]};
            color: {t["text_primary"]};
        }}

        QPushButton[roomItem="true"][active="true"] {{
            background-color: {t["bg_active_nav"]};
            color: {t["accent_soft_text"]};
            border: 1px solid {t["border"]};
            border-left: 3px solid {t["accent"]};
            font-weight: 600;
        }}

        /* --- Segmented Control --- */
        QFrame#segContainer {{
            background-color: {t["bg_subtle"]};
            border: 1px solid {t["border"]};
            border-radius: 6px;
        }}

        QPushButton[seg="true"] {{
            background-color: transparent;
            color: {t["text_secondary"]};
            border: none;
            border-radius: 5px;
            padding: 6px 10px;
            font-size: 12px;
            font-weight: 500;
        }}

        QPushButton[seg="true"]:hover {{
            color: {t["text_primary"]};
        }}

        QPushButton[seg="true"][active="true"] {{
            background-color: {t["bg_card"]};
            color: {t["text_primary"]};
            border: 1px solid {t["border_strong"]};
            font-weight: 600;
        }}

        /* --- Action Buttons --- */
        QPushButton[variant="primary"] {{
            background-color: {t["accent"]};
            color: {t["accent_text"]};
            border: 1px solid {t["accent"]};
            border-radius: 6px;
            padding: 8px 16px;
            font-weight: 600;
        }}

        QPushButton[variant="primary"]:hover {{
            background-color: {t["accent_hover"]};
            border-color: {t["accent_hover"]};
        }}

        QPushButton[variant="primary"]:pressed {{
            background-color: {t["accent_pressed"]};
            border-color: {t["accent_pressed"]};
        }}

        QPushButton[variant="primary"]:disabled {{
            background-color: {t["border_strong"]};
            border-color: {t["border_strong"]};
            color: {t["text_muted"]};
        }}

        QPushButton[variant="secondary"] {{
            background-color: {t["bg_card"]};
            color: {t["text_primary"]};
            border: 1px solid {t["border_strong"]};
            border-radius: 6px;
            padding: 8px 14px;
            font-weight: 500;
        }}

        QPushButton[variant="secondary"]:hover {{
            background-color: {t["bg_hover"]};
        }}

        QPushButton[variant="secondary"]:disabled {{
            color: {t["text_muted"]};
            border-color: {t["border"]};
        }}

        QPushButton[variant="danger"] {{
            background-color: {t["danger"]};
            color: #FFFFFF;
            border: 1px solid {t["danger"]};
            border-radius: 6px;
            padding: 8px 14px;
            font-weight: 600;
        }}

        QPushButton[variant="danger"]:hover {{
            background-color: {t["danger_hover"]};
            border-color: {t["danger_hover"]};
        }}

        QPushButton[variant="dangerSoft"] {{
            background-color: {t["danger_soft_bg"]};
            color: {t["danger"]};
            border: 1px solid {t["danger_soft_border"]};
            border-radius: 6px;
            padding: 7px 12px;
            font-weight: 500;
        }}

        QPushButton[variant="dangerSoft"]:hover {{
            background-color: {t["danger"]};
            border-color: {t["danger"]};
            color: #FFFFFF;
        }}

        QPushButton[variant="ghost"] {{
            background-color: transparent;
            color: {t["text_secondary"]};
            border: 1px solid transparent;
            border-radius: 6px;
            padding: 7px 10px;
            font-size: 12px;
            font-weight: 500;
        }}

        QPushButton[variant="ghost"]:hover {{
            background-color: {t["bg_hover"]};
            color: {t["text_primary"]};
        }}

        QPushButton[compact="true"] {{
            padding: 3px 10px;
            font-size: 12px;
        }}

        /* --- Category Tabs & Visual Product Cards (Simulasi Foto) --- */
        QPushButton[catTab="true"] {{
            background-color: {t["bg_subtle"]};
            color: {t["text_secondary"]};
            border: 1px solid {t["border"]};
            border-radius: 6px;
            padding: 6px 4px;
            font-size: 12px;
            font-weight: 500;
        }}

        QPushButton[catTab="true"]:hover {{
            background-color: {t["bg_hover"]};
            color: {t["text_primary"]};
        }}

        QPushButton[catTab="true"][active="true"] {{
            background-color: {t["bg_active_nav"]};
            color: {t["accent_soft_text"]};
            border: 1.5px solid {t["accent"]};
            font-weight: 600;
        }}

        QFrame[productCard="true"] {{
            background-color: {t["bg_subtle"]};
            border: 1px solid {t["border"]};
            border-radius: 8px;
        }}

        QFrame[productCard="true"]:hover {{
            background-color: {t["bg_hover"]};
            border-color: {t["border_strong"]};
        }}

        QFrame[productCard="true"][selected="true"] {{
            background-color: {t["bg_active_nav"]};
            border: 2px solid {t["accent"]};
        }}

        /* --- Inputs --- */
        QLineEdit, QTextEdit {{
            background-color: {t["bg_input"]};
            color: {t["text_primary"]};
            border: 1px solid {t["border_strong"]};
            border-radius: 6px;
            padding: 7px 10px;
            selection-background-color: {t["selection_bg"]};
            selection-color: {t["selection_text"]};
        }}

        QLineEdit:focus, QTextEdit:focus {{
            border: 1px solid {t["accent"]};
        }}

        QLineEdit:disabled, QTextEdit:disabled {{
            background-color: {t["bg_subtle"]};
            color: {t["text_muted"]};
            border-color: {t["border"]};
        }}

        QComboBox {{
            background-color: {t["bg_input"]};
            color: {t["text_primary"]};
            border: 1px solid {t["border_strong"]};
            border-radius: 6px;
            padding: 7px 10px;
            min-height: 20px;
        }}

        QComboBox:focus, QComboBox:on {{
            border: 1px solid {t["accent"]};
        }}

        QComboBox:disabled {{
            background-color: {t["bg_subtle"]};
            color: {t["text_muted"]};
            border-color: {t["border"]};
        }}

        QComboBox::drop-down {{
            subcontrol-origin: padding;
            subcontrol-position: top right;
            width: 26px;
            border: none;
        }}

        QComboBox::down-arrow {{
            image: url("{chevron_url}");
            width: 12px;
            height: 12px;
        }}

        QComboBox QAbstractItemView {{
            background-color: {t["bg_card"]};
            color: {t["text_primary"]};
            border: 1px solid {t["border_strong"]};
            selection-background-color: {t["selection_bg"]};
            selection-color: {t["selection_text"]};
            outline: none;
            padding: 4px;
        }}

        /* --- Checkbox --- */
        QCheckBox {{
            color: {t["text_primary"]};
            spacing: 8px;
            font-weight: 500;
        }}

        QCheckBox::indicator {{
            width: 16px;
            height: 16px;
            border-radius: 4px;
            border: 1px solid {t["border_strong"]};
            background-color: {t["bg_input"]};
        }}

        QCheckBox::indicator:checked {{
            background-color: {t["accent"]};
            border-color: {t["accent"]};
            image: url("{check_url}");
        }}

        /* --- Table --- */
        QTableWidget {{
            background-color: {t["bg_card"]};
            alternate-background-color: {t["table_alt"]};
            color: {t["text_primary"]};
            gridline-color: {t["border"]};
            border: 1px solid {t["border"]};
            border-radius: 8px;
            outline: none;
        }}

        QTableWidget::item {{
            padding: 6px 10px;
            border: none;
        }}

        QTableWidget::item:selected {{
            background-color: {t["selection_bg"]};
            color: {t["selection_text"]};
        }}

        QHeaderView::section {{
            background-color: {t["bg_subtle"]};
            color: {t["text_secondary"]};
            font-size: 12px;
            font-weight: 600;
            padding: 8px 10px;
            border: none;
            border-right: 1px solid {t["border"]};
            border-bottom: 1px solid {t["border"]};
        }}

        QHeaderView::section:vertical {{
            background-color: {t["bg_subtle"]};
            color: {t["text_muted"]};
            font-size: 12px;
            font-weight: 500;
            border: none;
            border-right: 1px solid {t["border"]};
            border-bottom: 1px solid {t["border"]};
        }}

        QTableCornerButton::section {{
            background-color: {t["bg_subtle"]};
            border: none;
            border-right: 1px solid {t["border"]};
            border-bottom: 1px solid {t["border"]};
        }}

        /* --- Scroll Area & Scrollbars --- */
        QScrollArea {{
            background-color: transparent;
            border: none;
        }}

        QScrollArea > QWidget > QWidget {{
            background-color: transparent;
        }}

        QScrollBar:vertical {{
            background-color: transparent;
            width: 8px;
            margin: 2px;
        }}

        QScrollBar::handle:vertical {{
            background-color: {t["scroll_handle"]};
            border-radius: 4px;
            min-height: 28px;
        }}

        QScrollBar::handle:vertical:hover {{
            background-color: {t["scroll_handle_hover"]};
        }}

        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
        QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
            background: none;
            height: 0px;
        }}

        QScrollBar:horizontal {{
            background-color: transparent;
            height: 8px;
            margin: 2px;
        }}

        QScrollBar::handle:horizontal {{
            background-color: {t["scroll_handle"]};
            border-radius: 4px;
            min-width: 28px;
        }}

        QScrollBar::handle:horizontal:hover {{
            background-color: {t["scroll_handle_hover"]};
        }}

        QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal,
        QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
            background: none;
            width: 0px;
        }}

        /* --- Menus & Message Boxes --- */
        QMenu {{
            background-color: {t["bg_card"]};
            color: {t["text_primary"]};
            border: 1px solid {t["border_strong"]};
            border-radius: 6px;
            padding: 4px;
        }}

        QMenu::item {{
            padding: 7px 18px;
            border-radius: 4px;
        }}

        QMenu::item:selected {{
            background-color: {t["selection_bg"]};
            color: {t["selection_text"]};
        }}

        QMenu::separator {{
            height: 1px;
            background-color: {t["border"]};
            margin: 4px 8px;
        }}

        QMessageBox {{
            background-color: {t["bg_card"]};
            color: {t["text_primary"]};
        }}

        QMessageBox QLabel {{
            color: {t["text_primary"]};
            background-color: transparent;
        }}

        /* --- Sliders & List Widget (Simulasi Foto) --- */
        QSlider::groove:horizontal {{
            border: none;
            height: 4px;
            background-color: {t["border_strong"]};
            border-radius: 2px;
        }}

        QSlider::sub-page:horizontal {{
            background-color: {t["accent"]};
            border-radius: 2px;
        }}

        QSlider::handle:horizontal {{
            background-color: {t["accent"]};
            border: 2px solid {t["bg_card"]};
            width: 14px;
            height: 14px;
            margin: -6px 0;
            border-radius: 7px;
        }}

        QSlider::handle:horizontal:hover {{
            background-color: {t["accent_hover"]};
        }}

        QListWidget {{
            background-color: {t["bg_subtle"]};
            color: {t["text_primary"]};
            border: 1px solid {t["border"]};
            border-radius: 6px;
            outline: none;
            padding: 3px;
        }}

        QListWidget::item {{
            padding: 6px 8px;
            border-radius: 4px;
        }}

        QListWidget::item:selected {{
            background-color: {t["selection_bg"]};
            color: {t["selection_text"]};
        }}

        QListWidget::item:hover {{
            background-color: {t["bg_hover"]};
        }}
    """


def repolish(widget: QWidget) -> None:
    """Memaksa Qt menerapkan ulang stylesheet setelah dynamic property berubah."""
    style = widget.style()
    if style is not None:
        style.unpolish(widget)
        style.polish(widget)
    widget.update()


class ThemeManager(QObject):
    """Pengelola tema Terang/Gelap terpusat untuk aplikasi desktop."""

    theme_changed = pyqtSignal(str)

    def __init__(self):
        super().__init__()
        self._mode = "light"

    @property
    def mode(self) -> str:
        return self._mode

    def tokens(self) -> dict:
        return THEMES[self._mode]

    def load_from_db(self) -> str:
        try:
            self._mode = ambil_theme_mode()
        except Exception as e:
            print(f"[Theme] Gagal memuat preferensi tema: {e}")
            self._mode = "light"
        return self._mode

    def apply_palette(self, app: QApplication) -> None:
        t = self.tokens()
        pal = app.palette()
        pal.setColor(QPalette.ColorRole.Window, QColor(t["bg_canvas"]))
        pal.setColor(QPalette.ColorRole.WindowText, QColor(t["text_primary"]))
        pal.setColor(QPalette.ColorRole.Base, QColor(t["bg_input"]))
        pal.setColor(QPalette.ColorRole.AlternateBase, QColor(t["table_alt"]))
        pal.setColor(QPalette.ColorRole.Text, QColor(t["text_primary"]))
        pal.setColor(QPalette.ColorRole.PlaceholderText, QColor(t["text_muted"]))
        pal.setColor(QPalette.ColorRole.Button, QColor(t["bg_card"]))
        pal.setColor(QPalette.ColorRole.ButtonText, QColor(t["text_primary"]))
        pal.setColor(QPalette.ColorRole.Highlight, QColor(t["selection_bg"]))
        pal.setColor(QPalette.ColorRole.HighlightedText, QColor(t["selection_text"]))
        app.setPalette(pal)

    def set_theme(self, mode: str, persist: bool = True) -> None:
        normalized = "dark" if str(mode).strip().lower() == "dark" else "light"
        self._mode = normalized
        app = QApplication.instance()
        if app is not None:
            self.apply_palette(app)
            app.setStyleSheet(build_stylesheet(normalized))
        if persist:
            try:
                simpan_theme_mode(normalized)
            except Exception as e:
                print(f"[Theme] Gagal menyimpan preferensi tema: {e}")
        self.theme_changed.emit(normalized)

    def toggle(self) -> str:
        next_mode = "dark" if self._mode == "light" else "light"
        self.set_theme(next_mode, persist=True)
        return next_mode


theme_manager = ThemeManager()
