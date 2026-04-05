from PySide6.QtWidgets import (QWizard, QWizardPage, QVBoxLayout, QHBoxLayout, QLabel,
                               QLineEdit, QComboBox, QSpinBox, QCheckBox, QPushButton,
                               QMessageBox, QGraphicsView, QGraphicsScene, QGraphicsPixmapItem)
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap, QPainter, QPen, QColor, QBrush
import numpy as np
from core.models import Province
from ui.map_canvas import array_to_qpixmap
from .province_panel import TRADE_GOODS


class BasicInfoPage(QWizardPage):
    def __init__(self, mod_data, parent=None):
        super().__init__(parent)
        self.mod_data = mod_data
        self.setTitle('Basic Information for New Province')
        self.setSubTitle('Enter the initial data for the province.')

        layout = QVBoxLayout()

        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText('Province name')
        layout.addWidget(QLabel('Name:'))
        layout.addWidget(self.name_edit)

        self.owner_combo = QComboBox()
        self.owner_combo.addItems([''] + sorted(mod_data.countries.keys()))
        layout.addWidget(QLabel('Owner:'))
        layout.addWidget(self.owner_combo)

        self.trade_combo = QComboBox()
        self.trade_combo.addItems([''] + TRADE_GOODS)
        layout.addWidget(QLabel('Trade Goods:'))
        layout.addWidget(self.trade_combo)

        self.life_spin = QSpinBox()
        self.life_spin.setRange(0, 99)
        self.life_spin.setValue(30)
        layout.addWidget(QLabel('Life Rating:'))
        layout.addWidget(self.life_spin)

        self.sea_check = QCheckBox('Is sea province')
        layout.addWidget(self.sea_check)

        self.setLayout(layout)

        self.registerField('name*', self.name_edit)
        self.registerField('owner', self.owner_combo, "currentText", self.owner_combo.currentTextChanged)
        self.registerField('trade_goods', self.trade_combo, "currentText", self.trade_combo.currentTextChanged)
        self.registerField('life_rating', self.life_spin)
        self.registerField('is_sea', self.sea_check)


class PaintCanvas(QGraphicsView):
    def __init__(self, scene, paint_page):
        super().__init__(scene)
        self.paint_page = paint_page
        self.setDragMode(QGraphicsView.DragMode.NoDrag)
        self._panning = False
        self._last_pos = None

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.RightButton:
            self._panning = True
            self._last_pos = event.pos()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
        elif event.button() == Qt.MouseButton.LeftButton:
            self.paint_page.painting = True
            self.paint_page._paint_at(event.pos())
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._panning:
            delta = event.pos() - self._last_pos
            self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() - delta.x())
            self.verticalScrollBar().setValue(self.verticalScrollBar().value() - delta.y())
            self._last_pos = event.pos()
        elif self.paint_page.painting:
            self.paint_page._paint_at(event.pos())
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.RightButton:
            self._panning = False
            self.setCursor(Qt.CursorShape.ArrowCursor)
        elif event.button() == Qt.MouseButton.LeftButton:
            self.paint_page.painting = False
        else:
            super().mouseReleaseEvent(event)

    def wheelEvent(self, event):
        zoom_in_factor = 1.25
        zoom_out_factor = 1 / zoom_in_factor
        if event.angleDelta().y() > 0:
            self.scale(zoom_in_factor, zoom_in_factor)
        else:
            self.scale(zoom_out_factor, zoom_out_factor)


class PaintPage(QWizardPage):
    def __init__(self, map_engine, parent=None):
        super().__init__(parent)
        self.map_engine = map_engine
        self.painted_pixels = set()
        self.rect_items = []
        self.setTitle('Paint the new province on the map')
        self.setSubTitle('Click and drag to draw the area of the new province.')

        layout = QVBoxLayout()

        self.scene = QGraphicsScene()
        self.canvas = PaintCanvas(self.scene, self)
        self.canvas.setMinimumSize(400, 300)

        if map_engine._bmp_array is not None:
            base_image = array_to_qpixmap(map_engine._bmp_array)
            self.base_item = self.scene.addPixmap(base_image)

        layout.addWidget(self.canvas)

        btn_layout = QHBoxLayout()
        self.clear_btn = QPushButton('Clear')
        self.clear_btn.clicked.connect(self.clear_paint)
        btn_layout.addWidget(self.clear_btn)

        layout.addLayout(btn_layout)
        self.setLayout(layout)

        self.painting = False
        self.brush = QBrush(QColor(255, 255, 0, 150))
        self.pen = QPen(Qt.PenStyle.NoPen)

    def _paint_at(self, pos):
        scene_pos = self.canvas.mapToScene(pos)
        x, y = int(scene_pos.x()), int(scene_pos.y())
        if self.map_engine._bmp_array is None:
            return
        h, w = self.map_engine._bmp_array.shape[0], self.map_engine._bmp_array.shape[1]
        
        for dx in range(-1, 2):
            for dy in range(-1, 2):
                px, py = x + dx, y + dy
                if 0 <= px < w and 0 <= py < h:
                    if (py, px) not in self.painted_pixels:
                        self.painted_pixels.add((py, px))
                        item = self.scene.addRect(px, py, 1, 1, self.pen, self.brush)
                        self.rect_items.append(item)

    def clear_paint(self):
        self.painted_pixels.clear()
        for item in self.rect_items:
            self.scene.removeItem(item)
        self.rect_items.clear()

    def validatePage(self):
        if not self.painted_pixels:
            QMessageBox.warning(self, 'Error', 'You must paint at least one pixel for the new province.')
            return False
        return True


class ConfirmationPage(QWizardPage):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setTitle('Confirmation')
        self.setSubTitle('Review the details before creating the province.')

        layout = QVBoxLayout()
        self.summary_label = QLabel()
        layout.addWidget(self.summary_label)
        self.setLayout(layout)

    def initializePage(self):
        wizard = self.wizard()
        name = wizard.field('name')
        owner = wizard.field('owner')
        trade = wizard.field('trade_goods')
        life = wizard.field('life_rating')
        is_sea = wizard.field('is_sea')
        pixels = len(wizard.page(1).painted_pixels)

        self.summary_label.setText(f"""
Name: {name}
Owner: {owner}
Trade Goods: {trade}
Life Rating: {life}
Sea Province: {'Yes' if is_sea else 'No'}
Painted pixels: {pixels}
""")


class NewProvinceWizard(QWizard):
    province_created = Signal(Province)

    def __init__(self, mod_data, map_engine, parent=None):
        super().__init__(parent)
        self.mod_data = mod_data
        self.map_engine = map_engine

        self.setWindowTitle('New Province')
        self.setWizardStyle(QWizard.WizardStyle.ModernStyle)

        self.addPage(BasicInfoPage(mod_data))
        self.addPage(PaintPage(map_engine))
        self.addPage(ConfirmationPage())

        self.button(QWizard.WizardButton.FinishButton).clicked.connect(self.on_finish)

    def on_finish(self):
        # Emit signal after successful creation
        pass
