import numpy as np
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QImage, QPixmap, QPainter
from PySide6.QtWidgets import QGraphicsScene, QGraphicsView, QGraphicsPixmapItem


def array_to_qpixmap(arr: np.ndarray) -> QPixmap:
    if arr is None:
        return QPixmap()
    h, w, c = arr.shape
    fmt = QImage.Format.Format_RGBA8888 if c == 4 else QImage.Format.Format_RGB888
    image = QImage(arr.tobytes(), w, h, w * c, fmt)
    return QPixmap.fromImage(image)


class MapCanvas(QGraphicsView):
    province_clicked = Signal(int)
    province_hovered = Signal(int)
    province_painted = Signal(int)
    painting_finished = Signal(set)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._scene = QGraphicsScene(self)
        self.setScene(self._scene)
        self._base_pixmap_item = None
        self._overlay_item = None
        self._highlight_item = None
        self._map_engine = None
        self._current_mode = 'political'
        self._selected_provinces = set()
        self._paint_mode = False
        self._paint_country = ''
        self._painting = False
        self._painted_provinces = set()
        self._setup_view()

    def _setup_view(self):
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)

    def load_map(self, engine):
        self._map_engine = engine
        self._scene.clear()
        self._base_pixmap_item = None
        self._overlay_item = None
        self._highlight_item = None

        if engine._bmp_array is None:
            return

        base_image = QImage(engine._bmp_array.tobytes(), engine._bmp_array.shape[1], engine._bmp_array.shape[0], engine._bmp_array.shape[1] * 3, QImage.Format.Format_RGB888)
        base_pixmap = QPixmap.fromImage(base_image)
        self._base_pixmap_item = self._scene.addPixmap(base_pixmap)
        self._base_pixmap_item.setZValue(0)

        self._update_overlay()

    def _update_overlay(self):
        if not self._map_engine or self._map_engine._bmp_array is None:
            return

        if self._current_mode == 'life_rating':
            overlay_arr = self._map_engine.generate_life_rating_overlay()
        else:
            overlay_arr = self._map_engine.generate_political_overlay()

        if overlay_arr is None:
            return

        overlay_pixmap = array_to_qpixmap(overlay_arr)
        if self._overlay_item is None:
            self._overlay_item = self._scene.addPixmap(overlay_pixmap)
            self._overlay_item.setZValue(1)
        else:
            self._overlay_item.setPixmap(overlay_pixmap)

        self._overlay_item.setOpacity(0.6)

    def highlight_provinces(self, province_ids, color_rgba=(255, 255, 0, 200)):
        if self._map_engine is None or self._map_engine._bmp_array is None:
            return

        h, w, _ = self._map_engine._bmp_array.shape
        overlay = np.zeros((h, w, 4), dtype=np.uint8)

        for pid in province_ids:
            prov = self._map_engine.mod_data.provinces.get(pid)
            if prov:
                mask = np.all(self._map_engine._bmp_array == list(prov.color), axis=2)
                overlay[mask, 0:4] = color_rgba

        if self._highlight_item is None:
            self._highlight_item = self._scene.addPixmap(array_to_qpixmap(overlay))
            self._highlight_item.setZValue(2)
        else:
            self._highlight_item.setPixmap(array_to_qpixmap(overlay))

        self._highlight_item.setOpacity(0.8)

    def set_paint_mode(self, enabled, country_tag=''):
        self._paint_mode = enabled
        self._paint_country = country_tag
        self._painting = False
        self._painted_provinces.clear()
        self.setCursor(Qt.CrossCursor if enabled else Qt.ArrowCursor)


    def set_mode(self, mode: str):
        self._current_mode = mode
        self._update_overlay()

    def select_province(self, province_id: int):
        if not self._map_engine:
            return
        if self._highlight_item:
            self._scene.removeItem(self._highlight_item)
            self._highlight_item = None

        overlay_arr = self._map_engine.highlight_province(province_id, (255, 255, 0, 204))
        if overlay_arr is None:
            return

        pixmap = array_to_qpixmap(overlay_arr)
        self._highlight_item = self._scene.addPixmap(pixmap)
        self._highlight_item.setZValue(2)
        self._highlight_item.setOpacity(0.8)

    def wheelEvent(self, event):
        factor = 1.15 if event.angleDelta().y() > 0 else 1 / 1.15
        self.scale(factor, factor)

    def mousePressEvent(self, event):
        if not self._map_engine:
            super().mousePressEvent(event)
            return

        scene_pos = self.mapToScene(event.position().toPoint())
        x, y = int(scene_pos.x()), int(scene_pos.y())
        province_id = self._map_engine.get_province_at(x, y)

        if event.button() == Qt.MouseButton.LeftButton and self._paint_mode:
            self._painting = True
            if province_id and province_id not in self._painted_provinces:
                self._painted_provinces.add(province_id)
                self.province_painted.emit(province_id)
            return

        if event.button() == Qt.MouseButton.LeftButton and province_id:
            self.province_clicked.emit(province_id)

        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._map_engine:
            scene_pos = self.mapToScene(event.position().toPoint())
            x, y = int(scene_pos.x()), int(scene_pos.y())
            province_id = self._map_engine.get_province_at(x, y)
            if province_id:
                self.province_hovered.emit(province_id)

            if self._paint_mode and self._painting and province_id and province_id not in self._painted_provinces:
                self._painted_provinces.add(province_id)
                self.province_painted.emit(province_id)

        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self._paint_mode and self._painting and event.button() == Qt.MouseButton.LeftButton:
            self._painting = False
            self.painting_finished.emit(self._painted_provinces.copy())
        super().mouseReleaseEvent(event)

    def center_on_province(self, province_id: int):
        if not self._map_engine:
            return
        centroid = self._map_engine.get_province_centroid(province_id)
        if centroid:
            self.centerOn(centroid[0], centroid[1])
