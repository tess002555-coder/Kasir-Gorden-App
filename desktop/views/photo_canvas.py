"""
photo_canvas.py
───────────────
Canvas interaktif PyQt6 untuk mengedit posisi dan ukuran layer gorden di atas foto ruangan.
Mendukung klik pilih layer, drag geser posisi, dan 8 handle resize.
"""

from PyQt6.QtCore import QPointF, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QImage, QPainter, QPen, QPixmap
from PyQt6.QtWidgets import QWidget
from PIL import Image
from utils.curtain_renderer import compose_simulation, render_curtain_layer
from utils.theme import theme_manager


def _pil_to_qpixmap(img: Image.Image) -> QPixmap:
    """Konversi aman PIL.Image (RGB/RGBA) ke QPixmap dengan copy data memori."""
    rgba = img.convert("RGBA")
    data = rgba.tobytes("raw", "RGBA")
    qimg = QImage(data, rgba.width, rgba.height, rgba.width * 4, QImage.Format.Format_RGBA8888).copy()
    return QPixmap.fromImage(qimg)


class PhotoEditorCanvas(QWidget):
    """Canvas drag & resize layer gorden di atas foto ruangan klien."""

    layer_selected = pyqtSignal(int)
    layers_changed = pyqtSignal()

    HANDLE_SIZE = 8.0
    MIN_SIZE = 0.04

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(460, 380)
        self.setMouseTracking(True)

        self.room_image: Image.Image | None = None
        self.room_pixmap: QPixmap | None = None
        self.ai_image: Image.Image | None = None
        self.ai_pixmap: QPixmap | None = None
        self.show_ai_result: bool = False

        self.layers: list[dict] = []
        self.selected_index: int = -1
        self.is_animating: bool = False
        self._layer_cache: dict[tuple, QPixmap] = {}

        # State drag/resize
        self._drag_mode: str | None = None  # "move" atau nama handle ("tl","t","tr","r","br","b","bl","l")
        self._drag_start_pos: QPointF = QPointF()
        self._drag_orig_rect: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)
        self._img_rect: QRectF = QRectF()

        theme_manager.theme_changed.connect(lambda _m: self.update())

    def set_room_image(self, img: Image.Image | None) -> None:
        self.room_image = img.convert("RGB") if img is not None else None
        self.room_pixmap = _pil_to_qpixmap(self.room_image) if self.room_image is not None else None
        self.ai_image = None
        self.ai_pixmap = None
        self.show_ai_result = False
        self._layer_cache.clear()
        self.update()

    def set_ai_image(self, img: Image.Image | None) -> None:
        self.ai_image = img.convert("RGB") if img is not None else None
        self.ai_pixmap = _pil_to_qpixmap(self.ai_image) if self.ai_image is not None else None
        self.show_ai_result = img is not None
        self.update()

    def set_show_ai(self, show: bool) -> None:
        self.show_ai_result = bool(show and self.ai_pixmap is not None)
        self.update()

    def invalidate_cache(self) -> None:
        self._layer_cache.clear()
        self.update()

    def _compute_image_rect(self) -> QRectF:
        active_pm = self.ai_pixmap if (self.show_ai_result and self.ai_pixmap is not None) else self.room_pixmap
        if active_pm is None or active_pm.isNull():
            return QRectF()
        margin = 14.0
        avail_w = max(10.0, self.width() - margin * 2)
        avail_h = max(10.0, self.height() - margin * 2)
        iw, ih = active_pm.width(), active_pm.height()
        scale = min(avail_w / max(1, iw), avail_h / max(1, ih))
        dw, dh = iw * scale, ih * scale
        dx = (self.width() - dw) / 2.0
        dy = (self.height() - dh) / 2.0
        return QRectF(dx, dy, dw, dh)

    def _layer_rect_px(self, layer: dict, img_rect: QRectF) -> QRectF:
        return QRectF(
            img_rect.x() + float(layer.get("x", 0.2)) * img_rect.width(),
            img_rect.y() + float(layer.get("y", 0.1)) * img_rect.height(),
            float(layer.get("w", 0.5)) * img_rect.width(),
            float(layer.get("h", 0.6)) * img_rect.height(),
        )

    def _handle_rects(self, rect: QRectF) -> dict[str, QRectF]:
        hs = self.HANDLE_SIZE
        half = hs / 2.0
        cx, cy = rect.center().x(), rect.center().y()
        return {
            "tl": QRectF(rect.left() - half, rect.top() - half, hs, hs),
            "t": QRectF(cx - half, rect.top() - half, hs, hs),
            "tr": QRectF(rect.right() - half, rect.top() - half, hs, hs),
            "r": QRectF(rect.right() - half, cy - half, hs, hs),
            "br": QRectF(rect.right() - half, rect.bottom() - half, hs, hs),
            "b": QRectF(cx - half, rect.bottom() - half, hs, hs),
            "bl": QRectF(rect.left() - half, rect.bottom() - half, hs, hs),
            "l": QRectF(rect.left() - half, cy - half, hs, hs),
        }

    def _get_layer_pixmap(self, layer: dict, w_px: int, h_px: int) -> QPixmap:
        # Bulatkan ke kelipatan 6px saat drag agar cache tetap ringan & cepat
        rw = max(16, int(round(w_px / 6.0) * 6))
        rh = max(16, int(round(h_px / 6.0) * 6))
        key = (
            layer.get("uid", id(layer)),
            rw,
            rh,
            layer.get("kategori", "Gorden"),
            layer.get("nama", ""),
            layer.get("foto_path", ""),
            layer.get("color_hex", "#7A8278"),
            int(layer.get("pleat_count", 8)),
            round(float(layer.get("split_open", 0.0)), 2),
            round(float(layer.get("opacity", 0.96)), 2),
            bool(layer.get("has_shadow", True)),
        )
        cached = self._layer_cache.get(key)
        if cached is not None:
            return cached
        pil_img = render_curtain_layer(
            width_px=rw,
            height_px=rh,
            kategori=layer.get("kategori", "Gorden"),
            foto_path=layer.get("foto_path", ""),
            color_hex=layer.get("color_hex", "#7A8278"),
            pleat_count=int(layer.get("pleat_count", 8)),
            split_open=float(layer.get("split_open", 0.0)),
            opacity=float(layer.get("opacity", 0.96)),
            has_shadow=bool(layer.get("has_shadow", True)),
            nama=layer.get("nama", ""),
        )
        pm = _pil_to_qpixmap(pil_img)
        if len(self._layer_cache) > 64:
            self._layer_cache.clear()
        self._layer_cache[key] = pm
        return pm

    def paintEvent(self, event):
        t = theme_manager.tokens()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

        painter.fillRect(self.rect(), QColor(t["bg_subtle"]))

        active_pm = self.ai_pixmap if (self.show_ai_result and self.ai_pixmap is not None) else self.room_pixmap
        if active_pm is None or active_pm.isNull():
            pen = QPen(QColor(t["text_muted"]))
            painter.setPen(pen)
            painter.drawText(
                self.rect(),
                Qt.AlignmentFlag.AlignCenter,
                "Belum ada foto ruangan.\nKlik 'Buka Foto' untuk memulai simulasi pemasangan.",
            )
            painter.end()
            return

        self._img_rect = self._compute_image_rect()
        painter.drawPixmap(self._img_rect.toRect(), active_pm)

        if not self.show_ai_result:
            # Render setiap layer di dalam area foto ruangan
            painter.save()
            painter.setClipRect(self._img_rect)
            for layer in self.layers:
                lr = self._layer_rect_px(layer, self._img_rect)
                pm = self._get_layer_pixmap(layer, int(lr.width()), int(lr.height()))
                painter.drawPixmap(lr.toRect(), pm)
            painter.restore()

            # Gambar frame seleksi & handle pada layer aktif (disembunyikan saat animasi)
            if not self.is_animating and 0 <= self.selected_index < len(self.layers):
                sel_rect = self._layer_rect_px(self.layers[self.selected_index], self._img_rect)
                accent_color = QColor(t["accent"])
                pen = QPen(accent_color, 1.5, Qt.PenStyle.DashLine)
                painter.setPen(pen)
                painter.setBrush(Qt.BrushStyle.NoBrush)
                painter.drawRect(sel_rect)

                painter.setPen(QPen(accent_color, 1.2))
                painter.setBrush(QColor("#FFFFFF"))
                for hr in self._handle_rects(sel_rect).values():
                    painter.drawRect(hr)

        painter.end()

    def _hit_test_handle(self, pos: QPointF) -> str | None:
        if self.show_ai_result or not (0 <= self.selected_index < len(self.layers)):
            return None
        sel_rect = self._layer_rect_px(self.layers[self.selected_index], self._img_rect)
        for name, hr in self._handle_rects(sel_rect).items():
            if hr.adjusted(-4, -4, 4, 4).contains(pos):
                return name
        return None

    def _cursor_for_handle(self, handle: str | None) -> Qt.CursorShape:
        if handle in ("tl", "br"):
            return Qt.CursorShape.SizeFDiagCursor
        if handle in ("tr", "bl"):
            return Qt.CursorShape.SizeBDiagCursor
        if handle in ("l", "r"):
            return Qt.CursorShape.SizeHorCursor
        if handle in ("t", "b"):
            return Qt.CursorShape.SizeVerCursor
        return Qt.CursorShape.ArrowCursor

    def mousePressEvent(self, event):
        if (
            event.button() != Qt.MouseButton.LeftButton
            or self.show_ai_result
            or self.is_animating
            or self.room_pixmap is None
        ):
            return
        pos = event.position()
        self._img_rect = self._compute_image_rect()

        # 1. Cek handle layer aktif
        handle = self._hit_test_handle(pos)
        if handle:
            layer = self.layers[self.selected_index]
            self._drag_mode = handle
            self._drag_start_pos = pos
            self._drag_orig_rect = (
                float(layer["x"]),
                float(layer["y"]),
                float(layer["w"]),
                float(layer["h"]),
            )
            return

        # 2. Cek klik layer dari paling atas ke bawah
        hit_idx = -1
        for idx in range(len(self.layers) - 1, -1, -1):
            lr = self._layer_rect_px(self.layers[idx], self._img_rect)
            if lr.contains(pos):
                hit_idx = idx
                break

        self.selected_index = hit_idx
        self.layer_selected.emit(hit_idx)
        if hit_idx >= 0:
            layer = self.layers[hit_idx]
            self._drag_mode = "move"
            self._drag_start_pos = pos
            self._drag_orig_rect = (
                float(layer["x"]),
                float(layer["y"]),
                float(layer["w"]),
                float(layer["h"]),
            )
        else:
            self._drag_mode = None
        self.update()

    def mouseMoveEvent(self, event):
        pos = event.position()
        if self._drag_mode is None:
            handle = self._hit_test_handle(pos)
            if handle:
                self.setCursor(self._cursor_for_handle(handle))
            elif (
                not self.show_ai_result
                and self.room_pixmap is not None
                and any(self._layer_rect_px(l, self._img_rect).contains(pos) for l in self.layers)
            ):
                self.setCursor(Qt.CursorShape.OpenHandCursor)
            else:
                self.setCursor(Qt.CursorShape.ArrowCursor)
            return

        if not (0 <= self.selected_index < len(self.layers)) or self._img_rect.width() <= 0:
            return

        dx = (pos.x() - self._drag_start_pos.x()) / self._img_rect.width()
        dy = (pos.y() - self._drag_start_pos.y()) / self._img_rect.height()
        ox, oy, ow, oh = self._drag_orig_rect
        layer = self.layers[self.selected_index]

        if self._drag_mode == "move":
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            layer["x"] = max(-0.2, min(1.0 - self.MIN_SIZE, ox + dx))
            layer["y"] = max(-0.2, min(1.0 - self.MIN_SIZE, oy + dy))
        else:
            nx, ny, nw, nh = ox, oy, ow, oh
            if "l" in self._drag_mode:
                new_w = max(self.MIN_SIZE, ow - dx)
                nx = ox + (ow - new_w)
                nw = new_w
            if "r" in self._drag_mode:
                nw = max(self.MIN_SIZE, ow + dx)
            if "t" in self._drag_mode:
                new_h = max(self.MIN_SIZE, oh - dy)
                ny = oy + (oh - new_h)
                nh = new_h
            if "b" in self._drag_mode:
                nh = max(self.MIN_SIZE, oh + dy)
            layer["x"], layer["y"], layer["w"], layer["h"] = nx, ny, nw, nh

        self.update()

    def mouseReleaseEvent(self, event):
        if self._drag_mode is not None:
            self._drag_mode = None
            self.setCursor(Qt.CursorShape.ArrowCursor)
            self.layers_changed.emit()
            self.update()

    def export_composite_pil(self, force_manual: bool = False) -> Image.Image:
        """Menghasilkan gambar gabungan resolusi penuh (RGB PIL.Image)."""
        if not force_manual and self.show_ai_result and self.ai_image is not None:
            return self.ai_image.copy()
        if self.room_image is None:
            raise ValueError("Belum ada foto ruangan yang dibuka.")
        return compose_simulation(self.room_image, self.layers)
